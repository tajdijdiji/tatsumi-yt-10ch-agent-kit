#!/usr/bin/env python3
"""チャンネル台帳（portfolio.json）の点検。

  python3 scripts/portfolio.py check   --file examples/portfolio.json [--out report.md]
  python3 scripts/portfolio.py can-add --file examples/portfolio.json --channel ch08
  python3 scripts/portfolio.py summary --file examples/portfolio.json

終了コード: 0=NGなし / 2=NGあり / 1=入力エラー
"""
import argparse
import itertools
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (IMPERSONATION_WORDS, ENGAGEMENT_BAIT, die, find_words, jaccard,  # noqa: E402
                    load_json, now_str, shingles, write_text)

MAX_CHANNELS = 10
REQUIRED = ["id", "name", "status", "genre", "audience", "promise", "original_elements",
            "human_reviewer", "review_minutes_per_video", "videos_per_week", "keywords", "materials_policy"]
# 「独自の要素」として弱いもの（これだけでは独自性にならない）
WEAK_ORIGINAL = ["ai生成", "ai音声", "テンプレ", "自動生成", "まとめ", "転載", "切り抜き", "フリー素材", "bgm"]
# 新しいチャンネルを足してよい条件
EXPAND_MIN_WEEKS = 8          # 既存の稼働チャンネルが全部この週数以上続いている
EXPAND_MAX_BACKLOG = 0        # 人のチェック待ちが残っていない
SIMILAR_NG = 0.45             # ジャンル・視聴者・キーワードの重なり（Jaccard）
SIMILAR_WARN = 0.30


def channel_text(c):
    return " ".join([c.get("genre", ""), c.get("audience", ""), " ".join(c.get("keywords", []))])


def load(path):
    if not os.path.exists(path):
        die("台帳が見つかりません: " + path)
    data = load_json(path)
    if "channels" not in data:
        die("台帳に channels がありません")
    return data


def active(data):
    return [c for c in data["channels"] if c.get("status") == "active"]


def load_minutes(chs):
    return sum(int(c.get("videos_per_week", 0)) * int(c.get("review_minutes_per_video", 0)) for c in chs)


def check(data):
    ng, warn = [], []
    chs = data["channels"]
    live = [c for c in chs if c.get("status") in ("active", "planned")]
    if len(live) > MAX_CHANNELS:
        ng.append("稼働中＋予定のチャンネルが %d 個。このキットの上限は %d 個です" % (len(live), MAX_CHANNELS))
    ids = [c.get("id") for c in chs]
    if len(ids) != len(set(ids)):
        ng.append("id が重複しています")

    for c in chs:
        cid = c.get("id", "?")
        miss = [k for k in REQUIRED if not c.get(k)]
        if miss:
            ng.append("%s: 空の項目 %s" % (cid, ", ".join(miss)))
        orig = [o for o in c.get("original_elements", []) if o.strip()]
        strong = [o for o in orig if not any(w in o.lower() for w in WEAK_ORIGINAL)]
        if len(strong) < 2:
            ng.append("%s: 独自の要素が足りません（AI生成・まとめ・フリー素材以外を2つ以上。いま %d 個）" % (cid, len(strong)))
        hits = find_words(c.get("name", "") + " " + c.get("handle", ""), IMPERSONATION_WORDS)
        if hits and not c.get("official_rights_note"):
            ng.append("%s: チャンネル名に %s。本当に自分（自社）の公式でない限り使えません（なりすまし）" % (cid, "・".join(hits)))
        bait = find_words(c.get("name", ""), ENGAGEMENT_BAIT)
        if bait:
            ng.append("%s: チャンネル名に見返り型の語 %s" % (cid, "・".join(bait)))
        if c.get("uses_others_content") and not c.get("commentary_plan"):
            ng.append("%s: 他人の映像を使うのに、解説・批評の中身（commentary_plan）が書かれていません（再利用コンテンツ）" % cid)
        voice = c.get("voice", "")
        if "他人" in voice or "有名人" in voice:
            ng.append("%s: 他人の声・顔のAI再現は使えません（なりすまし）" % cid)
        if c.get("status") == "active" and not c.get("youtube_channel_id"):
            warn.append("%s: youtube_channel_id が空です（数字の取得ができません）" % cid)
        if int(c.get("videos_per_week", 0) or 0) > 7:
            warn.append("%s: 週 %s 本。人のチェックが追いつく本数か確かめてください" % (cid, c.get("videos_per_week")))

    # チャンネル同士が似すぎていないか
    for a, b in itertools.combinations([c for c in live], 2):
        s = jaccard(shingles(channel_text(a), 2), shingles(channel_text(b), 2))
        if s >= SIMILAR_NG:
            ng.append("%s と %s が似すぎています（重なり %.2f）。1つにまとめるか、視聴者・切り口を分けてください" % (a["id"], b["id"], s))
        elif s >= SIMILAR_WARN:
            warn.append("%s と %s がやや似ています（重なり %.2f）" % (a["id"], b["id"], s))

    # 人のチェックの時間
    cap = int(data.get("review_capacity_minutes_per_week", 0))
    need = load_minutes(live)
    if cap <= 0:
        ng.append("review_capacity_minutes_per_week（人が1週間にチェックに使える分）が空です")
    elif need > cap:
        ng.append("人のチェックが足りません：必要 %d 分／週、使える %d 分／週。本数を減らすかチャンネルを止めてください" % (need, cap))

    reviewers = sorted({c.get("human_reviewer", "") for c in live if c.get("human_reviewer")})
    return ng, warn, {"live": len(live), "need": need, "cap": cap, "reviewers": reviewers}


