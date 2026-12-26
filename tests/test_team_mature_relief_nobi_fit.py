import copy
from collections import Counter
import pytest
import app
from generator import team_mature_relief_nobi_fit as fit
from test_team_relief_nobi_fit import card


def apply(players, diagnostics=None):
    fit.adjust(players, app.load_master_data().abilities,
               make_sub_rng=app.make_sub_rng, ability_numeric_value=app.ability_numeric_value,
               diagnostics=diagnostics)


def test_adjacent_only_and_deterministic():
    before = [card(32, g, i + 1000*j) for j,g in enumerate("BCD") for i in range(50)]
    before += [card(20,"D",4000+i) for i in range(60)]
    before += [card(25,"D",5000+i) for i in range(60)]
    players = copy.deepcopy(before)
    again = copy.deepcopy(before)
    d = Counter()
    apply(players,d)
    apply(again)
    assert players == again
    assert sum(d.values()) > 0
    assert any(k.startswith("swap_") for k in d)
    for b,a in zip(before,players):
        assert all(b[k]==a[k] for k in b if k != "abilities")
        assert all(b["abilities"][k]==a["abilities"][k] for k in b["abilities"] if k != "ranked_specials")
        assert b["abilities"]["ranked_specials"]["回復"] == a["abilities"]["ranked_specials"]["回復"]
        assert abs("ABCDEFG".index(fit.rank(b)[-1])-"ABCDEFG".index(fit.rank(a)[-1])) <= 1


@pytest.mark.parametrize("overrides", [
    {"position":"抑え"}, {"position":"先発"}, {"archetype":"速球"},
    {"special_abilities":["重い球"]}, {"special_abilities":["奪三振","球速安定"]},
    {"nationality":"米国"}, {"roster_origin":"foreign_import"},
    {"age":35}, {"category":"ドラフト候補用"}
])
def test_protected(overrides):
    players = [card(32,"B",i) for i in range(40)]
    for p in players: p.update(overrides)
    before=copy.deepcopy(players)
    apply(players)
    assert before==players


def test_high_speed_and_rank_extremes():
    players=[card(33,g,i+100*j,speed=s) for j,(g,s) in enumerate([("B",154),("A",152),("E",151),("F",150),("G",149)]) for i in range(20)]
    before=copy.deepcopy(players)
    apply(players)
    assert before==players


def test_recipient_constraints():
    recipients=[card(23,"C",1),card(20,"D",2,speed=149),card(20,"D",3,speed=155),
                card(20,"D",4,batting_throwing="左投左打"),card(20,"D",5,special_abilities=["軽い球"])]
    before=copy.deepcopy(recipients)
    apply(recipients+[card(33,"C",100+i) for i in range(40)])
    assert recipients==before
