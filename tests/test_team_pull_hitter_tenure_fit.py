from copy import deepcopy
from types import SimpleNamespace

import pytest

import app
from generator.team_pull_hitter_tenure_fit import NAME, adjust


def player(seed, years, specials, **kw):
    return {"seed": seed, "npb_years": years, "special_abilities": specials, "role": "野手",
            "category": "架空球団用", "roster_origin": "domestic", "nationality": "日本",
            "position": "外野手", "player_class": "一軍主力級", "batting_throwing": "右投右打",
            "abilities": {"パワー": app.ability(65), "弾道": 3}, "uniform_number": str(seed), **kw}


def run(players, roll=0.0):
    adjust(players, app.load_master_data().abilities, team_seed=123, ability_numeric_value=app.ability_numeric_value,
           special_count_bounds=app.special_count_bounds, is_countable_special=app.is_countable_special,
           is_special_allowed_for_player=app.is_special_allowed_for_player, special_rivals=app.fictional_special_rivals,
           conflicts=app.FICTIONAL_SPECIAL_CONFLICTS, make_sub_rng=lambda *_: SimpleNamespace(random=lambda: roll))


def test_only_one_pair_and_only_the_special_changes():
    players = [player(2, 5, [NAME, "初球○", "逆境○"]), player(1, 6, [NAME, "初球○", "逆境○"]),
               player(3, 11, []), player(4, 12, [])]
    expected = deepcopy(players)
    expected[1]["special_abilities"].remove(NAME)
    expected[2]["special_abilities"].append(NAME)
    run(players)
    assert players == expected


@pytest.mark.parametrize("case", ["source_floor", "dest_ceiling", "different_hand", "different_pos", "younger",
                                  "foreign", "trajectory_one", "power_gap", "rival", "no_draw"])
def test_no_move_when_constraints_fail(case):
    src = player(1, 6, [NAME, "初球○", "逆境○"])
    dst = player(2, 11, [])
    roll = 0
    if case == "source_floor": src["special_abilities"].pop()
    if case == "dest_ceiling": dst["special_abilities"] = ["初球○"] * 11
    if case == "different_hand": dst["batting_throwing"] = "右投左打"
    if case == "different_pos": dst["position"] = "三塁手"
    if case == "younger": dst["npb_years"] = 10
    if case == "foreign": dst.update(roster_origin="foreign_import", nationality="米国")
    if case == "trajectory_one": dst["abilities"]["弾道"] = 1
    if case == "power_gap": dst["abilities"]["パワー"] = app.ability(74)
    if case == "rival": dst["special_abilities"].append("広角打法")
    if case == "no_draw": roll = 0.5
    ps = [src, dst]
    expected = deepcopy(ps)
    run(ps, roll)
    assert ps == expected
