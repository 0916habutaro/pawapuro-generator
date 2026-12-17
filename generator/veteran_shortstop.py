"""Reduce late-career shortstop concentration without imposing year quotas."""
from collections import Counter

from .corner_tenure import has_position
from .highschool_shortstop import same_low_number_band
from .tenure_floor import is_counted

SHORT = "遊撃手"
OUTFIELD = "外野手"
THIRD = "三塁手"
# The candidate's main position is natively regenerated. Prefer an observed
# secondary fit, but do not require the outgoing fictional card's aptitudes.
# The year-11 OF and year-13–15 3B groups can absorb the reverse reassignment.
SHAPES = {
    "16–18": (OUTFIELD, {11: 1.0}, 0.50),
    "19+": (THIRD, {13: 0.45, 14: 0.60, 15: 1.0}, 0.34),
}


def options(domestic, foreign):
    players = [p for p in domestic if p["role"] == "野手" and is_counted(p)]
    counts = Counter(p["position"] for p in players)
    totals = counts + Counter(p["position"] for p in foreign if p["role"] == "野手")
    pairs, singles = [], {OUTFIELD: [], THIRD: []}
    for band, (position, donors, rate) in SHAPES.items():
        low, high = (16, 18) if band == "16–18" else (19, 99)
        cohort = [p for p in players if low <= p["npb_years"] <= high]
        # Do not add a second OF/3B in the same club and tenure band.
        if any(p["position"] == position for p in cohort):
            continue
        for veteran in cohort:
            if veteran["position"] != SHORT or not veteran["batting_throwing"].startswith("右投"):
                continue
            fit = has_position(veteran, position)
            for slot in players:
                weight = donors.get(slot["npb_years"], 0.0)
                if (not weight or slot["position"] != position
                        or not slot["batting_throwing"].startswith("右投")
                        or not same_low_number_band(veteran, slot)):
                    continue
                weight *= 1.55 if fit else 1.0
                weight *= 1.25 if has_position(slot, SHORT) else 1.0
                pairs.append(((slot, veteran), weight))
            # A small direct fallback where SS depth exists and the receiving
            # main position isn't already crowded for this club.
            cap = 12 if position == OUTFIELD else 4
            if counts[SHORT] >= 4 and totals[position] < cap:
                singles[position].append((veteran, rate * (1.35 if fit else 1.0)))
    return pairs, singles
