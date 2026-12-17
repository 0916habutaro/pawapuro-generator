"""Target career assignment jointly with age/route, not pitcher role counts."""
from .highschool_shortstop import same_low_number_band
from .tenure_floor import is_counted

START, RELIEF, OUTFIELD, SECOND = "先発", "中継ぎ", "外野手", "二塁手"


def young_right_starter_source_options(players):
    ps = [p for p in players if is_counted(p)]
    right = [p for p in ps if p["role"] == "投手" and p["position"] == START
             and p["batting_throwing"].startswith("右投")]
    if sum(1 <= p["npb_years"] <= 3 for p in right) >= 4:
        return []
    fs = [p for p in ps if p["role"] == "野手"]
    young = [p for p in fs if 1 <= p["npb_years"] <= 3 and p["entry_route"] == "高卒"]
    # The source and receiving position/year/route cells must all move in
    # the desired direction. Protect the depth of the existing young group.
    combinations = {
        OUTFIELD: (11, 15, "高卒", 2, 2, 1.0),
        SECOND: (4, 7, "社会人", 1, 2, 0.85),
    }
    result = []
    for pos, (lo, hi, route, keep, cap, weight) in combinations.items():
        if sum(p["position"] == pos and 1 <= p["npb_years"] <= 3 for p in fs) <= keep:
            continue
        if sum(p["position"] == pos and lo <= p["npb_years"] <= hi and p["entry_route"] == route
               for p in fs) >= cap:
            continue
        for f in young:
            if f["position"] != pos:
                continue
            for p in right:
                if (lo <= p["npb_years"] <= hi and p["entry_route"] == route
                        and p["player_class"] == f["player_class"] and same_low_number_band(p, f)):
                    result.append(((f,p),weight))
    return result


def mid_right_relief_source_options(players, legal_routes):
    """Use later debut at fixed age where it relieves an older surplus."""
    ps = [p for p in players if p["role"] == "投手" and p["position"] == RELIEF
          and p["batting_throwing"].startswith("右投") and is_counted(p)]
    mid = [p for p in ps if 8 <= p["npb_years"] <= 10]
    if len(mid) >= 3 or any(p["entry_route"] == "社会人" for p in mid):
        return []
    result = []
    for p in ps:
        year, route = p["npb_years"], p["entry_route"]
        if not ((11 <= year <= 12 and route == "大卒") or (13 <= year <= 15 and route == "高卒")):
            continue
        for dest in (8,9,10):
            weight = dict(legal_routes(p["age"],dest,p["player_class"])).get("社会人",0)
            if weight:
                result.append(((p,(dest,"社会人")),weight))
    return result
