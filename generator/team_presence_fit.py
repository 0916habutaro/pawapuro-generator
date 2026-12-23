"""Reassign existing presence slots within a finalized normal team.

2026 is the first comparable game edition (3 real pitchers, 5 fielders).
Use experience/current hitting strength as soft preferences, not exact quotas.
Keep the number for each role and club, other traits and the selected roster.
"""
from .rating import player_rating

NAMES = {"投手": "投手存在感", "野手": "野手存在感"}
ORIGINS = ("domestic", "foreign_import")
CORNER = ("一塁手", "三塁手", "外野手")


def profile(p, value, rating_without, team_pitcher_role):
    age = int(p.get("age") or 0)
    years = int(p.get("npb_years") or 0)
    foreign = p.get("roster_origin") == "foreign_import"
    ab = p.get("abilities", {})
    rating = rating_without
    if p["role"] == "投手":
        control = value(ab, "コントロール") or 0
        if foreign:
            eligible = age >= 29 and rating >= 320 and control >= 55
            # Overseas professional experience is not NPB tenure.
            experience = min(14, max(years, age - 23))
        else:
            eligible = age >= 29 and years >= 7 and (
                (rating >= 240 and control >= 48)
                or (age >= 35 and years >= 13 and control >= 42)
            )
            experience = min(years, 20)
        score = 2.0 * min(age, 41) + 1.6 * experience + .45 * control + .065 * rating
        weight = {"先発":1.35, "中継ぎ":1.0, "抑え":.70}.get(team_pitcher_role(p),1.0)
        if foreign:
            weight *= 1.35
        return eligible, score, weight
    contact = value(ab, "ミート") or 0
    power = value(ab, "パワー") or 0
    experience = min(years, 22) if not foreign else min(15,max(years,age-23))
    veteran = (not foreign and age >= 33 and years >= 12
               and power >= 58 and contact >= 39)
    hitter = age >= 27 and power >= 63 and contact >= 48
    eligible = hitter or veteran
    if foreign:
        eligible = age >= 27 and power >= 65 and contact >= 50
    score = .90 * contact + 1.0 * power + 1.1 * min(age, 43) + 1.3 * experience + .03 * rating
    weight = 1.35 if p.get("position") in CORNER else .75
    # Current hitting strength is particularly informative for fielders.
    # The veteran path remains available even after batting decline.
    if contact >= 55 and power >= 70:
        weight *= 2.8
    elif contact >= 55 or power >= 70:
        weight *= 1.35
    if foreign:
        weight *= 1.25
    return eligible, score, weight


