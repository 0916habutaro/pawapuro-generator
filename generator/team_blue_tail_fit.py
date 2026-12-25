"""Restore the low-blue tail for young catchers and mid-career third basemen.

The pooled mean conceals a shortage of zero-trait cards. Only alter blue
traits when the holder's ability/profile makes the existing trait marginal.
Neither a zero quota nor an absolute maximum is imposed.
"""
from collections import Counter

SALT = "team_blue_tail_fit_v1"
PRESENCE = {"存在感", "投手存在感", "野手存在感"}


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, conflicts, diagnostics=None):
    counts = diagnostics if diagnostics is not None else Counter()
    by_name = {r["name"]: r for r in ability_rows}
    groups = {n: r.get("group") or n for n, r in by_name.items()}

    def blue(name):
        return (name in by_name and name not in PRESENCE
                and by_name[name].get("kind") not in ("red", "green", "gold")
                and is_countable_special(name))

    for p in players:
        if (p.get("role") != "野手" or p.get("category") != "架空球団用"
                or p.get("roster_origin") != "domestic" or p.get("nationality") != "日本"):
            continue
        years, pos = p.get("npb_years"), p.get("position")
        if not isinstance(years, int):
            continue
        if pos == "捕手" and 2 <= years <= 7:
            group = "C2-7"
        elif pos == "三塁手" and 4 <= years <= 7:
            group = "3B4-7"
        else:
            continue

        traits = p["special_abilities"]
        lo, hi = special_count_bounds(p.get("category"), p.get("player_class"))
        n = sum(blue(t) for t in traits)
        # Existing presence is blue in the count, but cannot be edited.
        n += sum(t in PRESENCE for t in traits)
        counts[group, "cards"] += 1
        c, pw, run, arm, fld, catch = (ability_numeric_value(p["abilities"], key) or 0
                                        for key in ("ミート", "パワー", "走力", "肩力", "守備力", "捕球"))
        rng = make_sub_rng(p["seed"], SALT + ":" + group)
        left = (p.get("batting_throwing") or "").endswith("左打")

        def remove(options, chance, second=0.0):
            for probability in (chance, second):
                if not probability:
                    break
                if sum(map(is_countable_special, traits)) <= lo:
                    counts[group, "lower-bound"] += 1
                    break
                available = [(name, w) for name, w in options if w > 0 and name in traits and blue(name)]
                if not available:
                    counts[group, "no-removable"] += 1
                    break
                if rng.random() >= probability:
                    counts[group, "draw"] += 1
                    break
                name = rng.choices([x[0] for x in available], weights=[x[1] for x in available])[0]
                traits.remove(name)
                counts[group, "-" + name] += 1

        def add(options, chance):
            if sum(map(is_countable_special, traits)) >= hi:
                counts[group, "upper-bound"] += 1
                return
            available = [(name, w) for name, w in options if w > 0 and name not in traits and blue(name)
                         and by_name[name].get("target_role") in ("野手", "共通")
                         and is_special_allowed_for_player(name, "野手", pos, p.get("sub_positions"), None)
                         and not special_rivals(traits, name, groups, conflicts)]
            if not available:
                counts[group, "no-eligible"] += 1
                return
            if rng.random() >= chance:
                counts[group, "draw"] += 1
                return
            name = rng.choices([x[0] for x in available], weights=[x[1] for x in available])[0]
            traits.append(name)
            counts[group, "+" + name] += 1

        if group == "C2-7":
            if c <= 39 and 1 <= n <= 3:
                # Protect the young catcher's genuine defensive ability and
                # avoid stripping all traits purely because contact is low.
                opts = [
                    ("死球集中", 4), ("バント○", 3 if run < 59 else .5),
                    ("バント職人", 3 if run < 62 else .6),
                    ("対ストレート○", 3 if pw < 58 else .6),
                    ("流し打ち", 2 if c <= 35 else .6),
                    ("ホーム死守", 3 if fld < 53 or catch < 45 else 0),
                    ("満塁男", 2 if pw < 55 else 0), ("初球○", 2 if c <= 36 else 0),
                    ("春男", 1.5), ("お祭り男", 1.5),
                    ("ヘッドスライディング", 2 if run < 61 else 0),
                    ("カット打ち", 1.5 if c <= 34 and run < 62 else 0),
                    ("ラインドライブ", 2 if pw < 52 else 0),
                ]
                remove(opts, .88 if n == 1 else .76 if n == 2 else .38,
                       .65 if n == 2 else .22 if n == 3 else 0)
            elif 49 <= c and run >= 60 and 3 <= n <= 4:
                # The 5+ real cards correspond to just three distinct players.
                # Add at most one fitting trait, and do not manufacture an extreme tail.
                opts = [("流し打ち", 3 if left or c >= 54 else 1),
                        ("サヨナラ男", 2 if pw >= 52 else 0),
                        ("粘り打ち", 2), ("バント○", 1 if run >= 65 else 0),
                        ("初球○", 1 if c >= 53 else 0)]
                add(opts, .52)
        elif group == "3B4-7" and c <= 49 and 1 <= n <= 2:
            opts = [
                ("死球集中", 4), ("内野安打○", 3 if run < 75 else 0),
                ("アウトコースヒッター", 3 if c < 44 else 1),
                ("対ストレート○", 2 if c < 45 and pw < 60 else 0),
                ("ラインドライブ", 2 if pw < 50 else 0),
                ("流し打ち", 2 if c < 44 and run < 66 else 0),
                ("悪球打ち", 1 if c < 40 else 0),
                ("カット打ち", 2 if c < 45 and run < 62 else 0),
                ("バント○", 2 if run < 57 else 0),
                ("マルチ弾", 2 if pw < 63 else 0),
                ("ダメ押し", 1 if c < 43 and pw < 58 else 0),
            ]
            remove(opts, .86 if n == 1 else .55, .40 if n == 2 else 0)
