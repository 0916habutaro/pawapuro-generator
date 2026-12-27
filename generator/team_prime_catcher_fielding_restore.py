"""Restore only verified fielding losses from the statistical transform."""
from contextvars import ContextVar
from .team_middle_catcher_blue_fit import eligible as domestic_catcher

draws: ContextVar[dict | None] = ContextVar("prime_catcher_fielding_draws", default=None)
FIELD = "守備力"


def eligible(p):
    return (domestic_catcher(p) and 27 <= p["age"] <= 30
            and (p.get("npb_years") or 0) >= 4
            and p.get("position_style") == "平均型捕手"
            and p.get("player_class") in ("一軍主力級", "一軍控え級", "ベテラン型"))


def key(p):
    return (p["seed"], p["age"], p["npb_years"], p["position_style"], p["player_class"])


def remember(p, before, after, *, ability_numeric_value):
    current = draws.get()
    if current is None or not eligible(p):
        return
    a = ability_numeric_value(before, FIELD)
    b = ability_numeric_value(after, FIELD)
    current.pop(key(p), None)
    if a is not None and b is not None and b < 45 <= a and a-b >= 3:
        current[key(p)] = (a, b)


def finalize(players, *, ability_numeric_value, ability):
    current = draws.get()
    if not current:
        return
    for p in players:
        if not eligible(p) or "エラー" in p.get("special_abilities", []):
            continue
        a = p["abilities"]
        arm = ability_numeric_value(a, "肩力")
        catch = ability_numeric_value(a, "捕球")
        pair = current.get(key(p))
        if arm is None or catch is None or arm < 65 or catch < 42 or pair is None:
            continue
        before, after = pair
        # Do not double-correct a player whose fielding changed in another fit.
        if ability_numeric_value(a, FIELD) != after:
            continue
        a[FIELD] = ability(after + min(5, before-after))
