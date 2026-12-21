from collections import Counter
from copy import deepcopy
import random

from generator.team_underhand_form_fit import (
    FORM_FIELDS, MAX_RIGHT_REPLACEMENT_SPEED, MAX_SPEED, UNDERHAND, adjust, compatibility,
)

OVER = "オーバースロー"
THREE = "スリークォーター"
SIDE = "サイドスロー"


def card(seed, speed, hand, main_role, form, number=7, generic=1, **extra):
    return dict(seed=seed, role="投手", category="架空球団用", roster_origin="domestic", nationality="日本",
                batting_throwing=hand + "投右打", primary_role=main_role, abilities={"球速": speed}, uniform_number=str(seed),
                npb_years=3, pitching_form_type=form, pitching_form_number=number, pitching_form_is_generic=generic) | extra


def run(players):
    adjust(players, ability_numeric_value=dict.get, team_pitcher_role=lambda p: p["primary_role"],
           make_sub_rng=lambda seed, ns: random.Random(f"{seed}:{ns}"),
           set_pitcher_speed=lambda a, v: a.update({"球速": v}))


def forms(p):
    return tuple(p[k] for k in FORM_FIELDS)


def test_compatibility_is_soft_and_prefers_slower_right_starters():
    assert 0 < compatibility(162, "左", "中継ぎ") < compatibility(152, "左", "中継ぎ")
    assert compatibility(152, "左", "中継ぎ") < compatibility(152, "右", "中継ぎ")
    assert compatibility(152, "右", "中継ぎ") < compatibility(152, "右", "先発")
    assert compatibility(152, "右", "先発") < compatibility(143, "右", "先発")


def test_slow_reliever_is_closer_to_the_same_speed_starter():
    relative = lambda speed: compatibility(speed, "右", "中継ぎ") / compatibility(speed, "右", "先発")
    assert 0 < relative(155) < relative(145) < relative(138) < 1


def test_exchange_preserves_entire_forms_and_changes_nothing_else():
    players = [
        card(1, 159, "左", "中継ぎ", UNDERHAND, 39, 0),
        card(2, 137, "右", "先発", OVER, 6),
        card(3, 136, "右", "先発", SIDE, 13),
        card(4, 133, "右", "先発", THREE, roster_origin="foreign"),
        card(5, 132, "右", "先発", THREE, sub_positions=[{"position": "外野"}]),
        card(6, 133, "右", "先発", THREE, category="ドラフト候補"),
        card(7, 133, "右", "先発", THREE, role="野手"),
    ]
    original = deepcopy(players)
    run(players)
    assert forms(players[0]) == forms(original[1])
    assert forms(players[1]) == forms(original[0])
    assert players[2:] == original[2:]
    assert Counter(map(forms, players)) == Counter(map(forms, original))
    for new, old in zip(players, original):
        assert {k: v for k, v in new.items() if k not in FORM_FIELDS} == {
            k: v for k, v in old.items() if k not in FORM_FIELDS}
    repeat = deepcopy(original)
    run(repeat)
    assert repeat == players


def test_no_creation_or_forced_exchange_when_no_better_candidate():
    p = [card(1, MAX_SPEED, "右", "先発", UNDERHAND),
         card(2, 152, "右", "中継ぎ", THREE)]
    before = deepcopy(p)
    run(p)
    assert before == p
    p = [card(1, 136, "右", "先発", OVER)]
    before = deepcopy(p)
    run(p)
    assert before == p


def test_two_submarine_slots_cannot_reuse_one_player():
    players = [card(1, 155, "左", "中継ぎ", UNDERHAND, 6),
               card(2, 154, "左", "中継ぎ", UNDERHAND, 14),
               card(3, 136, "右", "先発", THREE)]
    before = deepcopy(players)
    run(players)
    assert forms(players[2]) == forms(before[0])
    assert forms(players[1]) == forms(before[1])
    assert 138 <= players[1]["abilities"]["球速"] <= MAX_SPEED
    assert Counter(map(forms, players)) == Counter(map(forms, before))


def test_natural_left_candidate_remains_if_no_nearby_right_candidate():
    p = [card(11, MAX_RIGHT_REPLACEMENT_SPEED + 1, "右", "先発", UNDERHAND),
         card(12, MAX_SPEED, "左", "中継ぎ", THREE),
         card(13, MAX_RIGHT_REPLACEMENT_SPEED + 1, "右", "先発", OVER)]
    b = deepcopy(p)
    run(p)
    assert forms(p[1]) == forms(b[0])
    assert [x["abilities"] for x in p] == [x["abilities"] for x in b]