def adjust(players, *, make_sub_rng, ability_numeric_value, special_count_bounds,
           is_countable_special, special_constraint_violations, team_pitcher_role,
           allowed_by_role, rating=player_rating):
    original_traits = {p["seed"]:list(p.get("special_abilities", [])) for p in players}
    for role, name in NAMES.items():
        if name not in allowed_by_role.get(role, ()):
            continue
        roster = [p for p in players if p.get("role") == role and p.get("roster_origin") in ORIGINS]
        holders = [p for p in roster if name in p.get("special_abilities", ())]
        if not holders:
            continue

        def fit(p):
            without = [s for s in p.get("special_abilities", ()) if s != name]
            return profile(p, ability_numeric_value, rating(p | {"special_abilities":without}), team_pitcher_role)

        profiles = {p["seed"]:fit(p) for p in roster}
        # Only move the pre-existing slots; a new recipient is never a donor.
        for donor in sorted(holders, key=lambda p:profiles[p["seed"]][1]):
            original = donor["special_abilities"]
            low, _ = special_count_bounds(donor.get("category"),donor.get("player_class"))
            if sum(is_countable_special(s) for s in original) <= low:
                continue
            eligible, score, _ = profiles[donor["seed"]]
            rng = make_sub_rng(donor["seed"], "team_presence_fit_v1")
            # Established plausible holders generally keep their trait.
            if rng.random() >= (.15 if eligible else .92):
                continue
            choices, weights = [], []
            for target in roster:
                if target is donor or name in target.get("special_abilities", ()):
                    continue
                valid, candidate_score, multiplier = profiles[target["seed"]]
                if not valid or candidate_score < score + 6:
                    continue
                current = target.get("special_abilities", [])
                _, high = special_count_bounds(target.get("category"), target.get("player_class"))
                if sum(is_countable_special(s) for s in current) >= high:
                    continue
                if special_constraint_violations(target | {"special_abilities":[*current,name]}):
                    continue
                # Greater fit gets more chances, but avoid always taking the
                # very best card or imposing an age/role/country quota.
                choices.append(target)
                weights.append((candidate_score - score) ** 1.5 * multiplier)
            if not choices:
                continue
            recipient = rng.choices(choices,weights=weights,k=1)[0]
            donor["special_abilities"] = [s for s in original if s != name]
            recipient["special_abilities"] = [*recipient["special_abilities"],name]

    # Tighten only the attributes observed in every 2026 holder. This
    # second pass keeps the first pass's sensible assignments whenever
    # possible, yet does not leave a random young/low-power holder when
    # the same club has a suitable alternative.
    for role, name in NAMES.items():
        if name not in allowed_by_role.get(role, ()):
            continue
        roster = [p for p in players if p.get("role") == role and p.get("roster_origin") in ORIGINS]

        def reference_match(p):
            age = int(p.get("age") or 0)
            if role == "投手":
                return age >= 31
            return age >= 27 and (ability_numeric_value(p.get("abilities", {}), "パワー") or 0) >= 60

        donors = [p for p in roster if name in p.get("special_abilities", ()) and not reference_match(p)]
        for donor in donors:
            original = donor["special_abilities"]
            low, _ = special_count_bounds(donor.get("category"), donor.get("player_class"))
            if sum(is_countable_special(s) for s in original) <= low:
                continue
            choices, fallback = [], []
            for target in roster:
                if target is donor or not reference_match(target):
                    continue
                current = target.get("special_abilities", [])
                _, high = special_count_bounds(target.get("category"), target.get("player_class"))
                if name in current or sum(is_countable_special(s) for s in current) >= high:
                    continue
                if special_constraint_violations(target | {"special_abilities":[*current, name]}):
                    continue
                target_rating = rating(target)
                suitable, score, weight = profile(target, ability_numeric_value, target_rating, team_pitcher_role)
                if suitable:
                    choices.append((target, score, weight))
                    continue
                # A less dominant but credible veteran/hitter is better
                # than forcing new base abilities or changing other traits.
                ab = target.get("abilities", {})
                if role == "投手":
                    foreign = target.get("roster_origin") == "foreign_import"
                    years = int(target.get("npb_years") or 0)
                    credible = (ability_numeric_value(ab, "コントロール") or 0) >= 42 and target_rating >= 220 and (
                        (foreign and target_rating >= 280) or (not foreign and years >= 8)
                    )
                else:
                    credible = (ability_numeric_value(ab, "ミート") or 0) >= 39 and target_rating >= 220
                if credible:
                    fallback.append((target, score, weight))
            options = choices or fallback
            if not options:
                # A club might lack any candidate with room in its trait
                # count. Keep the slot rather than break another constraint.
                continue
            minimum = min(score for _, score, _ in options)
            rng = make_sub_rng(donor["seed"], "team_presence_reference_limits_v1")
            recipient = rng.choices([p for p, _, _ in options],
                                    weights=[(score - minimum + 8) ** 1.5 * weight for _, score, weight in options],
                                    k=1)[0]
            donor["special_abilities"] = [s for s in original if s != name]
            recipient["special_abilities"] = [*recipient["special_abilities"], name]


    # If the two stages return a slot to its original holder, keep the
    # original card exactly, including the display order of its traits.
    for p in players:
        name = NAMES.get(p.get("role"))
        old = original_traits[p["seed"]]
        if name and (name in old) == (name in p.get("special_abilities", [])):
            p["special_abilities"] = old
