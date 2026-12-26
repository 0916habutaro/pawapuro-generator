"""31〜34歳国内右打ち捕手の対左投手ランクの偏りを緩和する。"""
from collections import Counter


def eligible(p):
    return (p.get("role") == "野手" and p.get("position") == "捕手"
            and p.get("category") == "架空球団用" and p.get("roster_origin") == "domestic"
            and p.get("nationality") == "日本" and isinstance(p.get("age"), int)
            and 31 <= p["age"] <= 34 and str(p.get("batting_throwing") or "").endswith("右打")
            and isinstance(p.get("npb_years"), int) and p["npb_years"] >= 7)


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    allowed = {r["name"] for r in ability_rows if r.get("target_role") in ("野手", "共通")}
    for p in players:
        if not eligible(p):
            continue
        ab = p.get("abilities") or {}
        ranks = ab.get("ranked_specials") or {}
        old = ranks.get("対左投手")
        meet, power = (ability_numeric_value(ab,k) for k in ("ミート","パワー"))
        if None in (meet, power):
            continue
        traits = set(p.get("special_abilities") or [])
        # The actual B sample is one card. Do not erase B or assume a
        # generic batting ability is a measurement of platoon skill.
        specialist = (bool({"アベレージヒッター","パワーヒッター","広角打法"} & traits)
                      or len({"流し打ち","粘り打ち","初球○","対ストレート○","対変化球○",
                              "インコースヒッター","アウトコースヒッター"} & traits) >= 2)
        if specialist or p.get("player_class") == "スター級" or meet >= 60 or power >= 70:
            continue
        if old == "対左投手B":
            new, rate = "対左投手C", .82 if meet <= 39 else .58
        elif old == "対左投手C":
            # In the observed mid-contact band (30–39), C itself is not
            # deficient in fit. Retain it; focus on the other bands.
            if 30 <= meet <= 39:
                continue
            new, rate = "対左投手D", .83 if meet <= 29 or 40 <= meet <= 49 else .50
        elif old == "対左投手D":
            if not (30 <= meet <= 39 and 38 <= power <= 58):
                continue
            new, rate = "対左投手E", .36
        else:
            continue
        if new not in allowed or make_sub_rng(p["seed"], "team_mature_catcher_vs_left_v1").random() >= rate:
            continue
        ranks["対左投手"] = new
        counters[old+"→"+new] += 1
