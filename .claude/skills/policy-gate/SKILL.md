---
name: policy-gate
description: >
  公開前ゲート。1本ずつ、人のチェック済みか、この動画ならではの中身、素材の権利、AI合成の開示、なりすまし、見返り型の登録・高評価の依頼、タイトルと中身の食い違いを点検し、PASS / HOLD を出す。
  「公開前チェックして」「この動画出していい？」「ゲートを通して」「規約的に大丈夫か見て」と言われたとき、およびアップロードの前に必ず使う。
---

# policy-gate（公開前ゲート）

## 実行
```
python3 scripts/policy_gate.py --video <動画フォルダの絶対パス> --portfolio <台帳の絶対パス>
echo $?
```
0 = PASS、2 = HOLD。結果は `<動画フォルダ>/gate.md`。meta.json のひな形は `templates/meta.json`。

## HOLD になる主なもの
- 人のチェック前（reviewer・reviewed_at・watched_full）、事実の裏取り前（claims_checked）
- この動画で足した自分だけの中身（original_contribution）が無い・短い
- 権利が確かめられていない素材。他人の映像の引用なのに解説が無い・本編の3割超
- 本物らしい合成・改変があるのに未開示。実在の人に言わせる合成、自分以外の声のクローン
- タイトルに「公式」「本人」など、見返り型の登録・高評価の依頼
- タイトルの約束を回収する文（title_promise_line）が台本に無い

## 決まり
- **human_review を AI が埋めない。** チェック担当が本編を最後まで見て、自分で書く
- HOLD の理由を消すために meta.json の値だけ書き換えない（実物を直す）
- PASS でも、アップロードはご本人が YouTube Studio で行う。PASS は規約違反でないことの保証ではない
- 迷ったら `docs/POLICY_RULES.md` の公式ページを開いて読む。読めなかったら「確かめられなかった」と伝える
