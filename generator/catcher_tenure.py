"""Optional isolated catcher-slot redistribution in younger-heavy clubs."""
from .tenure_floor import is_counted


def candidate_pairs(players):
    domestic = [p for p in players if p["role"] == "野手" and is_counted(p)]
    catchers = [p for p in domestic if p["position"] == "捕手"]
    young = [p for p in catchers if 1 <= p["npb_years"] <= 3]
    middle = [p for p in catchers if 8 <= p["npb_years"] <= 12]
    # Retain at least one young catcher; don't add to well-covered mid-career slots.
    if len(young) < 2 or len(middle) >= 2:
        return []
    peers = [p for p in domestic if p["position"] in ("二塁手", "三塁手", "外野手")
             and p["batting_throwing"].startswith("右投") and 8 <= p["npb_years"] <= 12]
    return [(p, q) for p in young for q in peers]


def pair_weight(pair):
    young, peer = pair
    # Prefer an older entrant among young catchers; don't target young high-school
    # catchers with the same strength. Prioritize the 8–10 shortfall, not a quota.
    return ((1.4 if young["player_class"] == peer["player_class"] else 1.0)
            * (1.8 if young["age"] >= 22 else 0.6)
            * (1.15 if young["npb_years"] == 1 else 1.0)
            * (1.4 if peer["npb_years"] <= 10 else 1.0))
