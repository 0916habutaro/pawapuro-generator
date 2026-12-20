from collections import Counter
from copy import deepcopy

import pytest

import app
from generator.rating import player_rating
from generator.team_low_pitch_command_fit import adjust


def pitcher(seed, control, traits, *, year=6, position="先発", move=7, weakness=""):
    return {"seed":seed,"role":"投手","position":position,"category":"架空球団用",
            "nationality":"日本","roster_origin":"domestic","npb_years":year,"batting_throwing":"右投右打",
            "weakness_profile":weakness,"uniform_number":str(seed),
            "breaking_balls":[{"kind":"breaking","movement":move}],
            "abilities":{"コントロール":app.ability(control), "スタミナ":app.ability(60), "球速":"150 km/h"},
            "special_abilities":list(traits)}


def run(players):
    adjust(players,app.load_master_data().abilities,
           ability_numeric_value=app.ability_numeric_value,primary_total_movement=app.primary_total_movement,
           is_special_allowed_for_player=app.is_special_allowed_for_player,aptitude_keys=app.PITCHER_APTITUDE_KEYS)


def test_low_pitch_moves_without_changing_any_count_or_rating():
    ps=[pitcher(1,55,["低め○","キレ○"]),pitcher(2,74,["打球反応○","球持ち○"])]
    old=deepcopy(ps)
    run(ps)
    assert ps[0]["special_abilities"]==["打球反応○","キレ○"]
    assert ps[1]["special_abilities"]==["低め○","球持ち○"]
    assert [player_rating(p) for p in ps]==[player_rating(p) for p in old]
    assert Counter(x for p in ps for x in p["special_abilities"])==Counter(x for p in old for x in p["special_abilities"])
    assert ps==[p|{"special_abilities":q["special_abilities"]} for p,q in zip(old,ps,strict=True)]


@pytest.mark.parametrize("weak,strong",[
    (pitcher(1,55,["低め○"],position="中継ぎ"),pitcher(2,74,["打球反応○"],position="中継ぎ")),
    (pitcher(1,64,["低め○"]),pitcher(2,71,["打球反応○"])),
    (pitcher(1,54,["低め○"],move=11),pitcher(2,74,["打球反応○"],move=7)),
    (pitcher(1,52,["低め○"],year=2),pitcher(2,80,["打球反応○"],year=13)),
    (pitcher(1,56,["低め○"]),pitcher(2,74,["打球反応○","荒れ球"])),
    (pitcher(1,41,["低め○"]),pitcher(2,74,["牽制○"])),
    (pitcher(1,64,["低め○"]),pitcher(2,80,["打球反応○"],weakness="低制球")),
])
def test_existing_shape_and_relievers_are_protected(weak,strong):
    ps=[deepcopy(weak),deepcopy(strong)]
    run(ps)
    assert ps==[weak,strong]


def test_one_exchange_per_club_and_repeatable_from_same_input():
    fresh=[pitcher(1,52,["低め○"]),pitcher(2,53,["低め○"]),
           pitcher(3,74,["打球反応○"]),pitcher(4,78,["打球反応○"])]
    a,b=deepcopy(fresh),deepcopy(fresh)
    run(a);run(b)
    assert a==b
    assert sum(x!=y for x,y in zip(fresh,a,strict=True))==2

def test_relaxed_exact_boundaries_keep_rosters_and_basic_abilities():
    a = pitcher(1, 67, ["低め○"], year=2, move=9)
    b = pitcher(2, 75, ["打球反応○"], year=12, move=6)
    before = [deepcopy(a), deepcopy(b)]
    run([a, b])
    assert [a, b] == [before[0] | {"special_abilities": ["打球反応○"]},
                     before[1] | {"special_abilities": ["低め○"]}]


def test_only_appropriate_command_trait_can_be_given_to_original_holder():
    a = pitcher(1, 62, ["低め○", "四球"])
    b = pitcher(2, 74, ["内角攻め"])
    before = [deepcopy(a), deepcopy(b)]
    run([a,b])
    assert [a,b] == before


def test_relaxed_rule_still_requires_six_primary_movement():
    a = pitcher(1, 67, ["低め○"], move=5)
    b = pitcher(2, 76, ["打球反応○"], move=5)
    before = [deepcopy(a), deepcopy(b)]
    run([a,b])
    assert [a,b] == before
