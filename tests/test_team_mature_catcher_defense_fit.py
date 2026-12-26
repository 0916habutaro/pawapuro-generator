import copy
import pytest
import app
from generator import team_mature_catcher_defense_fit as fit
from test_team_middle_catcher_blue_fit import card


def mature(seed, **kw):
    p = card(seed, c=43, pw=55, arm=75, fld=56, catch=57, traits=["ホーム死守"],
             age=32, npb_years=14, entry_route="高卒", position_style="平均型捕手",
             player_class="一軍主力級")
    p.update(kw)
    return p


def apply(players):
    fit.adjust(players, make_sub_rng=app.make_sub_rng, ability_numeric_value=app.ability_numeric_value,
               ability=app.ability)


def test_fielding_only_deterministic():
    before=[mature(i) for i in range(100)]
    p=copy.deepcopy(before)
    q=copy.deepcopy(before)
    apply(p)
    apply(q)
    assert p==q and p!=before
    for x,y in zip(before,p):
        assert all(x[k]==y[k] for k in x if k!="abilities")
        assert all(x["abilities"][k]==y["abilities"][k] for k in x["abilities"] if k!="守備力")
        assert 0<=app.ability_numeric_value(y["abilities"],"守備力")-56<=6


@pytest.mark.parametrize("kw", [
    {"age":30},{"age":35},{"npb_years":12},{"entry_route":"大卒"},{"position":"外野手"},
    {"roster_origin":"foreign_import"},{"category":"ドラフト候補用"},{"player_class":"二軍級"},
])
def test_protect_non_targets(kw):
    p=[mature(i,**kw) for i in range(20)]
    before=copy.deepcopy(p)
    apply(p)
    assert p==before


@pytest.mark.parametrize("key,value", [("守備力",49),("守備力",60),("捕球",45)])
def test_preserve_low_and_high_profiles(key,value):
    p=[mature(i) for i in range(20)]
    for x in p:
        x["abilities"][key]=app.ability(value)
    before=copy.deepcopy(p)
    apply(p)
    assert p==before


def test_weak_batting_catcher_and_low_rank():
    p=[mature(i,position_style="打撃型捕手") for i in range(20)]
    for x in p:
        x["abilities"]["捕球"]=app.ability(51)
    before=copy.deepcopy(p)
    apply(p)
    assert p==before
    top=[mature(100+i) for i in range(2)]
    for x in top:
        x["abilities"]["パワー"]=app.ability(95)
        x["abilities"]["守備力"]=app.ability(70)
    low=[mature(i,special_abilities=[],position_style="平均型捕手") for i in range(20)]
    p=top+low
    before=copy.deepcopy(p)
    apply(p)
    assert p==before
