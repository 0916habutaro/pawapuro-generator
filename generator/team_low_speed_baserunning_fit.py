"""Soften only speed-induced D→E baserunning drops on slow domestic fielders."""
from contextvars import ContextVar

from .tenure_floor import is_counted

RANK_GROUP = "走塁"
RNG_NAMESPACE = "trial_run_d_to_e_soft_20261220"
KEEP_D_SHARE = 0.50
SPEED_CUTOFF = 50

# Do not change any card or rating during roster selection.
draws: ContextVar[dict[tuple, tuple[str, str, int]] | None] = ContextVar("low_speed_baserunning_draws", default=None)


def _card_key(player):
    return (player["seed"], player.get("npb_years"), player.get("age"), player.get("position"))


def _eligible(player):
    return (player.get("role") == "野手" and player.get("category") == "架空球団用"
            and player.get("npb_years") and is_counted(player))


def observer(player, speed, make_sub_rng):
    plans = draws.get()
    if plans is None or not _eligible(player):
        return None
    key = _card_key(player)
    plans.pop(key, None)
    if speed is None or speed >= SPEED_CUTOFF:
        return None

    def observe(base, speed_shift, other_shift, result, original_name, result_name):
        if (base == "D" and speed_shift == -1 and other_shift == 0 and result == "E"
                and make_sub_rng(player["seed"], RNG_NAMESPACE).random() < KEEP_D_SHARE):
            plans[key] = (original_name, result_name, speed)

    return observe


def finalize(players, *, ability_numeric_value):
    plans = draws.get()
    if not plans:
        return
    for player in players:
        if not _eligible(player):
            continue
        proposal = plans.get(_card_key(player))
        if proposal is None:
            continue
        original_name, result_name, speed = proposal
        abilities = player["abilities"]
        ranks = abilities.get("ranked_specials") or {}
        if ranks.get(RANK_GROUP) == result_name and ability_numeric_value(abilities, "走力") == speed:
            player["abilities"] = {**abilities, "ranked_specials": {**ranks, RANK_GROUP: original_name}}