def test_only_over_limit_submarine_receives_a_speed_edit_when_no_exchange_is_possible():
    p = [card(21, 152, "右", "先発", UNDERHAND),
         card(22, 135, "右", "中継ぎ", SIDE),
         card(23, 152, "右", "先発", UNDERHAND, roster_origin="foreign")]
    p[0]["abilities"].update({"スタミナ": 65, "コントロール": 51})
    p[0]["special_abilities"] = ["キレ○"]
    p[0]["breaking_balls"] = [{"name": "スライダー", "movement": 4}]
    b = deepcopy(p)
    run(p)
    assert p[1:] == b[1:]
    assert 138 <= p[0]["abilities"]["球速"] <= MAX_SPEED
    p[0]["abilities"]["球速"] = 152
    assert p == b


def test_natural_right_candidate_has_priority_over_natural_left_without_speed_change():
    p = [card(31, 153, "右", "中継ぎ", UNDERHAND),
         card(32, 136, "左", "先発", THREE),
         card(33, 142, "右", "中継ぎ", OVER)]
    before = deepcopy(p)
    run(p)
    assert forms(p[2]) == forms(before[0])
    assert [x["abilities"] for x in p] == [x["abilities"] for x in before]


def test_fallback_prefers_nearby_right_candidate_without_eliminating_left_form():
    p = [card(41, 155, "左", "中継ぎ", UNDERHAND),
         card(42, 143, "左", "先発", THREE),
         card(43, 146, "右", "中継ぎ", OVER)]
    before = deepcopy(p)
    run(p)
    assert forms(p[2]) == forms(before[0])
    assert p[1] == before[1]
    assert 138 <= p[2]["abilities"]["球速"] <= MAX_SPEED



def test_reassigns_existing_low_speed_left_only_to_nearby_right_and_caps_the_recipient():
    p = [card(51, 139, "左", "先発", UNDERHAND),
         card(52, MAX_RIGHT_REPLACEMENT_SPEED, "右", "中継ぎ", OVER)]
    before = deepcopy(p)
    run(p)
    assert forms(p[0]) == forms(before[1])
    assert forms(p[1]) == forms(before[0])
    assert p[0]["abilities"] == before[0]["abilities"]
    assert 138 <= p[1]["abilities"]["球速"] <= MAX_SPEED


def test_reassigned_left_reliever_that_would_have_been_capped_keeps_its_speed():
    p = [card(61, 143, "左", "中継ぎ", UNDERHAND),
         card(62, MAX_RIGHT_REPLACEMENT_SPEED, "右", "先発", THREE)]
    run(p)
    assert p[0]["abilities"]["球速"] == 143
    assert forms(p[1])[0] == UNDERHAND
    assert p[1]["abilities"]["球速"] <= MAX_SPEED


def test_no_second_right_pitcher_means_other_left_slot_is_preserved():
    p = [card(71, 140, "左", "先発", UNDERHAND, 9),
         card(72, 141, "左", "中継ぎ", UNDERHAND, 10),
         card(73, 141, "右", "先発", OVER),
         card(74, MAX_RIGHT_REPLACEMENT_SPEED + 1, "右", "先発", THREE)]
    before = deepcopy(p)
    run(p)
    assert Counter(map(forms, p)) == Counter(map(forms, before))
    assert forms(p[2])[0] == UNDERHAND
    assert sum(forms(x)[0] == UNDERHAND and x["batting_throwing"].startswith("左") for x in p) == 1
    assert [x["abilities"] for x in p] == [x["abilities"] for x in before]


def test_provisional_left_recipient_keeps_original_non_submarine_form():
    p = [card(81, 155, "右", "先発", UNDERHAND, 9),
         card(82, 140, "左", "中継ぎ", OVER, 10),
         card(83, 146, "右", "先発", THREE, 11)]
    before = deepcopy(p)
    run(p)
    assert p[1] == before[1]
    assert forms(p[0]) == forms(before[2])
    assert forms(p[2]) == forms(before[0])
    assert p[2]["abilities"]["球速"] <= MAX_SPEED
