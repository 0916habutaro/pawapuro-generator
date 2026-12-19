"""A bounded third-year left starter preference during initial slot assembly."""

from .tenure_floor import is_counted

_ROUTE_BY_BAND = {
    "age_u22": ("高卒", (20, 21), 0.83),
    "age_23_25": ("大卒", (24, 25), 0.30),
    "age_26_29": ("社会人", (26, 27), 0.32),
}


def left_starter_slot_options(
    card, roster, left_remaining, pitchers_remaining, valid_routes, band_of, class_allowed, gate,
):
    """Offer legal left-starter careers for one otherwise surplus right starter slot."""
    if (
        card["role"] != "投手" or not is_counted(card) or card["position"] != "先発"
        or not card["batting_throwing"].startswith("右投") or not 4 <= card["npb_years"] <= 7
        or left_remaining < 3 or pitchers_remaining - left_remaining < 2
    ):
        return []
    route_and_band = _ROUTE_BY_BAND.get(band_of(card["age"]))
    if route_and_band is None:
        return []
    route, ages, rate = route_and_band
    if gate >= rate:
        return []
    starters = [
        p for p in roster if p["role"] == "投手" and is_counted(p) and p["position"] == "先発"
    ]
    if len(starters) < 6 or sum(
        p["batting_throwing"].startswith("右投") and 4 <= p["npb_years"] <= 7 for p in starters
    ) < 2:
        return []
    if any(p["batting_throwing"].startswith("左投") and p["npb_years"] == 3 for p in starters):
        return []
    if sum(
        p["batting_throwing"].startswith("左投") and 1 <= p["npb_years"] <= 3 for p in starters
    ) >= 2:
        return []
    label = card["player_class"]
    return [
        (age, (3, route))
        for age in ages
        if abs(age - card["age"]) <= 2 and class_allowed(age, label)
        and dict(valid_routes(age, 3, label)).get(route, 0) > 0
    ]
