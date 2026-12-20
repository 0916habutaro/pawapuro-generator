from copy import deepcopy
from types import SimpleNamespace

import pytest

import app
from generator.team_power_hitter_power_fit import NAME, adjust


def player(power, traj, specials=(), **kwargs):
    p = {"seed": 1, "role": "野手", "category": "架空球団用", "roster_origin": "domestic",
         "nationality": "日本", "npb_years": 4, "player_class": "一軍主力級", "position": "外野手",
         "abilities": {"パワー": app.ability(power), "弾道": app.ability(traj)}, "special_abilities": list(specials)}
    return p | kwargs


def run(ps, roll=0.01, additions=True):
    adjust(ps, app.load_master_data().abilities, make_sub_rng=lambda *_: SimpleNamespace(random=lambda: roll),
           ability_numeric_value=app.ability_numeric_value, special_count_bounds=app.special_count_bounds,
           is_countable_special=app.is_countable_special, is_special_allowed_for_player=app.is_special_allowed_for_player,
           special_rivals=app.fictional_special_rivals, conflicts=app.FICTIONAL_SPECIAL_CONFLICTS, include_additions=additions)


@pytest.mark.parametrize("power,traj,keep", [(69, 4, False), (70, 2, False), (70, 3, True), (80, 4, True)])
def test_existing_holders(power, traj, keep):
    p = player(power, traj, [NAME, "広角打法"])
    before = deepcopy(p)
    run([p])
    assert p == before | {"special_abilities": [NAME, "広角打法"] if keep else ["広角打法"]}


@pytest.mark.parametrize("power,traj,roll,add", [(74, 4, .01, False), (80, 3, .01, False), (75, 4, .14, True),
                                                   (79, 4, .20, False), (80, 4, .20, True), (80, 4, .31, False)])
def test_addition_prefers_power_and_trajectory_four(power, traj, roll, add):
    p = player(power, traj, ["プルヒッター", "三振"])
    run([p], roll=roll)
    assert (NAME in p["special_abilities"]) == add


def test_other_categories_incompatible_styles_and_cap_are_unchanged():
    players = [player(95, 4, ["ラインドライブ"]), player(95, 4, ["アベレージヒッター"]),
               player(95, 4, ["固め打ち", "初球○", "流し打ち", "満塁男", "代打○"], player_class="二軍級"),
               player(95, 4, weakness_profile="低パワー"),
               player(40, 2, [NAME], nationality="米国", roster_origin="foreign_import"),
               player(40, 2, [NAME], category="ドラフト候補用"), player(40, 2, [NAME], role="投手"),
               player(40, 2, [NAME], npb_years=0)]
    before = deepcopy(players)
    run(players)
    assert players == before


def test_removal_only_mode_never_adds():
    p = player(95, 4)
    run([p], additions=False)
    assert p["special_abilities"] == []
