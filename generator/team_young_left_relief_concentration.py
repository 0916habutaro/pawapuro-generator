"""Rebalance one starter/relief pair within a strongly concentrated bullpen."""
from .tenure_floor import is_counted

NAMESPACE = "team_young_left_relief_concentration_v1"
ROSTER_FIELDS = ("team_seed", "roster_index", "roster_group", "roster_year", "uniform_number")


def role_pairs(players):
    pitchers = [p for p in players if p["role"] == "投手" and is_counted(p)]

    def group(hand, low, high, starter):
        return [
            p for p in pitchers if p["batting_throwing"].startswith(hand)
            and low <= p["npb_years"] <= high and (p["position"] == "先発") == starter
        ]

    young_relief = group("左投", 1, 3, False)
    if (
        len(young_relief) < 2 or len(group("左投", 1, 3, True)) >= 3
        or sum(p["position"] == "先発" and p["batting_throwing"].startswith("左投") for p in pitchers) >= 7
    ):
        return []

    donors = []
    # 実在より多い右先発と、薄い同年数帯の右救援を同時に補う。
    for lo, hi, starts, max_relief, weight in ((4, 7, 4, 4, 1.0), (11, 15, 2, 1, 0.85)):
        right_starts = group("右投", lo, hi, True)
        right_relief = len(group("右投", lo, hi, False))
        if len(right_starts) >= starts and right_relief <= max_relief:
            donors.extend((q, weight) for q in right_starts)
        elif lo == 4 and len(right_starts) == 3 and right_relief <= 3:
            # A thin mid-career bullpen may use one arm but keeps two right starters.
            donors.extend((q, 0.75 * weight) for q in right_starts)

    options = []
    for p in young_relief:
        # 3年目は不足しているので、1・2年目の中継ぎだけを対象にする。
        if p["position"] != "中継ぎ" or p["npb_years"] > 2:
            continue
        weight = 2.4 if p["npb_years"] == 2 else 1.0
        if p["starter_aptitude"] in ("◎", "○"):
            weight *= 1.6
        options.extend(((p, q), weight * donor_weight) for q, donor_weight in donors)
    return options


def adjust(domestic, foreign, master, profile, team_seed, *, make_rng,
           redraw, aptitude_keys, fix_pitches, link_birthday, shape_ok=lambda *_: True):
    """Rebuild both slots atomically, keeping each age, tenure, route and handedness."""
    options = role_pairs(domestic)
    rng = make_rng(team_seed, NAMESPACE)
    if not options or rng.random() >= 0.85:
        return False
    for _ in range(min(3, len(options))):
        pick = rng.choices(range(len(options)), weights=[w for _, w in options])[0]
        (young, donor), _ = options.pop(pick)
        names = {p["name"] for p in (*domestic, *foreign)}
        seeds = {p["seed"] for p in (*domestic, *foreign)}
        result = []
        for old, peer in ((young, donor), (donor, young)):
            spec = {
                **old, "position": peer["position"], "archetype": peer["archetype"],
                **{k: peer[k] for k in aptitude_keys},
            }
            draw = make_rng(team_seed, f"{NAMESPACE}:{old['seed']}:{spec['position']}")
            for _ in range(28):
                new = redraw(
                    spec, master, profile, (old["npb_years"], old["entry_route"]), old["age"],
                    old["player_class"], draw, names, seeds, role="投手", match_same_archetype=True,
                )
                if new is None or shape_ok(new, peer):
                    break
            else:
                new = None
            if new is None:
                break
            new.update({k: old[k] for k in ROSTER_FIELDS})
            link_birthday(new)
            result.append((old, new))
        if len(result) == 2:
            fix_pitches([new for _, new in result])
            for old, new in result:
                old.clear()
                old.update(new)
            return True
    return False
