from copy import deepcopy
import pytest
import app
from generator import team_senior_outfield_fielding_fit as fit

def player(**kw):
    p=dict(seed=37,age=37,npb_years=19,role="野手",position="外野手",
           position_style="走攻守外野手",archetype="バランス",player_class="ベテラン型",
           category="架空球団用",nationality="日本",roster_origin="domestic",
           batting_throwing="右投左打",uniform_number="22",
           special_abilities=["カット打ち","内野安打○"],
           abilities={"走力":app.ability(58),"肩力":app.ability(47),"守備力":app.ability(57),
                      "捕球":app.ability(50),"ミート":app.ability(45),
                      "ranked_specials":{"走塁":"走塁C","盗塁":"盗塁D","送球":"送球C","回復":"回復D"}})
    p.update(kw)
    return p

@pytest.mark.parametrize("kw",[
    {"age":36},{"npb_years":15},{"position":"一塁手"},{"role":"投手"},
    {"category":"ドラフト候補用"},{"nationality":"米国"},{"roster_origin":"foreign_import"}
])
def test_scope(kw):
    assert not fit.eligible(player(**kw))

@pytest.mark.parametrize("age,arch,raw,guard,balanced,field,expected",[
    (37,"バランス",43,54,57,57,46),
    (40,"バランス",33,57,64,62,52),
    (40,"バランス",43,51,56,50,48),
    (38,"バランス",49,54,58,52,52), # prior age correction already removed guard lift
    (37,"バランス",50,54,57,57,57),
    (37,"バランス",49,51,55,55,55),
    (37,"守備",43,54,57,57,57),
    (37,"バランス",33,54,55,50,40),
    (40,"バランス",33,54,55,45,45),
])
def test_only_remaining_actual_lift(age,arch,raw,guard,balanced,field,expected):
    assert fit.corrected_fielding(player(age=age,archetype=arch),
        fit.Plan(raw,guard,guard,balanced),field)==expected

def apply(p,plan):
    tok=fit.draws.set({fit.key(p):plan})
    try:fit.finalize([p],ability_numeric_value=app.ability_numeric_value,ability=app.ability)
    finally:fit.draws.reset(tok)

def test_only_fielding_changes():
    p=player()
    want=deepcopy(p);want["abilities"]["守備力"]=app.ability(46)
    apply(p,fit.Plan(43,54,54,57))
    assert p==want

def test_defensive_specialist_is_preserved():
    p=player(special_abilities=["守備職人","カット打ち"])
    before=deepcopy(p)
    apply(p,fit.Plan(43,54,54,57))
    assert p==before

def test_capture_first_guard_and_scope():
    p=player()
    tok=fit.draws.set({})
    captured=[];ct=fit.guard_capture.set(captured)
    try:
        fit.observe_guard(43,54);fit.observe_guard(54,54)
        fit.remember(p,captured)
        assert fit.proposal(p)==fit.Plan(43,54)
        assert fit.proposal({**p,"npb_years":20}) is None
    finally:
        fit.guard_capture.reset(ct);fit.draws.reset(tok)
    assert fit.proposal(p) is None
