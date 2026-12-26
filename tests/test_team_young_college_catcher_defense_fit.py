import copy
import pytest
import app
from generator import team_young_college_catcher_defense_fit as fit
from test_team_middle_catcher_blue_fit import card


def make(seed, **kw):
    p=card(seed,c=34,pw=48,arm=75,fld=79,catch=64,traits=[],
           age=24,npb_years=2,entry_route="大卒",position_style="守備型捕手",
           player_class="一軍主力級")
    p["archetype"]="守備"
    p["abilities"]["ranked_specials"]={"送球":"送球C","キャッチャー":"キャッチャーD"}
    p.update(kw)
    return p


def apply(players):
    fit.adjust(players,make_sub_rng=app.make_sub_rng,ability_numeric_value=app.ability_numeric_value,
               ability=app.ability)


def test_defense_only_deterministic():
    p=[make(i) for i in range(100)]
    a=copy.deepcopy(p);b=copy.deepcopy(p);apply(a);apply(b)
    assert a==b and a!=p
    for x,y in zip(p,a):
        assert all(x[k]==y[k] for k in x if k!="abilities")
        assert all(x["abilities"][k]==y["abilities"][k] for k in x["abilities"] if k!="守備力")
        assert 69<=app.ability_numeric_value(y["abilities"],"守備力")<=79


@pytest.mark.parametrize("kw",[
    {"npb_years":4},{"npb_years":0},{"entry_route":"高卒"},{"entry_route":"社会人"},
    {"position":"外野手"},{"roster_origin":"foreign_import"},{"category":"ドラフト候補用"},
    {"player_class":"スター級"},
])
def test_protected_cohorts(kw):
    p=[make(i,**kw) for i in range(20)];a=copy.deepcopy(p);apply(a);assert a==p


def test_ordinary_fielding_preserved():
    p=[make(i) for i in range(20)]
    for x in p:x["abilities"]["守備力"]=app.ability(59)
    a=copy.deepcopy(p);apply(a);assert a==p


def test_fielding_specialist_keeps_threshold_and_ranks():
    p=[make(i,special_abilities=["守備職人"]) for i in range(100)]
    for x in p:x["abilities"]["守備力"]=app.ability(64)
    before=copy.deepcopy(p);apply(p)
    assert p!=before
    assert all(app.ability_numeric_value(x["abilities"],"守備力")>=60 for x in p)
    assert all(x["abilities"]["ranked_specials"]==y["abilities"]["ranked_specials"] for x,y in zip(p,before))
