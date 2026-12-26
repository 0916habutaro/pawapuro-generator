import copy
import pytest
import app
from generator import team_mature_catcher_vs_left_fit as fit
from test_team_middle_catcher_throw_fit import card as base


def card(seed, grade="B", meet=35, power=50, **kw):
    defaults=dict(age=32,npb_years=11)
    defaults.update(kw)
    p=base(seed,**defaults)
    p["abilities"].update({"ミート":app.ability(meet),"パワー":app.ability(power)})
    p["abilities"]["ranked_specials"]["対左投手"]="対左投手"+grade
    return p


def apply(players):
    fit.adjust(players,app.load_master_data().abilities,make_sub_rng=app.make_sub_rng,
               ability_numeric_value=app.ability_numeric_value)


def test_adjacent_only_deterministic():
    before=[card(i,"B") for i in range(100)]+[card(i+100,"C",meet=45) for i in range(100)]+[card(i+200,"D") for i in range(100)]
    p=copy.deepcopy(before);q=copy.deepcopy(before);apply(p);apply(q)
    assert p==q
    for i,grade in enumerate("CDE"):
        assert any(a["abilities"]["ranked_specials"]["対左投手"]=="対左投手"+grade for a in p[i*100:(i+1)*100])
    for a,b in zip(before,p):
        assert all(a[k]==b[k] for k in a if k!="abilities")
        assert all(a["abilities"][k]==b["abilities"][k] for k in a["abilities"] if k!="ranked_specials")
        assert all(a["abilities"]["ranked_specials"][k]==b["abilities"]["ranked_specials"][k]
                   for k in a["abilities"]["ranked_specials"] if k!="対左投手")
        assert "ABCDEFG".index(b["abilities"]["ranked_specials"]["対左投手"][-1])-"ABCDEFG".index(a["abilities"]["ranked_specials"]["対左投手"][-1]) in (0,1)


@pytest.mark.parametrize("kw",[
    {"age":30},{"age":35},{"npb_years":6},{"batting_throwing":"右投左打"},{"batting_throwing":"右投両打"},
    {"position":"外野手"},{"roster_origin":"foreign_import"},{"category":"ドラフト候補用"},
    {"player_class":"スター級"},{"meet":60},{"power":70},{"special_abilities":["広角打法"]},
    {"special_abilities":["流し打ち","粘り打ち"]}
])
def test_protected_profiles(kw):
    p=[card(i,**kw) for i in range(30)]
    before=copy.deepcopy(p);apply(p);assert p==before


@pytest.mark.parametrize("grade",["A","E","F","G"])
def test_preserves_other_grades(grade):
    p=[card(i,grade) for i in range(30)]
    before=copy.deepcopy(p);apply(p);assert p==before


def test_band_protection():
    p=[card(i,"C",meet=35) for i in range(30)]+[card(i+100,"D",meet=45) for i in range(30)]
    before=copy.deepcopy(p);apply(p);assert p==before
