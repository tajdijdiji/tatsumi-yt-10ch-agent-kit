---
name: portfolio-report
description: >
  全チャンネルの登録者・総再生・動画数を YouTube Data API v3（channels.list・読み取りだけ）で取り、前回と比べたレポートを作る。キーが無ければ dry-run でサンプルを使う。
  「全チャンネルの数字を見せて」「今週の伸びは？」「チャンネル別レポート」「10chの数字をまとめて」と言われたときに使う。
---

# portfolio-report（チャンネル別の数字）

## 実行
```
# キー無し（サンプルで形を確かめる）
python3 scripts/yt_stats.py --portfolio examples/portfolio.json --dry-run --snapshots <一時フォルダ> --out <一時フォルダ>/report.md

# 本番（.env に YOUTUBE_API_KEY）
python3 scripts/yt_stats.py --portfolio <台帳の絶対パス> --snapshots <作業フォルダ>/snapshots --out <作業フォルダ>/reports/<YYYY-MM-DD>.md
```

## 知っておくこと（公式ドキュメントより）
- channels.list は1回 1 ユニット。id 指定は1回で最大50チャンネル。既定の割り当ては、その他のエンドポイント合計で 10,000 ユニット／日
- 登録者数は上3桁に丸められる。非公開設定のチャンネルは登録者数が返らない
- 動画ごとの再生時間・クリック率などは、YouTube Studio か YouTube Analytics API（OAuth が必要）で見る
- API キーで取った数字は取得から30日で消える（YouTube API デベロッパー ポリシー III.E.4.b・d。docs/POLICY_RULES.md 6-1）。増減は30日以内の記録とだけ比べる
- チャンネルをまたいだ合計・順位・比率は作らない（同 III.E.2・III.E.4.h）

## 伝え方
- 取った時刻を必ず添える
- 伸びたチャンネルより、**落ちた・止まったチャンネル**を先に伝え、「本数を増やす」ではなく「1本の中身を見直す」案を出す
- 数字が悪いチャンネルを止める・まとめる判断は、ご本人が決める

## やらないこと
- 書き込み系の API（アップロード・編集・コメント）の呼び出し
- 他人のチャンネルの画面のスクレイピング
- キーを画面に出すこと
