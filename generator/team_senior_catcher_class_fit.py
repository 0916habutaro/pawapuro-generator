"""Test a slot-local reduction of the 35+ catcher class bias.

Redraw using the native class-dependent generator, after the club is fixed.
Do not re-run the roster sampler or turn a main player into a backup merely
by editing the class label.
"""
from collections import Counter
from .team_middle_catcher_blue_fit import eligible as domestic_catcher

HIGH = frozenset(("一軍主力級", "ベテラン型"))
KEYS = ("ミート", "パワー", "肩力", "守備力", "捕球")
PROFILE_KEYS = ("player_class", "growth_type", "growth_type_label", "development_stage",
                "acquisition_role", "weakness_profile", "abilities", "special_abilities")


def adjust(players, *, make_sub_rng, ability_numeric_value, redraw, valid, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    pool = [p for p in players if domestic_catcher(p)]
    def values(p):
        return tuple(ability_numeric_value(p["abilities"], k) for k in KEYS)
    pool = [p for p in pool if None not in values(p)]
    def score(p):
        return sum(values(p))
    for p in pool:
        if not (35 <= p["age"] <= 37 and p.get("player_class") in HIGH):
            continue
        c, power, arm, field, catch = values(p)
        # Protect real defensive and outstanding veteran profiles.
        if (p.get("position_style") == "守備型捕手" or field >= 65 or catch >= 65
                or (field >= 60 and catch >= 55) or c >= 60 or power >= 70
                or "存在感" in p.get("special_abilities", [])):
            continue
        peers = [q for q in pool if q is not p and 27 <= q["age"] <= 34]
        if not peers:
            continue
        counters["eligible"] += 1
        rng = make_sub_rng(p["seed"], "team_senior_catcher_class_v1")
        # Soften old-age class weighting only for non-defensive veterans;
        # keep the original player on all failed or unsuitable redraws.
        rank = 1 + sum(score(q) > score(p) for q in pool)
        if rng.random() >= (.85 if rank <= 2 else .60):
            continue
        counters["draw"] += 1
        changed = False
        # The slot identity is not redrawn. Separate random draws provide
        # native ability profiles of the new class, constrained to the same
        # player type and approximately the same physique. Existing subpositions
        # are retained and the resulting card is checked for special conflicts.
        for attempt in range(64):
            profile_seed = p["seed"] if attempt == 0 else rng.randrange(2**31)
            new = redraw(p, "一軍控え級", profile_seed)
            if new is None:
                counters["redraw_failed"] += 1
                continue
            if any(new.get(k) != p.get(k) for k in
                   ("age", "npb_years", "entry_route", "position", "batting_throwing",
                    "archetype", "position_style")):
                counters["profile_mismatch"] += 1
                continue
            if (new.get("player_class") != "一軍控え級" or None in values(new)
                    or abs(new.get("height_cm", 0) - p.get("height_cm", 0)) > 6
                    or abs(new.get("weight_kg", 0) - p.get("weight_kg", 0)) > 12):
                continue
            nc, np, na, nf, nk = values(new)
            if not (5 <= score(p) - score(new) <= 35 and -7 <= na-arm <= 5
                    and -6 <= nf-field <= 6 and -6 <= nk-catch <= 6
                    and nc <= c+3 and np <= power+3):
                counters["shape_rejected"] += 1
                continue
            proposed = {**p, **{k: new[k] for k in PROFILE_KEYS}}
            if not valid(proposed):
                counters["invalid"] += 1
                continue
            p.update({k: new[k] for k in PROFILE_KEYS})
            counters["changed"] += 1
            changed = True
            break
        if not changed:
            continue
        # One local class change per club.
        break
