"""Team-v1 rank corrections for established domestic third basemen."""

from collections.abc import Callable
from random import Random
from typing import Any

from .tenure_floor import is_counted


def adjust(players: list[dict[str, Any]], make_sub_rng: Callable[[int, str], Random]) -> None:
    """Adjust D/C only, after final tenure and position are assigned."""
    for player in players:
        if (
            player.get("role") != "野手"
            or player.get("category") != "架空球団用"
            or player.get("position") != "三塁手"
            or not is_counted(player)
            or not 4 <= (player.get("npb_years") or 0) <= 7
        ):
            continue
        abilities = player["abilities"]
        ranks = abilities.get("ranked_specials") or {}
        updates: dict[str, str] = {}
        run_speed = abilities.get("走力")
        if isinstance(run_speed, dict):
            run_speed = run_speed.get("value")
        seed = int(player["seed"])

        # 走力と走塁の関係を維持し、高走力層とA・Bの上振れは残す。
        if ranks.get("走塁") == "走塁C" and isinstance(run_speed, (int, float)) and 1 <= run_speed < 75:
            chance = 0.70 if run_speed < 65 else 0.25
            if make_sub_rng(seed, "team_mid_3b_baserunning_v1").random() < chance:
                updates["走塁"] = "走塁D"

        # 不足は右打者側。左打・両打やE以下を動かす必要はない。
        if ranks.get("対左投手") == "対左投手D" and str(player.get("batting_throwing", "")).endswith("右打"):
            if make_sub_rng(seed, "team_mid_3b_left_pitcher_v1").random() < 0.48:
                updates["対左投手"] = "対左投手C"

        if updates:
            player["abilities"] = {**abilities, "ranked_specials": {**ranks, **updates}}
