"""球速帯を揃えて残った国内31〜34歳救援のノビの上振れを緩和する。"""
from collections import Counter

from generator.team_relief_nobi_fit import domestic_relief


def rank(p):
    return p.get("abilities", {}).get("ranked_specials", {}).get("ノビ")


def protected(p):
    traits = set(p.get("special_abilities") or [])
    return (p.get("position") == "抑え" or p.get("archetype") == "速球"
            or "重い球" in traits or {"奪三振", "球速安定"} <= traits)


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    allowed = {r["name"] for r in ability_rows if r.get("target_role") in ("投手", "共通")}
    if not {"ノビB", "ノビC", "ノビD"} <= allowed:
        return

    def speed(p):
        return ability_numeric_value(p.get("abilities", {}), "球速")

    def hand(p):
        return (p.get("batting_throwing") or "")[:2]

    def set_rank(p, grade):
        p["abilities"]["ranked_specials"]["ノビ"] = grade

    eligible = [p for p in players if domestic_relief(p) and speed(p) is not None
                and hand(p) in ("右投", "左投")]
    donors = [p for p in eligible if 31 <= p["age"] <= 34 and speed(p) <= 153
              and rank(p) in ("ノビB", "ノビC") and not protected(p)]
    recipients = [p for p in eligible if 18 <= p["age"] <= 26 and 150 <= speed(p) <= 153
                  and (rank(p) == "ノビD" or (p["age"] <= 22 and rank(p) == "ノビC"))
                  and "軽い球" not in (p.get("special_abilities") or [])]
    used = set()
    # C不足が残る若手を優先し、Bへの交換は18〜22歳に絞る。
    for q in sorted(recipients, key=lambda p: (p["age"] > 22, rank(p) != "ノビD",
                                               -speed(p), p["seed"])):
        lower = rank(q)
        upper = "ノビC" if lower == "ノビD" else "ノビB"
        chance = .82 if q["age"] <= 22 else .60
        if make_sub_rng(q["seed"], "team_mature_relief_nobi_swap_v1").random() >= chance:
            continue
        pool = [p for p in donors if p["seed"] not in used and rank(p) == upper
                and hand(p) == hand(q) and -1 <= speed(q) - speed(p) <= 6]
        if not pool:
            continue
        p = min(pool, key=lambda v: (abs(speed(q) - speed(v)), -v["age"], v["seed"]))
        set_rank(p, lower)
        set_rank(q, upper)
        used.add(p["seed"])
        counters["swap_" + upper + "→" + lower] += 1

    # 全救援でもBが過多。交換できなかった低〜中球速の非速球型のみ、
    # 隣接一段階を限定補正する。A・赤ランクや高球速は変更しない。
    for p in sorted(donors, key=lambda v: v["seed"]):
        if p["seed"] in used:
            continue
        old = rank(p)
        chance = .40 if old == "ノビB" else .28
        if make_sub_rng(p["seed"], "team_mature_relief_nobi_trim_v1").random() < chance:
            new = "ノビC" if old == "ノビB" else "ノビD"
            set_rank(p, new)
            counters["trim_" + old + "→" + new] += 1
