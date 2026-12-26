import copy
import pytest
import app
from generator import team_mature_catcher_rank_fit as fit
from test_team_middle_catcher_throw_fit import card as throw_card


def card(seed, grade="E", **kw):
    defaults=dict(age=32,npb_years=10,field=53,catch=49)
    defaults.update(kw)
    p=throw_card(seed,**defaults)
    p["abilities"]["ranked_specials"]["キャッチャー"]="キャッチャー"+grade
    return p


def apply(players):
    fit.adjust(players,app.load_master_data().abilities,make_sub_rng=app.make_sub_rng,
               ability_numeric_value=app.ability_numeric_value)


def test_adjacent_deterministic_only():
    before=[card(i, "F") for i in range(100)]+[card(i+100,"E") for i in range(100)]
    p=copy.deepcopy(before);q=copy.deepcopy(before);apply(p);apply(q)
    assert p==q
    assert any(a["abilities"]["ranked_specials"]["キャッチャー"]=="キャッチャーE" for a in p[:100])
    assert any(a["abilities"]["ranked_specials"]["キャッチャー"]=="キャッチャーD" for a in p[100:])
    for a,b in zip(before,p):
        assert all(a[k]==b[k] for k in a if k!="abilities")
        assert all(a["abilities"][k]==b["abilities"][k] for k in a["abilities"] if k!="ranked_specials")
        assert all(a["abilities"]["ranked_specials"][k]==b["abilities"]["ranked_specials"][k]
                   for k in a["abilities"]["ranked_specials"] if k!="キャッチャー")
        assert "ABCDEFG".index(a["abilities"]["ranked_specials"]["キャッチャー"][-1])-"ABCDEFG".index(b["abilities"]["ranked_specials"]["キャッチャー"][-1]) in (0,1)


@pytest.mark.parametrize("kw",[
    {"age":30},{"age":35},{"npb_years":6},{"field":44},{"catch":40},
    {"weakness_profile":"低守備"},{"weakness_profile":"低捕球"},
    {"position":"外野手"},{"roster_origin":"foreign_import"},{"category":"ドラフト候補用"}
])
def test_protection(kw):
    p=[card(i,**kw) for i in range(30)]
    before=copy.deepcopy(p);apply(p)
    assert p==before


@pytest.mark.parametrize("grade",["A","B","C","D","G"])
def test_other_grades_unmodified(grade):
    p=[card(i,grade) for i in range(30)]
    before=copy.deepcopy(p);apply(p)
    assert p==before
