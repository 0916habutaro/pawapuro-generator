"""Keep Laser Beam on domestic team fielders with the requisite final arm strength."""
from .tenure_floor import is_counted

NAME = "レーザービーム"
MIN_ARM = 65


def adjust(players, *, ability_numeric_value):
    """Apply after the roster is finalized, without changing ratings fed into selection."""
    for p in players:
        if (p.get("role") != "野手" or p.get("category") != "架空球団用"
                or not is_counted(p) or not p.get("npb_years")):
            continue
        specials = p.get("special_abilities", ())
        if NAME not in specials:
            continue
        arm = ability_numeric_value(p["abilities"], "肩力")
        if arm is not None and arm < MIN_ARM:
            p["special_abilities"] = [name for name in specials if name != NAME]
