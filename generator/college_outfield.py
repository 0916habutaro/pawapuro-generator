"""Soft, edition-derived fielding mix for mid-career college entrants."""
from collections import Counter

from .corner_tenure import has_position
from .highschool_shortstop import same_low_number_band
from .tenure_floor import is_counted

# 2024–26 domestic player cards: totals, outfield, the surplus infield position.
TARGETS = {
    4: (47, 21, "遊撃手", 6),
    5: (43, 19, "三塁手", 2),
}
# The year-11 overall outfield surplus is clearest; age 10 has a third-base
# shortage and year 12 a smaller shortstop shortage. Do not borrow young OF.
DONORS = {"遊撃手": {11: 1.0, 12: 0.60}, "三塁手": {10: 0.65, 11: 1.0}}


def options(players):
    fielders = [p for p in players if p["role"] == "野手" and is_counted(p)]
    result = []
    for year, (n, of_count, infield, if_count) in TARGETS.items():
        cohort = [p for p in fielders if p["npb_years"] == year and p["entry_route"] == "大卒"]
        if not cohort:
            continue
        c = Counter(p["position"] for p in cohort)
        of_gap = len(cohort) * of_count / n - c["外野手"]
        if_gap = c[infield] - len(cohort) * if_count / n
        # Only consider swaps in the target direction and when the two-position
        # squared error would fall. The goal informs a lottery, not a roster quota.
        improvement = 2 * (of_gap + if_gap - 1)
        if of_gap <= 0 or if_gap <= 0 or improvement <= 0:
            continue
        sources = [p for p in cohort if p["position"] == infield and p["batting_throwing"].startswith("右投")]
        for source in sources:
            for slot in fielders:
                weight = DONORS[infield].get(slot["npb_years"], 0.0)
                if (not weight or slot["position"] != "外野手"
                        or not slot["batting_throwing"].startswith("右投")
                        or not same_low_number_band(slot, source)):
                    continue
                shape = (1.35 if has_position(source, "外野手") else 1.0)
                shape *= (1.35 if has_position(slot, infield) else 1.0)
                result.append(((slot, source), weight * min(improvement, 2.0) * shape))
    return result
