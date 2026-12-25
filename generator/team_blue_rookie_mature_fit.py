"""Conditional blue-count correction for rookie hitters and mature third basemen.

Entry-route and contact-level distributions motivate the rookie side. A
strong rookie is not forced to have few traits. Mature 3B profiles are a
small real sample: add at most two fitting traits to the intermediate count.
"""
from collections import Counter

SALT = "team_blue_rookie_mature_fit_v1"
PRESENCE = {"存在感", "投手存在感", "野手存在感"}


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, conflicts, diagnostics=None):
    counts = diagnostics if diagnostics is not None else Counter()
    by_name = {r["name"]: r for r in ability_rows}
    groups = {n: r.get("group") or n for n, r in by_name.items()}

    def blue(name):
        return (name not in PRESENCE and name in by_name
                and by_name[name].get("kind") not in ("red", "green", "gold")
                and is_countable_special(name))

    def n_blue(names):
        return sum(blue(t) or t in PRESENCE for t in names)

    for p in players:
        if (p.get("role") != "野手" or p.get("category") != "架空球団用"
                or p.get("roster_origin") != "domestic" or p.get("nationality") != "日本"):
            continue
        years, pos, route = p.get("npb_years"), p.get("position"), p.get("entry_route")
        if not isinstance(years, int):
            continue
        if years == 1 and route in ("高卒", "社会人", "独立・クラブ"):
            group = "rookie-" + route
        elif 8 <= years <= 10 and pos == "三塁手":
            group = "3B8-10"
        else:
            continue
        traits = p["special_abilities"]
        n = n_blue(traits)
        lo, hi = special_count_bounds(p.get("category"), p.get("player_class"))
        counts[group, "cards"] += 1
        rng = make_sub_rng(p["seed"], SALT + ":" + group)
        c, pw, run, arm, fld, catch = (ability_numeric_value(p["abilities"], k) or 0
                                       for k in ("ミート", "パワー", "走力", "肩力", "守備力", "捕球"))

        def remove(options, chance, second=0.0, floor=0):
            for probability in (chance, second):
                if not probability or n_blue(traits) <= floor:
                    break
                if sum(map(is_countable_special, traits)) <= lo:
                    counts[group, "lower-bound"] += 1
                    break
                available = [(name, w) for name, w in options if w > 0 and name in traits and blue(name)]
                if not available:
                    counts[group, "no-marginal"] += 1
                    break
                if rng.random() >= probability:
                    counts[group, "draw"] += 1
                    break
                name = rng.choices([x[0] for x in available], weights=[x[1] for x in available])[0]
                traits.remove(name)
                counts[group, "-" + name] += 1

        def add(options, chance, second=0.0):
            for probability in (chance, second):
                if not probability or n_blue(traits) >= 6:
                    break
                if sum(map(is_countable_special, traits)) >= hi:
                    counts[group, "upper-bound"] += 1
                    break
                available = [(name, w) for name, w in options if w > 0 and name not in traits and blue(name)
                             and by_name[name].get("target_role") in ("野手", "共通")
                             and is_special_allowed_for_player(name, "野手", pos, p.get("sub_positions"), None)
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

        if group.startswith("rookie-"):
            if group == "rookie-高卒":
                if c > 29 or n < 1:
                    continue
            elif c > 49 or n < 1:
                continue
            opts = [
                ("サヨナラ男", 3 if c < 46 and pw < 58 else 0),
                ("決勝打", 3 if c < 48 and pw < 60 else 0),
                ("満塁男", 2 if c < 43 and pw < 57 else 0),
                ("固め打ち", 3 if c < 44 else 0),
                ("初球○", 2 if c < 44 else 0),
                ("バント○", 2 if run < 70 else 0),
                ("バント職人", 2 if run < 73 else 0),
                ("死球集中", 3),
                ("内野安打○", 2 if run < 75 else 0),
                ("ホーム突入", 2 if run < 70 else 0),
                ("ヘッドスライディング", 2 if run < 65 else 0),
                ("ホーム死守", 2 if fld < 55 or catch < 45 else 0),
                ("守備職人", 2 if fld < 65 and catch < 55 else 0),
                ("対ストレート○", 2 if c < 45 and pw < 57 else 0),
                ("プルヒッター", 2 if pw < 60 else 0),
                ("ラインドライブ", 1 if pw < 50 else 0),
                ("流し打ち", 2 if c < 35 and run < 68 else 0),
            ]
            if group == "rookie-高卒":
                remove(opts, .76 if n <= 2 else .88, .32 if n >= 3 else 0)
            elif n >= 2:
                # On a card already rich in blue traits, the marginal
                # alternatives can include experience-dependent traits.
                # Never remove a clear speed or power specialist's defining skill.
                if n >= 3:
                    opts.extend([
                        ("かく乱", 2 if run < 73 else 0),
                        ("いぶし銀", 2 if c < 48 else 0),
                        ("ヘッドスライディング", 1 if run < 72 else 0),
                        ("サヨナラ男", 2 if c < 49 and pw < 62 else 0),
                        ("決勝打", 2 if c < 49 and pw < 63 else 0),
                        ("バント○", 1 if run < 74 else 0),
                        ("初球○", 1 if c < 46 else 0),
                        ("流し打ち", 1 if c < 40 and run < 72 else 0),
                    ])
                strength = .96 if group == "rookie-社会人" else .83
                remove(opts, strength if n >= 3 else strength * .75,
                       .76 if n >= 3 else 0, floor=1)
            elif c <= 39:
                remove(opts, .46 if group == "rookie-社会人" else .38)
        elif group == "3B8-10" and 44 <= c and pw >= 50 and 3 <= n <= 4:
            opts = [
                ("満塁男", 3 if c >= 44 and pw >= 55 else 0),
                ("サヨナラ男", 2 if c >= 46 and pw >= 56 else 0),
                ("固め打ち", 2 if c >= 45 else 0),
                ("決勝打", 1.5 if c >= 47 and pw >= 59 else 0),
                ("粘り打ち", 2 if c >= 43 else 0),
                ("インコースヒッター", 2 if c >= 53 and pw >= 68 else 0),
            ]
            add(opts, .78 if n == 4 else .58,
                .57 if n == 3 and (c >= 50 or pw >= 60) else 0)
