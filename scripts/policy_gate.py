#!/usr/bin/env python3
"""公開前ゲート：1本ずつ、YouTube の規約に引っかかりやすい所を機械で点検し、人のチェック済みかを確かめる。

  python3 scripts/policy_gate.py --video examples/videos/ch01/V0101 --portfolio examples/portfolio.json

判定
  PASS : 機械で見つかる問題なし、かつ人のチェック済み → ご本人が YouTube Studio でアップロードしてよい
  HOLD : 直す所あり（理由を gate.md に書く）。直すまで公開しない

このゲートは「最低限」です。通っても規約違反でないことの保証にはなりません。
終了コード: 0=PASS / 2=HOLD / 1=入力エラー
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (CLICKBAIT_WATCH, ENGAGEMENT_BAIT, IMPERSONATION_WORDS, die, find_words,  # noqa: E402
                    load_json, norm, now_str, write_text)

OK_LICENSES = {"own", "public-domain", "cc0", "cc-by", "stock-licensed", "permission", "quote-with-commentary"}
MAX_TAGS_WARN = 15


def check(meta, script, channel):
    hold, warn = [], []
    title = meta.get("title", "")
    desc = meta.get("description", "")

    # 1 人のチェック
    hr = meta.get("human_review") or {}
    if not hr.get("reviewer") or not hr.get("reviewed_at"):
        hold.append("人のチェックが済んでいません（human_review の reviewer と reviewed_at）")
    if not hr.get("watched_full"):
        hold.append("チェック担当が本編を最後まで見ていません（watched_full が true でない）")
    if channel and hr.get("reviewer") and channel.get("human_reviewer") and \
            norm(hr["reviewer"]) not in norm(channel["human_reviewer"]):
        warn.append("チェックした人（%s）が台帳の担当（%s）と違います" % (hr["reviewer"], channel["human_reviewer"]))
    if not meta.get("claims_checked"):
        hold.append("数字・事実の裏取りが済んでいません（claims_checked）")

    # 2 この動画ならではの中身（再利用・量産対策）
    oc = (meta.get("original_contribution") or "").strip()
    if len(oc) < 20:
        hold.append("この動画で足した自分だけの中身（original_contribution）が短すぎます（20文字以上で具体的に）")
    if len(norm(script)) < 300:
        warn.append("台本が短いです（%d 文字）。中身が薄く見えないか確かめてください" % len(norm(script)))

    # 3 素材の権利
    for i, m in enumerate(meta.get("materials", []), 1):
        lic = (m.get("license") or "").lower()
        src = m.get("source", "")
        if lic not in OK_LICENSES:
            hold.append("素材%d（%s）: 権利が確かめられていません（license=%s）" % (i, src or m.get("type", "?"), lic or "空"))
        if lic == "quote-with-commentary" and not (m.get("commentary") or "").strip():
            hold.append("素材%d: 他人の映像の引用なのに、何を解説・批評しているか（commentary）が空です" % i)
        if m.get("type") == "clip" and lic != "own" and m.get("share_of_video", 0) > 0.3:
            hold.append("素材%d: 他人の映像が本編の %d%% を占めています。自分の解説が主になるよう作り直す" % (i, int(m["share_of_video"] * 100)))
        if lic in ("cc-by",) and src and norm(src) not in norm(desc):
            warn.append("素材%d: CC BY は表記が必要です。概要欄に出典（%s）が見当たりません" % (i, src))

    # 4 AI・合成の開示となりすまし
    ai = meta.get("ai_usage") or {}
    need_disclose = any([ai.get("realistic_synthetic_visuals"), ai.get("altered_real_footage"),
                         ai.get("ai_music_main"), ai.get("real_person_made_to_say")])
    if ai.get("real_person_made_to_say") and not ai.get("real_person_consent"):
        hold.append("実在の人が言っていないことを言うように作っています。本人の同意の記録が無い限り使えません（なりすまし）")
    if ai.get("cloned_voice_of") and ai.get("cloned_voice_of") not in ("self", "本人"):
        hold.append("自分以外の声のクローン（%s）は使えません（なりすまし）" % ai.get("cloned_voice_of"))
    if need_disclose and meta.get("altered_content_disclosed") is not True:
        hold.append("本物らしく見える合成・改変があります。アップロード時に合成・改変コンテンツの開示（YouTube Studio のアップロード画面の該当項目）を「はい」にし、altered_content_disclosed を true に")
    if not need_disclose and meta.get("altered_content_disclosed") is None:
        warn.append("合成・改変の開示が要るか、人が判断して altered_content_disclosed に true/false を書いてください")

    # 5 タイトル・概要・タグ
    imp = find_words(title, IMPERSONATION_WORDS)
    if imp and not (channel or {}).get("official_rights_note"):
        hold.append("タイトルに %s（公式・本人を装う語）" % "・".join(imp))
    bait = find_words(title + " " + desc, ENGAGEMENT_BAIT)
    if bait:
        hold.append("見返りで登録・高評価を集める表現: %s（エンゲージメントの操作）" % "・".join(bait))
    cb = find_words(title + " " + meta.get("thumbnail_text", ""), CLICKBAIT_WATCH)
    promise = (meta.get("title_promise_line") or "").strip()
    if not promise:
        hold.append("タイトルの約束を本編のどこで回収するか（title_promise_line）が空です")
    elif norm(promise) not in norm(script):
        hold.append("title_promise_line の文が台本に見つかりません。タイトルと中身が食い違っていないか確かめる")
    if cb:
        warn.append("煽りやすい語 %s。本編で本当にその通りか、人が確かめてください" % "・".join(cb))
    tags = meta.get("tags", [])
    if len(tags) > MAX_TAGS_WARN:
        warn.append("タグが %d 個。動画と関係のある語だけに絞る" % len(tags))
    for name in meta.get("other_creator_names_in_metadata", []):
        if not meta.get("other_creator_reason"):
            hold.append("他の人・チャンネルの名前（%s）をタイトル・タグ・概要に入れる理由が書かれていません" % name)
    urls = re.findall(r"https?://\S+", desc)
    if len(urls) != len(set(urls)):
        warn.append("概要欄に同じリンクが重複しています")
    return hold, warn


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--video", required=True, help="meta.json と script.md がある動画フォルダ")
    p.add_argument("--portfolio", help="チャンネル台帳（担当者・公式の確認に使う）")
    p.add_argument("--out", help="結果の保存先（省略時は <動画フォルダ>/gate.md）")
    a = p.parse_args()
    mp = os.path.join(a.video, "meta.json")
    sp = os.path.join(a.video, "script.md")
    if not os.path.isfile(mp) or not os.path.isfile(sp):
        die("meta.json と script.md が必要です: " + a.video)
    meta = load_json(mp)
    with open(sp, encoding="utf-8") as f:
        script = f.read()
    channel = None
    if a.portfolio:
        for c in load_json(a.portfolio).get("channels", []):
            if c.get("id") == meta.get("channel"):
                channel = c
        if channel is None:
            warn_ch = "台帳に %s がありません" % meta.get("channel")
            print("注意: " + warn_ch)
        elif channel.get("status") != "active":
            print("注意: %s は台帳上まだ active ではありません（試作として扱う）" % channel["id"])
    hold, warn = check(meta, script, channel)
    verdict = "HOLD" if hold else "PASS"
    L = ["# 公開前ゲート: %s" % verdict, "", "- 点検した時刻: " + now_str(),
         "- 動画: %s「%s」" % (os.path.abspath(a.video), meta.get("title", "")), ""]
    L += ["- 直す: " + x for x in hold] or ["- 機械の点検で止める理由はありません"]
    L += [""] + ["- 注意: " + x for x in warn]
    L += ["", "PASS でも、アップロードはご本人が YouTube Studio で行います。PASS は規約違反でないことの保証ではありません。"]
    text = "\n".join(L) + "\n"
    out = a.out or os.path.join(a.video, "gate.md")
    write_text(out, text)
    print("保存: " + os.path.abspath(out))
    print(text)
    sys.exit(2 if hold else 0)


if __name__ == "__main__":
    main()
