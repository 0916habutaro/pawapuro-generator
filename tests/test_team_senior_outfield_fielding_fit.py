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


@pytest.mark.parametrize("raw,guard,pre,post,original,after_floor,expected", [
    (53,54,54,59,59,59,55),
    (50,54,54,57,57,57,54),
    (49,54,54,58,52,52,52),  # previous age reduction already consumed it
    (47,57,57,61,61,51,47),  # guard release and statistical gain separate
    (47,57,57,61,57,50,50),  # already removed by age correction
    (55,55,55,55,55,55,55),  # no actual transform rise
    (60,60,60,66,62,62,62),  # genuine high pre-guard defense
    (48,54,54,60,60,49,49),  # already low after floor release
])
def test_transform_only_remaining_uplift(raw,guard,pre,post,original,after_floor,expected):
    p=player()
    assert fit.corrected_transform_fielding(p,fit.Plan(raw,guard,pre,post),
        original,after_floor)==expected


def test_transform_preserves_defensive_specialists():
    plan=fit.Plan(52,57,57,63)
    assert fit.corrected_transform_fielding(player(archetype="守備"),plan,63,63)==63
    assert fit.corrected_transform_fielding(player(special_abilities=["守備職人"]),plan,63,63)==63


def test_combined_fit_only_changes_fielding():
    p=player()
    p["abilities"]["守備力"]=app.ability(61)
    want=deepcopy(p)
    # Original floor correction 10; separate transform correction 4.
    want["abilities"]["守備力"]=app.ability(47)
    apply(p,fit.Plan(47,57,57,61))
    assert p==want
