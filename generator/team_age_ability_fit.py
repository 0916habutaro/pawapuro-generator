"""Team-only year-end age / position calibration against 2024–26 cards.

Observed extremes are sample-dependent. Adjust the deficient band, not a
universal age cap. Use independent per-card draws after roster, specials and
jersey assignment. Keep role, origin, weaknesses and unrelated attributes.
"""


SALT = "team_age_ability_fit_v1"


def adjust(players, *, make_sub_rng, ability, ability_numeric_value, pitcher_speed_value, set_pitcher_speed):
    for p in players:
        domestic = p.get("roster_origin") == "domestic" and p.get("category") == "架空球団用"
        foreign = p.get("roster_origin") == "foreign_import"
        # Stored/displayed game age already represents Dec 31 for reference comparison.
        # Do not add a birthday offset to the displayed age.
        age = p.get("age")
        if not isinstance(age, int) or not (domestic or foreign):
            continue
        pos = p.get("position")
        weak = p.get("weakness_profile")
        ab = p["abilities"]
        if p.get("role") == "投手":
            if not domestic or not 31 <= age <= 34:
                continue
            speed = pitcher_speed_value(ab)
            if speed is None or speed < 149:
                continue
            rng = make_sub_rng(p["seed"], SALT + "_velocity")
            # Older starters and relievers have similarly shifted high tails;
            # retain the rare fastball specialist instead of an observed-max cap.
            probability = {31: .48, 32: .62, 33: .90, 34: .85}[age]
            if rng.random() < probability:
                drop = rng.randint(2, 4) if speed >= 156 else rng.randint(1, 2)
                if speed >= 160:
                    drop += 1
                set_pitcher_speed(ab, speed - drop)
            continue
        if p.get("role") != "野手":
            continue

        def change(key, rule):
            v = ability_numeric_value(ab, key)
            if v is None:
                return
            rng = make_sub_rng(p["seed"], SALT + key)
            new = rule(int(v), rng)
            if new != v:
                ab[key] = ability(new)

        if foreign:
            if 26 <= age <= 29 and pos in ("外野手", "遊撃手", "一塁手") and weak != "低肩力":
                def foreign_arm(v, rng):
                    if v < 68 and rng.random() < .90:
                        return min(72, v + (rng.randint(4, 7) if pos == "一塁手" else rng.randint(7, 12)))
                    if pos != "一塁手" and v < 76 and rng.random() < .60:
                        return v + rng.randint(2, 5)
                    return v
                change("肩力", foreign_arm)
            continue

        if age in (19, 20):
            def young_field(v, rng):
                if pos not in ("外野手", "遊撃手"):
                    return v
                if v >= 37 and rng.random() < (.90 if age == 19 else .65):
                    drop = (rng.randint(5, 8) if pos == "外野手" else rng.randint(3, 6))
                    return max(31, v - drop)
                return v

            def young_catch(v, rng):
                if v < 24:
                    # Very weak catching is still possible, but not single digits
                    # for the ordinary young roster.
                    return v + min(18, max(1, (24 - v) * 3 // 4)) if weak == "低捕球" else rng.randint(22, 27)
                if pos == "捕手" and v >= 34 and rng.random() < (.92 if age == 19 else .50):
                    return max(26, v - rng.randint(5, 9))
                if pos == "遊撃手" and v >= 36 and rng.random() < (.70 if age == 19 else .40):
                    return v - rng.randint(2, 4)
                if v > 50 and rng.random() < .80:
                    return rng.randint(45, 50)
                return v

            change("守備力", young_field)
            change("捕球", young_catch)

        if 21 <= age <= 23:
            def young_power(v, rng):
                # The 22-year-old outfield/third/shortstop middle is deficient.
                # Catcher power was already high in the full roster, and lifting
                # 21/23-year-old low tails compressed the overall outfield spread.
                if age != 22 or pos not in ("外野手", "三塁手", "遊撃手") or weak == "低パワー":
                    return v
                if v < 25:
                    return v + rng.randint(3, 6) if rng.random() < .85 else v
                low, high, probability, delta = {
                    "外野手": (35, 57, .92, (6, 10)),
                    "三塁手": (35, 57, .85, (5, 9)),
                    "遊撃手": (25, 51, .92, (5, 9)),
                }[pos]
                if low <= v < high and rng.random() < probability:
                    return v + rng.randint(*delta)
                return v

            def young_arm(v, rng):
                if pos not in ("外野手", "遊撃手", "三塁手", "捕手") or weak == "低肩力":
                    return v
                if v < 67 and rng.random() < ({21:.45,22:.90,23:.45}[age]):
                    return min(70, v + rng.randint(4, 8))
                if age == 22 and v > 92 and rng.random() < .85:
                    return rng.randint(87, 92)
                return v
            change("パワー", young_power)
            change("肩力", young_arm)

        if 30 <= age <= 33 and weak != "低守備":
            def middle_field(v, rng):
                if pos not in ("二塁手", "遊撃手", "外野手", "一塁手") or v > 61:
                    return v
                if rng.random() < (.85 if pos == "外野手" else .67):
                    return min(66, v + rng.randint(4, 7))
                return v
            change("守備力", middle_field)

        if age >= 38:
            def old_field(v, rng):
                # No real 38+ 2B/SS in this window. Do not extrapolate a
                # corner-position maximum to premium positions.
                target = {"一塁手":43,"三塁手":55,"外野手":61,"捕手":62,"二塁手":69,"遊撃手":69}.get(pos, 65)
                if v > target and rng.random() < .88:
                    return target + (v-target)//3
                if pos in ("一塁手","三塁手","外野手") and v > 40 and rng.random() < .65:
                    return v - rng.randint(3, 6)
                return v

            def old_run(v, rng):
                if v < 33:
                    # Preserve low-speed archetypes, but reduce unsupported
                    # exceptionally low tails (including single-digit speed).
                    if weak == "低走力":
                        return v + max(1, (33-v)*3//4)
                    if rng.random() < .90:
                        return rng.randint(30, 35)
                return v

            change("守備力", old_field)
            change("走力", old_run)
