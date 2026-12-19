"""Bounded post-assembly choices for the domestic young right-handed cohorts."""
from collections import Counter

from .tenure_floor import TEAM_TENURE_MINIMUMS, is_counted, tenure_cap

HS = "高卒"
SOCIETY = "社会人"
INDEPENDENT = "独立・クラブ"


def _right(players):
    return [p for p in players if p["role"] == "投手" and is_counted(p)
            and p["batting_throwing"].startswith("右投")]


def _young(p):
    return 1 <= p["npb_years"] <= 3


def role_choices(players):
    """A young high-school middle reliever can trade roles with one existing starter."""
    right = _right(players)
    young = [p for p in right if _young(p)]
    starts = [p for p in young if p["position"] == "先発"]
    relief = [p for p in young if p["position"] != "先発"]
    hs = [p for p in relief if p["position"] == "中継ぎ" and p["entry_route"] == HS]
    if not hs or sum(p["entry_route"] == HS for p in starts) >= 2:
        return [], []
    # The young RHS society share is high in the rotation but low in relief.
    # Keep each player's complete career and exchange the two aptitude vectors.
    society = [p for p in starts if p["entry_route"] == SOCIETY]
    swap = [(a,b) for a in hs for b in society] if not any(
        p["entry_route"] == SOCIETY for p in relief) else []

    early_starts = sum(p["role"] == "投手" and p["position"] == "先発" and _young(p)
                       and is_counted(p) for p in players)
    middle = [p for p in right if p["position"] == "先発" and 4 <= p["npb_years"] <= 7]
    # If the youth cohort lacks starters but already has spare RH relief,
    # move one starter opportunity from a deeper middle-career rotation.
    cross = [(a,b) for a in hs for b in middle if b["entry_route"] in ("大卒", SOCIETY)] if (
        len(hs) >= 2 and len(relief) >= 4 and len(starts) <= 3 and early_starts < 6 and len(middle) >= 4) else []
    return swap, cross


def independent_choices(players, valid_routes, excluded=()):
    """Reallocate only a legally eligible high-school RHS middle-relief slot."""
    relief = [p for p in _right(players) if _young(p) and p["position"] != "先発"]
    if any(p["entry_route"] == INDEPENDENT for p in relief):
        return []
    hs = [p for p in relief if p["entry_route"] == HS]
    if len(hs) < 2 and len(relief) < 4:
        return []
    counts = Counter(p["npb_years"] for p in players if is_counted(p))
    options = []
    for p in hs:
        year = p["npb_years"]
        if p["position"] != "中継ぎ" or p["roster_index"] in excluded:
            continue
        for y in (1, 2, 3):
            if y != year and (counts[year] <= TEAM_TENURE_MINIMUMS[year - 1] or counts[y] >= tenure_cap(y)):
                continue
            if dict(valid_routes(p["age"], y, p["player_class"])).get(INDEPENDENT, 0) > 0:
                options.append(((p,(y,INDEPENDENT)), 1.0 / (1 + abs(y-year))))
    return options


def relief_route_choices(players, valid_routes, band_of, class_allowed):
    """Return legal non-HS careers for a scarce route in a young RHS pen."""
    right = [p for p in _right(players) if _young(p) and p["position"] != "先発"]
    hs = [p for p in right if p["entry_route"] == HS and p["position"] == "中継ぎ"]
    if len(right) < 3 or not hs:
        return []
    routes = Counter(p["entry_route"] for p in right)
    years = Counter(p["npb_years"] for p in players if is_counted(p))
    young_age = sum(band_of(p["age"]) == "age_u22" for p in players if is_counted(p))
    older_relief = sum(24 <= p["age"] <= 25 for p in right)
    options = []
    for p in hs:
        age, year, label = p["age"], p["npb_years"], p["player_class"]
        if routes[INDEPENDENT] == 0 and len(hs) >= 2:
            for y in (1, 2, 3):
                if y != year and (years[year] <= TEAM_TENURE_MINIMUMS[year - 1] or years[y] >= tenure_cap(y)):
                    continue
                if dict(valid_routes(age, y, label)).get(INDEPENDENT, 0) > 0:
                    options.append(((p, age, (y, INDEPENDENT)), 1.25 / (1 + abs(y - year))))
        # In the reference, the RHS pen is too young and ages 24–25 are sparse.
        # Keep the same pro year and try one established non-HS debut only if
        # this club has room in that particular age slice.
        if age not in (20, 21) or young_age < 9 or older_relief >= 2:
            continue
        for new_age in (24, 25):
            if new_age - age > 4 or not class_allowed(new_age, label):
                continue
            eligible = dict(valid_routes(new_age, year, label))
            for route, weight in ((SOCIETY, 1.0), ("大卒", 1.1)):
                if routes[route] >= 2 or eligible.get(route, 0) <= 0:
                    continue
                # Prefer a missing route and later amateur debuts with real support.
                weight *= 1.45 if routes[route] == 0 else 1.0
                options.append(((p, new_age, (year, route)), weight / (new_age - age)))
    return options


def relief_route_gap_choices(players, valid_routes, band_of, class_allowed):
    """Additional same-tenure options; only when the narrower repair did not run."""
    right = [p for p in _right(players) if _young(p) and p["position"] != "先発"]
    if len(right) < 3:
        return []
    hs = [p for p in right if p["entry_route"] == HS and p["position"] == "中継ぎ"]
    if not hs:
        return []
    routes = Counter(p["entry_route"] for p in right)
    young_age = sum(band_of(p["age"]) == "age_u22" for p in players if is_counted(p))
    age24_25 = sum(24 <= p["age"] <= 25 for p in right)
    age26_27 = sum(26 <= p["age"] <= 27 for p in right)
    targets = []
    # Only the three identified routes are modeled; the unknown reference
    # category is not imputed. Age slices are guards, not roster quotas.
    if not routes[INDEPENDENT]:
        targets.append((INDEPENDENT, 1.25, (20, 21, 22, 23)))
    if routes[SOCIETY] < 2:
        targets.append((SOCIETY, 1.20, (24, 25, 26, 27)))
    if not routes["大卒"]:
        targets.append(("大卒", 0.80, (23, 24, 25)))

    options = []
    for route, weight, ages in targets:
        route_options = []
        for p in hs:
            age, year, label = p["age"], p["npb_years"], p["player_class"]
            for new_age in ages:
                step = new_age - age
                if not 0 <= step <= 6 or not class_allowed(new_age, label):
                    continue
                if band_of(age) == "age_u22" and band_of(new_age) != "age_u22" and young_age < 9:
                    continue
                if 24 <= new_age <= 25 and age24_25 >= 2:
                    continue
                if 26 <= new_age <= 27 and age26_27:
                    continue
                if dict(valid_routes(new_age, year, label)).get(route, 0) <= 0:
                    continue
                route_options.append(((p, new_age, (year, route)), 1.0 / (2 + step)))
        # Avoid favoring a route merely because it has more legal age choices.
        scale = sum(w for _, w in route_options)
        if scale:
            options.extend((opt, weight * w / scale) for opt, w in route_options)
    return options
