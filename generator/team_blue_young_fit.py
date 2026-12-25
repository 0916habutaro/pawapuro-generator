"""Restore missing modest blue-trait counts in selected domestic cohorts.

Compare tenure, hand and entry route rather than raising generation-wide
probabilities. Keep the low-skill archetype and all non-blue attributes.
"""
from collections import Counter

SALT = "team_blue_young_fit_v1"
PRESENCE = {"存在感", "投手存在感", "野手存在感"}


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value, pitch_movement,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, conflicts, aptitude_keys, diagnostics=None):
    counts = diagnostics if diagnostics is not None else Counter()
    by_name = {r["name"]: r for r in ability_rows}
    groups = {n: r.get("group") or n for n, r in by_name.items()}

    def blue(name):
        return (name in by_name and name not in PRESENCE
                and by_name[name].get("kind") not in ("red", "green", "gold")
                and is_countable_special(name))

    for p in players:
        if (p.get("category") != "架空球団用" or p.get("roster_origin") != "domestic"
                or p.get("nationality") != "日本"):
            continue
        years, pos, role = p.get("npb_years"), p.get("position"), p.get("role")
        if not isinstance(years, int):
            continue
        hand = p.get("batting_throwing") or ""
        route = p.get("entry_route")
        if role == "投手" and pos == "先発" and years in (2, 3) and hand.startswith("右投"):
            group = "RH-SP2-3"
        elif role == "野手" and pos == "遊撃手" and years in (2, 3):
            group = "SS2-3"
        elif role == "野手" and pos == "二塁手" and 4 <= years <= 6 and route in ("高卒", "大卒"):
            group = "2B4-6"
        else:
            continue
        traits = p["special_abilities"]
        n = sum(blue(t) or t in PRESENCE for t in traits)
        _, hi = special_count_bounds(p.get("category"), p.get("player_class"))
        counts[group, "cards"] += 1
        rng = make_sub_rng(p["seed"], SALT + ":" + group)

        def val(key):
            return ability_numeric_value(p["abilities"], key) or 0

        def add(options, chance, second=0.0, maximum=3):
            for probability in (chance, second):
                if not probability or sum(blue(t) or t in PRESENCE for t in traits) >= maximum:
                    break
                if sum(map(is_countable_special, traits)) >= hi:
                    counts[group, "upper-bound"] += 1
                    break
                available = [(name, w) for name, w in options
                             if w > 0 and name not in traits and blue(name)
                             and by_name[name].get("target_role") in (role, "共通")
                             and is_special_allowed_for_player(name, role, pos, p.get("sub_positions"),
                                                               {k: p.get(k) for k in aptitude_keys})
                             and not special_rivals(traits, name, groups, conflicts)]
                if not available:
                    counts[group, "no-eligible"] += 1
                    break
                if rng.random() >= probability:
                    counts[group, "draw"] += 1
                    break
                name = rng.choices([x[0] for x in available], weights=[x[1] for x in available])[0]
                traits.append(name)
                counts[group, "+" + name] += 1

        if group == "RH-SP2-3" and n <= 1:
            ct, sta, speed = (val(k) for k in ("コントロール", "スタミナ", "球速"))
            balls = [b for b in p.get("breaking_balls", ())
                     if b.get("kind") == "breaking" and not b.get("is_second_pitch")]
            total = sum(pitch_movement(b) for b in balls)
            q = ((speed - 150.4) / 4.3 + (ct - 55.3) / 13.3 + (sta - 56.6) / 11
                 + (total - 6.5) / 1.63) / 4
            # Some young right starters have a decent individual skill despite
            # modest overall ability; do not raise left starters in aggregate.
            options = [
                ("リリース○", 4 if speed >= 147 and ct >= 38 and total >= 4 else 0),
                ("牽制○", 2 if ct >= 43 and speed >= 146 else 0),
                ("回またぎ○", 2 if speed >= 148 and sta >= 47 and ct >= 41 else 0),
                ("内角攻め", 1 if ct >= 52 and total >= 5 else 0),
                ("ナチュラルシュート", 2 if speed >= 147 and 38 <= ct <= 54 and total >= 4 else 0),
                ("球速安定", 1 if speed >= 150 and ct >= 40 else 0),
            ]
            add(options, .65 if n == 0 and q <= .25 else .30 if n == 0 else .39 if q <= -.10 else .10,
                maximum=2)
        elif group == "SS2-3":
            c, pw, run, fld = (val(k) for k in ("ミート", "パワー", "走力", "守備力"))
            left = hand.endswith("左打")
            options = [("流し打ち", 3 if c >= (35 if left else 40) and run >= 62 else 0),
                       ("インコースヒッター", 2 if c >= 32 and pw >= 41 else 0),
                       ("サヨナラ男", 2 if c >= 34 and pw >= 44 else 0),
                       ("粘り打ち", 2 if c >= 40 else 0),
                       ("バント○", 1 if c >= 36 and run >= 75 else 0),
                       ("満塁男", 1 if c >= 42 and pw >= 48 else 0)]
            if n == 0:
                add(options, .62 if not left else .40, maximum=1)
            elif left and route in ("大卒", "社会人") and 3 <= n <= 4 and c >= 46 and run >= 60:
                # Preserve the previous same-team high-tail safeguard.
                if n == 4 and sum(
                    q.get("position") == "遊撃手"
                    and sum(blue(t) or t in PRESENCE for t in q["special_abilities"]) >= 5
                    for q in players
                ) >= 2:
                    counts[group, "club-high-tail"] += 1
                    continue
                # Very few real high-count young shortstops; at most a mild
                # profile-based addition for those already skilled.
                add(options, .32, maximum=5)
        elif group == "2B4-6" and n <= 2:
            c, pw, run = (val(k) for k in ("ミート", "パワー", "走力"))
            left = hand.endswith("左打")
            options = [("バント○", 3 if c >= 37 and run >= 63 else 0),
                       ("流し打ち", 3 if c >= (34 if left else 41) and run >= 53 else 0),
                       ("サヨナラ男", 2 if c >= 43 and pw >= 48 else 0),
                       ("満塁男", 2 if c >= 43 and pw >= 50 else 0),
                       ("初球○", 1 if c >= 45 else 0),
                       ("逆境○", 1 if c >= 43 and pw >= 50 else 0)]
            if route == "高卒":
                chance = .70 if n == 2 else .42 if n == 1 else .22
                second = .18
            else:
                chance = .84 if n == 2 else .61 if n == 1 else .29
                second = .32
            if years == 6:
                chance *= .72
            add(options, chance, second if n == 1 and c >= 40 else 0, maximum=3)
