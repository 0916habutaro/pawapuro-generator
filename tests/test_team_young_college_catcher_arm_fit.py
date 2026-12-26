import copy
import pytest
import app
from generator import team_young_college_catcher_arm_fit as fit
from test_team_middle_catcher_blue_fit import card


def make(seed, **kw):
    p=card(seed,c=37,pw=49,arm=100,fld=51,catch=48,traits=[],
           age=24,npb_years=2,entry_route="大卒",position_style="守備型捕手",
           player_class="若手素材型")
    p["archetype"]="強肩"
    p["abilities"]["ranked_specials"]={"送球":"送球C","キャッチャー":"キャッチャーD"}
    p.update(kw)
    return p


def apply(players):
    fit.adjust(players,make_sub_rng=app.make_sub_rng,ability_numeric_value=app.ability_numeric_value,
               ability=app.ability)


def test_arm_only_deterministic_and_no_perfect_pileup():
    p=[make(i) for i in range(100)]
    a=copy.deepcopy(p);b=copy.deepcopy(p);apply(a);apply(b)
    assert a==b and a!=p
    for x,y in zip(p,a):
        assert all(x[k]==y[k] for k in x if k!="abilities")
        assert all(x["abilities"][k]==y["abilities"][k] for k in x["abilities"] if k!="肩力")
        assert 88<=app.ability_numeric_value(y["abilities"],"肩力")<=92


@pytest.mark.parametrize("kw",[
    {"npb_years":4},{"npb_years":0},{"entry_route":"高卒"},{"entry_route":"社会人"},
    {"position":"外野手"},{"roster_origin":"foreign_import"},{"category":"ドラフト候補用"},
])
def test_protected_cohorts(kw):
    p=[make(i,**kw) for i in range(20)];a=copy.deepcopy(p);apply(a);assert a==p


@pytest.mark.parametrize("arm,style,cls",[(84,"守備","一軍主力級"),(89,"強肩","一軍主力級"),(88,"バランス","スター級")])
def test_preserve_ordinary_or_valid_high(arm,style,cls):
    p=[make(i,archetype=style,player_class=cls) for i in range(20)]
    for x in p:x["abilities"]["肩力"]=app.ability(arm)
    a=copy.deepcopy(p);apply(a);assert a==p


def test_never_cross_throwing_boundary():
    p=[make(i,archetype="バランス",player_class="一軍主力級") for i in range(20)]
    for x in p:x["abilities"]["肩力"]=app.ability(85)
    before=copy.deepcopy(p);apply(p)
    assert p!=before
    assert all(app.ability_numeric_value(x["abilities"],"肩力")>=81 for x in p)
    assert all(x["abilities"]["ranked_specials"]==y["abilities"]["ranked_specials"] for x,y in zip(p,before))
