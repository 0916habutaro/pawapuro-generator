"""Separate age/role residual fit for foreign team cards (2024–26 reference).

Keep roster and pitch count fixed, retain weaknesses and explicit finisher
profiles. The small real cohorts are guides, not absolute caps.
"""
SALT = "team_foreign_age_ability_fit_v1"


def adjust(players, *, ability, ability_numeric_value, make_sub_rng,
           team_pitcher_role, pitch_movement, breaking_by_name):
    for p in players:
        if p.get("roster_origin") != "foreign_import":
            continue
        age = p.get("age")
        if not isinstance(age, int):
            continue
        ab = p["abilities"]
        weak = p.get("weakness_profile")
        pos = p.get("position")
        def rng(key):
            return make_sub_rng(p["seed"], SALT + ":" + key)
        def value(key):
            return ability_numeric_value(ab, key)
        if p.get("role") == "野手":
            # The weak arm tail is largely in outfield, not first base.
            if 26 <= age <= 29 and pos in ("外野手", "捕手", "遊撃手", "三塁手") and weak != "低肩力":
                v = value("肩力")
                r = rng("arm")
                if v is not None and v < 75 and r.random() < (.90 if v < 68 else .60):
                    ab["肩力"] = ability(min(78, v + r.randint(5, 9)))
            if 26 <= age <= 29 and pos == "一塁手" and weak != "低肩力":
                v = value("肩力")
                r = rng("firstbase_arm")
                # Retain rare genuinely weak arms (real min 43), but reduce
                # the excessive middle-low band without lifting typical 1B.
                if v is not None and 51 <= v <= 63 and r.random() < .72:
                    ab["肩力"] = ability(min(68, v + r.randint(5, 8)))
            # Older real OF already has comparable catching; focus on 1B.
            if 34 <= age <= 37 and pos == "一塁手" and weak != "低捕球":
                v = value("捕球")
                r = rng("catch")
                if v is not None and v < 57 and r.random() < .85:
                    ab["捕球"] = ability(min(64, v + r.randint(4, 7)))
            continue

        if p.get("role") != "投手":
            continue
        hand = str(p.get("batting_throwing", ""))
        primary = team_pitcher_role(p)
        if pos in ("中継ぎ", "抑え") and primary in ("中継ぎ", "抑え"):
            # Recovery C+ is deficient in 30–33 right relief, while excessive
            # in young right starters. Correct both cohorts rather than lower
            # overall recovery indiscriminately.
            ranks = ab.get("ranked_specials", {})
            sta = value("スタミナ")
            control = value("コントロール")
            if (30 <= age <= 33 and hand.startswith("右投")
                    and weak != "スタミナ不足" and ranks.get("回復") == "回復D"
                    and sta is not None and sta >= 44 and control is not None and control >= 40
                    and rng("relief_recovery").random() < .90):
                ranks["回復"] = "回復C"
            continue
        if pos != "先発" or primary != "先発":
            continue
        if hand.startswith("左投") and weak != "低制球":
            v = value("コントロール")
            r = rng("control")
            if v is not None and 47 <= v <= 63 and r.random() < .85:
                ab["コントロール"] = ability(min(68, v + r.randint(4, 7)))
        if 30 <= age <= 33 and weak not in ("球種不足", "変化量不足"):
            balls = p.get("breaking_balls") or []
            first = [b for b in balls if b.get("kind") == "breaking" and not b.get("is_second_pitch")]
            total = sum(map(pitch_movement, first))
            r = rng("movement")
            if len(first) >= 2 and 5 <= total <= 7 and r.random() < .88:
                peak = max(map(pitch_movement, first))
                # One point to a supporting direction; do not change the main
                # decisive ball, second pitch, or the number of pitch types.
                choices = [b for b in first if pitch_movement(b) < peak
                           and pitch_movement(b) < breaking_by_name.get(b.get("name"), {}).get("max_movement", 0)]
                if not choices and peak <= 3:
                    # Equal low levels have no distinct finisher to preserve.
                    choices = [b for b in first if pitch_movement(b) < breaking_by_name.get(b.get("name"), {}).get("max_movement", 0)]
                if choices:
                    b = min(choices, key=pitch_movement)
                    n = pitch_movement(b) + 1
                    limit = min(peak, breaking_by_name[b["name"]]["max_movement"])
                    if total <= 6 and r.random() < .70 and n < limit:
                        n += 1
                    p["breaking_balls"] = [{**q, "level": n, "movement": n} if q is b else q for q in balls]
        if 26 <= age <= 29 and hand.startswith("右投"):
            ranks = ab.get("ranked_specials", {})
            sta = value("スタミナ")
            r = rng("recovery")
            years = p.get("npb_years") or 0
            if sta is not None and ranks.get("回復") == "回復C":
                probability = .63 if sta < 63 else .32
                if years <= 2:
                    probability = min(.95, probability + .08)
                if r.random() < probability:
                    ranks["回復"] = "回復D"
            elif sta is not None and ranks.get("回復") == "回復B" and sta <= 58 and r.random() < .65:
                ranks["回復"] = "回復D" if years <= 2 else "回復C"
