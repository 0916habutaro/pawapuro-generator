"""国内31〜34歳捕手の回復ランクの両側の乖離を選手像で緩和する。"""
from collections import Counter
from generator.team_mature_catcher_chance_fit import eligible


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    allowed = {r["name"] for r in ability_rows if r.get("target_role") in ("野手", "共通")}
    for p in players:
        if not eligible(p):
            continue
        ab = p.get("abilities") or {}
        ranks = ab.get("ranked_specials") or {}
        old = ranks.get("回復")
        meet, field, catch = (ability_numeric_value(ab, k) for k in ("ミート", "守備力", "捕球"))
        if None in (meet, field, catch):
            continue
        years = p["npb_years"]
        cls = p.get("player_class")
        traits = set(p.get("special_abilities") or [])
        elite = (cls == "スター級" or bool({"存在感", "野手存在感"} & traits)
                 or (field >= 85 and catch >= 80))
        # In the reference, C appears on established catchers (13+ years,
        # fielding 60+). These are soft guides, not universal rank caps.
        if old == "回復B" and not elite:
            new, rate = "回復C", .88 if years <= 12 or field < 60 else .65
        elif old == "回復C" and not elite:
            if years >= 13 and field >= 60 and catch >= 50:
                continue
            if cls == "一軍主力級" and field >= 70 and catch >= 65:
                continue
            new, rate = "回復D", .85 if field < 60 else .60
        elif old == "回復F":
            injury = str(ranks.get("ケガしにくさ") or "D")[-1]
            # Preserve clearly low-ability or injury-prone profiles.
            if injury in ("F", "G") or p.get("weakness_profile") in ("ケガ不安", "回復不安"):
                continue
            if not (field >= 42 and catch >= 39 and meet >= 25):
                continue
            new, rate = "回復E", .87 if field >= 50 and catch >= 45 else .62
        elif old == "回復E":
            # Real fielding-60+ catchers have D or higher. Restore only
            # established defensive catchers, not the low-ability E group.
            if not (field >= 60 and catch >= 50 and years >= 10
                    and cls in ("一軍主力級", "ベテラン型", "スター級")):
                continue
            new, rate = "回復D", .80
        else:
            continue
        if new not in allowed or make_sub_rng(p["seed"], "team_mature_catcher_recovery_v1").random() >= rate:
            continue
        ranks["回復"] = new
        counters[old + "→" + new] += 1
