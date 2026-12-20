from copy import deepcopy
from types import SimpleNamespace

import pytest

import app
from generator.team_average_hitter_contact_fit import NAME, adjust


def player(meet, specials=(), **extra):
    return {"seed":1, "role":"野手", "category":"架空球団用", "roster_origin":"domestic",
            "nationality":"日本", "npb_years":4, "player_class":"一軍控え級", "position":"外野手",
            "abilities":{"ミート":app.ability(meet)}, "special_abilities":list(specials), **extra}


def run(players, roll=0.01, include_additions=True):
    adjust(players,app.load_master_data().abilities,
           make_sub_rng=lambda _seed,_salt:SimpleNamespace(random=lambda:roll),
           ability_numeric_value=app.ability_numeric_value,special_count_bounds=app.special_count_bounds,
           is_countable_special=app.is_countable_special,is_special_allowed_for_player=app.is_special_allowed_for_player,
           special_rivals=app.fictional_special_rivals,conflicts=app.FICTIONAL_SPECIAL_CONFLICTS,
           include_additions=include_additions)


def test_low_contact_removal_changes_only_the_target_trait():
    p=player(52,[NAME,"初球○"]);before=deepcopy(p)
    run([p])
    assert p==before|{"special_abilities":["初球○"]}


@pytest.mark.parametrize("contact,expected",[(59,[]),(60,[NAME]),(65,[NAME]),(71,[NAME])])
def test_existing_holders_are_preserved_from_contact_60(contact,expected):
    p=player(contact,[NAME]);run([p], roll=1.0);assert p["special_abilities"]==expected


def test_recipient_floor_and_controlled_addition():
    a,b=player(69),player(70)
    run([a,b])
    assert a["special_abilities"]==[] and b["special_abilities"]==[NAME]
    a,b=player(70),player(75)
    run([a,b],roll=0.30)
    assert a["special_abilities"]==[] and b["special_abilities"]==[NAME]
    p=player(75);run([p],include_additions=False)
    assert p["special_abilities"]==[]


@pytest.mark.parametrize("blocker",["パワーヒッター","ラインドライブ","三振"])
def test_incompatible_or_different_batting_profile_stays_unchanged(blocker):
    p=player(74,[blocker]);before=deepcopy(p)
    run([p])
    assert p==before


def test_contact_floor_takes_priority_over_class_count_floor():
    p=player(42,[NAME,"初球○"])
    p["player_class"]="一軍主力級"
    run([p],roll=1.0)
    assert p["special_abilities"]==["初球○"]


def test_count_cap_and_outside_cohort():
    b=player(73,["流し打ち","広角打法","初球○","満塁男","代打○","固め打ち","粘り打ち"])
    c=player(73);c["roster_origin"]="foreign_import"
    d=player(73);d["role"]="投手"
    e=player(81,weakness_profile="低ミート")
    c["nationality"]="米国"
    ps=[b,c,d,e]; before=deepcopy(ps)
    run(ps)
    assert ps==before
