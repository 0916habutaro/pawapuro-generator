"""外国人投手の起用適性（◎の組）を実在に近づける（洗い出し結果_2026-12-27_改修指示.md PR 2）。

球団確定後の最終段で呼ぶ。個別生成の表では先発は先発だけが◎になるので、中継ぎ・抑えの印を◎に上げる。
適性の印だけを変え、ポジション・能力・特能・背番号は変えない（印を下げることはない）。
"""
from collections import Counter

STARTER, RELIEVER, CLOSER = "starter_aptitude", "reliever_aptitude", "closer_aptitude"
# 先発のうち、中継ぎも◎にする割合と、中継ぎ・抑えとも◎にする割合（残りはそのまま）
STARTER_RELIEVER_RATE, STARTER_ALL_RATE = 0.69, 0.11
# 中継ぎ・抑えのうち、抑えが◎でない投手を抑え◎にする割合
RELIEVER_CLOSER_RATE = 0.30


def eligible(p):
    return p.get("role") == "投手" and p.get("roster_origin") == "foreign_import"


def raised_keys(p, draw):
    """◎に上げる適性。draw は選手ごとの副乱数（0以上1未満）。"""
    if p.get("position") == "先発":
        if draw < STARTER_RELIEVER_RATE:
            return (RELIEVER,)
        return (RELIEVER, CLOSER) if draw < STARTER_RELIEVER_RATE + STARTER_ALL_RATE else ()
    return (CLOSER,) if draw < RELIEVER_CLOSER_RATE else ()


def adjust(players, *, make_sub_rng, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    for p in players:
        if not eligible(p):
            continue
        for key in raised_keys(p, make_sub_rng(p["seed"], "team_foreign_aptitude_v1").random()):
            if p.get(key) == "◎":
                continue
            # 適性は選手と能力の両方に入っている
            p[key] = p["abilities"][key] = "◎"
            counters[p.get("position"), key] += 1
