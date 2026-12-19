from copy import deepcopy
from types import SimpleNamespace

import pytest

from generator.team_veteran_right_starter_movement import adjust_team_veteran_right_starter_movement


def pitch(name, direction, level, *, second=False):
    return dict(name=name, direction_code=direction, kind="breaking",
                level=level, movement=level, is_second_pitch=second)


def card(arsenal, **updates):
    return dict(role="投手", category="架空球団用", position="先発", roster_origin="domestic",
                nationality="日本", npb_years=11, batting_throwing="右投右打", seed=123,
                breaking_balls=arsenal) | updates


def adjust(players, *, draw=0.0, first_cap=7, second_min=1):
    master = {"slider": {"min_movement": 1, "max_movement": first_cap},
              "fork": {"min_movement": second_min, "max_movement": 7}}
    adjust_team_veteran_right_starter_movement(
        players, pitch_master=master, pitch_movement=lambda p: p["movement"],
        make_sub_rng=lambda *_: SimpleNamespace(random=lambda: draw, choice=lambda options: options[0]),
    )


def test_three_to_four_preserves_total_types_and_secondary():
    first, donor = pitch("slider", 1, 3), pitch("fork", 3, 2)
    secondary = pitch("second fork", 3, 1, second=True)
    p = card([first, donor, secondary])
    adjust([p])
    assert p["breaking_balls"] == [pitch("slider", 1, 4), pitch("fork", 3, 1), secondary]
    assert (first["movement"], donor["movement"]) == (3, 2)


def test_two_to_three_and_scope_boundaries():
    p = card([pitch("slider", 1, 2), pitch("fork", 3, 2)], npb_years=15)
    others = [
        dict(npb_years=10), dict(npb_years=16), dict(batting_throwing="左投左打"), dict(position="中継ぎ"),
        dict(roster_origin="foreign_import"), dict(nationality="米国"), dict(category="ドラフト候補用"), dict(role="野手"),
    ]
    other_cards = [card(deepcopy(p["breaking_balls"]), npb_years=13) | update for update in others]
    old = deepcopy(other_cards)
    adjust([p, *other_cards])
    assert [b["movement"] for b in p["breaking_balls"]] == [3, 1]
    assert other_cards == old


@pytest.mark.parametrize("balls,kwargs", [
    ([pitch("slider", 1, 3), pitch("fork", 3, 2)], {"first_cap": 3}),
    ([pitch("slider", 1, 3), pitch("fork", 3, 2)], {"second_min": 2}),
    ([pitch("slider", 1, 3), pitch("fork", 3, 2), pitch("second fork", 3, 2, second=True)], {}),
    ([pitch("slider", 1, 3), pitch("fork", 3, 2)], {"draw": 0.32}),
    ([pitch("slider", 1, 4), pitch("fork", 3, 2)], {}),
])
def test_respects_master_ranges_secondary_floor_and_draw_gate(balls, kwargs):
    p = card(balls)
    old = deepcopy(p)
    adjust([p], **kwargs)
    assert p == old
