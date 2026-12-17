"""Soft domestic-roster weights for veteran first basemen."""
from collections import Counter

from .corner_tenure import has_position
from .tenure_floor import is_counted

FIRST = "一塁手"
# Two groups with different sources of excess. 19+ second base is not
# forbidden: the 2024–26 reference for that tier contains only 23 cards.
RATES = {
    "16–18": {"三塁手": 0.85, "遊撃手": 0.68},
    "19+": {"二塁手": 0.95, "遊撃手": 0.48},
}


def options(domestic, foreign):
    fielders = [p for p in domestic if p["role"] == "野手" and is_counted(p)]
    counts = Counter(p["position"] for p in fielders)
    all_first = counts[FIRST] + sum(p["position"] == FIRST for p in foreign)
    # Never stack a second late-career first baseman, or add one to a club
    # with three already. Clubs with fewer than two have the strongest need.
    if all_first >= 3 or any(p["position"] == FIRST and p["npb_years"] >= 16 for p in fielders):
        return []
    result = []
    for p in fielders:
        y = p["npb_years"]
        band = "19+" if y >= 19 else "16–18" if y >= 16 else None
        pos = p["position"]
        rate = RATES.get(band, {}).get(pos, 0)
        if not rate or counts[pos] <= 2:
            continue
        # Position-specific native generation handles ability/style balance.
        # An existing cross-position fit helps, but isn't a compulsory quota.
        fit = has_position(p, FIRST)
        chance = min(0.98, rate * (1.22 if fit else 1.0) * (0.90 if all_first == 2 else 1.0))
        result.append((p, chance))
    return result
