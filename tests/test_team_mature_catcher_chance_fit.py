import copy
import pytest
import app
from generator import team_mature_catcher_chance_fit as fit
from test_team_mature_catcher_vs_left_fit import card as base


def card(seed, chance="B", **kw):
    kw.setdefault("special_abilities", [])
    p = base(seed, **kw)
    p["abilities"]["ranked_specials"]["チャンス"] = "チャンス" + chance
    return p


def apply(players):
    fit.adjust(players, app.load_master_data().abilities, make_sub_rng=app.make_sub_rng,
               ability_numeric_value=app.ability_numeric_value)


def test_adjacent_only_deterministic():
    before = [card(i, "B") for i in range(100)] + [card(i+100, "C") for i in range(100)]
    p = copy.deepcopy(before)
    q = copy.deepcopy(before)
    apply(p)
    apply(q)
    assert p == q and p != before
    assert any(x["abilities"]["ranked_specials"]["チャンス"] == "チャンスC" for x in p[:100])
    assert any(x["abilities"]["ranked_specials"]["チャンス"] == "チャンスD" for x in p[100:])
    for x, y in zip(before, p):
        assert all(x[k] == y[k] for k in x if k != "abilities")
        assert all(x["abilities"][k] == y["abilities"][k] for k in x["abilities"] if k != "ranked_specials")
        assert all(x["abilities"]["ranked_specials"][k] == y["abilities"]["ranked_specials"][k]
                   for k in x["abilities"]["ranked_specials"] if k != "チャンス")
        assert "ABCDEFG".index(y["abilities"]["ranked_specials"]["チャンス"][-1]) - "ABCDEFG".index(x["abilities"]["ranked_specials"]["チャンス"][-1]) in (0, 1)


@pytest.mark.parametrize("kw", [
    {"age":30}, {"age":35}, {"npb_years":6}, {"position":"外野手"},
    {"roster_origin":"foreign_import"}, {"category":"ドラフト候補用"},
    {"player_class":"スター級"}, {"meet":60}, {"power":70},
    {"special_abilities":["満塁男","サヨナラ男"]}, {"special_abilities":["パワーヒッター"]},
    {"special_abilities":["存在感"]},
])
def test_protected_profiles(kw):
    cards = [card(i, **kw) for i in range(30)]
    before = copy.deepcopy(cards)
    apply(cards)
    assert cards == before


@pytest.mark.parametrize("chance", ["A", "D", "E", "F", "G"])
def test_other_ranks_unchanged(chance):
    cards = [card(i, chance) for i in range(30)]
    before = copy.deepcopy(cards)
    apply(cards)
    assert cards == before


def test_protect_c_with_clutch_or_mid_contact():
    cards = [card(i, "C", meet=45) for i in range(30)] + [
        card(i+30, "C", special_abilities=["満塁男"]) for i in range(30)]
    before = copy.deepcopy(cards)
    apply(cards)
    assert cards == before
