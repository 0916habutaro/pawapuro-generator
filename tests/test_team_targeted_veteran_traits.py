from copy import deepcopy
from types import SimpleNamespace

import pytest

import app
from generator.mid_right_slow_starter import SLOW_STARTER, adjust_team_mid_right_slow_starter
from generator.team_mid_left_starter_movement import adjust_team_mid_left_starter_movement


def rng(value):
    return lambda *_: SimpleNamespace(random=lambda: value)


def pitcher(**kw):
    return dict(
        role="投手", position="先発", category="架空球団用", nationality="日本", roster_origin="domestic",
        npb_years=8, age=27, seed=42, player_class="中堅", batting_throwing="右投右打",
        special_abilities=[], abilities={"コントロール": {"value": 50}},
    ) | kw


ROWS = [
    dict(name=SLOW_STARTER, kind="red", group="g1"), dict(name="立ち上がり○", kind="blue", group="g2"),
    dict(name="競合", kind="blue", group="g1"), dict(name="赤1", kind="red", group="g3"),
    dict(name="赤2", kind="red", group="g4"), dict(name="青1", kind="blue", group="g5"),
    dict(name="青2", kind="blue", group="g6"),
]


def slow(cards, roll):
    adjust_team_mid_right_slow_starter(
        cards, ROWS, make_sub_rng=rng(roll), special_count_bounds=lambda *_: (0, 2),
        is_countable_special=lambda _: True, ability_numeric_value=app.ability_numeric_value,
    )


@pytest.mark.parametrize("change", [
    {"npb_years": 7}, {"npb_years": 11}, {"position": "中継ぎ"}, {"batting_throwing": "左投右打"},
    {"nationality": "米国"}, {"roster_origin": "foreign_import"}, {"category": "ドラフト候補用"},
    {"special_abilities": [SLOW_STARTER]}, {"special_abilities": ["立ち上がり○"]},
    {"abilities": {"コントロール": {"value": 49}}}, {"abilities": {}},
    {"special_abilities": ["競合"]}, {"special_abilities": ["赤1", "赤2"]}, {"special_abilities": ["青1", "青2"]},
])
def test_slow_ignores_noneligible_cards(change):
    p = pitcher(**change)
    old = deepcopy(p)
    slow([p], 0.0)
    assert p == old


@pytest.mark.parametrize("years", [8, 10])
def test_slow_is_additive_and_once(years):
    p = pitcher(npb_years=years, special_abilities=["赤1"])
    old = deepcopy(p)
    slow([p], 0.28)
    assert p == old
    slow([p], 0.0)
    slow([p], 0.0)
    assert p == (old | {"special_abilities": ["赤1", SLOW_STARTER]})


def balls(peak=3, second=1):
    return [
        app.make_breaking_ball("スライダー", peak, False, 1),
        app.make_breaking_ball("カーブ", 2, False, 1),
        app.make_breaking_ball("スローカーブ", second, True, 2),
    ]


def concentrate(cards, roll=0):
    adjust_team_mid_left_starter_movement(
        cards, pitch_master=app.BREAKING_BY_NAME, pitch_movement=app.pitch_movement,
        make_sub_rng=rng(roll), young_max_age=app.FICTIONAL_YOUNG_BREAKING_MAX_AGE,
    )


@pytest.mark.parametrize("peak,year", [(2, 4), (3, 7)])
def test_left_shift_retains_type_slots_and_total(peak, year):
    p = pitcher(npb_years=year, batting_throwing="左投左打", breaking_balls=balls(peak))
    expected = deepcopy(p)
    for i, target in [(0, peak+1), (1, 1)]:
        expected["breaking_balls"][i].update(level=target, movement=target)
    concentrate([p])
    assert p == expected


@pytest.mark.parametrize("override,roll", [
    ({"npb_years": 3}, 0), ({"npb_years": 8}, 0),
    ({"age": app.FICTIONAL_YOUNG_BREAKING_MAX_AGE}, 0),
    ({"nationality": "米国"}, 0), ({"position": "中継ぎ"}, 0),
    ({"breaking_balls": balls(3, 2)}, 0), ({"breaking_balls": balls(4)}, 0),
    ({}, .48),
])
def test_left_leaves_blocked_donor_or_scope_intact(override, roll):
    data = dict(npb_years=6, batting_throwing="左投左打", breaking_balls=balls())
    p = pitcher(**(data | override))
    old = deepcopy(p)
    concentrate([p], roll)
    assert p == old
