"""Small within-club adjustments to domestic position/tenure allocation."""
from .corner_tenure import has_position
from .highschool_shortstop import same_low_number_band
from .tenure_floor import is_counted

START, RELIEF, SHORT, OUTFIELD = "先発", "中継ぎ", "遊撃手", "外野手"


def _cards(players, role, hand=None):
    return [p for p in players if p["role"] == role and is_counted(p)
            and (hand is None or p["batting_throwing"].startswith(hand))]


def young_left_starter_options(players):
    """Use existing lefty starter and relief slots; don't create young pitchers."""
    ps = _cards(players, "投手", "左投")
    if sum(p["position"] == START and 1 <= p["npb_years"] <= 3 for p in ps) >= 2:
        return []
    starters = [p for p in ps if p["position"] == START and 11 <= p["npb_years"] <= 15]
    young = [p for p in ps if p["position"] == RELIEF and 1 <= p["npb_years"] <= 3]
    return [((s, y), 1.25 if s["npb_years"] >= 13 else 1.0)
            for s in starters for y in young if same_low_number_band(s, y)]


def mid_right_reliever_options(players):
    """Address part of the mid-career right bullpen gap from older relief slots."""
    ps = _cards(players, "投手", "右投")
    cohort = [p for p in ps if 8 <= p["npb_years"] <= 10]
    starters = [p for p in cohort if p["position"] == START]
    if len(starters) < 2 or sum(p["position"] != START for p in cohort) >= 3:
        return []
    veterans = [p for p in ps if p["position"] == RELIEF and p["npb_years"] >= 16]
    vets1618 = sum(p["npb_years"] <= 18 for p in veterans)
    return [((v, s), 1.0 if v["npb_years"] >= 19 else 0.55)
            for v in veterans for s in starters
            if (v["npb_years"] >= 19 or vets1618 >= 2) and same_low_number_band(v, s)]


def young_shortstop_options(players):
    """Move one HS OF/shortstop pair; keep catcher and team depth intact."""
    ps = _cards(players, "野手", "右投")
    filled = {p["npb_years"] for p in ps if p["position"] == SHORT and p["entry_route"] == "高卒"}
    older = [p for p in ps if p["position"] == SHORT and 4 <= p["npb_years"] <= 7]
    if len(older) < 2:
        return []
    result = []
    for y in ps:
        if (y["position"] != OUTFIELD or y["entry_route"] != "高卒"
                or y["npb_years"] not in (1, 2) or y["npb_years"] in filled):
            continue
        for o in older:
            if not same_low_number_band(y, o):
                continue
            weight = 1.60 if y["npb_years"] == 1 else 1.0
            weight *= 1.35 if has_position(y, SHORT) else 1.0
            weight *= 1.25 if has_position(o, OUTFIELD) else 1.0
            result.append(((y,o),weight))
    return result
