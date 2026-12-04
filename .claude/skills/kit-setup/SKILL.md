---
name: kit-setup
description: >
  10ch運用キットの初期設定と試し運転。Python の確認、selftest、作業フォルダ（台帳・キュー・動画フォルダ）の用意までを行う。
  「キットの初期設定をして」「セットアップして」「動くか確かめて」「試し運転して」と言われたとき、または最初に使うときに使う。
---

# kit-setup（初期設定と試し運転）

## 手順
1. 道具の確認
   ```
   python3 --version
   ```
   3.8 以上なら OK。追加のライブラリは要りません（標準ライブラリのみ）。
2. 試し運転（サンプルだけで全スクリプトを動かす。キー不要）
   ```
   python3 scripts/selftest.py
   ```
   最後に「10 / 10 通りました」と出れば OK。終了コードも 0 か確かめる（パイプを通さずに `echo $?`）。
3. 作業フォルダを作る（ご本人に場所を聞く。既定は `~/yt10ch`）。**絶対パスで扱う**
   ```
   mkdir -p ~/yt10ch/videos
   cp templates/portfolio.json ~/yt10ch/portfolio.json
   cp templates/queue.csv ~/yt10ch/queue.csv
   ```
4. CLAUDE.md の「フォルダの地図」に、作業フォルダの絶対パスを書く（`echo $HOME` で確かめてから）
5. 数字を取りたい場合だけ：`.env.example` を `.env` にコピーし、ご本人に YouTube Data API のキーを入れてもらう。
   **キーを画面に出さない・読み上げない・コミットしない。** キー無しでも数字以外は全部使えます

## 伝え方
- 「試し運転 10/10 OK・作業フォルダ <絶対パス>・次は portfolio-design で1ch目を設計」の3点を短く
- 失敗したら、エラー全文をそのまま見せる（要約しない）
