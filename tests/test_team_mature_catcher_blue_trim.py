import copy
import pytest
import app
from generator import team_mature_catcher_blue_trim as fit
from test_team_middle_catcher_blue_fit import card

BASE = ("ホーム死守", "バント○", "流し打ち")


def mature(seed, traits=(*BASE, "プルヒッター"), **kw):
    p = card(seed, traits=traits, age=32, npb_years=10, **kw)
    p["abilities"]["ranked_specials"] = {"チャンス": "チャンスD"}
    return p


def apply(players):
    fit.adjust(players, app.load_master_data().abilities, make_sub_rng=app.make_sub_rng,
               ability_numeric_value=app.ability_numeric_value,
               special_count_bounds=app.special_count_bounds, is_countable_special=app.is_countable_special,
               is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals, conflicts=app.FICTIONAL_SPECIAL_CONFLICTS,
               aptitude_keys=app.PITCHER_APTITUDE_KEYS)


@pytest.mark.parametrize("name,kw", [
    ("プルヒッター", {"c": 40, "pw": 55}),
    ("マルチ弾", {"pw": 53}),
    ("内野安打○", {"run": 48}),
    ("決勝打", {"c": 39, "pw": 53}),
    ("サヨナラ男", {"c": 35, "pw": 46}),
])
def test_limited_removal(name, kw):
    cards = [mature(i, traits=(*BASE, name), **kw) for i in range(100)]
    before = copy.deepcopy(cards)
    repeat = copy.deepcopy(cards)
    apply(cards)
    apply(repeat)
    assert cards == repeat and cards != before
    for x, y in zip(before, cards):
        assert all(x[k] == y[k] for k in x if k != "special_abilities")
        assert set(y["special_abilities"]) >= set(BASE)
        assert len(y["special_abilities"]) in (3, 4)


@pytest.mark.parametrize("change", [
    {"age": 30}, {"age": 35}, {"npb_years": 6}, {"position": "外野手"},
    {"roster_origin": "foreign_import"}, {"category": "ドラフト候補用"},
    {"player_class": "スター級"}, {"archetype": "長打"},
    {"special_abilities": ["プルヒッター", "バント○", "流し打ち"]},
    {"special_abilities": [*BASE, "プルヒッター", "広角打法"]},
    {"special_abilities": [*BASE, "プルヒッター", "存在感"]},
])
def test_protection(change):
    cards = [mature(i, c=40, pw=55) for i in range(20)]
    for p in cards:
        p.update(change)
    before = copy.deepcopy(cards)
    apply(cards)
    assert cards == before


def test_clutch_and_fast_archetypes():
    cards = [mature(i, traits=(*BASE, "決勝打"), c=39, pw=53) for i in range(20)]
    for p in cards:
        p["abilities"]["ranked_specials"]["チャンス"] = "チャンスC"
    cards += [mature(i, traits=(*BASE, "内野安打○"), run=48, archetype="俊足") for i in range(20,40)]
    before = copy.deepcopy(cards)
    apply(cards)
    assert cards == before


def test_high_batting_ability_protected():
    cards = [mature(i, c=65, pw=55) for i in range(20)]
    before = copy.deepcopy(cards)
    apply(cards)
    assert cards == before
