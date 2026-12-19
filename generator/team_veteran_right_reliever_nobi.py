"""Bring the C/D boundary back in line for veteran domestic right relievers."""
from .tenure_floor import is_counted

NAMESPACE = "team_veteran_right_reliever_nobi_v1"


def adjust(players, *, make_sub_rng, ability_numeric_value):
    for p in players:
        if (p.get("role") != "投手" or p.get("category") != "架空球団用"
                or not is_counted(p) or not 11 <= (p.get("npb_years") or 0) <= 15
                or p.get("position") not in ("中継ぎ", "抑え")
                or not str(p.get("batting_throwing", "")).startswith("右投")):
            continue
        ab = p["abilities"]
        ranks = ab.get("ranked_specials", {})
        if ranks.get("ノビ") != "ノビC":
            continue
        speed = ability_numeric_value(ab, "球速")
        if speed is None or speed >= 157:
            continue
        # Concentrate the correction where the excess was strongest; leave the fastest tail untouched.
        rate = 0.55 if speed >= 154 else 0.35
        if make_sub_rng(p["seed"], NAMESPACE).random() < rate:
            p["abilities"] = {**ab, "ranked_specials": {**ranks, "ノビ": "ノビD"}}
