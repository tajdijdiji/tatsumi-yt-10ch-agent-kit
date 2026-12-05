#!/usr/bin/env python3
"""キットの試し運転。サンプルだけで全部のスクリプトを動かし、期待どおりの判定になるかを確かめる。

  python3 scripts/selftest.py

API キー・ネット接続は不要です。結果は一時フォルダに書き、リポジトリの中は変えません。
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, "scripts")
E = os.path.join(ROOT, "examples")


def run(args, expect, label):
    r = subprocess.run([sys.executable] + args, capture_output=True, text=True)
    ok = r.returncode == expect
    print("%s %s（終了コード %d／期待 %d）" % ("OK " if ok else "NG ", label, r.returncode, expect))
    if not ok:
        print(r.stdout[-800:], r.stderr[-800:])
    return ok


def main():
    if sys.version_info < (3, 8):
        print("Python 3.8 以上が必要です（いま %s）" % sys.version.split()[0])
        sys.exit(1)
    tmp = tempfile.mkdtemp(prefix="yt10ch_")
    vids = os.path.join(tmp, "videos")
    shutil.copytree(os.path.join(E, "videos"), vids)
    bad = os.path.join(tmp, "videos_bad")
    shutil.copytree(os.path.join(E, "videos_bad"), bad)
    snaps = os.path.join(tmp, "snapshots")
    shutil.copytree(os.path.join(E, "output", "snapshots"), snaps)
    pf = os.path.join(E, "portfolio.json")
    # YouTube API デベロッパー ポリシー III.E.4.b・d：取得から30日を過ぎた API の数字は消える
    old_api = os.path.join(snaps, "2026-01-01_0900.json")
    with open(old_api, "w", encoding="utf-8") as f:
        f.write('{"taken_at": "2026-01-01 09:00", "mode": "api", "channels": {}}')
    os.utime(old_api, (0, 0))
    results = [
        run([S + "/portfolio.py", "check", "--file", pf, "--out", tmp + "/p.md"], 0, "台帳の点検（良い例は OK）"),
        run([S + "/portfolio.py", "check", "--file", E + "/portfolio_bad.json"], 2, "台帳の点検（悪い例は NG）"),
        run([S + "/portfolio.py", "can-add", "--file", pf, "--channel", "ch04"], 0, "チャンネル追加の条件"),
        run([S + "/plan_week.py", "--portfolio", pf, "--queue", E + "/queue.csv", "--start", "2026-12-07",
             "--out", tmp + "/w.md"], 0, "今週の制作表"),
        run([S + "/originality_check.py", "--root", vids], 0, "独自性チェック（良い例は OK）"),
        run([S + "/originality_check.py", "--root", bad], 2, "独自性チェック（使い回しは NG）"),
        run([S + "/policy_gate.py", "--video", vids + "/ch01/V0101", "--portfolio", pf], 0, "公開前ゲート（PASS の例）"),
        run([S + "/policy_gate.py", "--video", vids + "/ch01/V0102", "--portfolio", pf], 2, "公開前ゲート（人のチェック前は HOLD）"),
        run([S + "/policy_gate.py", "--video", bad + "/ch02/V9902", "--portfolio", pf], 2, "公開前ゲート（量産・権利不明は HOLD）"),
        run([S + "/yt_stats.py", "--portfolio", pf, "--dry-run", "--snapshots", snaps, "--out", tmp + "/s.md"], 0,
            "数字の取得（dry-run）"),
    ]
    ok = not os.path.exists(old_api)
    print("%s 取得から30日を過ぎた API の数字は消える" % ("OK " if ok else "NG "))
    results.append(ok)
    shutil.rmtree(tmp, ignore_errors=True)
    n = sum(results)
    print("\n%d / %d 通りました" % (n, len(results)))
    sys.exit(0 if n == len(results) else 1)


if __name__ == "__main__":
    main()
