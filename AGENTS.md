# 日本法令リポジトリ利用ガイド (ChatGPT / Codex / エージェント向け)

このリポジトリは日本の全法令（e-Gov 法令データ、約 9,000 件）を `laws/` 配下に Markdown 形式で収録しています。

## 1. GitHub コネクタ（ファイル検索・閲覧のみ）で調べる場合
ファイル名は法令 ID（例: `129AC0000000089.md`）になっているため、**最初に必ずインデックスを検索してパスを特定**してください。

1. ルートの **`INDEX.md`**（主要法令クイック一覧＋全法令一覧）または **`index/<カテゴリ>.md`**（`constitution.md` / `act.md` / `cabinet-order.md` / `ministerial-ordinance.md` / `rule.md` / `imperial-order.md`）を法令名・略称で検索する
2. 見つかった `laws/.../*.md` ファイルを開き、該当する条文を原文のまま正確に引用して回答する

## 2. Codex 等（Python 実行可能な環境）で調べる場合
外部通信不要・Python 3 標準ライブラリのみで動くオフライン検索 CLI を利用できます。

```bash
python3 -I .agents/skills/houritsu-offline/scripts/houritsu_cli.py find 民法
python3 -I .agents/skills/houritsu-offline/scripts/houritsu_cli.py article 民法 709 709の2
python3 -I .agents/skills/houritsu-offline/scripts/houritsu_cli.py grep 労基法 "解雇 予告" -a
```

詳細は `.agents/skills/houritsu-offline/SKILL.md` を参照してください。
