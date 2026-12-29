"""国内の主外野手に対するミートと走力の連動補正。"""

from copy import deepcopy
from unittest.mock import patch

import app
from generator import foreign_names


def test_outfield_speed_uses_batting_side_and_preserves_centers():
    for hand, contact, speed in (("左投右打", 42, 71), ("右投左打", 46, 76), ("右投両打", 44, 74)):
        assert app.fictional_outfield_speed(speed, contact, hand) == speed
        assert app.fictional_outfield_speed(speed, contact + 20, hand) == speed - 5
        assert app.fictional_outfield_speed(speed, contact - 20, hand) == speed + 5
    assert app.fictional_outfield_speed(1, 100, "右投右打") == 1
    assert app.fictional_outfield_speed(100, 1, "右投左打") == 100


def test_outfield_speed_scope():
    master = app.load_master_data()
    player = app.generate_player("野手", "架空球団用", master, seed=2024)
    with patch.object(app, "fictional_outfield_speed", wraps=app.fictional_outfield_speed) as adjust:
        for age, position in ((21, "外野手"), (22, "遊撃手")):
            example = {**deepcopy(player), "age": age, "position": position}
            app.apply_fictional_fielder_balance(example, example["seed"], master)
        for role, category in (("投手", "架空球団用"), ("野手", "助っ人外国人用"), ("野手", "ドラフト候補用")):
            app.generate_player(role, category, master, seed=2024)
        adjust.assert_not_called()
        app.apply_fictional_fielder_balance({**player, "age": 22, "position": "外野手"}, player["seed"], master)
        adjust.assert_called_once()


def test_speed_threshold_crossings_keep_unrelated_draws():
    master = app.load_master_data()
    player = app.generate_player("野手", "架空球団用", master, seed=2024)
    player.update(age=22, position="外野手")

    def generate(previous, adjusted):
        base = {**player["abilities"], "走力": app.ability(previous)}
        with patch.object(app, "fictional_fielder_abilities", return_value=base), \
             patch.object(app, "fictional_outfield_speed", return_value=adjusted):
            result = app.apply_fictional_fielder_balance(deepcopy(player), player["seed"], master)
        assert result["abilities"].pop("走力") == app.ability(adjusted)
        result.pop("special_abilities")  # 走力を参照する特能と個数上限による入れ替え
        for group in ("走塁", "盗塁"):
            result["abilities"]["ranked_specials"].pop(group, None)
        return result

    for old, new in ((79, 80), (80, 79), (50, 51), (51, 50)):
        assert generate(old, old) == generate(old, new)


def test_team_generation_keeps_roster_and_other_abilities():
    master = app.load_master_data()
    seed = 20261016
    # 最終段の1年目・独立の仕上げはミート・走力を動かし、上限・下限は補正後の走力も縮める。
    # ここは走力の補正だけを比べるので、前後とも止める。
    # 外国人名DBの有無で球団が変わらないように、DBなしに固定する。
    with patch.object(foreign_names, "imported_db_ready", return_value=False), patch.object(app.team_ability_range_fit, "adjust"), \
            patch.object(app.team_rookie_spread_fit, "adjust"), patch.object(app.team_entry_route_fit, "adjust"):
        with patch.object(app, "fictional_outfield_speed", side_effect=lambda speed, *_: speed):
            before = app.generate_team(seed, master=master)["players"]
        after = app.generate_team(seed, master=master)["players"]
    assert [p["seed"] for p in before] == [p["seed"] for p in after]
    changed = 0
    for old, new in zip(before, after):
        # 査定順位で背番号の抽選順が変わる。対象外の選手は背番号以外の全項目を比較する。
        old.pop("uniform_number")
        new.pop("uniform_number")
        if old["roster_origin"] == "domestic" and old["position"] == "外野手" and old["age"] >= 22:
            original = old["abilities"].pop("走力")
            expected = app.fictional_outfield_speed(
                original["value"], old["abilities"]["ミート"]["value"], old["batting_throwing"],
            )
            assert new["abilities"].pop("走力") == app.ability(expected)
            changed += original["value"] != expected
            for p in (old, new):
                p.pop("special_abilities")
                for group in ("走塁", "盗塁"):
                    p["abilities"]["ranked_specials"].pop(group, None)
        assert old == new
    assert changed > 0
