"""Team-only age/NPB tenure residual fit.

Stay within the selected roster. Small shifts in the age of an otherwise
equivalent pro-route profile retain the original tenure and entry years,
and replay the age-dependent mean offsets in foreign_fielder_abilities.
Neither the age mix nor the observed minima/maxima are hard quotas.
"""
SALT = "team_foreign_age_tenure_fit_v1"
PRO_ROUTES = frozenset(("north_america_pro", "cuba_domestic", "korea_pro",
                        "taiwan_pro", "other_foreign_pro"))


def first_year(p):
    return p.get("npb_years") == 1 and not p.get("is_returnee")


def eligible(p):
    return (p.get("roster_origin") == "foreign_import"
            and isinstance(p.get("age"), int)
            and isinstance(p.get("npb_years"), int) and p["npb_years"] >= 1)


def shift(p, key, delta, ability, value, lower=1, upper=99):
    old = value(p["abilities"], key)
    if old is not None and delta:
        # Never clamp an untouched outlier in the opposite direction.
        new = min(max(old, upper), max(min(old, lower), old + delta))
        if new != old:
            p["abilities"][key] = ability(new)


def fitted_age(p, make_sub_rng):
    """Age after the fit, without changing the card (also used to plan the club's age bands)."""
    age = p.get("age")
    if (not eligible(p) or p.get("role") != "野手"
            or p.get("foreign_route") not in PRO_ROUTES
            or p.get("player_class") == "育成素材型"
            or p.get("acquisition_role") == "若手育成"):
        return age
    entry = p.get("pro_entry_age")
    if not isinstance(entry, int) or entry < 18:
        return age
    r = make_sub_rng(p["seed"], SALT + ":age")
    new = age
    if first_year(p):
        if 23 <= age <= 26 and r.random() < .62:
            new = min(age + 4, r.choice((27, 28, 29, 30, 30, 30)))
        elif 30 <= age <= 32 and r.random() < (.17 if age == 30 else .46):
            new = r.choice((33, 34))
    else:
        if 30 <= age <= 32 and r.random() < .35:
            new = min(age + 3, r.choice((33, 34, 35)))
        elif age == 30 and r.random() < .18:
            new = r.choice((27, 28, 29))
        elif age == 27 and r.random() < .30:
            new = 26
        elif 36 <= age <= 38 and r.random() < .45:
            new = r.choice((34, 35, 35)) if age <= 37 else 35
    return age if entry + new - age < 18 else new


def adjust_age(players, *, make_sub_rng, ability, ability_numeric_value):
    """Choose a nearby age for selected mature foreign fielder profiles."""
    for p in players:
        age = p.get("age")
        new = fitted_age(p, make_sub_rng)
        if new == age:
            continue
        entry = p["pro_entry_age"]
        p["age"] = new
        p["pro_entry_age"] = entry + new - age
        # Match the existing age terms in foreign_fielder_abilities, without
        # redrawing position, class, body, traits or any other player's card.
        power_delta = 2 * (int(age <= 24) - int(new <= 24))
        speed_offset = lambda a: -4 if a >= 33 else 2 if a <= 25 else 0
        field_delta = 2 * (int(age >= 34) - int(new >= 34))
        shift(p, "パワー", power_delta, ability, ability_numeric_value, 38, 85)
        shift(p, "走力", speed_offset(new) - speed_offset(age) - round(.35 * power_delta),
              ability, ability_numeric_value, 25, 90)
        shift(p, "守備力", field_delta, ability, ability_numeric_value, 25, 65)
        shift(p, "捕球", round(.6 * field_delta), ability, ability_numeric_value, 25, 70)


def adjust_abilities(players, *, make_sub_rng, ability, ability_numeric_value,
                     pitcher_speed_value, set_pitcher_speed):
    """Calibrate selected lower/upper tails while retaining player archetypes."""
    for p in players:
        if not eligible(p):
            continue
        age, pos = p["age"], p.get("position")
        first = first_year(p)
        weak = p.get("weakness_profile")
        typ = p.get("archetype")
        traits = set(p.get("special_abilities", ()))
        a = p["abilities"]
        def value(key):
            return ability_numeric_value(a, key)
        def draw(key, chance, low, high):
            r = make_sub_rng(p["seed"], SALT + ":" + key)
            return r.randint(low, high) if r.random() < chance else 0
        def move(key, delta, lo=1, hi=99):
            shift(p, key, delta, ability, ability_numeric_value, lo, hi)
        if p.get("role") == "野手":
            contact, power, arm = (value(k) for k in ("ミート", "パワー", "肩力"))
            if not first and 27 <= age <= 32:
                if contact is not None and 25 <= contact <= 43 and weak != "低ミート":
                    move("ミート", draw("contact", .80, 5, 9), 20, 70)
                # Fit only the shoulder of the lower tail. Do not compress
                # genuine low-power profiles or the upper tail: the overall
                # foreign fielder power SD already runs below the real cards.
                if (power is not None and 60 <= power <= 63 and weak != "低パワー"
                        and pos != "捕手" and typ not in ("俊足", "守備")):
                    move("パワー", draw("power", .85, 3, 5), 38, 85)
            if arm is not None:
                if first and 30 <= age <= 32 and 50 <= arm <= 76 and typ != "強肩" and "レーザービーム" not in traits:
                    move("肩力", -draw("arm_first", .68 if pos == "外野手" else .45, 4, 8), 35, 95)
                if not first and 30 <= age <= 32 and 45 <= arm <= 72 and weak != "送球不安":
                    move("肩力", draw("arm_later", .83 if pos in ("外野手","遊撃手","三塁手","捕手") else .38, 4, 8), 35, 95)
                if (not first and 33 <= age <= 35 and pos == "外野手" and 56 <= arm <= 83
                        and typ != "強肩" and "レーザービーム" not in traits):
                    move("肩力", -draw("arm_veteran_of", .67, 5, 9), 35, 95)
            if not first and 33 <= age <= 35 and pos == "一塁手" and weak != "低守備":
                field = value("守備力")
                if field is not None and 35 <= field <= 50:
                    move("守備力", draw("field_veteran_1b", .50, 2, 4), 25, 65)
            # The 27–29 run-speed gap mostly comes from position mix; no
            # blanket running reduction. The 30–32 OF sample is small.
            continue
        if first or p.get("role") != "投手" or pos not in ("中継ぎ","抑え"):
            continue
        if 27 <= age <= 29 and weak != "球速不足":
            speed = pitcher_speed_value(a)
            if (speed is not None and 149 <= speed <= 156
                    and p.get("pitching_form_type") != "アンダースロー"):
                new = speed + draw("speed_relief", .83, 2, 3)
                if new != speed:
                    set_pitcher_speed(a, min(158, new))
        if 30 <= age <= 32 and weak != "低制球":
            ct = value("コントロール")
            if ct is not None and 28 <= ct <= 40:
                # Deliberately wild relief remains; don't erase its profile.
                chance = .38 if traits.intersection(("四球","荒れ球","抜け球")) else .83
                move("コントロール", draw("control_relief", chance, 4, 7), 22, 75)


def adjust(players, **kwargs):
    adjust_age(players, make_sub_rng=kwargs["make_sub_rng"], ability=kwargs["ability"],
               ability_numeric_value=kwargs["ability_numeric_value"])
    adjust_abilities(players, **kwargs)
