from copy import deepcopy

import pytest

import app
from generator import team_crossfire_early_fit as fit, team_pitcher_age_role_fit, team_special_finish_fit, team_starter_rating_shape_fit


@pytest.mark.parametrize("years,speed,result", [(0,144,1), (3,None,1), (1,145,.30), (4,146,.55),
    (11,145,.20), (11,146,.40), (8,145,1), (10,153,1), (1,147,1.60), (3,150,1.80),
    (4,149,2.20), (7,150,2.65), (11,150,1)])
def test_weight(years,speed,result):
    assert fit.weight(years,speed)==result


def starter(speed=150,years=4,specials=(),**extra):
    return {"seed":123,"role":"投手","category":"架空球団用","roster_origin":"domestic","nationality":"日本",
            "position":"先発","starter_aptitude":"◎","handedness":"左投","npb_years":years,"player_class":"一軍主力級",
            "abilities":{"球速":speed},"uniform_number":"18","special_abilities":list(specials),**extra}


@pytest.mark.parametrize("scenario", ["add","remove","changed_speed","changed_role","otherwise_ineligible",
                                      "changed_year","below_floor","existing_change","not_planned","full"])
def test_finalization_only_applies_valid_original_proposal(scenario):
    p=starter()
    proposal=(123,4,2.65,False,True)
    expected=[]
    if scenario=="add":
        expected=[fit.NAME]
    if scenario in ("remove","below_floor"):
        p=starter(145,specials=[fit.NAME,"牽制○","奪三振"] if scenario=="remove" else [fit.NAME,"牽制○"])
        proposal=(123,4,.30,True,False)
        expected=[n for n in p["special_abilities"] if n!=fit.NAME] if scenario=="remove" else p["special_abilities"]
    if scenario=="changed_speed":p["abilities"]["球速"]=146
    if scenario=="changed_role":p.update(starter_aptitude="○",reliever_aptitude="◎")
    if scenario=="otherwise_ineligible":p["handedness"]="右投"
    if scenario=="changed_year":p["npb_years"]=5
    if scenario=="existing_change":p["special_abilities"]=expected=[fit.NAME]
    if scenario=="full":p["special_abilities"]=expected=["牽制○"]*11
    if scenario!="not_planned":p[fit.PROPOSAL]=proposal
    old=deepcopy(p);old.pop(fit.PROPOSAL,None);old["special_abilities"]=expected
    app.finalize_team_crossfire_draw([p],app.load_master_data())
    assert p==old


def test_rebuilt_proposal_replaces_old_and_is_optional():
    p={fit.PROPOSAL: (123,4,2.2,False,True)}
    new={fit.PROPOSAL: (123,5,.3,True,False)}
    fit.copy_proposal(p,new)
    assert p==new
    fit.copy_proposal(p,{})
    assert p=={}


def test_roster_tenure_rebuild_has_no_side_effect(monkeypatch):
    master=app.load_master_data()
    # 最終段の投手と特能の仕上げは特能の数・査定を見て動くので、比べるときは前後とも止める
    for stage in (team_pitcher_age_role_fit, team_starter_rating_shape_fit, team_special_finish_fit):
        monkeypatch.setattr(stage, "adjust", lambda *a, **k: None)
    corrected=app.generate_team(20388011,master=master)
    monkeypatch.setattr(fit,"weight",lambda *_:1.0)
    baseline=app.generate_team(20388011,master=master)
    assert corrected.keys()==baseline.keys()
    assert [corrected[k] for k in corrected if k not in {"players","elapsed_seconds"}]==[baseline[k] for k in baseline if k not in {"players","elapsed_seconds"}]
    for x,y in zip(corrected["players"],baseline["players"],strict=True):
        assert fit.PROPOSAL not in x
        assert {**x,"special_abilities":[n for n in x["special_abilities"] if n!=fit.NAME]}=={
            **y,"special_abilities":[n for n in y["special_abilities"] if n!=fit.NAME]}


@pytest.mark.parametrize("w,roll,expected", [(.3,.9,True),(1,.01,False),(2.2,.399,True),(2.2,.4,False)])
def test_positive_weight_is_mixed_with_original(w,roll,expected):
    from types import SimpleNamespace
    assert fit.use_weighted_draw(123,w,lambda *_:SimpleNamespace(random=lambda:roll)) is expected


@pytest.mark.parametrize(("speed", "years", "has_provenance", "extra_count", "same_seed", "expected_drop"), [
    (146,11,True,2,True,True), (147,11,True,2,True,False), (146,10,True,2,True,False),
    (146,11,False,2,True,False), (146,11,True,1,True,False), (146,11,True,2,False,False),
])
def test_only_veteran_slow_blue_profile_gain_is_skipped(speed, years, has_provenance, extra_count, same_seed, expected_drop):
    extras = ["牽制○", "奪三振"][:extra_count]
    p = starter(speed, years, specials=[fit.NAME, *extras])
    if has_provenance:
        p[fit.LATE_GAIN] = (123 if same_seed else 124, years)
    app.finalize_team_crossfire_draw([p], app.load_master_data())
    assert p["special_abilities"] == (extras if expected_drop else [fit.NAME, *extras])
    assert fit.LATE_GAIN not in p
    assert p["uniform_number"] == "18"


def test_late_provenance_follows_tenure_rebuild():
    p = {fit.LATE_GAIN: (123, 11)}
    fit.copy_proposal(p, {fit.LATE_GAIN: (123, 12)})
    assert p == {fit.LATE_GAIN: (123, 12)}
    fit.copy_proposal(p, {})
    assert not p
