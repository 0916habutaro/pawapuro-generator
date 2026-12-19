"""Concentrate existing movement for some 11th-to-15th-year right starters."""

from .tenure_floor import is_counted

NAMESPACE = "team_veteran_right_starter_movement_v1"
APPLY_RATES = {2: 0.38, 3: 0.32}


def adjust_team_veteran_right_starter_movement(
    players, *, pitch_master, pitch_movement, make_sub_rng,
):
    """Transfer one existing level without changing any pitch or arsenal total."""
    for p in players:
        if (
            p.get("role") != "投手" or p.get("category") != "架空球団用"
            or p.get("position") != "先発" or not is_counted(p)
            or not p.get("batting_throwing", "").startswith("右投")
            or p.get("npb_years") not in range(11, 16)
        ):
            continue
        balls = p.get("breaking_balls", ())
        secondary = {
            b["direction_code"]: pitch_movement(b) for b in balls
            if b.get("kind") == "breaking" and b.get("is_second_pitch")
        }
        primary = [
            (i, pitch_movement(b), pitch_master.get(b["name"], {}), b["direction_code"])
            for i, b in enumerate(balls)
            if b.get("kind") == "breaking" and not b.get("is_second_pitch")
        ]
        if len(primary) < 2:
            continue
        peak = max(level for _, level, _, _ in primary)
        rate = APPLY_RATES.get(peak)
        if rate is None:
            continue
        donors = [
            (i, level) for i, level, spec, direction in primary
            if spec and level > max(int(spec.get("min_movement", 1)), secondary.get(direction, 0))
        ]
        options = [
            (receiver, donor, donor_level)
            for receiver, level, spec, _ in primary
            if level == peak and int(spec.get("max_movement", 0)) > peak
            for donor, donor_level in donors if donor != receiver
        ]
        if not options:
            continue
        rng = make_sub_rng(p["seed"], NAMESPACE)
        if rng.random() >= rate:
            continue
        # Reduce the strongest eligible donor, and avoid bias from list order on ties.
        best_donor = max(option[2] for option in options)
        receiver, donor, _ = rng.choice([o for o in options if o[2] == best_donor])
        result = list(balls)
        result[receiver] = {**balls[receiver], "movement": peak + 1, "level": peak + 1}
        result[donor] = {**balls[donor], "movement": best_donor - 1, "level": best_donor - 1}
        p["breaking_balls"] = result
