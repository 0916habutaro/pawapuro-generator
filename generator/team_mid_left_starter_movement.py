"""Concentrate existing movement for some fourth-to-seventh-year left starters."""
from .tenure_floor import is_counted

NAMESPACE = "team_mid_left_starter_movement_v1"
APPLY_RATES = {2: 0.80, 3: 0.48}


def adjust_team_mid_left_starter_movement(
    players, *, pitch_master, pitch_movement, make_sub_rng, young_max_age,
):
    """Move one existing level onto the strongest pitch without adding movement."""
    for player in players:
        if (
            player.get("role") != "投手" or player.get("category") != "架空球団用"
            or player.get("position") != "先発" or not is_counted(player)
            or not player["batting_throwing"].startswith("左投")
            or not 4 <= player["npb_years"] <= 7 or player["age"] <= young_max_age
        ):
            continue
        balls = player.get("breaking_balls", [])
        primaries = [
            i for i, ball in enumerate(balls)
            if ball.get("kind") == "breaking" and not ball.get("is_second_pitch")
        ]
        if len(primaries) < 2:
            continue
        movement = {i: pitch_movement(balls[i]) for i in primaries}
        peak = max(movement.values())
        rate = APPLY_RATES.get(peak, 0.0)
        if not rate or make_sub_rng(player["seed"], NAMESPACE).random() >= rate:
            continue
        second_by_direction = {
            ball["direction_code"]: pitch_movement(ball) for ball in balls
            if ball.get("kind") == "breaking" and ball.get("is_second_pitch")
        }
        masters = {i: pitch_master.get(balls[i]["name"], {}) for i in primaries}
        donors = [
            i for i in primaries if masters[i] and movement[i] > max(
                int(masters[i].get("min_movement", 1)),
                second_by_direction.get(balls[i]["direction_code"], 0),
            )
        ]
        for receiver in primaries:
            if movement[receiver] != peak or int(masters[receiver].get("max_movement", 0)) <= peak:
                continue
            donor = max((i for i in donors if i != receiver), key=movement.__getitem__, default=None)
            if donor is None:
                continue
            result = list(balls)
            result[receiver] = {**balls[receiver], "movement": peak + 1, "level": peak + 1}
            result[donor] = {**balls[donor], "movement": movement[donor] - 1, "level": movement[donor] - 1}
            player["breaking_balls"] = result
            break
