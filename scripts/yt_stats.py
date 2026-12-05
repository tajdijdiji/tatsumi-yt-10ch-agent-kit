#!/usr/bin/env python3
"""全チャンネルの数字（登録者・総再生・動画数）を YouTube Data API v3 の channels.list で取り、前回と比べる。

  # キー無しで試す（サンプルの応答を使う）
  python3 scripts/yt_stats.py --portfolio examples/portfolio.json --dry-run \
      --snapshots examples/output/snapshots --out examples/output/stats_report.md

  # 本番（.env に YOUTUBE_API_KEY）
  python3 scripts/yt_stats.py --portfolio <台帳の絶対パス> --snapshots <保存先の絶対パス> --out <レポートの絶対パス>

- 読むだけです。投稿・編集・コメントなど、書き込みは一切しません
- 公開されているチャンネル情報（id 指定）だけを取ります
- 1回の呼び出しで最大50チャンネル。channels.list は1回 1 ユニット（公式「Quota Calculator」より）
- 登録者数は公式の仕様で上3桁に丸められます。非公開設定のチャンネルは登録者数が返りません
- スクレイピングはしません（公式 API だけ）

保存のルール（YouTube API デベロッパー ポリシー、2026-12-05 原文確認 developers.google.com/youtube/terms/developer-policies）
- API キーで取る数字は、自分のチャンネルでもログイン（OAuth）を通していないので「Non-Authorized Data」（IV 定義）
- III.E.4.b・d: その統計は30日を超えて保存しない → 取得から30日を過ぎたスナップショットは実行のたびに消し、比べる相手は30日以内のものだけ
- III.E.4.h: 新しい指標は作らない。出すのは API の値と「前回からの増減」（公式ガイドが使ってよい例に挙げる、増えた・減った数）だけ
- III.E.2: チャンネルをまたいだ合計・順位は出さない（チャンネルごとに並べるだけ）
- 30日より長い推移は、各チャンネルの YouTube Studio（またはログインして使う YouTube Analytics API）で見る
"""
import argparse
import glob
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import KIT_ROOT, die, load_env, load_json, now_str, write_text  # noqa: E402

API = "https://www.googleapis.com/youtube/v3/channels"
RETENTION_DAYS = 30
SAMPLE = os.path.join(KIT_ROOT, "examples", "api", "channels_list_sample.json")


