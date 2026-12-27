import copy
import pytest
import app
from generator import team_prime_catcher_depth_fit as fit
from test_team_middle_catcher_blue_fit import card

def make(seed, arm=75, fld=55, catch=43, **kw):
    p=card(seed,c=40,pw=50,arm=arm,fld=fld,catch=catch,traits=[],age=29,
           npb_years=8,entry_route="大卒",position_style="平均型捕手",player_class="一軍控え級")
    p.update(kw)
    return p

def apply(players):
    fit.adjust(players,make_sub_rng=app.make_sub_rng,ability_numeric_value=app.ability_numeric_value,
               ability=app.ability)

def test_second_option_and_only_capture():
    n=0
    for i in range(100):
        before=[make(10000+i,arm=85,fld=65),make(i),make(20000+i,arm=70,fld=50)]
        p=copy.deepcopy(before);q=copy.deepcopy(before);apply(p);apply(q)
        assert p==q and p[0]==before[0] and p[2]==before[2]
        for x,y in zip(before,p):
            assert all(x[k]==y[k] for k in x if k!="abilities")
            assert all(x["abilities"][k]==y["abilities"][k] for k in x["abilities"] if k!="捕球")
        if p!=before:
            n+=1
            assert 3<=app.ability_numeric_value(p[1]["abilities"],"捕球")-43<=6
    assert n>60

@pytest.mark.parametrize("kw",[
 {"age":26},{"age":35},{"npb_years":3},{"position":"外野手"},{"roster_origin":"foreign_import"},
 {"category":"ドラフト候補用"},{"player_class":"スター級"},{"player_class":"二軍級"},
 {"position_style":"打撃型捕手"},{"weakness_profile":"捕球難"},
])
def test_scope(kw):
    for i in range(30):
        p=[make(10000+i,arm=85,fld=65),make(i,**kw)]
        before=copy.deepcopy(p);apply(p);assert p==before

@pytest.mark.parametrize("arm,fld,catch",[(64,55,43),(75,47,43),(75,55,35),(75,55,50)])
def test_ability_scope(arm,fld,catch):
    for i in range(30):
        p=[make(10000+i,arm=85,fld=65),make(i,arm=arm,fld=fld,catch=catch)]
        before=copy.deepcopy(p);apply(p);assert p==before
