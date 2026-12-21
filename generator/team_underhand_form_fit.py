"""Redistribute existing submarine forms without changing the roster."""

from .tenure_floor import is_counted

UNDERHAND = "アンダースロー"
MAX_SPEED = 142
MAX_RIGHT_REPLACEMENT_SPEED = MAX_SPEED + 6
EXCHANGE_FORMS = ("オーバースロー", "スリークォーター")
FORM_FIELDS = (
    "pitching_form_type",
    "pitching_form_number",
    "pitching_form_is_generic",
)


def compatibility(speed, hand, role):
    """Soft preference for slower right-handed starters; no exclusions by speed or hand."""
    hand_weight = 1.0 if hand == "右" else 0.012
    # Give slower relievers a better chance without raising the weight for fast relief arms.
    role_weight = 1.0 if role == "先発" else 0.28 + 0.52 / (1 + 2 ** ((speed - 145) / 1.5))
    return hand_weight * role_weight * 2 ** ((144 - max(135, speed)) / 1.05)


def _exchange(a, b):
    for key in FORM_FIELDS:
        a[key], b[key] = b[key], a[key]


def adjust(players, *, ability_numeric_value, team_pitcher_role, make_sub_rng, set_pitcher_speed):
    eligible = []
    for p in players:
        if (p.get("role") != "投手" or p.get("category") != "架空球団用"
                or not is_counted(p) or p.get("sub_positions")
                or not all(key in p for key in FORM_FIELDS)):
            continue
        hand = p.get("batting_throwing", "")[:1]
        role = team_pitcher_role(p)
        speed = ability_numeric_value(p["abilities"], "球速")
        if hand in ("右", "左") and role in ("先発", "中継ぎ", "抑え") and speed is not None:
            eligible.append((p, speed, compatibility(speed, hand, role)))

    initial_forms = [(p, tuple(p[key] for key in FORM_FIELDS)) for p, _, _ in eligible]
    # Already compliant submarine pitchers do not need a speed edit.
    donors = sorted(
        ((p, speed, w) for p, speed, w in eligible if p[FORM_FIELDS[0]] == UNDERHAND and speed > MAX_SPEED),
        key=lambda entry: (-entry[1], entry[0]["seed"]),
    )
    pool = [(p, speed, w) for p, speed, w in eligible if p[FORM_FIELDS[0]] in EXCHANGE_FORMS]
    for original, speed, weight in donors:
        rng = make_sub_rng(original["seed"], "team_underhand_form_limit_slot_v1")
        natural = [(i, w) for i, (_, v, w) in enumerate(pool) if v <= MAX_SPEED]
        if natural:
            # Within the cap, prefer the right-handed group before drawing by fit.
            right = [(i, w) for i, w in natural if pool[i][0]["batting_throwing"].startswith("右")]
            indices, weights = zip(*(right or natural))
            target, _, _ = pool.pop(rng.choices(indices, weights=weights, k=1)[0])
            _exchange(original, target)
            continue

        # Prefer a pitcher already near the cap; do not turn a much faster pitcher into a submarine
        # just to match a role. Keep the original among the candidates when it is close enough.
        slowest = min([speed, *(v for _, v, _ in pool)])
        close = [(i, w) for i, (_, v, w) in enumerate(pool) if v <= slowest + 2]
        if speed <= slowest + 2:
            close.append((-1, 2.0 * weight))
        # If a comparable right-hander exists, avoid making the fallback a left-handed
        # submarine simply because the left-hander was marginally slower.
        right = [(i, w) for i, (p, v, w) in enumerate(pool)
                 if p["batting_throwing"].startswith("右") and v <= slowest + 4]
        if original["batting_throwing"].startswith("右") and speed <= slowest + 4:
            right.append((-1, 2.0 * weight))
        indices, weights = zip(*(right or close))
        index = rng.choices(indices, weights=weights, k=1)[0]
        if index >= 0:
            target, _, _ = pool.pop(index)
            _exchange(original, target)

    # Preserve left-handed exceptions, but reassign within the club when a right-handed
    # pitcher already at (or just above) the cap is available. Never reuse a recipient.
    left_slots = [(p, speed) for p, speed, _ in eligible
                  if p[FORM_FIELDS[0]] == UNDERHAND and p["batting_throwing"].startswith("左")]
    right_pool = [(p, speed, w) for p, speed, w in eligible
                  if p[FORM_FIELDS[0]] in EXCHANGE_FORMS and p["batting_throwing"].startswith("右")
                  and speed <= MAX_RIGHT_REPLACEMENT_SPEED]
    reassigned = False
    for left, _ in sorted(left_slots, key=lambda entry: (-entry[1], entry[0]["seed"])):
        if not right_pool:
            break
        # Only consider an above-cap right-hander when no right-hander fits without a speed change.
        natural = [i for i, (_, speed, _) in enumerate(right_pool) if speed <= MAX_SPEED]
        indices = natural or list(range(len(right_pool)))
        rng = make_sub_rng(left["seed"], "team_underhand_left_reassignment_v1")
        index = rng.choices(indices, weights=[right_pool[i][2] for i in indices], k=1)[0]
        right, _, _ = right_pool.pop(index)
        _exchange(left, right)
        reassigned = True

    if reassigned:
        # A provisional left-handed recipient may have passed its submarine slot on.
        # Restore pitchers whose final status matches their initial non-submarine status.
        released = [initial for p, initial in initial_forms
                    if initial[0] != UNDERHAND and p[FORM_FIELDS[0]] == UNDERHAND]
        former = [p for p, initial in initial_forms
                  if initial[0] == UNDERHAND and p[FORM_FIELDS[0]] != UNDERHAND]
        for p, initial in initial_forms:
            if initial[0] != UNDERHAND and p[FORM_FIELDS[0]] != UNDERHAND:
                p.update(zip(FORM_FIELDS, initial))
        for p, swap_form in zip(former, released, strict=True):
            p.update(zip(FORM_FIELDS, swap_form))

    # Cap only the final submarine pitchers. Reassigned left-hander stats stay intact.
    for target, speed, _ in eligible:
        if target[FORM_FIELDS[0]] != UNDERHAND or speed <= MAX_SPEED:
            continue
        speed_rng = make_sub_rng(target["seed"], "team_underhand_speed_limit_v1")
        limited = speed_rng.choices(range(MAX_SPEED - 4, MAX_SPEED + 1), weights=(1, 2, 3, 3, 1), k=1)[0]
        set_pitcher_speed(target["abilities"], limited)
