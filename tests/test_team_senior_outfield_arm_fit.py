from copy import deepcopy
import pytest
import app
from generator import team_senior_outfield_arm_fit as fit

def player(**kw):
    p=dict(seed=37, age=40, npb_years=19, role="野手", position="外野手",
           position_style="守備外野手", archetype="バランス", player_class="ベテラン型",
           category="架空球団用", nationality="日本", roster_origin="domestic",
           batting_throwing="右投左打", uniform_number="22",
           special_abilities=["レーザービーム", "カット打ち", "内野安打○"],
           abilities={"走力":app.ability(58),"肩力":app.ability(67),"守備力":app.ability(55),
                      "捕球":app.ability(50),"ミート":app.ability(45),
                      "ranked_specials":{"走塁":"走塁C","盗塁":"盗塁D","送球":"送球C"}})
    p.update(kw)
    return p

@pytest.mark.parametrize("kw",[
    {"age":39},{"npb_years":15},{"position":"一塁手"},{"role":"投手"},
    {"category":"ドラフト候補用"},{"nationality":"米国"},{"roster_origin":"foreign_import"}
])
def test_scope(kw):
    assert not fit.eligible(player(**kw))

@pytest.mark.parametrize("archetype,before,after,arm,expected",[
    ("バランス",52,66,63,63),("バランス",45,66,63,47),
    ("バランス",63,66,63,63),("強肩",46,66,63,63),
    ("強肩",64,66,70,70),("バランス",48,48,41,41),
    ("バランス",30,66,50,44),("バランス",30,66,41,41)
])
def test_actual_uplift(archetype,before,after,arm,expected):
    assert fit.corrected_arm(player(archetype=archetype,special_abilities=[]),
                             fit.Plan(before,after),arm)==expected

def apply(p,plan):
    tok=fit.draws.set({fit.key(p):plan})
    try:fit.finalize([p],ability_numeric_value=app.ability_numeric_value,
                     ability=app.ability,shifted_rank=app.shifted_rank)
    finally:fit.draws.reset(tok)

def test_only_arm_and_recheck_laser():
    p=player()
    want=deepcopy(p);want["abilities"]["肩力"]=app.ability(51)
    want["special_abilities"].remove("レーザービーム")
    apply(p,fit.Plan(48,66,67))
    assert p==want

def test_laser_profile_with_real_arm_is_preserved():
    p=player()
    apply(p,fit.Plan(60,66,67))
    assert p["abilities"]["肩力"]["value"]==67
    assert "レーザービーム" in p["special_abilities"]

def test_only_observed_throwing_bonus():
    p=player()
    p["abilities"]["肩力"]=app.ability(81)
    apply(p,fit.Plan(48,66,81,1,"送球C"))
    assert p["abilities"]["肩力"]["value"]==65
    assert p["abilities"]["ranked_specials"]["送球"]=="送球D"

def test_later_throwing_adjustment_is_not_reversed():
    p=player()
    p["abilities"]["肩力"]=app.ability(81)
    apply(p,fit.Plan(48,66,81,1,"送球B"))
    assert p["abilities"]["ranked_specials"]["送球"]=="送球C"

def test_capture_scope():
    p=player()
    tok=fit.draws.set({})
    captured=[];ct=fit.guard_capture.set(captured)
    try:
        fit.observe_guard(51,66);fit.observe_guard(66,66)
        fit.remember(p,captured)
        assert fit.proposal(p)==fit.Plan(51,66)
        assert fit.proposal({**p,"npb_years":20}) is None
    finally:
        fit.guard_capture.reset(ct);fit.draws.reset(tok)
    assert fit.proposal(p) is None
