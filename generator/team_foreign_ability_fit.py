"""Narrow adjustments for foreign 1B hitters and relief pitchers in team mode.

Use independent draws after roster decisions so changed ability points cannot
alter roster selection or jersey numbers. Do not force exact observed rates.
"""


def adjust(players, *, ability, ability_numeric_value, make_sub_rng,
           special_count_bounds, is_countable_special):
    for p in players:
        if p.get("roster_origin") != "foreign_import":
            continue
        pos = p.get("position")
        if (p.get("role"), pos) not in (("野手","一塁手"),("投手","中継ぎ"),("投手","抑え")):
            continue
        a = p["abilities"]
        traits = list(p.get("special_abilities", []))
        low, high = special_count_bounds("助っ人外国人用",p.get("player_class"))
        def count():
            return sum(is_countable_special(s) for s in traits)
        def draw(namespace, chance):
            return make_sub_rng(p["seed"], f"team_foreign_ability_fit_v1:{namespace}").random() < chance
        def add(name, chance):
            if name not in traits and count() < high and draw(name,chance):
                traits.append(name)
        if pos == "一塁手":
            run = ability_numeric_value(a,"走力")
            power = ability_numeric_value(a,"パワー")
            contact = ability_numeric_value(a,"ミート")
            if run is None or power is None or contact is None:
                continue
            # The actual 40–49 speed band has the clearest double-play deficit.
            # Preserve the already common trait at very low speeds; never force
            # it onto runners with speed >=60.
            if 40 <= run <= 59 and power >= 60:
                add("併殺", .66 if run <= 49 else .42)
            if power >= 64 and contact >= 40 and "プルヒッター" not in traits:
                add("広角打法", .55 if contact >= 50 else .35)
            ranks = dict(a.get("ranked_specials",{}))
            if contact >= 42 and power >= 65 and p.get("weakness_profile") != "低ミート":
                for key,chance in (("チャンス",.37),("対左投手",.32)):
                    if ranks.get(key) == key+"D" and draw(key,chance):
                        ranks[key] = key+"C"
            if ranks != a.get("ranked_specials",{}):
                p["abilities"] = {**a,"ranked_specials":ranks}
        else:
            value = ability_numeric_value(a,"コントロール")
            if value is None:
                continue
            # Lift a small upper-middle tail only; avoid increasing pitchers
            # explicitly designed for poor command or changing other abilities.
            poor = p.get("weakness_profile") == "低制球"
            if 56 <= value <= 64 and not poor:
                rng = make_sub_rng(p["seed"],"team_foreign_ability_fit_v1:control")
                if rng.random() < (.85 if p.get("archetype") in ("制球","総合") else .70):
                    value += rng.randint(3,5) if value >= 60 else rng.randint(2,3)
                    p["abilities"] = {**a,"コントロール":ability(value)}
            if "四球" in traits and count() > low:
                if value >= 60:
                    chance = .80
                elif value >= 50:
                    chance = .65
                elif value >= 40:
                    chance = .20
                else:
                    chance = .05
                if poor or "荒れ球" in traits:
                    chance *= .45
                if draw("四球",chance):
                    traits.remove("四球")
        if traits != p.get("special_abilities",[]):
            p["special_abilities"] = traits
