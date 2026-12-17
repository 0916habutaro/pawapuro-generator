"""Rebalance established team pitching slots, keeping relief headcounts guarded."""
from collections import Counter

from .highschool_shortstop import same_low_number_band
from .tenure_floor import TEAM_TENURE_MINIMUMS, is_counted


def options(players, valid_routes):
    """Candidate plans with slot, assigned age, NPB years and entry route."""
    domestic = [p for p in players if is_counted(p)]
    ps = [p for p in domestic if p["role"] == "投手"]
    counts = Counter(p["npb_years"] for p in domestic)
    right = [p for p in ps if p["batting_throwing"].startswith("右投")]
    left = [p for p in ps if p["batting_throwing"].startswith("左投")]

    def years(p, lo, hi):
        return lo <= p["npb_years"] <= hi

    mid = [p for p in right if p["position"] == "先発" and years(p, 4, 7)]
    if len(mid) < 4 or sum(p["position"] == "先発" and years(p, 1, 3) for p in right) >= 4:
        return [], []
    starters = [p for p in mid if p["entry_route"] == "大卒" and p["age"] <= 29]

    def initial(p):
        return p["age"], p["npb_years"], p["entry_route"]

    def legal(slot, career):
        age, year, route = career
        return route in dict(valid_routes(age, year, slot["player_class"]))

    def pairs(younger):
        for starter in starters:
            old = initial(starter)
            for reliever in younger:
                young = initial(reliever)
                if (starter["player_class"] == reliever["player_class"]
                        and same_low_number_band(starter, reliever)
                        and legal(starter, young) and legal(reliever, old)):
                    yield [(starter, *young), (reliever, *old)]

    left_young = [p for p in left if p["position"] != "先発" and years(p, 1, 3)]
    left_middle = sum(p["position"] != "先発" and years(p, 4, 7) for p in left)
    # Use only surplus young left relief, leaving at least one on the club.
    left_plans = list(pairs([p for p in left_young if p["position"] == "中継ぎ" and p["age"] <= 29])
                      ) if len(left_young) >= 2 and left_middle < 2 else []

    young_hs = [p for p in right if p["position"] == "中継ぎ" and years(p, 1, 3) and p["entry_route"] == "高卒"]
    if sum(p["position"] != "先発" and years(p, 1, 3) and p["entry_route"] == "社会人" for p in right) >= 2:
        return left_plans, []
    # A righty pair is only allowed with a same-age replacement. That keeps
    # righty relief counts in both 1–3 and 4–7 unchanged.
    replacements = [
        ((p, p["age"], year, "社会人"), weight)
        for p in right
        if (p["position"] == "中継ぎ" and p["entry_route"] == "高卒"
            and years(p, 6, 7) and p["age"] in (24, 25)
            and counts[p["npb_years"]] > TEAM_TENURE_MINIMUMS[p["npb_years"] - 1])
        for year in (1, 2)
        if counts[year] < 8
        for route, weight in valid_routes(p["age"], year, p["player_class"])
        if route == "社会人" and weight > 0
    ]
    if not replacements:
        return left_plans, []
    return left_plans, [(pair + [extra], weight) for pair in pairs(young_hs) for extra, weight in replacements]


def _pitchers(players, throw):
    return [p for p in players if is_counted(p) and p["role"] == "投手"
            and p["batting_throwing"].startswith(throw)]


def _in_years(p, lo, hi):
    return lo <= p["npb_years"] <= hi


def _ready_middle(p):
    return p["position"] == "中継ぎ" and p["age"] <= 29


def _career(p):
    return p["age"], p["npb_years"], p["entry_route"]


def _mid_college_starters(right):
    return [p for p in right if p["position"] == "先発" and _in_years(p, 4, 7)
            and p["entry_route"] == "大卒" and p["age"] <= 29]


def left_rotation_options(players):
    """Trade role slots at fixed careers; the left bullpen keeps at least one youngster."""
    left, right = (_pitchers(players, hand) for hand in ("左投", "右投"))
    young_left = [p for p in left if _in_years(p, 1, 3)]
    left_starters = sum(p["position"] == "先発" for p in young_left)
    young_relief = [p for p in young_left if p["position"] != "先発"]
    middle_right = [p for p in right if p["position"] == "先発" and _in_years(p, 4, 7)]
    donors = _mid_college_starters(right)
    if (left_starters >= 2 or len(young_relief) < 2 or len(middle_right) < 4 or len(donors) < 2
            or sum(p["position"] == "先発" for p in left) >= 7):
        return []
    return [
        # The aptitude vectors trade whole, while each player's career stays.
        (((young, young, starter), (starter, starter, young)),
         (1.5 if young["starter_aptitude"] in ("◎", "○") else 1.0)
         * (1.2 if starter["reliever_aptitude"] in ("◎", "○") else 1.0))
        for young in young_relief if _ready_middle(young)
        for starter in donors
    ]


