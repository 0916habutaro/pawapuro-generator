"""31〜34歳国内捕手で守備・捕球に対して低いキャッチャーランクを緩和。"""
from collections import Counter


def eligible(p):
    return (p.get("role") == "野手" and p.get("position") == "捕手"
            and p.get("category") == "架空球団用" and p.get("roster_origin") == "domestic"
            and p.get("nationality") == "日本" and isinstance(p.get("age"), int)
            and 31 <= p["age"] <= 34 and isinstance(p.get("npb_years"), int)
            and p["npb_years"] >= 7
            and p.get("weakness_profile") not in ("低守備", "低捕球"))


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    allowed = {r["name"] for r in ability_rows if r.get("target_role") in ("野手", "共通")}
    for p in players:
        if not eligible(p):
            continue
        ab = p.get("abilities") or {}
        ranks = ab.get("ranked_specials") or {}
        old = ranks.get("キャッチャー")
        field, catch = (ability_numeric_value(ab,k) for k in ("守備力","捕球"))
        if None in (field, catch):
            continue
        # All 43 real cards have fielding >=45 and catching >=41.
        # Preserve weak defensive profiles outside the observed ability range.
        if field < 45 or catch < 41:
            continue
        if old == "キャッチャーF":
            new, rate = "キャッチャーE", .83 if field >= 49 and catch >= 45 else .70
        elif old == "キャッチャーE":
            new, rate = "キャッチャーD", .78 if field >= 50 and catch >= 47 else .63
        else:
            # High ranks are not altered to meet the small B/C sample.
            continue
        if new not in allowed or make_sub_rng(p["seed"], "team_mature_catcher_rank_v1").random() >= rate:
            continue
        ranks["キャッチャー"] = new
        counters[old+"→"+new] += 1
