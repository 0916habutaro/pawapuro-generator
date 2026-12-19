"""Reduce overrepresented veteran starters' ball-holding specials without reducing blue count."""
from .tenure_floor import is_counted

HOLD = "球持ち○"
PICKOFF = "牽制○"
REACTION = "打球反応○"
NAMESPACE = "team_veteran_starter_ball_hold_v1_swap"


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value, is_countable_special):
    by_name = {row["name"]: row for row in ability_rows}
    if by_name.get(HOLD, {}).get("kind") != "blue" or not is_countable_special(HOLD):
        return
    for p in players:
        if (p.get("role") != "投手" or p.get("position") != "先発"
                or p.get("category") != "架空球団用" or not is_counted(p)
                or not 11 <= (p.get("npb_years") or 0) <= 15):
            continue
        specials = p["special_abilities"]
        if specials.count(HOLD) != 1:
            continue
        control = ability_numeric_value(p["abilities"], "コントロール")
        hand = (p.get("batting_throwing") or "")[:1]
        if hand not in ("右", "左") or control is None or not 1 <= control <= 100:
            continue
        # Keep the command link by reducing weak/middle command more than high command.
        chance = ((0.61 if control < 55 else 0.38 if control < 65 else 0.13)
                  if hand == "右" else
                  (0.64 if control < 55 else 0.43 if control < 65 else 0.32))
        rng = make_sub_rng(p["seed"], NAMESPACE)
        if rng.random() >= chance:
            continue
        # 右の中〜高制球帯は牽制○を優先し、反応○への置換を少し減らす。
        prefer_pickoff = 0.90 if hand == "右" and control >= 55 else 0.78
        preferred = PICKOFF if rng.random() < prefer_pickoff else REACTION
        alternate = REACTION if preferred == PICKOFF else PICKOFF
        used = {by_name.get(name, {}).get("group") for name in specials if name != HOLD}
        for name in (preferred, alternate):
            row = by_name.get(name, {})
            if (name not in specials and row.get("kind") == "blue"
                    and row.get("target_role") == "投手" and is_countable_special(name)
                    and (not row.get("group") or row["group"] not in used)):
                # 左では牽制○まで押し上げないよう、打球反応○の一部だけ見送る。
                # 後から他の特能を選ばず、元の球持ち○を残す。
                if name == REACTION and hand == "左" and rng.random() >= 0.45:
                    break
                p["special_abilities"] = [name if item == HOLD else item for item in specials]
                break
