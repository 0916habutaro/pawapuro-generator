"""Soften just the confirmed fielding loss for older domestic team catchers."""
from contextvars import ContextVar

from .tenure_floor import is_counted

FIELDING = "守備力"
STYLES = frozenset({"平均型捕手", "打撃型捕手"})
MIN_TENURE = 11
LOW_FIELDING_CUTOFF = 45
RESTORE_POINTS = 3

# Keep preliminary abilities out of player cards, roster scoring and retry comparisons.
draws: ContextVar[dict[tuple, tuple[int, int]] | None] = ContextVar("veteran_catcher_fielding_draws", default=None)


def _eligible(player):
    return (player.get("role") == "野手" and player.get("category") == "架空球団用"
            and player.get("position") == "捕手" and player.get("position_style") in STYLES
            and (player.get("npb_years") or 0) >= MIN_TENURE and is_counted(player))


def _key(player):
    return (player["seed"], player.get("npb_years"), player.get("age"), player.get("position_style"))


def remember(player, before, after, *, ability_numeric_value):
    """Remember the exact pre/post balance pair without changing the generated card."""
    current = draws.get()
    if current is None or not _eligible(player):
        return
    key = _key(player)
    initial = ability_numeric_value(before, FIELDING)
    adjusted = ability_numeric_value(after, FIELDING)
    if (initial is None or adjusted is None or not adjusted < LOW_FIELDING_CUTOFF <= initial
            or initial - adjusted < RESTORE_POINTS):
        current.pop(key, None)
        return
    current[key] = (initial, adjusted)


def finalize(players, *, ability_numeric_value, ability):
    """Restore three lost points only after roster and specials are finalized."""
    current = draws.get()
    if not current:
        return
    for player in players:
        if not _eligible(player):
            continue
        pair = current.get(_key(player))
        if pair is None:
            continue
        initial, adjusted = pair
        if ability_numeric_value(player["abilities"], FIELDING) == adjusted:
            player["abilities"][FIELDING] = ability(min(initial, adjusted + RESTORE_POINTS))
