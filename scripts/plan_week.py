#!/usr/bin/env python3
"""全チャンネルの「今週の制作表」を作る。人のチェック時間を超える分は自動で来週へ回す。

  python3 scripts/plan_week.py --portfolio examples/portfolio.json --queue examples/queue.csv \
      --start 2026-12-07 --out examples/output/week_plan.md

queue.csv の列: channel,video_id,title,stage,priority,original_point
  stage   : idea / script / edit / review / ready / published
  priority: 1（高）〜 3（低）
  original_point: この1本で足す自分だけの要素（空だと公開枠に入れない）

このスクリプトは予定表を作るだけです。アップロード・予約公開はしません（人が YouTube Studio で行う）。
"""
import argparse
import csv
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import die, load_json, now_str, write_text  # noqa: E402

DAYS = ["月", "火", "水", "木", "金", "土", "日"]
STAGE_ORDER = {"ready": 0, "review": 1, "edit": 2, "script": 3, "idea": 4}
STAGE_JA = {"idea": "ネタ", "script": "台本", "edit": "編集", "review": "人のチェック待ち", "ready": "公開準備OK"}


def read_queue(path):
    if not os.path.exists(path):
        die("キューが見つかりません: " + path)
    with open(path, encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r.get("stage") != "published"]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--portfolio", required=True)
    p.add_argument("--queue", required=True)
    p.add_argument("--start", help="週の始まり（月曜）YYYY-MM-DD。省略時は次の月曜")
    p.add_argument("--out")
    a = p.parse_args()

    data = load_json(a.portfolio)
    cap = int(data.get("review_capacity_minutes_per_week", 0))
    chs = {c["id"]: c for c in data["channels"]}
    queue = read_queue(a.queue)

    if a.start:
        start = datetime.strptime(a.start, "%Y-%m-%d")
    else:
        t = datetime.now()
        start = t + timedelta(days=(7 - t.weekday()) % 7 or 7)
    dates = {DAYS[i]: (start + timedelta(days=i)).strftime("%m/%d") for i in range(7)}

    used = 0
    slots, moved, blocked, pilots = [], [], [], []
    for cid, c in chs.items():
        if c.get("status") == "planned":
            n = len([q for q in queue if q["channel"] == cid])
            pilots.append("%s %s: まだ公開しない（キュー %d 本）" % (cid, c["name"], n))
            continue
        if c.get("status") != "active":
            continue
        mins = int(c.get("review_minutes_per_video", 0))
        days = c.get("publish_days") or ["土"]
        want = int(c.get("videos_per_week", 0))
        cands = sorted([q for q in queue if q["channel"] == cid and q["stage"] in STAGE_ORDER],
                       key=lambda q: (STAGE_ORDER[q["stage"]], int(q.get("priority") or 3)))
        filled = 0
        for q in cands:
            if filled >= want:
                break
            if not (q.get("original_point") or "").strip():
                blocked.append("%s %s「%s」: この1本で足す独自の要素（original_point）が空" % (cid, q["video_id"], q["title"]))
                continue
            if q["stage"] in ("idea",):
                continue
            if used + mins > cap:
                moved.append("%s %s「%s」: 人のチェック時間が足りないので来週へ" % (cid, q["video_id"], q["title"]))
                continue
            used += mins
            day = days[filled % len(days)]
            slots.append((DAYS.index(day), day, c, q, mins))
            filled += 1
        if filled < want:
            moved.append("%s %s: 公開枠 %d のうち %d 本しか埋まりません。無理に埋めず、空けたままにする" % (cid, c["name"], want, filled))

    slots.sort(key=lambda s: s[0])
    L = ["# 今週の制作表（%s〜）" % start.strftime("%Y-%m-%d"), "",
         "- 作った時刻: " + now_str(),
         "- 人のチェック: %d 分使う／使える %d 分" % (used, cap),
         "- アップロード・公開は人が YouTube Studio で行う（このキットは投稿しない）", "", "## 公開の予定", ""]
    if not slots:
        L.append("- 今週の公開予定はありません")
    for _, day, c, q, mins in slots:
        L.append("- %s（%s） %s｜%s「%s」 いま: %s ／ チェック %d 分（%s） ／ 独自要素: %s" % (
            dates[day], day, c["id"], c["name"], q["title"], STAGE_JA.get(q["stage"], q["stage"]), mins,
            c.get("human_reviewer", "未定"), q["original_point"]))
    L += ["", "## 公開の前日までにやること", "",
          "- 1本ずつ `python3 scripts/policy_gate.py --video <動画フォルダ>` が PASS になること",
          "- `python3 scripts/originality_check.py --root <動画の親フォルダ>` で NG が無いこと",
          "- チェック担当が本編を最後まで見て、meta.json の human_review に名前と時刻を書くこと", ""]
    if moved:
        L += ["## 来週へ回したもの・空けた枠", ""] + ["- " + m for m in moved] + [""]
    if blocked:
        L += ["## 公開枠に入れなかったもの（直せば入る）", ""] + ["- " + b for b in blocked] + [""]
    if pilots:
        L += ["## 準備中のチャンネル（まだ公開しない）", "",
              "始めるのは1回に1chだけ。`portfolio.py can-add` が通ったら、試作3本を非公開で作り、人のチェックと公開前ゲートを通してから公開を始める。", ""] + ["- " + x for x in pilots] + [""]
    text = "\n".join(L) + "\n"
    if a.out:
        write_text(a.out, text)
        print("保存: " + os.path.abspath(a.out))
    print(text)


if __name__ == "__main__":
    main()
