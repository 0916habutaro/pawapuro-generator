from copy import deepcopy

import pytest

from generator import team_veteran_catcher_fielding_fit as fit


def catcher(**overrides):
    return {"seed": 123, "role": "野手", "category": "架空球団用", "nationality": "日本",
            "roster_origin": "domestic", "position": "捕手", "position_style": "平均型捕手",
            "npb_years": 11, "age": 34, "uniform_number": "12",
            "special_abilities": ["ホーム死守"], "abilities": {"守備力": 42, "捕球": 45}, **overrides}


@pytest.mark.parametrize(("initial", "adjusted", "updates", "later", "expected"), [
    (46, 42, {}, 42, 45), (60, 39, {"position_style":"打撃型捕手"}, 39, 42),
    (44, 38, {}, 38, 38), (45, 43, {}, 43, 43), (49, 45, {}, 45, 45),
    (48, 42, {}, 43, 43), (48, 42, {"npb_years":10}, 42, 42),
    (48, 42, {"position_style":"守備型捕手"}, 42, 42),
    (48, 42, {"position":"一塁手"}, 42, 42),
    (48, 42, {"nationality":"米国"}, 42, 42),
    (48, 42, {"category":"ドラフト候補用"}, 42, 42),
])
def test_only_restore_captured_loss(initial, adjusted, updates, later, expected):
    p = catcher(**updates)
    token = fit.draws.set({})
    try:
        fit.remember(p, {"守備力": initial}, {"守備力": adjusted}, ability_numeric_value=dict.get)
        p["abilities"]["守備力"] = later
        want = deepcopy(p)
        want["abilities"]["守備力"] = expected
        fit.finalize([p], ability_numeric_value=dict.get, ability=int)
        assert p == want
    finally:
        fit.draws.reset(token)


def test_individual_generation_does_not_store_a_proposal():
    p = catcher()
    fit.remember(p, {"守備力": 47}, {"守備力": 42}, ability_numeric_value=dict.get)
    fit.finalize([p], ability_numeric_value=dict.get, ability=int)
    assert p["abilities"]["守備力"] == 42


def test_rebuilt_capture_replaces_stale_observation_and_tenure_key():
    p = catcher()
    token = fit.draws.set({})
    try:
        fit.remember(p, {"守備力": 50}, {"守備力": 42}, ability_numeric_value=dict.get)
        rebuilt = dict(p, npb_years=12)
        fit.finalize([rebuilt], ability_numeric_value=dict.get, ability=int)
        assert rebuilt["abilities"]["守備力"] == 42
        fit.remember(p, {"守備力": 44}, {"守備力": 42}, ability_numeric_value=dict.get)
        fit.finalize([p], ability_numeric_value=dict.get, ability=int)
        assert p["abilities"]["守備力"] == 42
    finally:
        fit.draws.reset(token)
