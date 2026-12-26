import copy
import pytest
import app
from generator import team_senior_catcher_class_fit as fit
from test_team_middle_catcher_blue_fit import card


def make(seed, **kw):
    p = card(seed, c=43, pw=55, arm=65, fld=51, catch=49,
             age=36, npb_years=14, entry_route="大卒", position_style="平均型捕手",
             player_class="一軍主力級", traits=[])
    p.update(archetype="バランス", growth_type="普通", growth_type_label="普通",
             development_stage="", acquisition_role="主力", weakness_profile="",
             sub_positions=[], **{k:v for k,v in kw.items() if k not in p})
    p.update(kw)
    return p


def replacement(p, label, seed):
    new=copy.deepcopy(p)
    new["player_class"]=label
    new["abilities"]["ミート"]=app.ability(37)
    new["abilities"]["パワー"]=app.ability(50)
    return new


def apply(players, redraw=replacement):
    fit.adjust(players, make_sub_rng=app.make_sub_rng, ability_numeric_value=app.ability_numeric_value,
               redraw=redraw, valid=lambda p: True)


def test_deterministic_unchanged_other_players_and_identity():
    n=0
    for i in range(100):
        p=[make(i),make(1000+i,age=29,npb_years=8)]
        q=copy.deepcopy(p);r=copy.deepcopy(p)
        apply(q);apply(r)
        assert q==r and q[1]==p[1]
        assert all(q[0][k]==p[0][k] for k in p[0] if k not in fit.PROFILE_KEYS)
        n+=int(q!=p)
    assert 65<=n<=95


@pytest.mark.parametrize("kw", [
    {"age":34},{"age":38},{"position":"外野手"},{"player_class":"スター級"},
    {"player_class":"一軍控え級"},{"position_style":"守備型捕手"},
    {"roster_origin":"foreign_import"},{"category":"ドラフト候補用"},
    {"special_abilities":["存在感"]},
])
def test_protected(kw):
    for i in range(12):
        p=[make(i,**kw),make(1000+i,age=29,npb_years=8)]
        q=copy.deepcopy(p);apply(q);assert p==q


def test_no_mid_peer_and_invalid_shape():
    for i in range(20):
        p=[make(i)];q=copy.deepcopy(p);apply(q);assert p==q
        p.append(make(100+i,age=29,npb_years=8));q=copy.deepcopy(p)
        def bad(player,label,seed):
            new=replacement(player,label,seed)
            new["archetype"]="強肩"
            return new
        apply(q,bad);assert p==q
