"""31〜34歳国内捕手の送球E/F過多を守備・捕球と肩力に応じて緩和する。"""
from collections import Counter


def eligible(p):
    return (p.get("role") == "野手" and p.get("position") == "捕手"
            and p.get("category") == "架空球団用" and p.get("roster_origin") == "domestic"
            and p.get("nationality") == "日本" and isinstance(p.get("age"), int)
            and 31 <= p["age"] <= 34 and isinstance(p.get("npb_years"), int)
            and p["npb_years"] >= 7
            and p.get("weakness_profile") != "送球不安")


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    allowed = {r["name"] for r in ability_rows if r.get("target_role") in ("野手", "共通")}
    for p in players:
        if not eligible(p):
            continue
        ab = p.get("abilities") or {}
        ranks = ab.get("ranked_specials") or {}
        old = ranks.get("送球")
        arm, field, catch = (ability_numeric_value(ab,k) for k in ("肩力","守備力","捕球"))
        if None in (arm, field, catch):
            continue
        # The real ability-matched C+ rate is already close. Restore some D
        # grades, not more upper grades. Arm strength alone is not accuracy.
        if not (field >= 45 and catch >= 41 and
                (arm >= 60 or (arm >= 55 and field >= 49 and catch >= 48))):
            continue
        if old == "送球F":
            new, rate = "送球E", .88 if field >= 50 and catch >= 45 else .73
        elif old == "送球E":
            new, rate = "送球D", .78 if field >= 50 and catch >= 45 else .63
        else:
            continue
        if new not in allowed or make_sub_rng(p["seed"], "team_mature_catcher_throw_v1").random() >= rate:
            continue
        ranks["送球"] = new
        counters[old+"→"+new] += 1
