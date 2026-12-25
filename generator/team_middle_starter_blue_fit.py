"""27〜30歳先発の実在との青特残差を、適性のある既存選手で補う。"""
from collections import Counter


def eligible(p):
    return (p.get("role") == "投手" and p.get("position") == "先発"
            and p.get("category") == "架空球団用" and p.get("roster_origin") == "domestic"
            and p.get("nationality") == "日本" and isinstance(p.get("age"), int)
            and 27 <= p["age"] <= 30)


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, conflicts, aptitude_keys, primary_total_movement, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    by_name = {r["name"]: r for r in ability_rows}
    groups = {n: r.get("group") or n for n, r in by_name.items()}
    presence = {"存在感", "投手存在感", "野手存在感"}

    def blue(n):
        return n in presence or (n in by_name and by_name[n].get("kind") == "blue" and is_countable_special(n))

    def val(p, k):
        return ability_numeric_value(p.get("abilities", {}), k)

    def quality(p):
        # Approximate the established four-ability starter profile by its
        # real-data standardized values. Used only to avoid concentrating
        # still more blue traits on already-strong pitchers.
        return ((val(p, "球速")-150.4)/4.27 + (val(p, "コントロール")-55.27)/13.27
                + (val(p, "スタミナ")-56.56)/11.04
                + (primary_total_movement(p.get("breaking_balls") or [])-6.50)/1.63)/4

    def donors(name, recipient):
        out = []
        for q in players:
            if (q.get("role") != "投手" or q.get("position") != "先発"
                    or q.get("category") != "架空球団用" or q.get("roster_origin") != "domestic"
                    or q.get("nationality") != "日本" or not isinstance(q.get("age"), int)
                    or name not in q["special_abilities"] or q["seed"] in used
                    or any(val(q,k) is None for k in ("球速","コントロール","スタミナ"))):
                continue
            ct, sta, speed = (val(q,k) for k in ("コントロール","スタミナ","球速"))
            n = sum(map(blue, q["special_abilities"]))
            low, _ = special_count_bounds(q["category"], q.get("player_class"))
            if n < 3 or sum(map(is_countable_special,q["special_abilities"])) <= low:
                continue
            # 31–34歳の低制球牽制は実在保有者が少ない。35歳以上の
            # リリース過多は高保有層や実在の球速・持久力範囲から外れる例に限定。
            if name == "牽制○":
                marginal = 31 <= q["age"] <= 34 and ct < 62
            else:
                marginal = q["age"] >= 35 and (ct < 62 or (ct >= 70 and n >= 4
                            and not (ct >= 80 and p_archetype(q) and n < 7)))
            # A transfer to a player already carrying many blue traits can
            # increase variance instead of concentrating ability linkage.
            # Keep the existing overall quality/count relation restrained.
            rcount = sum(map(blue,recipient["special_abilities"]))
            if marginal and quality(q)-quality(recipient) >= .16*(n-rcount-1)-.08:
                out.append(q)
        return out

    def p_archetype(p):
        return p.get("archetype") in ("制球", "変化球")

    used = set()
    # One addition maximum, no additions to existing high-blue tails.
    for p in players:
        if not eligible(p):
            continue
        traits = p["special_abilities"]
        n = sum(map(blue, traits))
        if n >= 6:
            continue
        _, high = special_count_bounds(p["category"], p.get("player_class"))
        if sum(map(is_countable_special, traits)) >= high:
            continue
        ct, sta, speed, field, catch = (val(p, k) for k in
                    ("コントロール", "スタミナ", "球速", "守備力", "捕球"))
        if ct is None or sta is None or speed is None:
            continue
        movement = primary_total_movement(p.get("breaking_balls") or [])
        if not (145 <= speed <= 157 and 50 <= sta <= 82 and movement >= 5):
            continue
        # 50台制球は実在との比較で不足しない。70以上を優先し、
        # 低制球は制球以外の投球・守備適性を持つ例のみに限定。
        rates = []
        defensive = field is not None and catch is not None and field >= 43 and catch >= 38
        if sta >= 58 and defensive:
            if ct >= 70:
                rates.append(("牽制○", .80))
            elif 60 <= ct < 70:
                rates.append(("牽制○", .24))
        # 実在の低制球保有者は奪三振や変化球で特徴を持つ先発が多い。
        # 制球は低くても牽制やフォームの適性が成立する選手像を残す。
        low_command = 40 <= ct <= 49 and movement >= 6
        technical = bool({"奪三振", "キレ○", "球持ち○", "緩急○", "荒れ球"}.intersection(traits))
        if low_command and sta >= 53 and (technical or movement >= 7) and field is not None and catch is not None and field >= 40 and catch >= 35:
            rates.append(("牽制○", .83))
        if "抜け球" not in traits and movement >= 5:
            if ct >= 70 and sta >= 54 and movement >= 6:
                rates.append(("リリース○", .78))
            elif low_command and (technical or p.get("archetype") in ("制球", "変化球")):
                rates.append(("リリース○", .85))
        for name, rate in rates:
            if (name in traits or name not in by_name or by_name[name].get("kind") != "blue"
                or by_name[name].get("target_role") not in ("投手", "共通")
                or not is_countable_special(name)
                or not is_special_allowed_for_player(name, p["role"], p["position"], p.get("sub_positions"),
                                                    {k:p.get(k) for k in aptitude_keys})
                or special_rivals(traits, name, groups, conflicts)):
                continue
            if make_sub_rng(p["seed"], "team_middle_starter_blue_v1:" + name).random() >= rate:
                continue
            # Keep club-level concentration stable: do not generate a third
            # starter with six or more ordinary blue traits by this adjustment.
            if n == 5 and sum(q.get("role") == "投手" and q.get("position") == "先発"
                              and sum(map(blue, q.get("special_abilities") or [])) >= 6
                              for q in players) >= 2:
                continue
            pool = [(q, name) for q in donors(name, p)]
            if not pool:
                other = "リリース○" if name == "牽制○" else "牽制○"
                pool = [(q, other) for q in donors(other, p)]
            if pool:
                donor, removed = max(pool, key=lambda pair: (quality(pair[0]), sum(map(blue,pair[0]["special_abilities"])), -pair[0]["seed"]))
                donor["special_abilities"].remove(removed)
                used.add(donor["seed"])
                counters["transfer",removed+"→"+name] += 1
            elif quality(p) <= .16*(n-2.4) + .075:
                counters["add",name] += 1
            else:
                continue
            traits.append(name)
            break
