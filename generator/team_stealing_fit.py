"""Keep high stealing grades off slow domestic team-mode fielders."""
from .tenure_floor import is_counted

MIN_RUN = 45
MAX_TENURE_GAP = 8
C_GRADE = "盗塁C"
D_GRADE = "盗塁D"
HIGH_GRADES = frozenset({"盗塁S", "盗塁A", "盗塁B", C_GRADE})


def _eligible(p):
    return (p.get("category") == "架空球団用" and p.get("role") == "野手"
            and is_counted(p) and bool(p.get("npb_years")))


def _grade(p):
    return (p["abilities"].get("ranked_specials") or {}).get("盗塁")


def _set_grade(p, grade):
    a = p["abilities"]
    p["abilities"] = {**a, "ranked_specials": {**a["ranked_specials"], "盗塁": grade}}


def adjust(players, *, ability_numeric_value):
    """Process one finalized team. Transfer an eligible grade once, or cap it at D."""
    pool = [(p, ability_numeric_value(p["abilities"], "走力")) for p in players if _eligible(p)]
    donors = [p for p, run in pool if run is not None and run < MIN_RUN and _grade(p) in HIGH_GRADES]
    recipients = [(p, run) for p, run in pool if run is not None and run >= MIN_RUN and _grade(p) == D_GRADE
                  and p.get("weakness_profile") != "低走力"]

    for donor in sorted(donors, key=lambda p: (p["position"], p["npb_years"], p["seed"])):
        grade = _grade(donor)
        required = MIN_RUN if grade == C_GRADE else 55
        ideal = max(required, 52)
        candidates = [(p, run) for p, run in recipients if p["position"] == donor["position"] and run >= required
                      and abs(p["npb_years"] - donor["npb_years"]) <= MAX_TENURE_GAP]
        if candidates:
            dest = min(candidates, key=lambda item: (abs(item[1] - ideal),
                       abs(item[0]["npb_years"] - donor["npb_years"]), item[0]["seed"]))
            recipients.remove(dest)
            _set_grade(dest[0], grade)
        _set_grade(donor, D_GRADE)


def soften_low_speed_stealing_e(players, *, ability_numeric_value, make_sub_rng):
    """Compare a smaller E tail after removing low-speed high grades."""
    for p in players:
        if (not _eligible(p) or _grade(p) != "盗塁E"
                or p["position"] not in {"捕手", "一塁手", "三塁手"}):
            continue
        run = ability_numeric_value(p["abilities"], "走力")
        if (run is not None and run < 50
                and make_sub_rng(p["seed"], "team_slow_steal_e_fit_v1").random() < 0.60):
            _set_grade(p, D_GRADE)
