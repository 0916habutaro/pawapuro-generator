"""Plan native generation for second-year high-school shortstop slots."""
from .tenure_floor import is_counted

SHORTSTOP = "遊撃手"
SOURCES = ("二塁手", "三塁手", "外野手")


def candidate_pairs(players):
    fielders = [p for p in players if p["role"] == "野手" and is_counted(p)]
    second_shortstops = [p for p in fielders if p["position"] == SHORTSTOP and p["npb_years"] == 2]
    if any(p["entry_route"] == "高卒" for p in second_shortstops):
        return [], []
    peers = [p for p in fielders if p["npb_years"] == 2 and p["entry_route"] == "高卒"
             and p["position"] in SOURCES and p["batting_throwing"].startswith("右投")]
    veteran_slots = [p for p in fielders if p["position"] == SHORTSTOP and p["npb_years"] >= 11]
    aging = [(p, q) for p in peers for q in veteran_slots]
    # Rare fallback in clubs with two non-high-school shortstops in year 2.
    # Protect the only existing college/social-entry year-2 shortstop.
    same_year = [(p, q) for p in peers for q in second_shortstops] if len(second_shortstops) >= 2 else []
    return aging, same_year


def pair_weight(pair):
    peer, slot = pair
    current_fit = any(s["position"] == SHORTSTOP and s["aptitude"] in ("○", "◎")
                      for s in peer["sub_positions"])
    return ((1.45 if current_fit else 1.0)
            * (1.2 if slot["npb_years"] >= 16 else 1.0)
            * (1.15 if slot["player_class"] == peer["player_class"] else 1.0)
            * {"二塁手": 1.2, "三塁手": 0.85, "外野手": 1.0}[peer["position"]])
