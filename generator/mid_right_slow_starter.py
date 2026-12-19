"""球団生成v1で、8〜10年目の国内右先発に不足する赤特を補う。"""

from generator import tenure_floor

SLOW_STARTER = "スロースターター"
MIN_CONTROL = 50
APPLY_RATE = 0.28


def adjust_team_mid_right_slow_starter(
    players, ability_rows, *, make_sub_rng, special_count_bounds, is_countable_special, ability_numeric_value,
):
    """先発の役割と基本能力は維持し、選手格の上限内で1件だけ加える。"""
    target = next((row for row in ability_rows if row["name"] == SLOW_STARTER), None)
    if target is None or target.get("kind") != "red":
        return
    group = target.get("group")
    protected = {SLOW_STARTER, "立ち上がり○"}
    if isinstance(group, str) and group.startswith("g"):
        protected.update(row["name"] for row in ability_rows if row.get("group") == group)
    reds = {row["name"] for row in ability_rows if row.get("kind") == "red"}

    for player in players:
        if (
            player.get("role") != "投手" or player.get("position") != "先発"
            or player.get("category") != "架空球団用" or not tenure_floor.is_counted(player)
            or not (player.get("batting_throwing") or "").startswith("右投")
            or not 8 <= (player.get("npb_years") or 0) <= 10
        ):
            continue
        # 制球49以下は新旧の実在資料とも大きな不足がないため対象外。
        control = ability_numeric_value(player["abilities"], "コントロール")
        if control is None or control < MIN_CONTROL:
            continue
        specials = player["special_abilities"]
        _, high = special_count_bounds(player["category"], player.get("player_class"))
        if (
            protected.intersection(specials)
            or sum(is_countable_special(name) for name in specials) >= high
            or sum(name in reds for name in specials) >= 2
        ):
            continue
        # 赤特の少ないカードに限り、既存の抽選を動かさない独立した補正を行う。
        if make_sub_rng(player["seed"], "team_mid_right_slow_starter_v1").random() < APPLY_RATE:
            player["special_abilities"] = [*specials, SLOW_STARTER]