def fetch(ids, key):
    items, calls = [], 0
    for i in range(0, len(ids), 50):
        q = urllib.parse.urlencode({"part": "snippet,statistics", "id": ",".join(ids[i:i + 50]), "key": key})
        try:
            with urllib.request.urlopen(API + "?" + q, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            try:
                reason = json.loads(body)["error"]["errors"][0].get("reason", "")
            except Exception:
                reason = ""
            die("YouTube API がエラーを返しました（HTTP %s %s）。キーの制限・API の有効化・クォータを確かめてください" % (e.code, reason))
        except urllib.error.URLError as e:
            die("接続できませんでした: %s" % e.reason)
        calls += 1
        items += data.get("items", [])
    return items, calls


def to_int(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def snapshot_time(path):
    """スナップショットの取得時刻（ファイル名 YYYY-MM-DD_HHMM と更新日時の古いほう）。"""
    t = os.path.getmtime(path)
    try:
        t = min(t, datetime.strptime(os.path.basename(path)[:15], "%Y-%m-%d_%H%M").timestamp())
    except ValueError:
        pass
    return t


def purge_old(folder, days=RETENTION_DAYS):
    """取得から30日を過ぎた API のスナップショットを消す（dry-run の架空データは対象外）。消したパスを返す。"""
    limit = datetime.now().timestamp() - min(days, RETENTION_DAYS) * 86400
    gone = []
    for f in sorted(glob.glob(os.path.join(folder, "*.json"))):
        try:
            mode = load_json(f).get("mode")
        except Exception:
            mode = None
        if mode != "dry-run" and snapshot_time(f) < limit:
            os.remove(f)
            gone.append(f)
    return gone


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--portfolio", required=True)
    p.add_argument("--snapshots", required=True, help="取った数字を日付ごとに保存するフォルダ")
    p.add_argument("--out")
    p.add_argument("--dry-run", action="store_true", help="API を呼ばずサンプル応答を使う")
    a = p.parse_args()

    chs = [c for c in load_json(a.portfolio)["channels"] if c.get("youtube_channel_id")]
    if not chs:
        die("台帳に youtube_channel_id が入ったチャンネルがありません")
    ids = [c["youtube_channel_id"] for c in chs]

    if a.dry_run:
        items, calls = load_json(SAMPLE)["items"], 0
        mode = "dry-run（サンプル応答。数字は架空）"
    else:
        key = load_env().get("YOUTUBE_API_KEY", "")
        if not key or key.startswith("your_"):
            die(".env に YOUTUBE_API_KEY がありません。キー無しで試すなら --dry-run")
        items, calls = fetch(ids, key)
        mode = "YouTube Data API v3（channels.list）"

    taken = now_str()
    snap = {"taken_at": taken, "mode": "dry-run" if a.dry_run else "api", "channels": {}}
    for it in items:
        st = it.get("statistics", {})
        snap["channels"][it["id"]] = {
            "title": it.get("snippet", {}).get("title", ""),
            "subscribers": None if st.get("hiddenSubscriberCount") else to_int(st.get("subscriberCount")),
            "views": to_int(st.get("viewCount")), "videos": to_int(st.get("videoCount"))}

    os.makedirs(a.snapshots, exist_ok=True)
    for g in purge_old(a.snapshots):
        print("消しました（取得から%d日を過ぎた API の数字）: %s" % (RETENTION_DAYS, os.path.abspath(g)))
    limit = datetime.now().timestamp() - RETENTION_DAYS * 86400
    prev_files = [f for f in sorted(glob.glob(os.path.join(a.snapshots, "*.json"))) if snapshot_time(f) >= limit or a.dry_run]
    prev = load_json(prev_files[-1]) if prev_files else None
    fname = os.path.join(a.snapshots, datetime.now().strftime("%Y-%m-%d_%H%M") + ".json")
    with open(fname, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=2)

    def diff(cur, old):
        if cur is None or old is None:
            return ""
        d = cur - old
        return "（%+d）" % d

    L = ["# チャンネル別の数字", "", "- 取った時刻: " + taken, "- 取り方: " + mode,
         "- API 呼び出し: %d 回（channels.list 1回 = 1 ユニット）" % calls,
         "- 比べた相手: " + (prev["taken_at"] if prev else "なし（初回か、30日以内の記録が無い）"),
         "- 数字は YouTube Data API の値そのまま。（+n）はこのキットが前回の値との差を計算したもので、YouTube の指標ではありません",
         "- 取った数字は取得から%d日で消します（YouTube API デベロッパー ポリシー III.E.4.b・d）。チャンネルをまたいだ合計や順位は出しません" % RETENTION_DAYS, ""]
    for c in chs:
        cur = snap["channels"].get(c["youtube_channel_id"])
        if not cur:
            L.append("- %s %s: 取れませんでした（id の誤り・非公開・削除の可能性）" % (c["id"], c["name"]))
            continue
        old = (prev or {}).get("channels", {}).get(c["youtube_channel_id"], {})
        subs = "非公開" if cur["subscribers"] is None else "%d%s" % (cur["subscribers"], diff(cur["subscribers"], old.get("subscribers")))
        L.append("- %s %s: 登録者 %s ／ 総再生 %s%s ／ 動画 %s%s" % (
            c["id"], c["name"], subs, cur["views"], diff(cur["views"], old.get("views")),
            cur["videos"], diff(cur["videos"], old.get("videos"))))
    L += ["", "登録者数は公式の仕様で上3桁に丸められます。動画ごとの細かい数字は YouTube Studio（または YouTube Analytics API）で見ます。",
          "数字が伸びないチャンネルに本数を足すより、まず1本の中身（独自の要素）を見直してください。"]
    text = "\n".join(L) + "\n"
    print("保存: " + os.path.abspath(fname))
    if a.out:
        write_text(a.out, text)
        print("保存: " + os.path.abspath(a.out))
    print(text)


if __name__ == "__main__":
    main()
