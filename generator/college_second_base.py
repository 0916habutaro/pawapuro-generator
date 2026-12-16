"""Plan isolated second-base slots for eligible mid-career college entrants."""
from .highschool_shortstop import same_low_number_band
from .tenure_floor import is_counted


def can_cover_second(player):
    return (player["batting_throwing"].startswith("右投")
            and any(s["position"] == "二塁手" and s["aptitude"] in ("○", "◎")
                    for s in player["sub_positions"]))


def candidate_pairs(players):
    fielders = [p for p in players if p["role"] == "野手" and is_counted(p)]
    mid_college = [p for p in fielders if 8 <= p["npb_years"] <= 10 and p["entry_route"] == "大卒"]
    if any(p["position"] == "二塁手" for p in mid_college):
        return []
    peers = [p for p in mid_college if p["position"] == "三塁手" and can_cover_second(p)]
    donors = [p for p in fielders if p["position"] == "二塁手" and p["npb_years"] >= 11
              and p["batting_throwing"].startswith("右投")]
    return [(slot, peer) for peer in peers for slot in donors if same_low_number_band(slot, peer)]


def pair_weight(pair):
    slot, peer = pair
    return ((1.2 if slot["npb_years"] <= 15 else 1.0)
            * (1.2 if slot["player_class"] == peer["player_class"] else 1.0))
