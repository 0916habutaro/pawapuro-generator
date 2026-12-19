from copy import deepcopy
from types import SimpleNamespace

import pytest
from generator import team_veteran_starter_ball_hold as hold


def card(**kw):
    return dict(
        role="投手", category="架空球団用", nationality="日本", roster_origin="domestic",
        position="中継ぎ", npb_years=4, batting_throwing="左投右打", seed=1, starter_aptitude="◎",
        reliever_aptitude="◎", closer_aptitude="△", age=23, entry_route="高卒", player_class="一軍控え級",
        archetype="速球", name="甲野", team_seed=503, roster_index=1, roster_group="domestic",
        roster_year=2026, uniform_number="22", abilities={"コントロール":60},
        breaking_balls=[{"kind":"breaking","movement":4}], special_abilities=["緩急○","逃げ球"],
    ) | kw


def randoms(*draws):
    return lambda *_: SimpleNamespace(random=iter(draws).__next__, choices=lambda *a, **k: [0])


ROWS=[dict(name=n,kind="blue",target_role="投手",group=f"u{i}")
      for i,n in enumerate(("球持ち○","牽制○","打球反応○","キレ○","緩急○","逃げ球"))]


def hold_adjust(p,roll=0,preference=0,reaction_roll=0):
    hold.adjust([p],ROWS,make_sub_rng=randoms(roll,preference,reaction_roll),
                ability_numeric_value=lambda a,k:a.get(k),is_countable_special=lambda _:True)


@pytest.mark.parametrize("hand,control,roll,swap",[
    ("右",54,.60,True),("右",55,.39,False),("右",70,.15,False),
    ("左",70,.30,True),("左",70,.32,False),
])
def test_ball_hold_preserves_blue_total_and_weighs_hand_and_control(hand,control,roll,swap):
    p=card(position="先発",npb_years=11,batting_throwing=hand+"投右打",
           abilities={"コントロール":control},special_abilities=["球持ち○","逃げ球"])
    expected=deepcopy(p)
    if swap:expected["special_abilities"][0]="牽制○"
    hold_adjust(p,roll)
    assert p==expected


def test_ball_hold_skips_duplicates_or_uses_other_replacement():
    p=card(position="先発",npb_years=15,special_abilities=["球持ち○","牽制○"])
    hold_adjust(p)
    assert p["special_abilities"]==["打球反応○","牽制○"]
    q=card(position="先発",npb_years=15,special_abilities=["球持ち○","牽制○","打球反応○"])
    assert_before=deepcopy(q);hold_adjust(q);assert q==assert_before


@pytest.mark.parametrize("control,expected", [(54,"打球反応○"), (55,"牽制○"), (65,"牽制○")])
def test_right_pickoff_preference_is_limited_to_higher_control(control,expected):
    p=card(position="先発",npb_years=13,batting_throwing="右投右打",
           abilities={"コントロール":control},special_abilities=["球持ち○"])
    hold_adjust(p,preference=.85)
    assert p["special_abilities"]==[expected]


@pytest.mark.parametrize("roll,expected", [(.44,"打球反応○"),(.45,"球持ち○")])
def test_left_reaction_can_be_declined_without_redirecting(roll,expected):
    p=card(position="先発",npb_years=13,batting_throwing="左投右打",
           special_abilities=["球持ち○","牽制○"])
    hold_adjust(p,reaction_roll=roll)
    assert p["special_abilities"]==[expected,"牽制○"]


def test_left_reaction_veto_does_not_raise_pickoff():
    p=card(position="先発",npb_years=14,batting_throwing="左投右打",special_abilities=["球持ち○"])
    before=deepcopy(p)
    hold_adjust(p,preference=.8,reaction_roll=.5)
    assert p==before
