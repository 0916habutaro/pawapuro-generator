"""先発の年齢別赤特残差を球団内の選手像に合う範囲で移す。"""
from collections import Counter


def cohort(p):
    if (p.get("role") != "投手" or p.get("position") != "先発"
            or p.get("category") != "架空球団用" or p.get("roster_origin") != "domestic"
            or p.get("nationality") != "日本" or not isinstance(p.get("age"), int)):
        return None
    if 18 <= p["age"] <= 22:
        return "young"
    if 31 <= p["age"] <= 34:
        return "mature"


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, conflicts, aptitude_keys, stages=None, diagnostics=None):
    """回復ランクの交換と通常赤特の移動を分離し、全体の個数を保存する。"""
    counters = diagnostics if diagnostics is not None else Counter()
    stages = ("recovery", "fourball", "slow") if stages is None else stages
    by_name = {r["name"]: r for r in ability_rows}
    groups = {n: r.get("group") or n for n, r in by_name.items()}
    reds = {n for n, r in by_name.items() if r.get("kind") == "red"}

    def val(p, k):
        return ability_numeric_value(p.get("abilities", {}), k)

    def ct(p):
        return val(p, "コントロール")

    def sta(p):
        return val(p, "スタミナ")

    def rank(p):
        return p.get("abilities", {}).get("ranked_specials", {}).get("回復")

    def draw(p, label):
        return make_sub_rng(p["seed"], "team_starter_red_fit_v1:" + label).random()

    eligible = [p for p in players if cohort(p) and ct(p) is not None and sta(p) is not None]
    young = [p for p in eligible if cohort(p) == "young"]
    mature = [p for p in eligible if cohort(p) == "mature"]

    if "recovery" in stages and all(n in by_name for n in ("回復D", "回復E", "回復F")):
        old = [p for p in mature if rank(p) in ("回復E", "回復F") and sta(p) >= 49 and ct(p) >= 43]
        for q in sorted(young, key=lambda p: (rank(p) != "回復D", p["age"], sta(p), p["seed"])):
            if rank(q) not in ("回復D", "回復E") or sta(q) >= 60 or ct(q) >= 65:
                continue
            if draw(q, "recovery") >= (.82 if q["age"] <= 21 else .58):
                continue
            pool = [p for p in old if rank(p) in ("回復E", "回復F") and rank(p) > rank(q)
                    and sta(p) >= sta(q)]
            if not pool:
                continue
            p = max(pool, key=lambda p: (rank(p) == "回復F", sta(p), ct(p), -p["seed"]))
            before_q, before_p = rank(q), rank(p)
            q["abilities"]["ranked_specials"]["回復"] = before_p
            p["abilities"]["ranked_specials"]["回復"] = before_q
            old.remove(p)
            counters["recovery", before_q + "↔" + before_p] += 1

    def can_receive(p, name):
        traits = p["special_abilities"]
        _, high = special_count_bounds(p["category"], p.get("player_class"))
        return (name in by_name and by_name[name].get("kind") == "red"
                and by_name[name].get("target_role") in ("投手", "共通")
                and name not in traits and sum(map(is_countable_special, traits)) < high
                and len(reds.intersection(traits)) < 3
                and is_special_allowed_for_player(name, p["role"], p["position"], p.get("sub_positions"),
                                                  {k: p.get(k) for k in aptitude_keys})
                and not special_rivals(traits, name, groups, conflicts))

    used = set()
    for stage, name, gate in (("fourball", "四球", .75), ("slow", "スロースターター", .72)):
        if stage not in stages:
            continue
        if stage == "fourball":
            donors = [p for p in young if name in p["special_abilities"] and ct(p) >= 44]
            recipients = [p for p in mature if 38 <= ct(p) <= 66 and sta(p) >= 52]
            donors.sort(key=lambda p: (-ct(p), p["seed"]))
        else:
            donors = [p for p in young if name in p["special_abilities"] and (ct(p) < 43 or ct(p) > 63)]
            recipients = [p for p in mature if ct(p) >= 50 and sta(p) >= 54]
            donors.sort(key=lambda p: (min(ct(p)-43, 63-ct(p)), p["seed"]))
        for q in donors:
            low, _ = special_count_bounds(q["category"], q.get("player_class"))
            if sum(map(is_countable_special, q["special_abilities"])) <= low or draw(q, stage) >= gate:
                continue
            pool = [p for p in recipients if p["seed"] not in used and can_receive(p, name)]
            if not pool:
                continue
            if stage == "fourball":
                p = min(pool, key=lambda p: (abs(ct(p)-54), -sta(p), p["seed"]))
            else:
                p = min(pool, key=lambda p: (abs(ct(p)-63), -sta(p), p["seed"]))
            q["special_abilities"].remove(name)
            p["special_abilities"].append(name)
            used.add(p["seed"])
            counters[stage, name] += 1
