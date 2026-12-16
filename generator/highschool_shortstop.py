"""Plan native generation for young high-school shortstop slots."""
from .tenure_floor import is_counted

SHORTSTOP = "遊撃手"
SOURCES = ("二塁手", "三塁手", "外野手")


def candidate_pairs(players, *, year=2):
    if year not in (1, 2):
        return [], []
    fielders = [p for p in players if p["role"] == "野手" and is_counted(p)]
    young_shortstops = [p for p in fielders if p["position"] == SHORTSTOP and p["npb_years"] == year]
    if any(p["entry_route"] == "高卒" for p in young_shortstops):
        return [], []
    sources = SOURCES if year == 2 else ("二塁手", "外野手")
    peers = [p for p in fielders if p["npb_years"] == year and p["entry_route"] == "高卒"
             and p["position"] in sources and p["batting_throwing"].startswith("右投")]
    veteran_slots = [p for p in fielders if p["position"] == SHORTSTOP and p["npb_years"] >= 11]
    aging = [(p, q) for p in peers for q in veteran_slots]
    # Rare fallback in clubs with two non-high-school shortstops in year 2.
    # Protect the only existing college/social-entry year-2 shortstop.
    same_year = [(p, q) for p in peers for q in young_shortstops] if year == 2 and len(young_shortstops) >= 2 else []
    return aging, same_year


def pair_weight(pair, *, year=2):
    peer, slot = pair
    current_fit = any(s["position"] == SHORTSTOP and s["aptitude"] in ("○", "◎")
                      for s in peer["sub_positions"])
    weights = {"二塁手": 1.2, "三塁手": 0.85, "外野手": 1.0} if year == 2 else {"二塁手": 1.0, "外野手": 1.6}
    return ((1.45 if current_fit else 1.0)
            * (1.2 if slot["npb_years"] >= 16 else 1.0)
            * (1.15 if slot["player_class"] == peer["player_class"] else 1.0)
            * weights[peer["position"]])


def same_low_number_band(peer, slot):
    return (int(peer["uniform_number"]) <= 10) == (int(slot["uniform_number"]) <= 10)


def rookie_outfield_retry(options):
    """After a blocked rookie pair, only retry OF without crossing the low-number band."""
    return [(peer, slot) for peer, slot in options
            if peer["position"] == "外野手" and same_low_number_band(peer, slot)]
