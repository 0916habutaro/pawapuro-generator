"""Release only observed age-blind arm-floor uplift in senior domestic OF.

The 40+ reference contains eight cards (five distinct players). Preserve
the genuine strong-arm profile and the rest of the roster, rather than
matching that small sample mechanically.
"""
from contextvars import ContextVar
from dataclasses import dataclass

from .team_senior_outfield_speed_fit import eligible as senior_outfield, key
from .team_laser_beam_arm_fit import MIN_ARM, NAME as LASER_BEAM

draws = ContextVar("senior_outfield_arm_draws", default=None)
guard_capture = ContextVar("senior_outfield_arm_guard", default=None)


@dataclass
class Plan:
    before: int
    after: int
    balance_arm: int = 0
    throwing_shift: int = 0
    throwing_rank: str | None = None


def eligible(p):
    return senior_outfield(p) and p["age"] >= 40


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


def corrected_arm(p, plan, arm):
    """Never remove more than the actual guard added or change a naturally low arm."""
    uplift = plan.after - plan.before
    # Repeated real cards overrepresent the same two weak-arm players.
    # Use the clear weak-arm tail of the unguarded draw, not the card median,
    # and leave every true strong-arm archetype or modest lift alone.
    if (p.get("archetype") == "強肩" or plan.before > 50
            or uplift < 12 or arm <= 44):
        return arm
    return min(arm, max(44, arm - min(uplift, 16)))


def finalize(players, *, ability_numeric_value, ability, shifted_rank):
    for p in players:
        plan = proposal(p)
        if plan is None or not plan.balance_arm:
            continue
        a = p["abilities"]
        old = ability_numeric_value(a, "肩力")
        if old is None:
            continue
        new = corrected_arm(p, plan, old)
        if new >= old:
            continue
        a["肩力"] = ability(new)
        # Throwing technique is mainly linked to fielding/catching. Reverse
        # only an actually observed arm>=80 bonus if the rank was not changed
        # by a later team rule. No forced low throwing grade.
        ranks = a.get("ranked_specials") or {}
        rank = ranks.get("送球")
        if (plan.throwing_shift > 0 and plan.balance_arm >= 80 and new < 80
                and rank and rank == plan.throwing_rank and rank[-1] in "BCDE"):
            ranks["送球"] = "送球" + shifted_rank(rank[-1], -1)
        # Preserve the already-adopted final arm threshold for Laser Beam.
        if new < MIN_ARM and LASER_BEAM in p["special_abilities"]:
            p["special_abilities"].remove(LASER_BEAM)
