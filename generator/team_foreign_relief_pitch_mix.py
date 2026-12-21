"""Trim a weak third primary pitch from some team-mode foreign relievers."""

TRIM_RATE = 0.72
RELIEF_ROLES = ("中継ぎ", "抑え")


def adjust(players, *, team_pitcher_role, pitch_movement, make_sub_rng):
    for player in players:
        if (player.get("roster_origin") != "foreign_import" or player.get("role") != "投手"
                or player.get("sub_positions") or player.get("position") not in RELIEF_ROLES
                or team_pitcher_role(player) not in RELIEF_ROLES):
            continue
        balls = player.get("breaking_balls") or []
        primary = [(i, b) for i, b in enumerate(balls)
                   if b.get("kind") == "breaking" and not b.get("is_second_pitch")]
        if len(primary) != 3:
            continue
        peak = max(pitch_movement(b) for _, b in primary)
        protected = {str(b.get("direction_code")) for b in balls
                     if b.get("kind") == "breaking" and b.get("is_second_pitch")}
        candidates = [(pitch_movement(b), i) for i, b in primary
                      if str(b.get("direction_code")) not in protected
                      and 1 <= pitch_movement(b) <= 2 and pitch_movement(b) < peak]
        if not candidates:
            continue
        rng = make_sub_rng(player["seed"], "team_foreign_relief_pitch_mix_v1")
        if rng.random() >= TRIM_RATE:
            continue
        weakest = min(level for level, _ in candidates)
        discard = rng.choice([i for level, i in candidates if level == weakest])
        player["breaking_balls"] = [b for i, b in enumerate(balls) if i != discard]
