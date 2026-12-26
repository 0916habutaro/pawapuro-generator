import copy
import pytest
from test_team_middle_catcher_blue_fit import card
import app
from generator import team_mature_catcher_bunt_fit as fit


def apply(players):
    fit.adjust(players, app.load_master_data().abilities, make_sub_rng=app.make_sub_rng,
               ability_numeric_value=app.ability_numeric_value,
               special_count_bounds=app.special_count_bounds,
               is_countable_special=app.is_countable_special,
               is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals,
               conflicts=app.FICTIONAL_SPECIAL_CONFLICTS, aptitude_keys=app.PITCHER_APTITUDE_KEYS)


def mature(seed, **kw):
    return card(seed, age=32, npb_years=10, **kw)


def test_deterministic_selection():
    players = [mature(i, traits=["ホーム死守"]) for i in range(100)]
    other = copy.deepcopy(players)
    apply(players)
    apply(other)
    assert players == other
    assert 0 < sum("バント○" in p["special_abilities"] for p in players) < 100


def test_only_bunt_and_weakly_supported_traits():
    players = [mature(i, pw=50, traits=["プルヒッター", "ホーム死守", "流し打ち"]) for i in range(100)]
    before = copy.deepcopy(players)
    apply(players)
    assert any("バント○" in p["special_abilities"] for p in players)
    for x, y in zip(before, players):
        assert all(x[k] == y[k] for k in x if k != "special_abilities")
        assert len(x["special_abilities"]) == len(y["special_abilities"])
        assert "ホーム死守" in y["special_abilities"] and "流し打ち" in y["special_abilities"]


@pytest.mark.parametrize("change", [
    {"position": "外野手"}, {"roster_origin": "foreign_import"}, {"category": "ドラフト候補用"},
    {"age": 30}, {"age": 35}, {"npb_years": 6}, {"player_class": "スター級"},
    {"special_abilities": ["バント職人"]}, {"special_abilities": ["バント○"]},
    {"special_abilities": []}, {"special_abilities": ["広角打法", "ホーム死守"]},
    {"special_abilities": ["ホーム死守", "流し打ち", "初球○", "粘り打ち"]},
])
def test_protect_ineligible(change):
    players = [mature(i, traits=["ホーム死守"]) for i in range(20)]
    for p in players:
        p.update(change)
    before = copy.deepcopy(players)
    apply(players)
    assert players == before


@pytest.mark.parametrize("kw", [{"c": 60}, {"pw": 70}, {"fld": 40}, {"catch": 35}, {"arm": 45}])
def test_protect_inappropriate_profile(kw):
    players = [mature(i, traits=["ホーム死守"], **kw) for i in range(20)]
    before = copy.deepcopy(players)
    apply(players)
    assert players == before
