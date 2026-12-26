"""国内27〜30歳捕手の選手像に応じた通常青特補正。"""
from collections import Counter

TARGETS = ("サヨナラ男", "バント○", "逆境○")


def eligible(p):
    return (p.get("role") == "野手" and p.get("position") == "捕手"
            and p.get("category") == "架空球団用" and p.get("roster_origin") == "domestic"
            and p.get("nationality") == "日本" and isinstance(p.get("age"), int))


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, conflicts, aptitude_keys, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    by_name = {r["name"]: r for r in ability_rows}
    groups = {n: r.get("group") or n for n, r in by_name.items()}
    presence = {"存在感", "野手存在感", "投手存在感"}

    def blue(p):
        return sum(n in presence or (n in by_name and by_name[n].get("kind") == "blue"
                                      and is_countable_special(n)) for n in p["special_abilities"])

    def vals(p):
        return tuple(ability_numeric_value(p.get("abilities", {}), k) for k in
                     ("ミート", "パワー", "走力", "肩力", "守備力", "捕球"))

    def count(p):
        return sum(map(is_countable_special, p["special_abilities"]))

    used = set()
    # Do not increase the zero-blue tail or force one trait per catcher.
    for p in players:
        if not eligible(p) or not 27 <= p["age"] <= 30:
            continue
        c, pw, run, arm, fld, catch = vals(p)
        if None in (c, pw, run, arm, fld, catch):
            continue
        traits = p["special_abilities"]
        n = blue(p)
        _, high = special_count_bounds(p["category"], p.get("player_class"))
        if not 1 <= n <= 5 or count(p) >= high:
            continue
        if n == 5 and sum(eligible(q) and blue(q) >= 6 for q in players) >= 2:
            continue
        # Bunt is frequently found on low-contact defensive catchers. Do not
        # require foot speed or use it as a proxy for batting quality.
        rates = []
        if 25 <= c <= 43 and 40 <= pw <= 65 and 38 <= run <= 66 and arm >= 67 and fld >= 54 and catch >= 46:
            rates.append(("バント○", .86 if c <= 38 else .58))
        if n >= 2 and 30 <= c <= 62 and 50 <= pw <= 76 and fld >= 44 and catch >= 41:
            rates.append(("サヨナラ男", .68 if pw >= 58 else .34))
        if n >= 2 and 25 <= c <= 61 and 48 <= pw <= 74 and fld >= 53 and catch >= 46 and arm <= 78:
            rates.append(("逆境○", .80 if arm <= 70 and fld >= 55 and pw >= 55 else .52 if pw >= 55 else .24))
        rng = make_sub_rng(p["seed"], "team_middle_catcher_blue_v1")
        # Stable random tie-breaking only among eligible options.
        for name, prob in sorted(rates, key=lambda r: (r[0] != "バント○", rng.random())):
            if (name in traits or name not in by_name or by_name[name].get("kind") != "blue"
                    or by_name[name].get("target_role") not in ("野手","共通")
                    or not is_special_allowed_for_player(name, p["role"], p["position"], p.get("sub_positions"), None)
                    or special_rivals(traits, name, groups, conflicts)):
                continue
            if rng.random() >= prob:
                continue
            donors = []
            for q in players:
                if (not eligible(q) or q["seed"] in used or name not in q["special_abilities"]
                        or blue(q) < 2):
                    continue
                qc, qp, qr, qa, qf, qcatch = vals(q)
                if None in (qc, qp, qr, qa, qf, qcatch):
                    continue
                low, _ = special_count_bounds(q["category"], q.get("player_class"))
                if count(q) <= low:
                    continue
                # Preserve accomplished hitters and defensive standouts.
                if name == "サヨナラ男":
                    marginal = q["age"] >= 31 and (qp < 56 or qc < 34)
                elif name == "逆境○":
                    marginal = (23 <= q["age"] <= 26 or q["age"] >= 35) and (qp < 54 or qf < 46)
                else:
                    marginal = q["age"] <= 22 and (qf < 45 and qcatch < 40)
                if marginal:
                    donors.append(q)
            if donors:
                q = min(donors,key=lambda q:(vals(q)[1], vals(q)[4], q["seed"]))
                q["special_abilities"].remove(name)
                used.add(q["seed"])
                counters["transfer",name] += 1
            else:
                # A mild addition is preferable to worsening other age cohorts.
                if rng.random() >= (.85 if name == "バント○" and c <= 38 else .75 if name == "逆境○" and arm <= 70 and fld >= 55 else .60):
                    continue
                counters["add",name] += 1
            traits.append(name)
            break
