import copy
import pytest
import app
from generator import team_mature_catcher_recovery_fit as fit
from test_team_mature_catcher_chance_fit import card as base


def card(seed, recovery="C", **kw):
    p = base(seed, **kw)
    p["abilities"]["ranked_specials"]["回復"] = "回復" + recovery
    return p


def apply(players):
    fit.adjust(players, app.load_master_data().abilities, make_sub_rng=app.make_sub_rng,
               ability_numeric_value=app.ability_numeric_value)


@pytest.mark.parametrize("old,new,kw", [
    ("B", "C", {}),
    ("C", "D", {"field":55, "catch":50}),
    ("F", "E", {"field":52, "catch":45}),
    ("E", "D", {"field":62, "catch":55, "player_class":"ベテラン型"}),
])
def test_adjacent_deterministic(old,new,kw):
    before = [card(i,old,**kw) for i in range(100)]
    p = copy.deepcopy(before)
    q = copy.deepcopy(before)
    apply(p)
    apply(q)
    assert p == q and p != before
    assert any(x["abilities"]["ranked_specials"]["回復"] == "回復"+new for x in p)
    for x, y in zip(before, p):
        assert all(x[k] == y[k] for k in x if k != "abilities")
        assert all(x["abilities"][k] == y["abilities"][k] for k in x["abilities"] if k != "ranked_specials")
        assert all(x["abilities"]["ranked_specials"][k] == y["abilities"]["ranked_specials"][k]
                   for k in x["abilities"]["ranked_specials"] if k != "回復")
        assert y["abilities"]["ranked_specials"]["回復"][-1] in (old,new)


@pytest.mark.parametrize("kw", [
    {"age":30}, {"age":35}, {"npb_years":6}, {"position":"外野手"},
    {"roster_origin":"foreign_import"}, {"category":"ドラフト候補用"},
    {"player_class":"スター級"}, {"field":85,"catch":80}, {"special_abilities":["存在感"]},
])
def test_protect_non_target_and_elite(kw):
    cards = [card(i,"B",**kw) for i in range(30)]
    before = copy.deepcopy(cards)
    apply(cards)
    assert cards == before


@pytest.mark.parametrize("rank", ["A","D","G"])
def test_preserve_other_ranks(rank):
    cards = [card(i,rank) for i in range(30)]
    before = copy.deepcopy(cards)
    apply(cards)
    assert cards == before


def test_protect_c_established_and_weak_f_e():
    cards = [card(i,"C",field=62,catch=52,npb_years=13) for i in range(20)]
    cards += [card(i,"F",field=39,catch=35) for i in range(20,40)]
    cards += [card(i,"E",field=55,catch=52,player_class="ベテラン型") for i in range(40,60)]
    cards += [card(i,"F",field=55,catch=50) for i in range(60,80)]
    for p in cards[60:]:
        p["abilities"]["ranked_specials"]["ケガしにくさ"] = "ケガしにくさF"
    before = copy.deepcopy(cards)
    apply(cards)
    assert cards == before
