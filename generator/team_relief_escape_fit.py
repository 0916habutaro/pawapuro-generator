"""国内救援の逃げ球を、年齢と制球・変化球像に合わせて再配分する。"""
from collections import Counter
from generator.team_relief_nobi_fit import domestic_relief

TRAIT = "逃げ球"


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, conflicts, aptitude_keys, primary_total_movement, pitch_movement,
           diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    by_name = {r["name"]: r for r in ability_rows}
    if TRAIT not in by_name or by_name[TRAIT].get("kind") != "blue":
        return
    groups = {n: r.get("group") or n for n, r in by_name.items()}
    blues = {n for n, r in by_name.items() if r.get("kind") == "blue" and is_countable_special(n)}
    blues.update(("存在感", "投手存在感"))

    def vals(p):
        return tuple(ability_numeric_value(p["abilities"], k) for k in
                     ("球速", "コントロール", "スタミナ"))

    def movement(p):
        balls = p.get("breaking_balls") or []
        peak = max((pitch_movement(b) for b in balls if b.get("kind") == "breaking"
                    and not b.get("is_second_pitch")), default=0)
        return primary_total_movement(balls), peak

    def hand(p):
        return (p.get("batting_throwing") or "")[:2]

    def nblue(p):
        return len(blues.intersection(p["special_abilities"]))

    def count(p):
        return sum(map(is_countable_special, p["special_abilities"]))

    def quality(p):
        s, c, t = vals(p)
        m, _ = movement(p)
        return ((s-152)/4.5 + (c-50)/12 + (t-49)/7 + (m-6.5)/1.7)/4

    def donor(p):
        if not 27 <= p["age"] <= 34 or TRAIT not in p["special_abilities"] or nblue(p) < 3:
            return False
        if p["position"] == "抑え" or p.get("player_class") == "スター級":
            return False
        s, c, t = vals(p)
        m, peak = movement(p)
        low, _ = special_count_bounds(p["category"], p.get("player_class"))
        if count(p) <= low or (c >= 70 and peak >= 4 and p.get("archetype") in ("制球", "変化球")):
            return False
        # Age bands differ: younger actual holders tend to have more breaking
        # movement. Older actual holders include modest repertoires.
        if p["age"] <= 30:
            return (55 <= c <= 64 and (m <= 6 or (m <= 8 and nblue(p) >= 4))) or (c >= 65 and m <= 7)
        return (c >= 65 and m <= 7) or (55 <= c <= 69 and (m >= 7 or nblue(p) >= 4))

    def recipient(p):
        if not 23 <= p["age"] <= 34 or TRAIT in p["special_abilities"] or "寸前" in p["special_abilities"]:
            return False
        if p.get("weakness_profile") in ("低制球", "球種不足", "変化量不足"):
            return False
        s, c, t = vals(p)
        m, peak = movement(p)
        _, high = special_count_bounds(p["category"], p.get("player_class"))
        if not 1 <= nblue(p) <= 4 or count(p) >= high or not (145 <= s <= 160 and 42 <= t <= 61):
            return False
        if p["age"] <= 26:
            suitable = 45 <= c <= 54 and 6 <= m <= 9 and peak >= 4 and s >= 150
        elif p["age"] <= 30:
            suitable = 38 <= c <= 44 and 7 <= m <= 10 and peak >= 4
        else:
            suitable = 38 <= c <= 44 and 5 <= m <= 8 and peak >= 3
        return (suitable and is_special_allowed_for_player(TRAIT, p["role"], p["position"],
                    p.get("sub_positions"), {k:p.get(k) for k in aptitude_keys})
                and not special_rivals(p["special_abilities"], TRAIT, groups, conflicts))

    pool = [p for p in players if domestic_relief(p) and None not in vals(p)
            and hand(p) in ("右投", "左投")]
    used = set()
    for q in sorted(pool, key=lambda p: (-nblue(p), -vals(p)[1], p["seed"])):
        if q["seed"] in used or not donor(q):
            continue
        if make_sub_rng(q["seed"], "team_relief_escape_swap_v1").random() >= .82:
            continue
        qs, qc, _ = vals(q)
        options = []
        for p in pool:
            if p is q or p["seed"] in used or hand(p) != hand(q) or not recipient(p):
                continue
            ps, pc, _ = vals(p)
            if not 0 <= qc-pc <= 27 or abs(qs-ps) > 8:
                continue
            if p["age"] >= 27 and (p["age"] <= 30) != (q["age"] <= 30):
                continue
            # Keep the whole-pitcher ability and blue-count relationship.
            if quality(q)-quality(p) < .12*(nblue(q)-nblue(p)-1)-.18:
                continue
            options.append(p)
        if not options:
            continue
        # Prefer a different player in the same age band; use a missing
        # mid-career slot if no such player is available.
        p = min(options, key=lambda p: (p["age"] <= 26,
                                        abs(qs-vals(p)[0]), abs(qc-vals(p)[1]), p["seed"]))
        q["special_abilities"].remove(TRAIT)
        p["special_abilities"].append(TRAIT)
        used.update((q["seed"],p["seed"]))
        counters[f'{q["age"]}→{p["age"]}'] += 1
