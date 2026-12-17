"""Soft, domestic-only position adjustments from the 2024–26 card comparison."""
from collections import Counter

from .corner_tenure import has_position
from .highschool_shortstop import same_low_number_band
from .tenure_floor import is_counted

FIRST, SECOND, THIRD, SHORT, OUTFIELD, CATCHER = (
    "一塁手", "二塁手", "三塁手", "遊撃手", "外野手", "捕手",
)


def fielders(players):
    return [p for p in players if p["role"] == "野手" and is_counted(p)]


def totals(domestic, foreign):
    return Counter(p["position"] for p in (*domestic, *foreign) if p["role"] == "野手")


def college_second_options(domestic, foreign):
    """At most one extra college 2B, sourced from 3B or an excess SS."""
    ps = fielders(domestic)
    if totals(domestic, foreign)[SECOND] >= 5:
        return []
    college = [p for p in ps if 8 <= p["npb_years"] <= 10 and p["entry_route"] == "大卒"]
    if any(p["position"] == SECOND for p in college):
        return []
    mid_short = sum(p["position"] == SHORT and 8 <= p["npb_years"] <= 10 for p in ps)
    out = []
    for p in college:
        if not p["batting_throwing"].startswith("右投"):
            continue
        fit = any(s["position"] == SECOND and s["aptitude"] in ("○", "◎") for s in p["sub_positions"])
        if not fit:
            continue
        if p["position"] == THIRD:
            out.append((p, 0.95))
        elif p["position"] == SHORT and mid_short >= 2:
            out.append((p, 0.60))
    return out


def year11_outfield_options(domestic, foreign):
    """Only rebalance year 11; do not cut OF across the whole senior band."""
    cohort = [p for p in fielders(domestic) if p["npb_years"] == 11]
    counts = Counter(p["position"] for p in cohort)
    whole = totals(domestic, foreign)
    options = {FIRST: [], SHORT: []}
    for p in cohort:
        if p["position"] != OUTFIELD:
            continue
        for dst, cap, rate in ((FIRST, 3, 0.48), (SHORT, 7, 0.45)):
            if counts[dst] or whole[dst] >= cap:
                continue
            if dst == SHORT and not p["batting_throwing"].startswith("右投"):
                continue
            fit = has_position(p, dst)
            if fit or (counts[OUTFIELD] >= 2 and dst == FIRST):
                options[dst].append((p, rate * (1.35 if fit else 1.0)))
    return options


def catcher_pair_options(domestic):
    """Keep catcher count fixed while moving experience from an OF/2B slot."""
    ps = fielders(domestic)
    if any(p["npb_years"] == 12 and p["position"] == CATCHER for p in ps):
        return []
    young = [p for p in ps if p["position"] == CATCHER and p["entry_route"] == "大卒"
             and p["npb_years"] in (1, 2) and p["batting_throwing"].startswith("右投")]
    older = [p for p in ps if p["npb_years"] == 12 and p["position"] in (OUTFIELD, SECOND)
             and p["batting_throwing"].startswith("右投")]
    out = []
    for c in young:
        for p in older:
            if same_low_number_band(c, p):
                weight = (1.25 if c["npb_years"] == 1 else 1.0) * (1.40 if p["position"] == OUTFIELD else 0.85)
                out.append(((c, p), weight))
    return out


def third_year_catcher_pair_options(domestic):
    """Redistribute a young college catcher slot to an uncovered HS year 3."""
    ps = fielders(domestic)
    hs3 = [p for p in ps if p["npb_years"] == 3 and p["entry_route"] == "高卒"]
    if any(p["position"] == CATCHER for p in hs3):
        return []
    young = [p for p in ps if p["position"] == CATCHER and p["entry_route"] == "大卒"
             and p["npb_years"] in (1, 2) and p["batting_throwing"].startswith("右投")]
    donors = [p for p in hs3 if p["position"] in (OUTFIELD, SECOND)
              and p["batting_throwing"].startswith("右投")]
    return [((c, p), 1.5 if p["position"] == OUTFIELD else 1.0)
            for c in young for p in donors if same_low_number_band(c, p)]


def catcher_age_balance_pair_options(domestic):
    """Shift excess young college catcher allocation to an uncovered 11/13 slot."""
    ps = fielders(domestic)
    young = [p for p in ps if p["position"] == CATCHER and 1 <= p["npb_years"] <= 3]
    if len(young) < 2:
        return []
    covered = {p["npb_years"] for p in ps if p["position"] == CATCHER}
    # 2024–26: OF and 2B are both a little high at year 11, but
    # OF is not high at year 13. Leave the existing year-12 rule alone.
    older = {11: {OUTFIELD: 1.0, SECOND: 0.85}, 13: {SECOND: 1.4}}
    result = []
    for p in ps:
        y = p["npb_years"]
        weight = older.get(y, {}).get(p["position"], 0)
        if not weight or y in covered or not p["batting_throwing"].startswith("右投"):
            continue
        for c in young:
            if (c["entry_route"] != "大卒" or not c["batting_throwing"].startswith("右投")
                    or not same_low_number_band(c, p)):
                continue
            # Year 3 as a whole is already short on OF and above the
            # reference at 2B. Don't use its catcher to add another 2B.
            if c["npb_years"] == 3 and p["position"] != OUTFIELD:
                continue
            result.append(((c, p), weight * (1.75 if c["npb_years"] == 3 else 1.0)))
    return result
