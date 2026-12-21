"""Shift a subset of starter sidearm forms to comparable relief arms on the same club."""

from .team_underhand_form_fit import EXCHANGE_FORMS, FORM_FIELDS
from .tenure_floor import is_counted

SIDEARM = "サイドスロー"
OVERHAND = "オーバースロー"
TRANSFER_RATE = {"左": 0.68, "右": 0.33}
RELIEF_SPEED_CENTER = {"左": 145, "右": 151}


def relief_speed_weight(speed, hand):
    distance = (speed - RELIEF_SPEED_CENTER[hand]) / 3.0
    return 1.0 / (1.0 + distance * distance)


def _eligible(p):
    return (p.get("role") == "投手" and p.get("category") == "架空球団用"
            and is_counted(p) and not p.get("sub_positions")
            and all(key in p for key in FORM_FIELDS))


def adjust(players, *, pitcher_speed_value, team_pitcher_role, make_sub_rng):
    starters = {hand: [] for hand in TRANSFER_RATE}
    relievers = {hand: [] for hand in TRANSFER_RATE}
    for p in players:
        if not _eligible(p):
            continue
        hand = p.get("batting_throwing", "")[:1]
        if hand not in TRANSFER_RATE:
            continue
        role = team_pitcher_role(p)
        form = p[FORM_FIELDS[0]]
        if role == "先発" and form == SIDEARM:
            starters[hand].append(p)
        elif role in ("中継ぎ", "抑え") and form in EXCHANGE_FORMS:
            speed = pitcher_speed_value(p["abilities"])
            if speed is not None:
                relievers[hand].append((p, relief_speed_weight(speed, hand)))

    for hand in TRANSFER_RATE:
        pool = relievers[hand]
        if not pool:
            continue
        for original in starters[hand]:
            rng = make_sub_rng(original["seed"], "team_sidearm_relief_form_v1")
            if rng.random() >= TRANSFER_RATE[hand]:
                continue
            target, _ = rng.choices(pool, weights=[weight for _, weight in pool], k=1)[0]
            for key in FORM_FIELDS:
                original[key], target[key] = target[key], original[key]
            break  # At most one same-hand exchange per club.



def convert_right_starters(players, *, pitcher_speed_value, team_pitcher_role, make_sub_rng, draw_overhand):
    """After the exchanges, convert a small subset of the remaining right-handed starters."""
    for p in players:
        if (not _eligible(p) or p[FORM_FIELDS[0]] != SIDEARM
                or not p.get("batting_throwing", "").startswith("右")
                or team_pitcher_role(p) != "先発"):
            continue
        speed = pitcher_speed_value(p["abilities"])
        if speed is None:
            continue
        rng = make_sub_rng(p["seed"], "team_right_starter_overhand_form_v1")
        if rng.random() >= (0.24 if speed >= 151 else 0.16):
            continue
        p.update(zip(FORM_FIELDS, draw_overhand(rng), strict=True))
        break  # Never remove more than one sidearm slot from a club.
