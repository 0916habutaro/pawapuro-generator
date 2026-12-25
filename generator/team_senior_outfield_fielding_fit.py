"""Remove only the remaining artificial fielding-floor uplift in senior OF.

Use age at Dec 31, as in the prior speed and arm adjustments. Preserve
genuine defensive specialists and do not force the small reference sample's
observed maximum. The actual initial guard is observed without consuming RNG.
"""
from contextvars import ContextVar
from dataclasses import dataclass

from .team_senior_outfield_speed_fit import eligible, key

draws = ContextVar("senior_outfield_fielding_draws", default=None)
guard_capture = ContextVar("senior_outfield_fielding_guard", default=None)


@dataclass
class Plan:
    before: int
    after: int
    balance_before: int = 0
    balance_after: int = 0


def observe_guard(before, after):
    captured = guard_capture.get()
    if captured is not None:
        captured.append((before, after))


def remember(p, captured):
    plans = draws.get()
    if plans is None or not eligible(p):
        return
    plans.pop(key(p), None)
    if captured:
        plans[key(p)] = Plan(*captured[0])


def proposal(p):
    plans = draws.get()
    return plans.get(key(p)) if plans is not None and eligible(p) else None


def corrected_fielding(p, plan, fielding):
    if (p.get("archetype") == "守備" or "守備職人" in p["special_abilities"]
            or plan.before >= 50 or plan.after - plan.before < 4 or fielding < 50):
        return fielding
    # A previous age calibration may have already removed part of the
    # age-blind increase. Never subtract it twice, or make a blanket cap.
    remaining = max(0, plan.after - plan.before - max(0, plan.balance_after - fielding))
    reduction = min(remaining, 12 if p["age"] < 40 else 10)
    return min(fielding, max(40, fielding - reduction))


def corrected_transform_fielding(p, plan, fielding_before_floor_fit, fielding):
    """Release only the residual increase in the age-blind statistical transform.

    The existing floor fit remains independent. Conservatively credit the
    earlier age correction against the transform as well, so the second fit
    never subtracts an increase that has already disappeared.
    """
    if (p.get("archetype") == "守備" or "守備職人" in p["special_abilities"]
            or plan.before >= 60 or fielding < 50 or not plan.balance_before):
        return fielding
    transform_uplift = max(0, plan.balance_after - plan.balance_before)
    earlier_drop = max(0, plan.balance_after - fielding_before_floor_fit)
    remaining = max(0, transform_uplift - earlier_drop)
    return min(fielding, max(45, fielding - min(remaining, 4)))


def finalize(players, *, ability_numeric_value, ability):
    for p in players:
        plan = proposal(p)
        if plan is None or not plan.balance_after:
            continue
        a = p["abilities"]
        old = ability_numeric_value(a, "守備力")
        if old is None:
            continue
        floor_adjusted = corrected_fielding(p, plan, old)
        new = corrected_transform_fielding(p, plan, old, floor_adjusted)
        if new < old:
            a["守備力"] = ability(new)
