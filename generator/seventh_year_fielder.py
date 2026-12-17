"""A small team-only tenure correction with a fifth-year and age guard."""
from collections import Counter

from .tenure_floor import TEAM_TENURE_MINIMUMS, is_counted

HS = "高卒"


def options(players, valid_routes):
    """Return admissible 6→7 and 7→8 slot indices, without touching years 1–5."""
    domestic = [(i, p) for i, p in enumerate(players) if is_counted(p)]
    fielders = [(i, p) for i, p in domestic if p["role"] == "野手"]
    all_counts = Counter(p["npb_years"] for _, p in domestic)
    fielder_counts = Counter(p["npb_years"] for _, p in fielders)
    if (all_counts[6] <= TEAM_TENURE_MINIMUMS[5] or fielder_counts[6] < 2
            or any(p["npb_years"] == 7 and p["age"] <= 24 for _, p in fielders)):
        return [], []

    def eligible(old_year, age, new_year):
        return [i for i, p in fielders
                if (p["npb_years"], p["age"], p["entry_route"]) == (old_year, age, HS)
                and HS in dict(valid_routes(age, new_year, p["player_class"]))]

    source = eligible(6, 24, 7)
    if not source:
        return [], []
    peers = eligible(7, 25, 8)
    if not peers and fielder_counts[7] > 2:
        return [], []
    return source, peers
