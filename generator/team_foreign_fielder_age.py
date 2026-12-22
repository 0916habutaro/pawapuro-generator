"""Adjust team-mode pro-route foreign hitters before generating their cards."""
PRO_ROUTES = frozenset(("north_america_pro", "cuba_domestic", "korea_pro", "taiwan_pro", "other_foreign_pro"))


def age_weight(route, age):
    if route not in PRO_ROUTES:
        return 1.0
    if age <= 25:
        return .62
    if age <= 29:
        return .92
    if age <= 33:
        return 1.12
    return 2.05


def tenure_weight(route, age, years):
    if route not in PRO_ROUTES:
        return 1.0
    if years == 1:
        return .88 if age >= 26 else 1.0
    if years >= 4 and age >= 28:
        return 1.03
    return 1.0
