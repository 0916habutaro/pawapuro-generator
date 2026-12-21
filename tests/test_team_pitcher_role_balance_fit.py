from copy import deepcopy
from random import Random

import pytest

import app
from generator import team_pitcher_role_balance_fit as fit


class Pick(Random):
    def random(self):
        return .01

    def choice(self, seq):
        return seq[0]


def pitch(name, movement):
    return app.make_breaking_ball(name, movement, False, 1)


def player(year=2, position="先発", hand="左", **updates):
    return {"seed": 42, "role": "投手", "category": "架空球団用", "nationality": "日本",
            "roster_origin": "domestic", "npb_years": year, "age": 25,
            "position": position, "batting_throwing": hand + "投右打",
            "uniform_number": "18", "special_abilities": ["キレ○"],
            "abilities": {"球速": 151, "コントロール": 54, "スタミナ": 60, "ranked_specials": {"ノビ": "ノビD"}},
            "breaking_balls": [pitch("スライダー",2), pitch("フォーク",2)], **updates}


def adjust(p):
    fit.adjust([p], ability=int, ability_numeric_value=dict.get, make_sub_rng=lambda *_: Pick(),
               team_pitcher_role=lambda p:p["position"], primary_breaking_balls=app.primary_breaking_balls,
               pitch_movement=app.pitch_movement, breaking_by_name=app.BREAKING_BY_NAME,
               third_options=lambda p, used:[([("カーブ",1)],1)] if "2" not in used else [],
               make_breaking_ball=app.make_breaking_ball)


@pytest.mark.parametrize(("year","start","expected"),[
    (1,44,41),(3,43,43),(4,60,60),(8,74,78),(10,75,75),(11,72,75),(15,73,73),(16,60,60),
])
def test_right_starter_stamina_keeps_other_values(year,start,expected):
    p=player(year,hand="右")
    p["abilities"]["スタミナ"]=start
    old=deepcopy(p);old["abilities"]["スタミナ"]=expected
    adjust(p)
    assert p==old


@pytest.mark.parametrize(("year","role","hand","age","change"),[
    (1,"先発","左",20,True),(1,"先発","左",19,False),(3,"先発","右",24,False),
    (4,"中継ぎ","左",25,True),(7,"抑え","右",27,True),(8,"中継ぎ","右",29,False),
])
def test_weak_peak_limits(year,role,hand,age,change):
    p=player(year,role,hand,age=age)
    p["abilities"]["スタミナ"]=43  # isolate the pitch adjustment
    old=deepcopy(p)
    if change:
        old["breaking_balls"][0].update(movement=3,level=3)
        if role != "先発":
            old["breaking_balls"][1].update(movement=1,level=1)
    adjust(p)
    assert p==old


@pytest.mark.parametrize(("speed","rank","expected"),[(150,"D","C"),(149,"D","D"),(150,"E","E"),(150,"C","C")])
def test_only_d_promoted_for_young_left_relief(speed,rank,expected):
    p=player(3,"中継ぎ","左")
    p["abilities"]["球速"]=speed;p["abilities"]["ranked_specials"]["ノビ"]="ノビ"+rank
    old=deepcopy(p);old["abilities"]["ranked_specials"]["ノビ"]="ノビ"+expected
    adjust(p);assert p==old


@pytest.mark.parametrize(("first","second","extra","change"),[(4,4,False,True),(5,4,False,False),(4,4,True,False)])
def test_third_pitch_never_removes_existing_repertoire(first,second,extra,change):
    p=player(12,"中継ぎ","右")
    p["breaking_balls"]=[pitch("スライダー",first),pitch("フォーク",second)]
    if extra:p["breaking_balls"].append(app.make_breaking_ball("Hスライダー",1,True,2))
    old=deepcopy(p)
    if change:
        old["breaking_balls"][0].update(movement=3,level=3)
        old["breaking_balls"].append(pitch("カーブ",1))
    adjust(p);assert p==old


@pytest.mark.parametrize("overrides",[{"nationality":"米国"},{"category":"ドラフト候補用"},{"sub_positions":[{"position":"外野手","aptitude":"○"}]}])
def test_unrelated_profiles_not_modified(overrides):
    p=player(**overrides);old=deepcopy(p);adjust(p);assert p==old

def test_primary_donor_protects_the_existing_second_pitch():
    p=player(6,"中継ぎ","右")
    p["breaking_balls"] += [
        app.make_breaking_ball("Hスライダー",2,True,2),
        app.make_breaking_ball("SFF",2,True,2),
    ]
    old=deepcopy(p)
    adjust(p)
    assert p==old
