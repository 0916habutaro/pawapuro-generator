import copy
import pytest
import app
from generator import team_young_college_catcher_capture_fit as fit
from test_team_middle_catcher_blue_fit import card


def make(seed, **kw):
    p=card(seed,c=48,pw=58,arm=81,fld=56,catch=70,traits=[],
           age=24,npb_years=2,entry_route="大卒",position_style="平均型捕手",
           player_class="一軍主力級")
    p.update(kw)
    return p


def apply(players):
    fit.adjust(players,make_sub_rng=app.make_sub_rng,ability_numeric_value=app.ability_numeric_value,
               ability=app.ability)


def test_capture_only():
    p=[make(i) for i in range(100)]
    a=copy.deepcopy(p);b=copy.deepcopy(p);apply(a);apply(b)
    assert a==b and a!=p
    for x,y in zip(p,a):
        assert all(x[k]==y[k] for k in x if k!="abilities")
        assert all(x["abilities"][k]==y["abilities"][k] for k in x["abilities"] if k!="捕球")
        assert 0<=70-app.ability_numeric_value(y["abilities"],"捕球")<=9


@pytest.mark.parametrize("kw",[
    {"npb_years":4},{"npb_years":0},{"entry_route":"高卒"},{"entry_route":"社会人"},
    {"player_class":"スター級"},{"position":"外野手"},{"roster_origin":"foreign_import"},
    {"category":"ドラフト候補用"},
])
def test_protected(kw):
    p=[make(i,**kw) for i in range(20)];a=copy.deepcopy(p);apply(a);assert a==p


@pytest.mark.parametrize("k,v",[("捕球",54),("守備力",44)])
def test_protected_ordinary(k,v):
    p=[make(i) for i in range(20)]
    for x in p:x["abilities"][k]=app.ability(v)
    a=copy.deepcopy(p);apply(a);assert a==p


def test_defensive_specialist_smaller_change():
    a=[make(i,position_style="守備型捕手") for i in range(100)]
    b=[make(i) for i in range(100)]
    apply(a);apply(b)
    assert sum(app.ability_numeric_value(x["abilities"],"捕球") for x in a)>=sum(app.ability_numeric_value(x["abilities"],"捕球") for x in b)
    assert all(app.ability_numeric_value(x["abilities"],"捕球")>=63 for x in a)
