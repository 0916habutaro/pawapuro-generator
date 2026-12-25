"""Fit blue abilities to first-NPB-year foreign pitchers, using multiple editions.

Keep returnees, later arrivals, roster, basic abilities and ranked abilities
unchanged. Only a plausible missing skill can be appended.
"""
from collections import Counter

SALT = "team_blue_foreign_rookie_fit_v1"
TARGETS = {"回またぎ○", "球持ち○", "キレ○", "真っスラ"}
PRESENCE = {"存在感", "投手存在感", "野手存在感"}


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value, pitch_movement,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, conflicts, aptitude_keys, diagnostics=None):
    counts = diagnostics if diagnostics is not None else Counter()
    by_name = {r["name"]: r for r in ability_rows}
    groups = {n: r.get("group") or n for n, r in by_name.items()}

    def blue(name):
        return name in PRESENCE or (
            name in by_name and by_name[name].get("kind") not in ("red", "green", "gold")
            and is_countable_special(name))

    for p in players:
        pos = p.get("position")
        if (p.get("role") != "投手" or pos not in ("先発", "中継ぎ", "抑え")
                or p.get("category") != "助っ人外国人用" or p.get("roster_origin") != "foreign_import"
                or p.get("npb_years") != 1 or p.get("is_returnee")):
            continue
        counts["cards"] += 1
        traits = p["special_abilities"]
        n = sum(map(blue, traits))
        _, hi = special_count_bounds(p["category"], p.get("player_class"))
        if n >= 5 or sum(map(is_countable_special, traits)) >= hi:
            continue

        def val(key):
            return ability_numeric_value(p["abilities"], key) or 0

        speed, ct, sta = (val(k) for k in ("球速", "コントロール", "スタミナ"))
        balls = [b for b in p.get("breaking_balls", ())
                 if b.get("kind") == "breaking" and not b.get("is_second_pitch")]
        total = sum(pitch_movement(b) for b in balls)
        peak = max((pitch_movement(b) for b in balls), default=0)
        weak = p.get("weakness_profile")
        apt = {k: p.get(k) for k in aptitude_keys}
        if pos == "先発":
            options = [
                ("回またぎ○", 2.5 if apt.get("reliever_aptitude") in ("○", "◎")
                 and 51 <= sta <= 65 and 40 <= ct <= 64 and total >= 5
                 and weak != "スタミナ不足" else 0),
                ("球持ち○", 2 if ct >= 51 and sta >= 49 and total >= 5
                 and weak != "低制球" else 0),
            ]
        else:
            # A sizeable primary breaking pitch is essential for キレ○.
            # 真っスラ is straight-ball movement, not the slider pitch itself.
            options = [
                ("キレ○", 3.0 if peak >= 4 and total >= 6 and speed >= 152
                 and weak not in ("球種不足", "変化量不足") else 0),
                ("真っスラ", 2.0 if speed >= 152 and 34 <= ct <= 55
                 and 40 <= sta <= 58 and weak != "球速不足" else 0),
            ]
        available = [(name, weight) for name, weight in options
                     if weight and name not in traits and blue(name)
                     and by_name[name].get("target_role") in ("投手", "共通")
                     and is_special_allowed_for_player(name, "投手", pos, p.get("sub_positions"), apt)
                     and not special_rivals(traits, name, groups, conflicts)]
        if not available:
            continue
        # Keep high-count clustering and the established candidate count limits.
        if n == 4 and sum(q.get("role") == "投手"
                          and (q.get("position") == "先発") == (pos == "先発")
                          and sum(map(blue, q["special_abilities"])) >= 5
                          for q in players) >= 2:
            continue
        rng = make_sub_rng(p["seed"], SALT)
        # Skill-specific gates avoid filling a weak kire fit with a straight-ball
        # skill simply to match an average. A strong breaking pitch gets
        # priority, but existing red traits remain untouched.
        chances = {"回またぎ○": .55, "球持ち○": .27, "キレ○": .80, "真っスラ": .22}
        available = [(t, w) for t,w in available
                     if make_sub_rng(p["seed"], SALT + ":" + t).random()
                     < chances[t] * (1 if n <= 3 else .60)]
        if not available:
            continue
        name = rng.choices([x[0] for x in available], weights=[x[1] for x in available])[0]
        traits.append(name)
        counts["+" + name] += 1
