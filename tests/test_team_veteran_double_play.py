from copy import deepcopy
from types import SimpleNamespace

import pytest

from generator.team_veteran_double_play import adjust

ROWS = [{"name": name, "kind": "red"} for name in ("併殺", "三振", "エラー")]


def player(**overrides):
    return {"role": "野手", "category": "架空球団用", "roster_origin": "domestic", "nationality": "日本",
            "npb_years": 16, "batting_throwing": "右投右打", "player_class": "ベテラン型", "seed": 12,
            "abilities": {"走力": 49}, "special_abilities": ["三振"], **overrides}


def apply(p, roll=0):
    adjust([p], ROWS, make_sub_rng=lambda *_: SimpleNamespace(random=lambda: roll),
           ability_numeric_value=lambda a, k: a.get(k), special_count_bounds=lambda *_: (0, 5),
           is_countable_special=lambda _: True)


@pytest.mark.parametrize("speed,roll,added", [
    (49, .77, True), (49, .78, False), (50, .48, False), (59, .47, True),
    (60, .28, False), (69, .27, True), (70, 0, False),
])
def test_chances_and_no_other_card_fields_change(speed, roll, added):
    p = player(abilities={"走力": speed})
    expected = deepcopy(p)
    if added:
        expected["special_abilities"].append("併殺")
    apply(p, roll)
    apply(p, roll)
    assert p == expected


@pytest.mark.parametrize("overrides", [
    {"role": "投手"}, {"category": "ドラフト候補用"}, {"npb_years": 15}, {"batting_throwing": "右投左打"},
    {"batting_throwing": "右投両打"}, {"roster_origin": "foreign_import"}, {"nationality": "米国"},
    {"abilities": {}}, {"special_abilities": ["積極盗塁"]}, {"special_abilities": ["走塁○"]},
    {"special_abilities": ["三振", "エラー"]}, {"special_abilities": ["a", "b", "c", "d", "e"]},
])
def test_protected_cards_never_change(overrides):
    p = player(**overrides)
    expected = deepcopy(p)
    apply(p)
    assert p == expected
