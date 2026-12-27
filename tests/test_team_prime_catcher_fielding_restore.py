import copy
import pytest
import app
from generator import team_prime_catcher_fielding_restore as fit
from test_team_middle_catcher_blue_fit import card


def make(**kw):
    p=card(42,c=40,pw=50,arm=75,fld=40,catch=44,traits=[],age=28,
           npb_years=6,entry_route="大卒",position_style="平均型捕手",player_class="一軍控え級")
    p.update(kw)
    return p


def run(p, before=46, adjusted=40):
    tok=fit.draws.set({})
    try:
        a=copy.deepcopy(p["abilities"]); b=copy.deepcopy(a)
        a["守備力"]=app.ability(before); b["守備力"]=app.ability(adjusted)
        fit.remember(p,a,b,ability_numeric_value=app.ability_numeric_value)
        fit.finalize([p],ability_numeric_value=app.ability_numeric_value,ability=app.ability)
    finally:fit.draws.reset(tok)


def test_max_five_and_only_field():
    p=make();old=copy.deepcopy(p);run(p)
    assert app.ability_numeric_value(p["abilities"],"守備力")==45
    assert all(p[k]==old[k] for k in p if k!="abilities")
    assert all(p["abilities"][k]==old["abilities"][k] for k in p["abilities"] if k!="守備力")

@pytest.mark.parametrize("before,adjusted,expected",[(45,42,45),(46,44,44),(44,40,40),(48,44,48),(48,45,45)])
def test_exact_transform(before,adjusted,expected):
    p=make();p["abilities"]["守備力"]=app.ability(adjusted);run(p,before,adjusted)
    assert app.ability_numeric_value(p["abilities"],"守備力")==expected

@pytest.mark.parametrize("kw",[
 {"age":26},{"age":31},{"npb_years":3},{"position":"外野手"},{"roster_origin":"foreign_import"},
 {"category":"ドラフト候補用"},{"player_class":"スター級"},{"player_class":"二軍級"},
 {"position_style":"打撃型捕手"},{"position_style":"守備型捕手"},{"special_abilities":["エラー"]},
])
def test_excluded(kw):
    p=make(**kw);old=copy.deepcopy(p);run(p);assert p==old

@pytest.mark.parametrize("key,value",[("肩力",64),("捕球",41),("守備力",41)])
def test_final_guard(key,value):
    p=make();p["abilities"][key]=app.ability(value);old=copy.deepcopy(p);run(p);assert p==old

def test_no_context_no_restore():
    p=make();old=copy.deepcopy(p);fit.finalize([p],ability_numeric_value=app.ability_numeric_value,ability=app.ability);assert p==old
