"""Release age-blind outfield running floors, without changing roster draws.

Observe the actual physique-adjusted first guard and defer the correction
until the roster and shirt numbers have been finalized. Only the speed and
its own linked traits may change.
"""
from contextvars import ContextVar
from dataclasses import dataclass

SALT = "team_senior_outfield_speed_fit_v1"
draws = ContextVar("senior_outfield_speed_draws", default=None)
guard_capture = ContextVar("senior_outfield_speed_guard", default=None)


@dataclass
class Plan:
    before: int
    after: int
    speed: int = 0
    # Original speed-dependent draws; rank changes are applied only if the
    # original rank survived the later team adjustments.
    ranks: dict | None = None
    shifts: dict | None = None


def key(p):
    return (p["seed"], p.get("age"), p.get("npb_years"), p.get("position_style"),
            p.get("archetype"), p.get("player_class"), p.get("batting_throwing"))


def eligible(p):
    return (p.get("role") == "野手" and p.get("category") == "架空球団用"
            and p.get("roster_origin") == "domestic" and p.get("nationality") == "日本"
            and p.get("position") == "外野手" and (p.get("age") or 0) >= 37
            and (p.get("npb_years") or 0) >= 16)


def observe_guard(before, after):
    captured = guard_capture.get()
    if captured is not None:
        captured.append((before, after))


def remember(p, captured):
    plans = draws.get()
    if plans is None or not eligible(p):
        return
    plans.pop(key(p), None)
    if captured and captured[0][1] > captured[0][0]:
        plans[key(p)] = Plan(*captured[0])


def proposal(p):
    plans = draws.get()
    return plans.get(key(p)) if plans is not None and eligible(p) else None


def corrected_speed(p, plan, speed):
    # Preserve genuinely fast pre-guard players. The reduction cannot exceed
    # the amount the original guard actually added. Older players release more.
    if plan.before >= 65 or speed <= 45:
        return speed
    age = p["age"]
    fast = p.get("archetype") == "俊足"
    allowance = (9 if age < 40 else 14) if fast else (15 if age < 40 else 23)
    # Preserve the upper tail of older genuine runners, especially players
    # whose raw speed remains at least the high-50s before the style floor.
    if age < 40 and fast and plan.before >= 60:
        allowance = min(allowance, 4)
    if age >= 40 and speed >= 70:
        if (fast or p.get("position_style") == "俊足外野手") and plan.before >= 50:
            allowance = min(allowance, 4)
        if speed >= 75 and plan.before >= 55:
            allowance = min(allowance, 5)
        if plan.before >= 57:
            allowance = min(allowance, 3)
    reduction = min(plan.after - plan.before, allowance)
    return min(speed, max(45, 60 if fast and age < 40 else 55 if fast else 45,
                          speed - reduction))


def finalize(players, *, ability_numeric_value, ability, make_sub_rng,
             special_count_bounds, is_countable_special, shifted_rank,
             linked_rates, band_rate):
    for p in players:
        plan = proposal(p)
        if plan is None or not plan.speed:
            continue
        a = p["abilities"]
        old = ability_numeric_value(a, "走力")
        if old is None:
            continue
        new = corrected_speed(p, plan, old)
        if new >= old:
            continue
        a["走力"] = ability(new)
        ranks = a.get("ranked_specials") or {}
        # Replay the speed-specific bonuses, not the base grade draws. If a
        # subsequent team rule changed a grade, do not undo that rule.
        for group, (old_shift, roll, mid) in (plan.shifts or {}).items():
            rank = ranks.get(group)
            if not rank or rank != (plan.ranks or {}).get(group):
                continue
            rng = make_sub_rng(p["seed"], SALT + ":" + group)
            roll = rng.random() if roll is None else roll
            mid = rng.random() if mid is None else mid
            if group == "走塁":
                new_shift = int(new >= 80 and roll < .8) - int(new <= 50 and roll < .2)
                new_shift += int(70 <= new < 80 and mid < .5)
            else:
                new_shift = int(new >= 80 and roll < .35)
            # A slower runner may still have good technique. Never newly
            # promote or demote by more than a single rank.
            if new_shift < old_shift:
                letter = rank[-1]
                if letter in "BCDE":
                    ranks[group] = group + shifted_rank(letter, -1)

        # Real older left-handed contact hitters can retain 内野安打○ at
        # speed 57. Recheck only the clearly mismatched slow profiles.
        traits = p["special_abilities"]
        left = p.get("batting_throwing", "").endswith("左打")
        lo, _ = special_count_bounds(p["category"], p.get("player_class"))
        if ("内野安打○" in traits and new < (50 if left else 55)
                and sum(map(is_countable_special, traits)) > lo):
            rates = linked_rates("野手", "内野安打○", [.05,.31,.63], "左" if left else "右")
            old_rate = band_rate(old, [70,80], rates)
            new_rate = band_rate(new, [70,80], rates)
            # Existing holders may have acquired the ability elsewhere.
            # A modest conditional reduction leaves those cases possible.
            roll = make_sub_rng(p["seed"], SALT + ":内野安打○").random()
            if old_rate > new_rate and roll < .65 * (1 - new_rate / old_rate):
                traits.remove("内野安打○")
