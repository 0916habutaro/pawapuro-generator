import copy
import pytest
import app
from generator import team_mature_catcher_throw_fit as fit
from test_team_middle_catcher_throw_fit import card as base


def card(seed,rank="E",**kw):
    defaults=dict(age=32,npb_years=11,field=53,catch=49,arm=70)
    defaults.update(kw)
    return base(seed,rank=rank,**defaults)


def apply(players):
    fit.adjust(players,app.load_master_data().abilities,make_sub_rng=app.make_sub_rng,
               ability_numeric_value=app.ability_numeric_value)


def test_adjacent_only_deterministic():
    before=[card(i,"F") for i in range(100)]+[card(i+100,"E") for i in range(100)]
    p=copy.deepcopy(before);q=copy.deepcopy(before);apply(p);apply(q)
    assert p==q
    assert any(a["abilities"]["ranked_specials"]["送球"]=="送球E" for a in p[:100])
    assert any(a["abilities"]["ranked_specials"]["送球"]=="送球D" for a in p[100:])
    for a,b in zip(before,p):
        assert all(a[k]==b[k] for k in a if k!="abilities")
        assert all(a["abilities"][k]==b["abilities"][k] for k in a["abilities"] if k!="ranked_specials")
        assert all(a["abilities"]["ranked_specials"][k]==b["abilities"]["ranked_specials"][k]
                   for k in a["abilities"]["ranked_specials"] if k!="送球")
        assert "ABCDEFG".index(a["abilities"]["ranked_specials"]["送球"][-1])-"ABCDEFG".index(b["abilities"]["ranked_specials"]["送球"][-1]) in (0,1)


@pytest.mark.parametrize("kw",[
    {"age":30},{"age":35},{"npb_years":6},{"field":44},{"catch":40},{"arm":54},
    {"weakness_profile":"送球不安"},{"position":"外野手"},{"roster_origin":"foreign_import"},
    {"category":"ドラフト候補用"},{"arm":57,"field":48}
])
def test_weakness_and_non_targets(kw):
    p=[card(i,**kw) for i in range(30)]
    before=copy.deepcopy(p);apply(p);assert p==before


@pytest.mark.parametrize("grade",["A","B","C","D","G"])
def test_preserves_other_grades(grade):
    p=[card(i,grade) for i in range(30)]
    before=copy.deepcopy(p);apply(p);assert p==before


def test_lower_arm_requires_defensive_fit():
    p=[card(i,arm=57,field=52,catch=50) for i in range(40)]
    apply(p);assert any(x["abilities"]["ranked_specials"]["送球"]=="送球D" for x in p)
