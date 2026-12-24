"""Team-only foreign tenure calibration against 2024–26 game cards.

Arrival-year differences describe selection/retention, not guaranteed growth.
Run after roster allocation with per-player, per-trait random streams.
"""
SALT = "team_foreign_tenure_fit_v1"


def adjust_basics(p, *, ability, value, draw, rng, pitch_movement, breaking_by_name):
    years = p.get("npb_years")
    if not isinstance(years, int) or years < 1:
        return
    first_year = years == 1 and not p.get("is_returnee")
    ab = p["abilities"]
    weak = p.get("weakness_profile")
    pos = p.get("position")

    def shift(key, delta, ceiling=99, floor=1):
        v = value(key)
        if v is not None:
            ab[key] = ability(max(floor, min(ceiling, v + delta)))

    if p.get("role") == "野手":
        if pos in ("一塁手", "外野手"):
            v = value("ミート")
            if v is not None:
                if first_year and (44 if pos == "外野手" else 38) <= v <= 65 and draw("contact_first", .56 if pos == "外野手" else .70):
                    shift("ミート", -rng("contact_first_delta").randint(3, 6))
                elif not first_year and 35 <= v <= 63 and weak != "低ミート" and draw("contact_later", .80):
                    shift("ミート", rng("contact_later_delta").randint(4, 7), ceiling=70)
        return
    if p.get("role") != "投手":
        return
    if pos in ("中継ぎ", "抑え"):
        ct = value("コントロール")
        if ct is not None:
            if first_year and ct >= 45 and draw("control_first", .88 if ct >= 55 else .68):
                shift("コントロール", -rng("control_first_delta").randint(5, 9), floor=36)
            elif not first_year and 39 <= ct <= 65 and weak != "低制球" and draw("control_later", .76):
                shift("コントロール", rng("control_later_delta").randint(3, 6), ceiling=72)
    elif pos == "先発":
        sta = value("スタミナ")
        if sta is not None:
            if first_year and 60 <= sta <= 76 and draw("stamina_first", .60):
                shift("スタミナ", -rng("stamina_first_delta").randint(2, 4))
            elif not first_year and 48 <= sta <= 68 and weak != "スタミナ不足" and draw("stamina_later", .70):
                shift("スタミナ", rng("stamina_later_delta").randint(2, 4), ceiling=73)
    else:
        return

    if weak in ("球種不足", "変化量不足"):
        return
    balls = p.get("breaking_balls") or []
    primary = [b for b in balls if b.get("kind") == "breaking" and not b.get("is_second_pitch")]
    if len(primary) < 2:
        return
    total = sum(map(pitch_movement, primary))
    peak = max(map(pitch_movement, primary))
    # Do not touch a direction with a second pitch (including its ordering).
    paired = {b.get("direction") for b in balls if b.get("is_second_pitch")}
    available = [b for b in primary if b.get("direction") not in paired]
    if first_year and total >= 6 and draw("move_first", .32 if pos == "先発" else .72):
        choices = [b for b in available if pitch_movement(b) >= (4 if pos == "先発" else 2)]
        # Preserve a good finisher for strikeout/quality breaking-ball pitchers.
        if "キレ○" in p.get("special_abilities", []) or "奪三振" in p.get("special_abilities", []):
            choices = [b for b in choices if pitch_movement(b) < peak]
        if choices:
            b = max(choices, key=pitch_movement)
            n = pitch_movement(b) - 1
            b.update(level=n, movement=n)
    elif not first_year and ((pos == "先発" and total <= 8) or (pos != "先発" and total <= 7)) and draw("move_later", .86 if pos == "先発" else .66):
        choices = [b for b in available if pitch_movement(b) < min(6, breaking_by_name.get(b.get("name"), {}).get("max_movement", 0))]
        if choices:
            # Stronger primary pitch for relief; supporting direction for starters.
            b = (min if pos == "先発" else max)(choices, key=pitch_movement)
            n = pitch_movement(b) + 1
            b.update(level=n, movement=n)
            if pos == "先発" and total <= 6 and draw("move_later_second", .62):
                others = [q for q in choices if q is not b]
                if others:
                    q = min(others, key=pitch_movement)
                    n = pitch_movement(q) + 1
                    q.update(level=n, movement=n)


