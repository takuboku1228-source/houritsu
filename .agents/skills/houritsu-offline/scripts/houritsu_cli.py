#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""houritsu_cli.py - Kohei-Wada/houritsu 用 完全オフライン法令検索CLI（Python 3標準ライブラリのみ）"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

ALIASES = {
    "個情法": "個人情報の保護に関する法律",
    "個人情報保護法": "個人情報の保護に関する法律",
    "労基法": "労働基準法",
    "独禁法": "私的独占の禁止及び公正取引の確保に関する法律",
    "薬機法": "医薬品、医療機器等の品質、有効性及び安全性の確保等に関する法律",
    "金商法": "金融商品取引法",
    "行手法": "行政手続法",
    "行訴法": "行政事件訴訟法",
    "行審法": "行政不服審査法",
    "民訴法": "民事訴訟法",
    "刑訴法": "刑事訴訟法",
    "憲法": "日本国憲法",
    "建基法": "建築基準法",
    "道交法": "道路交通法",
    "著作権法": "著作権法",
    "特許法": "特許法",
}

KANJI_DIGITS = {"〇": 0, "零": 0, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
KANJI_UNITS = {"十": 10, "百": 100, "千": 1000}


def find_laws_root() -> Path:
    env_root = os.environ.get("HOURITSU_LAWS_DIR")
    if env_root and Path(env_root).is_dir():
        return Path(env_root)
    here = Path(__file__).resolve()
    for p in [Path.cwd(), *here.parents]:
        cand = p / "laws"
        if cand.is_dir():
            return cand
    raise FileNotFoundError("laws/ ディレクトリが見つかりません (HOURITSU_LAWS_DIR を指定するかリポジトリルートで実行してください)")


def kanji_to_int(s: str) -> int | None:
    if not s:
        return None
    if s.isdigit():
        return int(s)
    total = 0
    cur = 0
    for ch in s:
        if ch in KANJI_DIGITS:
            cur = KANJI_DIGITS[ch]
        elif ch in KANJI_UNITS:
            unit = KANJI_UNITS[ch]
            total += (cur if cur != 0 else 1) * unit
            cur = 0
        else:
            return None
    return total + cur


def normalize_art_key(raw: str) -> str:
    """'709', '709の2', '709-2', '第七百九条の二' -> '709' or '709-2'"""
    s = raw.strip()
    s = s.lstrip("第").replace("条", "")
    s = s.replace("の", "-")
    parts = [p for p in s.split("-") if p]
    nums = []
    for p in parts:
        v = kanji_to_int(p)
        if v is None:
            return raw.strip()
        nums.append(str(v))
    return "-".join(nums)


def parse_frontmatter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    fm_block = text[3:end].strip()
    body = text[end + 4:].lstrip("\r\n")
    meta = {}
    cur_sub = None
    for line in fm_block.splitlines():
        if not line.strip():
            continue
        if line.startswith("  ") and cur_sub and ":" in line:
            k, v = line.strip().split(":", 1)
            meta.setdefault(cur_sub, {})[k.strip()] = v.strip().strip('"')
            continue
        cur_sub = None
        if ":" in line:
            k, v = line.split(":", 1)
            k = k.strip()
            v = v.strip().strip('"')
            if v == "":
                cur_sub = k
                meta[k] = {}
            else:
                meta[k] = None if v == "null" else v
    return meta, body


def read_head_meta(path: Path) -> dict:
    with path.open("r", encoding="utf-8-sig") as f:
        head = f.read(2048)
    meta, _ = parse_frontmatter(head)
    meta["_path"] = str(path)
    return meta


def iter_law_files(root: Path, law_type: str | None = None):
    base = root / law_type if law_type else root
    if not base.is_dir():
        return
    for p in base.rglob("*.md"):
        yield p


def resolve_law(root: Path, query: str) -> list[dict]:
    q = ALIASES.get(query.strip(), query.strip())
    q_low = q.lower()
    exact = []
    partial = []
    for p in iter_law_files(root):
        meta = read_head_meta(p)
        title = meta.get("title") or ""
        abbrev = meta.get("abbrev") or ""
        law_id = meta.get("law_id") or ""
        law_num = meta.get("law_num") or ""
        kana = meta.get("title_kana") or ""
        if q == title or q == law_id or q == law_num or (abbrev and q in abbrev.split("、")):
            exact.append(meta)
        elif (
            q_low in title.lower()
            or q_low in kana.lower()
            or q_low in abbrev.lower()
            or q_low in law_id.lower()
            or q_low in law_num.lower()
        ):
            partial.append(meta)
    return exact if exact else partial


def pick_one_law(root: Path, query: str) -> tuple[dict, str]:
    matches = resolve_law(root, query)
    if not matches:
        print(f"エラー: 法令が見つかりません: {query}", file=sys.stderr)
        sys.exit(1)
    if len(matches) > 1:
        # タイトルが最短のものを優先候補として表示しつつ、完全一致がなければ上位表示
        matches.sort(key=lambda m: len(m.get("title") or ""))
    chosen = matches[0]
    text = Path(chosen["_path"]).read_text(encoding="utf-8-sig")
    meta, body = parse_frontmatter(text)
    meta["_path"] = chosen["_path"]
    return meta, body


ART_HEADING_RE = re.compile(r"^(#{2,6})\s+第([〇一二三四五六七八九十百千0-9]+条(?:の[〇一二三四五六七八九十百千0-9]+)*)(.*)$")
ANY_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")


def parse_articles(body: str):
    """Return list of dicts: {key, heading, text, is_suppl}"""
    lines = body.splitlines()
    articles = []
    cur = None
    in_suppl = False
    for line in lines:
        m_any = ANY_HEADING_RE.match(line)
        if m_any:
            h_text = m_any.group(2).strip()
            if h_text.startswith("附則") or h_text.startswith("附　則"):
                in_suppl = True
            m_art = ART_HEADING_RE.match(line)
            if m_art:
                if cur:
                    cur["text"] = "\n".join(cur["lines"]).strip()
                    del cur["lines"]
                    articles.append(cur)
                art_label = "第" + m_art.group(2)
                cur = {
                    "key": normalize_art_key(art_label),
                    "heading": line.strip(),
                    "lines": [line],
                    "is_suppl": in_suppl,
                }
                continue
            else:
                if cur:
                    cur["text"] = "\n".join(cur["lines"]).strip()
                    del cur["lines"]
                    articles.append(cur)
                    cur = None
                continue
        if cur is not None:
            cur["lines"].append(line)
    if cur:
        cur["text"] = "\n".join(cur["lines"]).strip()
        del cur["lines"]
        articles.append(cur)
    return articles


def expand_targets(specs: list[str]) -> list[str]:
    targets = []
    for sp in specs:
        for part in sp.split(","):
            part = part.strip()
            if ".." in part:
                a, b = part.split("..", 1)
                na, nb = kanji_to_int(normalize_art_key(a)), kanji_to_int(normalize_art_key(b))
                if na is not None and nb is not None and na <= nb:
                    for n in range(na, nb + 1):
                        targets.append(str(n))
                    continue
            targets.append(normalize_art_key(part))
    return targets


def cmd_find(args, root: Path):
    matches = resolve_law(root, args.query)
    if args.json:
        print(json.dumps(matches[: args.limit], ensure_ascii=False, indent=2))
        return
    if not matches:
        print("該当する法令がありません。")
        return
    for m in matches[: args.limit]:
        print(f"{m.get('law_id')} | {m.get('title')} ({m.get('law_num')}) [{m.get('law_type')}]")


def cmd_law(args, root: Path):
    meta, _ = pick_one_law(root, args.law)
    if args.json:
        print(json.dumps(meta, ensure_ascii=False, indent=2))
        return
    for k, v in meta.items():
        if k != "_path":
            print(f"{k}: {v}")


def cmd_article(args, root: Path):
    meta, body = pick_one_law(root, args.law)
    articles = parse_articles(body)
    pool = [a for a in articles if a["is_suppl"] == args.suppl]
    targets = expand_targets(args.articles)
    out = []
    for t in targets:
        # 完全一致、または枝番 (e.g. 709 -> 709, 709-2? No, exact first, prefix only if single?)
        hits = [a for a in pool if a["key"] == t]
        out.extend(hits)
    if args.json:
        print(json.dumps({"law": meta.get("title"), "law_id": meta.get("law_id"), "articles": out}, ensure_ascii=False, indent=2))
        return
    if not out:
        print(f"該当条文が見つかりません: {meta.get('title')} {args.articles}", file=sys.stderr)
        sys.exit(1)
    print(f"# {meta.get('title')} ({meta.get('law_num')})\n")
    for a in out:
        print(a["text"])
        print()


def cmd_toc(args, root: Path):
    meta, body = pick_one_law(root, args.law)
    print(f"# {meta.get('title')} 目次")
    for line in body.splitlines():
        if ANY_HEADING_RE.match(line):
            if args.grep and args.grep not in line:
                continue
            print(line)


def cmd_grep(args, root: Path):
    meta, body = pick_one_law(root, args.law)
    terms = args.query.split() if args.and_mode else [args.query]
    articles = parse_articles(body)
    hits = []
    for a in articles:
        if all(t in a["text"] for t in terms):
            hits.append(a)
    if args.json:
        print(json.dumps({"law": meta.get("title"), "hits": hits}, ensure_ascii=False, indent=2))
        return
    print(f"# {meta.get('title')} 検索結果 ({len(hits)}件)")
    for a in hits[: args.limit]:
        print(a["text"])
        print("-" * 40)


def cmd_search(args, root: Path):
    terms = args.query.split() if args.and_mode else [args.query]
    results = []
    for p in iter_law_files(root, args.type):
        text = p.read_text(encoding="utf-8-sig")
        if not all(t in text for t in terms):
            continue
        meta, body = parse_frontmatter(text)
        articles = parse_articles(body)
        matched_arts = [a["heading"].lstrip("# ").strip() for a in articles if all(t in a["text"] for t in terms)]
        results.append({
            "law_id": meta.get("law_id"),
            "title": meta.get("title"),
            "law_num": meta.get("law_num"),
            "matched_articles": matched_arts[:10],
        })
        if len(results) >= args.limit:
            break
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return
    for r in results:
        arts = ", ".join(r["matched_articles"]) if r["matched_articles"] else "(前文/見出し等)"
        print(f"{r['law_id']} | {r['title']} ({r['law_num']}) -> {arts}")


def main():
    if sys.stdout.encoding != "utf-8":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except AttributeError:
            pass
    parser = argparse.ArgumentParser(description="houritsu-offline CLI")
    parser.add_argument("--json", action="store_true")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_find = sub.add_parser("find")
    p_find.add_argument("query")
    p_find.add_argument("--limit", type=int, default=20)

    p_law = sub.add_parser("law")
    p_law.add_argument("law")

    p_art = sub.add_parser("article")
    p_art.add_argument("law")
    p_art.add_argument("articles", nargs="+")
    p_art.add_argument("--suppl", action="store_true")

    p_toc = sub.add_parser("toc")
    p_toc.add_argument("law")
    p_toc.add_argument("-g", "--grep", default=None)

    p_grep = sub.add_parser("grep")
    p_grep.add_argument("law")
    p_grep.add_argument("query")
    p_grep.add_argument("-a", "--and-mode", action="store_true")
    p_grep.add_argument("--limit", type=int, default=20)

    p_search = sub.add_parser("search")
    p_search.add_argument("query")
    p_search.add_argument("--type", default=None, help="act, cabinet-order, constitution, imperial-order, ministerial-ordinance, rule")
    p_search.add_argument("-a", "--and-mode", action="store_true")
    p_search.add_argument("--limit", type=int, default=20)

    args = parser.parse_args()
    root = find_laws_root()
    {"find": cmd_find, "law": cmd_law, "article": cmd_article, "toc": cmd_toc, "grep": cmd_grep, "search": cmd_search}[args.cmd](args, root)


if __name__ == "__main__":
    main()
