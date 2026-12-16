"""Pair first-base and outfield slots without changing club-wide position totals."""
from .tenure_floor import is_counted


def has_position(player, position):
    return any(s["position"] == position and s["aptitude"] in ("△", "○", "◎")
               for s in player["sub_positions"])


def candidate_pairs(players, *, reciprocal_only=False):
    fielders = [p for p in players if p["role"] == "野手" and is_counted(p)]
    mid = [p for p in fielders if p["position"] == "一塁手" and 4 <= p["npb_years"] <= 7]
    if not mid:
        return []
    mid_outfield = sum(p["position"] == "外野手" and 4 <= p["npb_years"] <= 7 for p in fielders)
    # Keep the preference off if this club has a normal first-base slot count
    # and already has enough mid-career outfielders.
    if len(mid) == 1 and mid_outfield >= 5:
        return []
    young_outfield = [p for p in fielders if p["position"] == "外野手" and 1 <= p["npb_years"] <= 3]
    young_first = sum(p["position"] == "一塁手" and 1 <= p["npb_years"] <= 3 for p in fielders)
    # An alternative only in clubs with no young regular at first and depth
    # at OF. Preserve at least two young outfield slots.
    young = young_outfield if not young_first and len(young_outfield) >= 3 else []
    return [
        (a, b) for a in mid for b in young
        if a["batting_throwing"][:2] == b["batting_throwing"][:2]
        and (not reciprocal_only or (has_position(a, "外野手") and has_position(b, "一塁手")))
    ]


def pair_weight(pair):
    a, b = pair
    # Favor existing cross-position ability, but a new native-position card
    # doesn't require fictional prior aptitude on the replaced candidate.
    return ((1.7 if has_position(a, "外野手") else 1.0)
            * (1.7 if has_position(b, "一塁手") else 1.0)
            * (1.25 if a["player_class"] == b["player_class"] else 1.0))
