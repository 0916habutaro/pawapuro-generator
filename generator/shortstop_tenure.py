"""Allocate shortstop slots among eligible players using an independent draw."""
from .tenure_floor import is_counted

SHORTSTOP = "遊撃手"
OTHER_POSITIONS = ("二塁手", "三塁手", "外野手")
PLAYABLE = ("△", "○", "◎")


def plan_shortstop_tenure_swaps(players, can_play, rng):
    """Pair qualified fielders; each year can gain at most one shortstop."""
    fielders = [i for i,p in enumerate(players) if p["role"] == "野手" and is_counted(p)]
    old = [i for i in fielders if players[i]["position"] == SHORTSTOP
           and 11 <= players[i]["npb_years"] <= 15]
    used = set()
    pairs = []
    for year in (1, 2):
        group = [i for i in fielders if players[i]["npb_years"] == year]
        if any(players[i]["position"] == SHORTSTOP for i in group):
            continue
        options, weights = [], []
        for i in group:
            p = players[i]
            dst = p["position"]
            if dst not in OTHER_POSITIONS or not can_play(p, SHORTSTOP):
                continue
            for j in old:
                if j not in used and can_play(players[j], dst):
                    options.append((i,j))
                    preferred = any(s["position"] == SHORTSTOP and s["aptitude"] in ("○", "◎")
                                    for s in p["sub_positions"])
                    weights.append({"二塁手": 3, "三塁手": 1, "外野手": 2}[dst]
                                   * (2 if preferred else 1))
        if options:
            pair = rng.choices(options, weights)[0]
            pairs.append(pair)
            used.add(pair[1])
    return pairs


def plan_additional_shortstop_slots(players, can_play, rng):
    """Draw reciprocal exchanges without rerolling any player or requiring a young SS."""
    fielders = [i for i, p in enumerate(players) if p["role"] == "野手" and is_counted(p)]
    middle_slots = [i for i in fielders if players[i]["position"] == SHORTSTOP
                    and 8 <= players[i]["npb_years"] <= 10]
    veteran_slots = [i for i in fielders if players[i]["position"] == SHORTSTOP
                     and players[i]["npb_years"] >= 11]
    if len(middle_slots) >= 2:
        veteran_slots += middle_slots
    young_counts = {y: sum(players[i]["npb_years"] == y and players[i]["position"] == SHORTSTOP
                           for i in fielders) for y in (1, 2)}
    # Existing teams with lots of young shortstops do not acquire another by adjustment.
    # Before selecting a second player from one year, offer both years their first slot.
    for desired in (0, 1):
        for year in (1, 2):
            if young_counts[year] != desired or sum(young_counts.values()) >= 3:
                continue
            options, weights = [], []
            for i in fielders:
                p = players[i]
                if p["npb_years"] != year or p["position"] not in OTHER_POSITIONS:
                    continue
                dst = p["position"]
                if not can_play(p, SHORTSTOP):
                    continue
                for j in veteran_slots:
                    if not can_play(players[j], dst):
                        continue
                    preferred = any(s["position"] == SHORTSTOP and s["aptitude"] in ("○", "◎")
                                    for s in p["sub_positions"])
                    veteran = players[j]
                    weight = {"二塁手": 3, "三塁手": 1, "外野手": 2}[dst]
                    weight *= 2 if preferred else 1
                    weight *= 1.35 if p.get("entry_route") == "高卒" else 1.0
                    if veteran["npb_years"] >= 16:
                        weight *= 1.4
                    elif veteran["npb_years"] <= 10:
                        weight *= 0.45
                    options.append((i, j))
                    weights.append(weight)
            if options and rng.random() < (0.95 if desired == 0 else 0.68):
                return [rng.choices(options, weights)[0]]
    return []


def exchange_main_and_sub(player, new_main, new_style):
    """Keep the former main position and all other existing secondary positions."""
    old_main = player["position"]
    player["sub_positions"] = [
        {**s, "position": old_main} if s["position"] == new_main else s
        for s in player["sub_positions"]
    ]
    if not any(s["position"] == old_main for s in player["sub_positions"]):
        player["sub_positions"].append({"position": old_main, "aptitude": "○"})
    player["position"] = new_main
    player["position_style"] = new_style
