"""国内31〜34歳捕手のチャンスB過多を、選手像を保持しながら緩和する。"""
from collections import Counter
from generator.team_middle_catcher_blue_fit import eligible as domestic_catcher

CLUTCH = frozenset(("満塁男", "決勝打", "サヨナラ男", "逆境○", "チャンスメーカー"))


def eligible(p):
    return (domestic_catcher(p) and 31 <= p["age"] <= 34
            and isinstance(p.get("npb_years"), int) and p["npb_years"] >= 7)


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    allowed = {r["name"] for r in ability_rows if r.get("target_role") in ("野手", "共通")}
    for p in players:
        if not eligible(p):
            continue
        ab = p.get("abilities") or {}
        ranks = ab.get("ranked_specials") or {}
        old = ranks.get("チャンス")
        meet, power = (ability_numeric_value(ab, k) for k in ("ミート", "パワー"))
        if None in (meet, power):
            continue
        traits = set(p.get("special_abilities") or [])
        clutch = len(CLUTCH & traits)
        if (p.get("player_class") == "スター級" or meet >= 60 or power >= 70
                or clutch >= 2 or {"存在感", "野手存在感"} & traits
                or {"アベレージヒッター", "パワーヒッター", "広角打法"} & traits):
            continue
        # The real sample has no B, but strong clutch profiles are kept.
        # Never eliminate a rank globally merely because the sample is small.
        if old == "チャンスB":
            new = "チャンスC"
            rate = .90 if meet <= 39 and clutch == 0 else .72 if meet <= 49 else .40
            if clutch == 1:
                rate *= .65
        elif old == "チャンスC" and meet <= 39 and power <= 55 and clutch == 0:
            # C is a genuine common rank among catchers. Adjust only a
            # fraction of the low-contact, weakly supported excess.
            new, rate = "チャンスD", .46 if meet <= 29 else .33
        else:
            continue
        if new not in allowed or make_sub_rng(p["seed"], "team_mature_catcher_chance_v1").random() >= rate:
            continue
        ranks["チャンス"] = new
        counters[old + "→" + new] += 1
