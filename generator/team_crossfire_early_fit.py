"""An isolated first-draw weight for domestic left-handed team starters."""
NAME = "クロスファイヤー"
DRAFT = "_team_crossfire_initial"
PROPOSAL = "_team_crossfire_proposal"
LATE_GAIN = "_team_crossfire_blue_profile_gain"
PRIVATE_KEYS = {PROPOSAL, LATE_GAIN}


def weight(years, speed):
    if not years or speed is None or 8 <= years <= 10:
        return 1.0
    if speed < 147:
        if years >= 11:
            return 0.20 if speed <= 145 else 0.40
        return 0.30 if speed <= 145 else 0.55
    if years <= 3:
        return 1.60 if speed < 150 else 1.80
    if years <= 7:
        return 2.20 if speed < 150 else 2.65
    return 1.0


def eligible(player):
    return (player.get("role") == "投手" and player.get("category") == "架空球団用"
            and player.get("position") == "先発" and player.get("handedness") == "左投"
            and player.get("roster_origin") == "domestic" and player.get("nationality") == "日本"
            and bool(player.get("npb_years")))


def copy_proposal(player, rebuilt):
    """Carry only the rebuilt draw; hidden metadata must not affect roster acceptance."""
    for key in PRIVATE_KEYS:
        player.pop(key, None)
        if key in rebuilt:
            player[key] = rebuilt[key]

BOOST_DRAW_NAMESPACE = "team_crossfire_initial_weight_v1"
BOOST_DRAW_SHARE = 0.40


def use_weighted_draw(seed, multiplier, make_sub_rng):
    """Mix weighted and original first draws, so the upward correction stays modest."""
    return multiplier < 1.0 or (
        multiplier > 1.0 and make_sub_rng(seed, BOOST_DRAW_NAMESPACE).random() < BOOST_DRAW_SHARE
    )


LATE_GAIN_NAMESPACE = "team_crossfire_veteran_blue_profile_v1"
LATE_GAIN_SKIP_SHARE = 0.75


def veteran_slow(player, speed):
    return eligible(player) and player["npb_years"] >= 11 and speed is not None and speed < 147


def skip_late_gain(seed, make_sub_rng):
    return make_sub_rng(seed, LATE_GAIN_NAMESPACE).random() < LATE_GAIN_SKIP_SHARE
