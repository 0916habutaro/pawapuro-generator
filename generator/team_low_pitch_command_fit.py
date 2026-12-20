"""Pair equal-point starter traits so 低め○ better reflects command."""
from .rating import special_points
from .tenure_floor import is_counted

LOW_PITCH = "低め○"
DONORS = ("打球反応○", "リリース○", "牽制○", "内角攻め")
DONOR_MIN_CONTROL = {"打球反応○": 0, "リリース○": 42, "牽制○": 46, "内角攻め": 56}
CONFLICT_PAIRS = frozenset({frozenset(("キレ○", "抜け球")), frozenset(("球持ち○", "抜け球")),
                            frozenset(("荒れ球", "ストライク先行"))})
COMMAND_CONFLICTS = frozenset({"荒れ球", "四球", "抜け球", "ボール先行"})


def adjust(players, ability_rows, *, ability_numeric_value, primary_total_movement,
           is_special_allowed_for_player, aptitude_keys):
    """Choose at most one pair, preserving every trait count and player rating."""
    traits = {row["name"]: row for row in ability_rows
              if row.get("kind") == "blue" and row.get("target_role") == "投手"}
    if LOW_PITCH not in traits:
        return
    value = special_points([LOW_PITCH], "投手")
    donors = tuple(n for n in DONORS if n in traits and value > 0 and special_points([n], "投手") == value)
    if not donors:
        return
    def can_add(p, new, old):
        group = traits[new].get("group")
        if not is_special_allowed_for_player(new, "投手", "先発", [],
                                             {k: p.get(k, "-") for k in aptitude_keys}):
            return False
        return all(
            existing != new
            and frozenset((existing, new)) not in CONFLICT_PAIRS
            and not (group and str(group).startswith("g") and traits.get(existing, {}).get("group") == group)
            for existing in p["special_abilities"] if existing != old
        )

    weak, strong = [], []
    for p in players:
        if (p.get("role") != "投手" or p.get("position") != "先発" or p.get("category") != "架空球団用"
                or not is_counted(p) or not p.get("npb_years")):
            continue
        names = p["special_abilities"]
        control = ability_numeric_value(p["abilities"], "コントロール")
        if control is None or len(names) != len(set(names)):
            continue
        move = primary_total_movement(p["breaking_balls"])
        if LOW_PITCH in names and control < 70:
            weak.append((p, control, move))
        elif (LOW_PITCH not in names and control >= 70 and move >= 6 and not
              COMMAND_CONFLICTS.intersection(names)
              and p.get("weakness_profile") != "低制球"):
            strong.append((p, control, move))

    best = None
    for weak_index, (weak_p, before, before_move) in enumerate(weak):
        for strong_p, after, after_move in strong:
            years = abs(weak_p["npb_years"] - strong_p["npb_years"])
            if after - before < 8 or years > 10 or after_move < before_move - 3:
                continue
            for rank, donor in enumerate(donors):
                if (donor not in strong_p["special_abilities"] or before < DONOR_MIN_CONTROL[donor]
                        or (donor == "内角攻め" and (COMMAND_CONFLICTS.intersection(weak_p["special_abilities"])
                                                  or weak_p.get("weakness_profile") == "低制球"))
                        or not can_add(weak_p, donor, LOW_PITCH) or not can_add(strong_p, LOW_PITCH, donor)):
                    continue
                same_hand = weak_p["batting_throwing"][0] == strong_p["batting_throwing"][0]
                score = (after-before)*0.55 + min(after_move, 10)*1.3 + 3*same_hand - 0.9*years - 2*rank
                # 先発1人につき同点なら候補順、送り手が複数なら後の送り手を優先。
                # 試験と同じ順序に固定し、特能と無関係な乱数は使わない。
                key = score, weak_index
                if best is None or key > best[0]:
                    best = key, weak_p, strong_p, donor
    if best is not None:
        _, p, q, donor = best
        p["special_abilities"] = [donor if s == LOW_PITCH else s for s in p["special_abilities"]]
        q["special_abilities"] = [LOW_PITCH if s == donor else s for s in q["special_abilities"]]
