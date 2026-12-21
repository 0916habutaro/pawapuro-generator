"""Narrow team-v1 corrections for observed starter/reliever ability profiles."""
from .tenure_floor import is_counted

STAMINA = "スタミナ"
NOBI = "ノビ"


def stamina_delta(current, years):
    if current is None:
        return 0
    if 1 <= years <= 3 and current >= 44:
        return -3
    if 8 <= years <= 10 and current <= 74:
        return 4
    if 11 <= years <= 15 and current <= 72:
        return 3
    return 0


def _can_give_point(ball, balls, pitch_movement, breaking_by_name):
    if pitch_movement(ball) <= breaking_by_name[str(ball["name"])]["min_movement"]:
        return False
    return not any(
        other.get("kind") == "breaking" and other.get("is_second_pitch")
        and other.get("direction_code") == ball.get("direction_code")
        and pitch_movement(other) >= pitch_movement(ball)
        for other in balls
    )


def adjust(
    players, *, ability, ability_numeric_value, make_sub_rng, team_pitcher_role,
    primary_breaking_balls, pitch_movement, breaking_by_name, third_options, make_breaking_ball,
):
    for p in players:
        if (p.get("role") != "投手" or p.get("category") != "架空球団用"
                or not is_counted(p) or not p.get("npb_years")
                or p.get("sub_positions")):
            continue
        role = team_pitcher_role(p)
        if role != p.get("position"):
            continue
        starter = role == "先発"
        relief = role in ("中継ぎ", "抑え")
        hand = str(p.get("batting_throwing", ""))[:1]
        year, age = p["npb_years"], p.get("age") or 0
        ab = p["abilities"]
        if starter and hand == "右":
            stamina = ability_numeric_value(ab, STAMINA)
            delta = stamina_delta(stamina, year)
            if delta and not (delta > 0 and p.get("weakness_profile") == "スタミナ不足"):
                p["abilities"] = {**ab, STAMINA: ability(stamina + delta)}

        young_left_starter = starter and hand == "左" and year <= 3 and age >= 20
        middle_relief = relief and 4 <= year <= 7
        balls = p["breaking_balls"]
        primaries = primary_breaking_balls(balls)
        if (young_left_starter or middle_relief) and max(map(pitch_movement, primaries), default=0) == 2:
            targets = [i for i, ball in enumerate(balls)
                       if ball.get("kind") == "breaking" and not ball.get("is_second_pitch")
                       and pitch_movement(ball) == 2
                       and breaking_by_name[str(ball["name"])]["max_movement"] >= 3]
            if middle_relief:
                donors = [j for j, ball in enumerate(balls)
                          if ball.get("kind") == "breaking" and not ball.get("is_second_pitch")
                          and _can_give_point(ball, balls, pitch_movement, breaking_by_name)]
                options = [(i, j) for i in targets for j in donors if j != i]
            else:
                options = [(i, None) for i in targets]
            rng = make_sub_rng(p["seed"], "team_pitcher_role_weak_peak_v1")
            if options and rng.random() < (0.52 if young_left_starter else 0.62):
                i, j = rng.choice(options)
                updated = list(balls)
                updated[i] = {**balls[i], "movement": 3, "level": 3}
                if j is not None:
                    reduced = pitch_movement(balls[j]) - 1
                    updated[j] = {**balls[j], "movement": reduced, "level": reduced}
                p["breaking_balls"] = updated

        if relief and hand == "左" and year <= 3:
            speed = ability_numeric_value(ab, "球速")
            ranks = ab.get("ranked_specials") or {}
            if (speed is not None and speed >= 150 and ranks.get(NOBI) == NOBI + "D"
                    and p.get("weakness_profile") != "球速不足"
                    and make_sub_rng(p["seed"], "team_young_left_relief_nobi_v1").random() < 0.55):
                p["abilities"] = {**ab, "ranked_specials": {**ranks, NOBI: NOBI + "C"}}

        if (relief and hand == "右" and 11 <= year <= 15 and len(balls) == len(primaries) == 2
                and p.get("weakness_profile") != "球種不足" and max(map(pitch_movement, primaries)) >= 3
                and sum(map(pitch_movement, primaries)) <= 8):
            donor_index = min(range(len(balls)), key=lambda i: pitch_movement(balls[i]))
            donor = balls[donor_index]
            if not _can_give_point(donor, balls, pitch_movement, breaking_by_name):
                continue
            used = {str(ball["direction_code"]) for ball in primaries}
            if len(used) != 2:
                continue
            rng = make_sub_rng(p["seed"], "team_veteran_right_relief_third_tail_v1")
            if rng.random() >= 0.78:
                continue
            options = third_options(p, used)
            if options:
                names = rng.choices([x[0] for x in options], [x[1] for x in options], k=1)[0]
                name = rng.choices([x[0] for x in names], [x[1] for x in names], k=1)[0]
                new_ball = make_breaking_ball(name, 1, False, 1)
                if pitch_movement(new_ball) != 1:
                    continue
                reduced = pitch_movement(donor) - 1
                updated = list(balls)
                updated[donor_index] = {**donor, "movement": reduced, "level": reduced}
                p["breaking_balls"] = [*updated, new_ball]