def report(path, ng, warn, info):
    lines = ["# チャンネル台帳の点検", "", "- 点検した時刻: " + now_str(), "- 台帳: " + os.path.abspath(path),
             "- 稼働中＋予定: %d ch（上限 %d）" % (info["live"], MAX_CHANNELS),
             "- 人のチェック: 必要 %d 分／週・使える %d 分／週" % (info["need"], info["cap"]),
             "- チェックする人: " + ("、".join(info["reviewers"]) or "（なし）"), "",
             "## 判定: " + ("NG %d 件" % len(ng) if ng else "OK"), ""]
    lines += ["- NG: " + x for x in ng] or ["- NG なし"]
    lines += [""] + ["- 注意: " + x for x in warn]
    return "\n".join(lines) + "\n"


def can_add(data, cid):
    target = [c for c in data["channels"] if c.get("id") == cid]
    if not target:
        die("台帳に %s がありません" % cid)
    t = target[0]
    reasons = []
    for c in active(data):
        if int(c.get("weeks_running", 0)) < EXPAND_MIN_WEEKS:
            reasons.append("%s がまだ %s 週目（%d 週続いてから増やす）" % (c["id"], c.get("weeks_running", 0), EXPAND_MIN_WEEKS))
        if int(c.get("review_backlog", 0)) > EXPAND_MAX_BACKLOG:
            reasons.append("%s に人のチェック待ちが %s 本残っています" % (c["id"], c.get("review_backlog")))
        if int(c.get("policy_holds_last_4w", 0)) > 0:
            reasons.append("%s で直近4週に公開前ゲートの保留が %s 件。原因を直してから増やす" % (c["id"], c.get("policy_holds_last_4w")))
    cap = int(data.get("review_capacity_minutes_per_week", 0))
    after = load_minutes(active(data)) + int(t.get("videos_per_week", 0)) * int(t.get("review_minutes_per_video", 0))
    if after > cap:
        reasons.append("増やすと人のチェックが %d 分／週になり、使える %d 分を超えます" % (after, cap))
    ng, _, _ = check({"channels": [t], "review_capacity_minutes_per_week": max(cap, 1)})
    reasons += [x for x in ng if x.startswith(cid)]
    return reasons


def main():
    p = argparse.ArgumentParser(description="チャンネル台帳の点検")
    p.add_argument("cmd", choices=["check", "can-add", "summary"])
    p.add_argument("--file", required=True)
    p.add_argument("--out")
    p.add_argument("--channel")
    a = p.parse_args()
    data = load(a.file)

    if a.cmd == "check":
        ng, warn, info = check(data)
        text = report(a.file, ng, warn, info)
        if a.out:
            write_text(a.out, text)
            print("保存: " + os.path.abspath(a.out))
        print(text)
        sys.exit(2 if ng else 0)
    if a.cmd == "can-add":
        if not a.channel:
            die("--channel が必要です")
        reasons = can_add(data, a.channel)
        if reasons:
            print("まだ増やせません（%s）:" % a.channel)
            for r in reasons:
                print("- " + r)
            sys.exit(2)
        print("%s を増やしてよい条件を満たしています（最後はご本人が決めます）" % a.channel)
        sys.exit(0)
    if a.cmd == "summary":
        for c in data["channels"]:
            print("%s [%s] %s ／ %s ／ 週%s本 ／ チェック: %s" % (
                c.get("id"), c.get("status"), c.get("name"), c.get("genre"),
                c.get("videos_per_week"), c.get("human_reviewer")))


if __name__ == "__main__":
    main()