def adjust_traits(p, *, value, draw, pitch_movement, pitcher_speed_value,
                  group_of, allowed_names, special_count_bounds, is_countable_special,
                  is_special_allowed_for_player, special_rivals, conflicts, aptitude_keys):
    years = p.get("npb_years")
    if not isinstance(years, int) or years < 1:
        return
    first = years == 1 and not p.get("is_returnee")
    pos, role = p.get("position"), p.get("role")
    weak = p.get("weakness_profile")
    a = p["abilities"]
    ranks = a.get("ranked_specials", {})
    traits = p["special_abilities"]
    lo, hi = special_count_bounds(p.get("category"), p.get("player_class"))

    def rank_step(name, before, after, chance):
        if ranks.get(name) == name + before and draw(name + before + after, chance):
            ranks[name] = name + after

    def remove(name, chance):
        if name in traits and sum(map(is_countable_special, traits)) - int(is_countable_special(name)) >= lo and draw("remove:" + name, chance):
            traits.remove(name)

    def add(name, chance):
        if (name in allowed_names.get(role, ()) and name not in traits
                and sum(map(is_countable_special, traits)) + int(is_countable_special(name)) <= hi
                and is_special_allowed_for_player(name, role, pos, p.get("sub_positions"), {k:p.get(k) for k in aptitude_keys})
                and not special_rivals(traits, name, group_of, conflicts)
                and draw("add:" + name, chance)):
            traits.append(name)

    if role == "投手":
        control = value("コントロール") or 0
        sta = value("スタミナ") or 0
        speed = pitcher_speed_value(a) or 0
        peak = max((pitch_movement(b) for b in p.get("breaking_balls", [])
                   if b.get("kind") == "breaking" and not b.get("is_second_pitch")), default=0)
        if pos == "先発":
            if first:
                remove("キレ○", .78 if peak < 5 or speed < 154 else .35)
                rank_step("打たれ強さ", "C", "D", .33 if control < 60 else .15)
                rank_step("クイック", "E", "D", .18)
                if control >= 48:
                    remove("抜け球", .68 if control >= 55 else .46)
            else:
                if peak >= 4 and speed >= 153 and weak != "変化量不足":
                    add("キレ○", .66 if peak >= 5 else .20)
                if peak <= 3 or speed < 150:
                    remove("キレ○", .65)
                if control >= 52 and weak != "低制球":
                    rank_step("打たれ強さ", "D", "C", .32)
                rank_step("クイック", "D", "E", .35)
        elif pos in ("中継ぎ", "抑え"):
            if first:
                rank_step("打たれ強さ", "C", "D", .70 if control < 55 else .35)
                rank_step("回復", "C", "D", .21 if sta < 52 else .10)
                remove("逃げ球", .80 if control >= 45 else .45 if speed < 158 else .18)
                if control <= 46:
                    add("抜け球", .32)
                    add("荒れ球", .32 if control <= 42 else .22)
                    add("ナチュラルシュート", .22)
            else:
                if control >= 50 and weak != "低制球":
                    rank_step("打たれ強さ", "D", "C", .58 if control >= 58 else .32)
                if sta >= 42 and weak != "スタミナ不足":
                    rank_step("回復", "D", "C", .42)
                if peak >= 4 and control >= 40:
                    add("逃げ球", (.37 if peak >= 5 else .17) * (1.0 if control <= 55 else .45))
                if peak < 4:
                    remove("逃げ球", .30)
                if control >= 47:
                    remove("抜け球", .75 if control >= 53 else .42)
                    remove("荒れ球", .66 if control >= 53 else .30)
                elif control <= 43:
                    add("抜け球", .18)
                    add("荒れ球", .15)
                remove("ナチュラルシュート", .55)
            # Re-evaluate walks using command, not tenure itself.
            if control >= 56 and weak != "低制球":
                remove("四球", .52)
            elif control <= 39:
                add("四球", .20)
    elif role == "野手":
        contact, power, run = (value(k) or 0 for k in ("ミート", "パワー", "走力"))
        if first:
            for name in ("チャンス", "対左投手"):
                rank_step(name, "C", "D", .44 if contact < 50 else .20)
            if contact < 48:
                remove("サヨナラ男", .40)
                remove("初球○", .40)
            if run >= 50:
                remove("併殺", .46)
            if contact < 48:
                remove("広角打法", .40)
        else:
            if contact >= 43 and weak != "低ミート":
                rank_step("チャンス", "D", "C", .20)
                rank_step("対左投手", "D", "C", .32)
            if contact >= 48:
                add("サヨナラ男", .25)
                add("初球○", .16)
                add("決勝打", .17)
            elif contact < 40:
                remove("サヨナラ男", .35)
            if power >= 65 and contact >= 48:
                add("広角打法", .23)
            if run <= 48:
                add("併殺", .40)
            remove("慎重打法", .55)


def adjust(players, *, ability, ability_numeric_value, make_sub_rng, pitch_movement,
           breaking_by_name, pitcher_speed_value, ability_rows, special_count_bounds,
           is_countable_special, is_special_allowed_for_player, special_rivals,
           pitcher_conflicts, fielder_conflicts, aptitude_keys):
    groups = {r["name"]: r.get("group") or r["name"] for r in ability_rows}
    allowed = {role: {r["name"] for r in ability_rows if r.get("target_role") == role}
               for role in ("投手", "野手")}
    for p in players:
        if p.get("roster_origin") != "foreign_import":
            continue
        def rng(key):
            return make_sub_rng(p["seed"], SALT + ":" + key)
        def draw(key, probability):
            return rng(key).random() < probability
        def value(key):
            return ability_numeric_value(p["abilities"], key)
        adjust_basics(p, ability=ability, value=value, draw=draw, rng=rng,
                      pitch_movement=pitch_movement, breaking_by_name=breaking_by_name)
        adjust_traits(p, value=value, draw=draw, pitch_movement=pitch_movement,
                      pitcher_speed_value=pitcher_speed_value, group_of=groups,
                      allowed_names=allowed, special_count_bounds=special_count_bounds,
                      is_countable_special=is_countable_special,
                      is_special_allowed_for_player=is_special_allowed_for_player,
                      special_rivals=special_rivals,
                      conflicts=pitcher_conflicts if p.get("role") == "投手" else fielder_conflicts,
                      aptitude_keys=aptitude_keys)
