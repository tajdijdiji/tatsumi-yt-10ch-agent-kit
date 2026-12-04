#!/usr/bin/env python3
"""台本どうしの「使い回し」「テンプレ量産」を見つける（全チャンネル横断）。

  python3 scripts/originality_check.py --root examples/videos --out examples/output/originality.md
  python3 scripts/originality_check.py --root examples/videos --only ch01/V0101   # 1本だけを全体と比べる

フォルダの形: <root>/<チャンネルid>/<動画id>/script.md （＋ meta.json の title）

見ているもの
  1 台本どうしの重なり（文字3-gram）。別チャンネルでの使い回しは特に厳しく見る
  2 定型文の比率。3本以上に同じ行があれば「定型」とみなし、本文の3割を超えたら NG
     （同じオープニング・エンディングは問題なし。中身の大半が同じなのが問題）
  3 タイトルの似すぎ

これは機械の目安です。最後は人が本編を見て判断します。
終了コード: 0=NGなし / 2=NGあり
"""
import argparse
import collections
import itertools
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import containment, die, jaccard, norm, now_str, shingles, write_text  # noqa: E402

PAIR_NG = 0.35          # 台本の Jaccard
PAIR_WARN = 0.20
CONTAIN_NG = 0.60       # 短い方の6割以上が長い方に入っている
CROSS_CH_NG = 0.25      # 別チャンネル同士はさらに厳しく
TEMPLATE_LINE_MIN = 3   # 何本に出たら定型とみなすか
TEMPLATE_RATIO_NG = 0.30
TITLE_WARN = 0.60
MIN_LINE = 8


def load_videos(root):
    vids = []
    if not os.path.isdir(root):
        die("フォルダがありません: " + root)
    for ch in sorted(os.listdir(root)):
        chdir = os.path.join(root, ch)
        if not os.path.isdir(chdir):
            continue
        for vid in sorted(os.listdir(chdir)):
            vdir = os.path.join(chdir, vid)
            sp = os.path.join(vdir, "script.md")
            if not os.path.isfile(sp):
                continue
            with open(sp, encoding="utf-8") as f:
                text = f.read()
            title = vid
            mp = os.path.join(vdir, "meta.json")
            if os.path.isfile(mp):
                with open(mp, encoding="utf-8") as f:
                    title = json.load(f).get("title", vid)
            lines = [norm(x) for x in text.splitlines() if len(norm(x)) >= MIN_LINE and not x.startswith("#")]
            vids.append({"key": "%s/%s" % (ch, vid), "ch": ch, "title": title, "text": text,
                         "sh": shingles(text, 3), "tsh": shingles(title, 2), "lines": lines})
    return vids


def analyze(vids, only=None):
    ng, warn = [], []
    counter = collections.Counter()
    for v in vids:
        for ln in set(v["lines"]):
            counter[ln] += 1
    for v in vids:
        if only and v["key"] != only:
            continue
        total = sum(len(x) for x in v["lines"]) or 1
        tmpl = sum(len(x) for x in v["lines"] if counter[x] >= TEMPLATE_LINE_MIN)
        r = tmpl / total
        if r > TEMPLATE_RATIO_NG:
            ng.append("%s: 本文の %.0f%% が他の %d 本以上と同じ定型文です（テンプレ量産に見えます）" % (v["key"], r * 100, TEMPLATE_LINE_MIN - 1))
    for a, b in itertools.combinations(vids, 2):
        if only and only not in (a["key"], b["key"]):
            continue
        j = jaccard(a["sh"], b["sh"])
        c = max(containment(a["sh"], b["sh"]), containment(b["sh"], a["sh"]))
        cross = a["ch"] != b["ch"]
        label = "別チャンネル間" if cross else "同じチャンネル内"
        if c >= CONTAIN_NG or j >= PAIR_NG or (cross and j >= CROSS_CH_NG):
            ng.append("%s と %s（%s）: 台本が重なりすぎ（重なり %.2f・含まれ率 %.2f）。中身を作り直してください" % (a["key"], b["key"], label, j, c))
        elif j >= PAIR_WARN:
            warn.append("%s と %s（%s）: 台本がやや似ています（重なり %.2f）" % (a["key"], b["key"], label, j))
        t = jaccard(a["tsh"], b["tsh"])
        if t >= TITLE_WARN:
            warn.append("%s「%s」と %s「%s」: タイトルが似ています（%.2f）" % (a["key"], a["title"], b["key"], b["title"], t))
    return ng, warn


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True)
    p.add_argument("--only", help="<ch>/<動画id> を1本だけ全体と比べる")
    p.add_argument("--out")
    a = p.parse_args()
    vids = load_videos(a.root)
    if not vids:
        die("script.md が1本も見つかりません: " + a.root)
    ng, warn = analyze(vids, a.only)
    L = ["# 独自性チェック（使い回し・テンプレ量産）", "", "- 点検した時刻: " + now_str(),
         "- 対象: %s（%d 本 / %d ch）" % (os.path.abspath(a.root), len(vids), len({v["ch"] for v in vids})),
         "- 目安の値: 台本の重なり NG %.2f（別チャンネル間 %.2f）／ 定型文 %.0f%% 超で NG" % (PAIR_NG, CROSS_CH_NG, TEMPLATE_RATIO_NG * 100),
         "", "## 判定: " + ("NG %d 件" % len(ng) if ng else "OK"), ""]
    L += ["- NG: " + x for x in ng] or ["- NG なし"]
    L += [""] + ["- 注意: " + x for x in warn]
    L += ["", "機械の目安です。NG が無くても、人が本編を見て「この動画ならではの中身があるか」を確かめてください。"]
    text = "\n".join(L) + "\n"
    if a.out:
        write_text(a.out, text)
        print("保存: " + os.path.abspath(a.out))
    print(text)
    sys.exit(2 if ng else 0)


if __name__ == "__main__":
    main()
