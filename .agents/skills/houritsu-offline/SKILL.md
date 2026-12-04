---
name: houritsu-offline
description: |
  リポジトリ内の全法令Markdown（laws/）を完全オフラインで検索・条文取得するスキル。外部通信不要・Python 3標準ライブラリのみ。
  使う場面: インターネット接続がない環境で「○○法○条を調べて」「○○という文言が含まれる法令を探して」「○○法の目次」など日本の法令を調査するとき。
compatibility: Python 3 標準ライブラリのみで動作（外部依存・ネットワーク不要）。
---

# houritsu-offline

リポジトリ内の `laws/` 配下の全法令 Markdown を直接検索・抽出する完全オフライン用 CLI です。

実行: `python3 -I .agents/skills/houritsu-offline/scripts/houritsu_cli.py <cmd> ...`

## コマンド
| cmd | 用途 | 例 |
|---|---|---|
| `find` | 法令名・略称・ID検索 | `find 民法` / `find 個情法` |
| `law` | 法令メタデータ表示 | `law 民法` |
| `article` | 条文取得（複数・範囲可） | `article 民法 709 709の2 1..5` |
| `toc` | 目次取得（`-g`で絞込） | `toc 民法 -g 不法行為` |
| `grep` | 特定法令内の全文検索（`-a`でAND） | `grep 労基法 "解雇 予告" -a` |
| `search` | 全法令横断検索（`-a`でAND） | `search "個人データ 漏えい" --type act -a` |

条指定: `709` `709の2` `709-2` `1..5`（範囲） `1,3,5`（カンマ区切り）。附則は `--suppl`。

## 必須ルール
1. 条文は記憶で書かず、必ず `article` の出力を原文のまま引用すること。
2. 該当リポジトリのデータ基準日（各ファイル先頭の `amendment.enforced` や `revision_id`）を確認し、最新改正の反映状況に留意すること。
