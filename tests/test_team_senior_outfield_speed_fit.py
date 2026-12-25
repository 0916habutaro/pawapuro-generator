from copy import deepcopy
from types import SimpleNamespace

import pytest

import app
from generator import team_senior_outfield_speed_fit as fit


def player(**kw):
    p = dict(seed=37, age=40, npb_years=19, role="野手", position="外野手",
             position_style="走攻守外野手", archetype="バランス", player_class="ベテラン型",
             category="架空球団用", nationality="日本", roster_origin="domestic",
             batting_throwing="右投左打", uniform_number="22",
             special_abilities=["内野安打○", "カット打ち", "流し打ち", "粘り打ち"],
             abilities={"走力": app.ability(73), "肩力": app.ability(65),
                        "守備力": app.ability(55), "ミート": app.ability(45),
                        "ranked_specials": {"走塁": "走塁C", "盗塁": "盗塁D", "送球": "送球C"}})
    p.update(kw)
    return p


@pytest.mark.parametrize("kw", [
    {"age":36}, {"npb_years":15}, {"position":"一塁手"}, {"role":"投手"},
    {"category":"ドラフト候補用"}, {"nationality":"米国"}, {"roster_origin":"foreign_import"}
])
def test_excluded(kw):
    assert not fit.eligible(player(**kw))


@pytest.mark.parametrize("age,archetype,before,after,speed,expected", [
    (37,"バランス",40,69,72,57), (40,"バランス",40,69,72,49),
    (40,"俊足",40,71,72,58), (37,"俊足",40,71,72,63),
    (40,"俊足",68,71,79,79), (40,"バランス",64,69,72,69),
    (40,"バランス",28,65,65,45), (40,"バランス",28,65,42,42),
])
def test_release(age,archetype,before,after,speed,expected):
    assert fit.corrected_speed(player(age=age,archetype=archetype),fit.Plan(before,after),speed)==expected


def finalize(p):
    fit.finalize([p], ability_numeric_value=app.ability_numeric_value, ability=app.ability,
                 make_sub_rng=lambda *_:SimpleNamespace(random=lambda:.0),
                 special_count_bounds=lambda *_:(1,8),
                 is_countable_special=app.is_countable_special, shifted_rank=app.shifted_rank,
                 linked_rates=app.fictional_linked_rates, band_rate=app.fictional_band_rate)


def test_only_speed_and_its_rank_and_link():
    p=player(batting_throwing="右投右打")
    token=fit.draws.set({})
    try:
        fit.remember(p,[(35,69)])
        plan=fit.proposal(p)
        plan.speed=73
        plan.ranks=deepcopy(p["abilities"]["ranked_specials"])
        plan.shifts={"走塁":(1,None,.1),"盗塁":(0,None,None)}
        original=deepcopy(p)
        finalize(p)
        expected=deepcopy(original)
        expected["abilities"]["走力"]=app.ability(50)
        expected["abilities"]["ranked_specials"]["走塁"]="走塁D"
        expected["special_abilities"].remove("内野安打○")
        assert p==expected
    finally:fit.draws.reset(token)


def test_preserve_later_rank_and_left_contact_hitter():
    p=player(age=37)
    token=fit.draws.set({})
    try:
        fit.remember(p,[(35,69)])
        plan=fit.proposal(p)
        plan.speed=73
        plan.ranks={"走塁":"走塁B"}
        plan.shifts={"走塁":(1,None,.1)}
        finalize(p)
        assert p["abilities"]["走力"]["value"]==58
        assert p["abilities"]["ranked_specials"]["走塁"]=="走塁C"
        assert "内野安打○" in p["special_abilities"]
    finally:fit.draws.reset(token)


def test_capture_is_scoped_and_observes_first_guard():
    p=player()
    token=fit.draws.set({})
    captured=[]
    ct=fit.guard_capture.set(captured)
    try:
        fit.observe_guard(35,69)
        fit.observe_guard(69,69)
        fit.remember(p,captured)
        assert (fit.proposal(p).before,fit.proposal(p).after)==(35,69)
        assert fit.proposal({**p,"npb_years":20}) is None
        fit.remember(p,[(69,69)])
        assert fit.proposal(p) is None
    finally:
        fit.guard_capture.reset(ct)
        fit.draws.reset(token)
    assert fit.proposal(p) is None
