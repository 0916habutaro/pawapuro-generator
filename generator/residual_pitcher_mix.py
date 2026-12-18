"""Small, native-slot corrections for the post-calibration pitcher cohorts."""
from collections import Counter

from .tenure_floor import TEAM_TENURE_MINIMUMS, is_counted, tenure_bucket, tenure_cap


def _pool(players):
    return [p for p in players if p["role"] == "投手" and is_counted(p)]


def _year(p):
    return p["npb_years"]


def _hand(p):
    return p["batting_throwing"][0]


def _in(pool, lo, hi, hand=None, starter=None):
    return [p for p in pool if lo <= _year(p) <= hi and (hand is None or _hand(p) == hand)
            and (starter is None or (p["position"] == "先発") == starter)]


def rotation_pairs(players):
    """Trade full aptitude vectors at unchanged age and career, not relief closers."""
    ps = _pool(players)
    young = _in(ps, 1, 3)
    if len(_in(young, 1, 3, starter=True)) >= 6:
        return []
    right_mid = _in(ps, 4, 7, "右", True)
    right_late = _in(ps, 11, 15, "右", True)
    right_eight = _in(ps, 8, 10, "右", True)
    d = []
    if len(right_mid) >= 4:
        d += [(p, 1.25 if p["entry_route"] in ("大卒", "社会人") else 0.65) for p in right_mid]
    if len(right_late) >= 2:
        d += [(p, 0.80) for p in right_late]
    # This simultaneously helps the RH relief shortage, but only from a club
    # with above-reference RH starter depth for these seasons.
    if len(right_eight) >= 3 and len(_in(ps, 8, 10, "右", False)) <= 2:
        d += [(p, 2.0 if p["entry_route"] == "高卒" else 1.35) for p in right_eight]

    plans = []
    for hand, s_floor, r_floor in (("左", 2, 1), ("右", 4, 2)):
        starters = _in(young, 1, 3, hand, True)
        relief = _in(young, 1, 3, hand, False)
        if len(starters) >= s_floor or len(relief) <= r_floor:
            continue
        if hand == "左" and len(_in(ps, 1, 99, "左", True)) >= 7:
            continue
        # Do not erase the only industry-entry arm to resolve a role-only gap.
        for p in relief:
            if (p["position"] != "中継ぎ" or p["age"] > 27
                    or (hand == "右" and p["entry_route"] not in ("大卒", "高卒"))):
                continue
            if (hand == "右" and p["entry_route"] == "高卒"
                    and sum(s["entry_route"] == "高卒" for s in starters) >= 2):
                continue
            weight = (3.6 if not starters else 1.8) if hand == "左" else 1.0
            if p["entry_route"] == ("大卒" if hand == "右" else "社会人"):
                weight *= 1.5
            if p["starter_aptitude"] in ("◎", "○"):
                weight *= 1.35
            for q, w in d:
                plans.append(((p, q), weight * w))
    return plans


def middle_relief_companion_careers(players, donor, valid_routes):
    """An older collegiate starter can fill a missing 8–10 year relief slot
    at the same age when a genuinely legal high-school debut fits the cohort."""
    year = _year(donor)
    if not (4 <= year <= 7 and donor["entry_route"] in ("大卒", "社会人")):
        return []
    if len(_in(_pool(players), 8, 10, "右", False)) >= 3:
        return []
    counts = Counter(_year(p) for p in players if is_counted(p))
    if counts[year] <= TEAM_TENURE_MINIMUMS[year - 1]:
        return []
    return [((y, "高卒"), 1.0 / (y - year))
            for y in (8, 9, 10) if counts[y] < tenure_cap(y)
            and dict(valid_routes(donor["age"], y, donor["player_class"])).get("高卒", 0) > 0]


def middle_right_relief_careers(players, valid_routes, excluded=()):
    """Use only surplus adjacent-year RHS pen depth; leave age and pitching role alone."""
    ps = _pool(players)
    target = _in(ps, 8, 10, "右", False)
    if len(target) >= 3:
        return []
    counts = Counter(_year(p) for p in players if is_counted(p))
    caps = Counter(tenure_bucket(_year(p)) for p in players if is_counted(p))
    sources = []
    for lo, hi, minimum in ((4, 7, 4), (11, 15, 2)):
        bullpen = _in(ps, lo, hi, "右", False)
        if len(bullpen) <= minimum:
            continue
        sources.extend(bullpen)
    options = []
    for p in sources:
        old_year = _year(p)
        old_floor = TEAM_TENURE_MINIMUMS[old_year - 1] if old_year <= len(TEAM_TENURE_MINIMUMS) else 0
        if (p["position"] != "中継ぎ" or p["roster_index"] in excluded or counts[old_year] <= old_floor
                or p["entry_route"] not in ("高卒", "大卒")):
            continue
        for y in (8, 9, 10):
            if abs(y-old_year) > 3 or caps[tenure_bucket(y)] >= tenure_cap(y):
                continue
            for route, w in valid_routes(p["age"], y, p["player_class"]):
                if route == p["entry_route"] and w > 0:
                    weight = (1.7 if route == "高卒" else 0.75) / abs(y-old_year)
                    options.append(((p, y, route), weight))
    return options