def right_college_followup_options(players, valid_routes, class_allowed, excluded_slots=()):
    """Move a mid-career college starter's career without thinning young or mid RH relief."""
    domestic = [p for p in players if is_counted(p)]
    counts = Counter(p["npb_years"] for p in domestic)
    right = _pitchers(domestic, "右投")
    young = [p for p in right if _in_years(p, 1, 3)]
    if sum(p["position"] == "先発" for p in young) >= 4:
        return []
    middle = [p for p in right if _in_years(p, 4, 7)]
    donors = _mid_college_starters(right)
    if len(donors) < 2 or sum(p["position"] == "先発" for p in middle) < 4:
        return []
    young_relief = [p for p in young if p["position"] != "先発"]
    paths = Counter(p["entry_route"] for p in young_relief)
    if paths["社会人"] >= 2:
        return []
    college_starts = sum(p["position"] == "先発" and p["entry_route"] == "大卒" for p in young)
    peers = [
        p for p in young_relief if _ready_middle(p)
        and ((p["entry_route"] == "大卒" and paths["大卒"] >= 2 and college_starts < 2)
             or p["entry_route"] == "高卒")
    ]
    # Refill the young bullpen with a later-debut career at the same age.
    # Both right-bullpen year bands keep their headcounts, and each individual
    # year is checked again after accounting for all three simultaneous moves.
    replacement = [
        (p, year, weight)
        for p in middle if _ready_middle(p) and p["entry_route"] in ("高卒", "大卒")
        and 24 <= p["age"] <= 27
        for year in (1, 2, 3) if counts[year] < 8
        for route, weight in valid_routes(p["age"], year, p["player_class"])
        if route == "社会人" and weight > 0
    ]

    def compatible(slot, new):
        age, year, route = _career(new)
        return (class_allowed(age, slot["player_class"])
                and route in dict(valid_routes(age, year, slot["player_class"])))

    plans = []
    for starter in donors:
        for peer in peers:
            if not (peer.get("roster_index") not in excluded_slots
                    and same_low_number_band(starter, peer)
                    and compatible(starter, peer) and compatible(peer, starter)):
                continue
            for opt, year, weight in replacement:
                old_year = opt["npb_years"]
                if (opt.get("roster_index") in excluded_slots
                        or counts[old_year] <= TEAM_TENURE_MINIMUMS[old_year - 1]):
                    continue
                # Prefer addressing the college starter gap, and avoid
                # consuming the college middle-relief replacement if possible.
                score = (2.0 if peer["entry_route"] == "大卒" else 1.0)
                score *= 1.15 if opt["entry_route"] == "高卒" else 1.0
                plans.append((((starter, _career(peer)), (peer, _career(starter)),
                               (opt, (opt["age"], year, "社会人"))), score * weight))
    return plans


def rotation_depth_options(players, valid_routes, excluded_slots=()):
    """Select role exchanges, prioritising clubs without a 1–3 year L starter."""
    left, right = (_pitchers(players, hand) for hand in ("左投", "右投"))
    counts = Counter(p["npb_years"] for p in players if is_counted(p))
    # An earlier adjustment in the same generation can already have rebuilt
    # these slots. Count them, but don't redraw the same card again.
    free = lambda p: p.get("roster_index") not in excluded_slots
    starts = lambda ps, lo, hi: [p for p in ps if p["position"] == "先発" and _in_years(p, lo, hi)]
    bullpen = lambda ps, lo, hi: [p for p in ps if p["position"] != "先発" and _in_years(p, lo, hi)]
    target = starts(left, 1, 3)
    right_mid = starts(right, 4, 7)
    college = _mid_college_starters(right)
    if len(right_mid) < 3 or len(college) < 2 or sum(p["position"] == "先発" for p in left) >= 7:
        return [], []
    donors = [p for p in college if free(p)]
    young_relief = bullpen(left, 1, 3)
    old_relief = [bullpen(left, 4, 7), bullpen(left, 8, 10)]

    def job(slot, role, career=None):
        return slot, role, career if career is not None else _career(slot)

    def rating(left_card, right_card):
        return (1.3 if left_card["starter_aptitude"] in ("◎", "○") else 1.0) * (
            1.2 if right_card["reliever_aptitude"] in ("◎", "○") else 1.0
        )

    # Refill from a left bullpen band that can spare an ordinary middle
    # reliever. A legal later-debut career keeps age and position unchanged.
    replacement = []
    if len(target) <= 1:
        for pool in old_relief:
            if len(pool) < 2:
                continue
            for p in pool:
                if not (free(p) and _ready_middle(p)):
                    continue
                age, old_year, _ = _career(p)
                if old_year <= 8 and counts[old_year] <= TEAM_TENURE_MINIMUMS[old_year - 1]:
                    continue
                if not 23 <= age <= 27:
                    continue
                for year in (1, 2, 3):
                    if counts[year] >= 8:
                        continue
                    for route, weight in valid_routes(age, year, p["player_class"]):
                        if route == "社会人" and weight > 0:
                            replacement.append((p, (age, year, route), weight))

    young = []
    for r in donors:
        # If its only young middle reliever can start, fill that relief
        # vacancy in the same transaction, rather than creating a new hole.
        if len(young_relief) == 1 and len(target) <= 1:
            p = young_relief[0]
            if free(p) and _ready_middle(p):
                for extra, career, w in replacement:
                    young.append(((job(p, r), job(r, p), job(extra, extra, career)),
                                  1.7 * w * rating(p, r)))
        if not target and len(young_relief) >= 2:
            for p in young_relief:
                if free(p) and _ready_middle(p):
                    young.append(((job(p, r), job(r, p)), rating(p, r)))
        # A later-debut lefty can be generated as a young starter directly
        # without consuming an existing young left reliever.
        if len(target) <= 1 and not any(p["entry_route"] == "社会人" for p in target):
            for p, career, w in replacement:
                young.append(((job(p, r, career), job(r, p)), w * rating(p, r)))
    middle = []
    if len(right_mid) >= 4 and len(starts(left, 4, 7)) < 2:
        for p in old_relief[0]:
            if not (free(p) and _ready_middle(p)):
                continue
            if len(old_relief[0]) < 3 and not (
                len(old_relief[0]) == 2 and len(college) >= 3 and p["starter_aptitude"] in ("◎", "○")
            ):
                continue
            for r in donors:
                middle.append(((job(p, r), job(r, p)), rating(p, r)))
    return young, middle
