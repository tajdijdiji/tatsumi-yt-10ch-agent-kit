"""共通の小道具（標準ライブラリのみ・Python 3.8 以上）。"""
import json
import os
import re
import sys
import unicodedata
from datetime import datetime

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# なりすまし・公式を装う語（チャンネル名・タイトルで使わない）
# 出典: YouTube ヘルプ「なりすましに関するポリシー」
IMPERSONATION_WORDS = [
    "公式", "オフィシャル", "official", "本人", "backup", "バックアップ",
    "サブチャンネル", "サブch", "切り抜き公認", "公認",
]

# 評価・登録の見返りを約束する語（エンゲージメント操作）
# 出典: YouTube ヘルプ「スパムに関するポリシー」Engagement manipulation
ENGAGEMENT_BAIT = [
    "登録したらプレゼント", "高評価でプレゼント", "登録者全員", "相互登録", "sub4sub",
    "sub for sub", "登録返し", "高評価したら", "登録してくれたら",
]

# 中身と食い違いやすい煽り語（禁止ではない。使うなら本編で回収しているかを人が見る）
CLICKBAIT_WATCH = [
    "衝撃", "閲覧注意", "【悲報】", "【速報】", "暴露", "絶対", "100%", "誰でも", "放置で",
    "完全放置", "確実に", "必ず稼げる", "稼げる",
]


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_text(path, text):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def norm(text):
    """比較用に正規化（全角半角・大文字小文字・空白をそろえる）。"""
    t = unicodedata.normalize("NFKC", text or "").lower()
    return re.sub(r"\s+", "", t)


def shingles(text, n=3):
    t = norm(text)
    t = re.sub(r"[、。，．,.!！?？「」『』（）()【】\[\]:：・\-—〜~\"'#*>]", "", t)
    if len(t) < n:
        return {t} if t else set()
    return {t[i:i + n] for i in range(len(t) - n + 1)}


def jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def containment(a, b):
    """a のうち b にも含まれる割合（短い台本が長い台本の写しかを見る）。"""
    if not a:
        return 0.0
    return len(a & b) / len(a)


def find_words(text, words):
    t = norm(text)
    hits = []
    for w in words:
        if norm(w) and norm(w) in t:
            hits.append(w)
    return hits


def load_env(path=None):
    """.env を読む（値は返すだけ。画面には出さない）。"""
    path = path or os.path.join(KIT_ROOT, ".env")
    env = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    for k, v in os.environ.items():
        env.setdefault(k, v)
    return env


def die(msg, code=1):
    print("エラー: " + msg, file=sys.stderr)
    sys.exit(code)
