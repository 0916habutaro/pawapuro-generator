"""Team-v1 total repertoire fit (first + second breaking + secondary fastball).

Fit the displayed count rather than primary directions. Never redraw a player's
role, jersey, special abilities, or existing decisive pitch.
"""

NAMESPACE = "team_total_pitch_count_fit_v1"
RELIEF = ("中継ぎ", "抑え")


def adjust(players, *, make_sub_rng, team_pitcher_role, pitch_movement,
           breaking_by_name, add_pitch):
    for p in players:
        if p.get("role") != "投手" or p.get("sub_positions"):
            continue
        position = p.get("position")
        if position not in ("先発", *RELIEF):
            continue
        primary_role = team_pitcher_role(p)
        # Middle relief and closer belong to the same audited relief cohort.
        # Do not treat dual ◎ relief aptitudes as a starter/reliever mismatch.
        if primary_role != position and not (position in RELIEF and primary_role in RELIEF):
            continue
        foreign = p.get("roster_origin") == "foreign_import"
        domestic = p.get("roster_origin") == "domestic" and p.get("category") == "架空球団用"
        if not (foreign or domestic):
            continue
        balls = p.get("breaking_balls") or []
        first = [b for b in balls if b.get("kind") == "breaking" and not b.get("is_second_pitch")]
        extra = [b for b in balls if b.get("kind") == "second_fastball"
                 or (b.get("kind") == "breaking" and b.get("is_second_pitch"))]
        if len(first) + len(extra) != len(balls) or not first:
            continue
        starter = position == "先発"
        if primary_role != position and not (domestic and not starter and len(balls) == len(first) == 1):
            continue
        rng = make_sub_rng(p["seed"], NAMESPACE)
        # Four first directions are close to real; trim only the additional
        # slot on top of three primary directions. Keep some rare combinations.
        if domestic and len(balls) == 4 and len(first) == 3 and len(extra) == 1:
            if rng.random() < (0.86 if starter else 0.94):
                # Preserve secondary possession when a weak, unpaired primary
                # can safely be removed. Otherwise remove the surplus secondary.
                # Transfer at most one movement point to a weaker survivor.
                peak = max(map(pitch_movement, first))
                secondary_dirs = {str(b.get("direction_code")) for b in extra
                                  if b.get("kind") == "breaking"}
                weak = [b for b in first if str(b.get("direction_code")) not in secondary_dirs
                        and pitch_movement(b) <= 2 and pitch_movement(b) < peak]
                if weak:
                    discard = min(weak, key=pitch_movement)
                    kept = [b for b in balls if b is not discard]
                    donors = [i for i,b in enumerate(kept) if b in first
                              and pitch_movement(b) < peak
                              and pitch_movement(b) < breaking_by_name[b["name"]]["max_movement"]]
                    if donors:
                        i = min(donors, key=lambda j:pitch_movement(kept[j]))
                        level = pitch_movement(kept[i]) + 1
                        kept[i] = {**kept[i], "movement":level, "level":level}
                    p["breaking_balls"] = kept
                else:
                    p["breaking_balls"] = list(first)
            continue

        # One visible pitch is absent in the 2024–26 comparison. A very weak
        # supporting pitch retains the one-pitch archetype's decisive ball.
        if domestic and not starter and len(balls) == len(first) == 1:
            new = add_pitch(p, first, 1, rng)
            if new:
                p["breaking_balls"] = [*balls, new]
            continue

        if len(balls) != 2 or len(first) != 2:
            continue
        if (not foreign and p.get("weakness_profile") == "球種不足") or max(map(pitch_movement, first)) < 3:
            continue
        if foreign:
            if not starter:
                continue
            weak_repertoire = p.get("weakness_profile") == "球種不足"
            rate = 0.76 if weak_repertoire else 0.86
            # A level-one supporting pitch preserves the shallow repertoire
            # even when the visible count is three.
            movement = 1 if weak_repertoire else (2 if rng.random() < 0.60 else 1)
        elif starter:
            if not str(p.get("batting_throwing", "")).startswith("右投"):
                continue
            rate = 0.45
            movement = 1
        else:
            rate = 0.19
            movement = 1
        if not foreign and (p.get("age") or 0) <= 19:
            continue
        if rng.random() >= rate:
            continue
        new = add_pitch(p, first, movement, rng)
        if new is None:
            continue
        # Limit domestic movement growth. Transfer a point from a non-peak
        # primary where possible, without changing the strongest pitch.
        updated = list(balls)
        if not foreign:
            peak = max(map(pitch_movement, first))
            donors = [i for i, b in enumerate(first)
                      if breaking_by_name[b["name"]]["min_movement"] < pitch_movement(b) < peak]
            if donors:
                i = min(donors, key=lambda j: pitch_movement(first[j]))
                level = pitch_movement(first[i]) - 1
                updated[i] = {**first[i], "movement": level, "level": level}
        p["breaking_balls"] = [*updated, new]
