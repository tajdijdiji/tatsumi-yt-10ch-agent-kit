---
name: weekly-production
description: >
  全チャンネルの今週の制作表を作る。人のチェック時間を超える分は来週へ回し、独自の要素が書かれていない動画は公開枠に入れない。準備中のチャンネルは公開しない。
  「今週の制作表を作って」「10chの段取りを出して」「今週どれを出す？」「キューにネタを足して」と言われたときに使う。
---

# weekly-production（全チャンネルの週の制作表）

## 毎週月曜
```
python3 scripts/plan_week.py --portfolio <台帳の絶対パス> --queue <キューの絶対パス> --out <作業フォルダ>/weekly/<YYYY-MM-DD>.md
```
`--start` を省くと次の月曜から。

## キュー（queue.csv）の書き方
列：channel, video_id, title, stage, priority, original_point
- stage：idea → script → edit → review（人のチェック待ち）→ ready → published
- original_point：**この1本で足す自分だけの要素**。空だと公開枠に入らない
- ネタを足すときは、ご本人の体験・撮れる物から出たものを優先。他人のヒット動画のタイトルを言い換えたネタは足さない

## 伝え方（全文を貼らない）
- 今週の公開予定 ◯本（ch別）／人のチェック ◯分／使える ◯分
- 来週へ回したもの・空けた枠 ◯件。**空いた枠を量産で埋めない**。埋めるかどうかはご本人が決める
- 公開の前日までに、各動画で originality-check と policy-gate を通す

## やらないこと
- アップロード・予約公開・公開設定の変更（ご本人が YouTube Studio で行う）
- チェック時間を減らして本数を増やす提案
