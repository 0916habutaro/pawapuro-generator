from collections import Counter
from copy import deepcopy

from generator.team_sidearm_form_fit import FORM_FIELDS, SIDEARM, adjust, relief_speed_weight
from generator.team_underhand_form_fit import UNDERHAND


OVER = "オーバースロー"
THREE = "スリークォーター"


def card(seed, hand, main_role, form, speed, **kw):
    return dict(seed=seed, role="投手", category="架空球団用", roster_origin="domestic",
                nationality="日本", batting_throwing=hand + "投右打", main_role=main_role,
                abilities={"球速": speed}, special_abilities=["奪三振"], uniform_number=str(seed),
                pitching_form_type=form, pitching_form_number=seed, pitching_form_is_generic=int(seed < 20)) | kw


def forms(p):
    return tuple(p[k] for k in FORM_FIELDS)


def run(players, roll=0):
    class Rng:
        def random(self):
            return roll

        def choices(self, seq, *, weights, k):
            return [seq[max(range(len(weights)), key=weights.__getitem__)]]

    adjust(players, pitcher_speed_value=lambda a: a.get("球速"), team_pitcher_role=lambda p: p["main_role"],
           make_sub_rng=lambda seed, namespace: Rng())


def test_selects_comparable_same_hand_relief_and_moves_complete_form():
    players = [card(80, "左", "先発", SIDEARM, 152),
               card(2, "右", "中継ぎ", OVER, 145),
               card(3, "左", "中継ぎ", THREE, 152),
               card(4, "左", "抑え", OVER, 145),
               card(5, "左", "中継ぎ", UNDERHAND, 140),
               card(6, "左", "中継ぎ", OVER, 145, roster_origin="foreign"),
               card(7, "左", "中継ぎ", OVER, 145, sub_positions=[{"position": "外野"}])]
    before = deepcopy(players)
    run(players)
    assert forms(players[0]) == forms(before[3])
    assert forms(players[3]) == forms(before[0])
    assert players[1:3] == before[1:3] and players[4:] == before[4:]
    assert Counter(map(forms, players)) == Counter(map(forms, before))
    for p, q in zip(players, before, strict=True):
        assert {k: v for k, v in p.items() if k not in FORM_FIELDS} == {
            k: v for k, v in q.items() if k not in FORM_FIELDS}


def test_at_most_one_transfer_per_hand():
    p = [card(1, "右", "先発", SIDEARM, 154), card(2, "右", "先発", SIDEARM, 153),
         card(3, "右", "中継ぎ", OVER, 151), card(4, "右", "中継ぎ", THREE, 152),
         card(5, "左", "先発", SIDEARM, 147), card(6, "左", "中継ぎ", THREE, 145)]
    run(p)
    assert p[0]["pitching_form_type"] == OVER
    assert p[1]["pitching_form_type"] == SIDEARM
    assert p[2]["pitching_form_type"] == SIDEARM
    assert p[3]["pitching_form_type"] == THREE
    assert p[5]["pitching_form_type"] == SIDEARM


def test_does_not_force_transfer_or_create_sidearm_slots():
    p = [card(1, "右", "先発", SIDEARM, 154), card(2, "右", "中継ぎ", OVER, 150),
         card(3, "左", "中継ぎ", OVER, 144)]
    b = deepcopy(p)
    run(p, roll=0.99)
    assert p == b
    run(p[1:])
    assert p == b
    run([p[0], p[2]])
    assert p == b


def test_strength_and_speed_preferences_preserve_pitcher_variety():
    assert relief_speed_weight(145, "左") > relief_speed_weight(151, "左") > 0
    assert relief_speed_weight(151, "右") > relief_speed_weight(145, "右") > 0


def test_direct_conversion_changes_only_a_remaining_right_starter_once():
    from generator.team_sidearm_form_fit import convert_right_starters

    class Rng:
        def random(self):
            return 0.20

    p = [card(1, "左", "先発", SIDEARM, 154), card(2, "右", "中継ぎ", SIDEARM, 154),
         card(3, "右", "先発", UNDERHAND, 141), card(4, "右", "先発", SIDEARM, 149),
         card(5, "右", "先発", SIDEARM, 154, roster_origin="foreign"),
         card(6, "右", "先発", SIDEARM, 154, sub_positions=[{"position": "外野"}]),
         card(7, "右", "先発", SIDEARM, 153), card(8, "右", "先発", SIDEARM, 151)]
    before = deepcopy(p)
    convert_right_starters(p, pitcher_speed_value=lambda a: a.get("球速"),
                           team_pitcher_role=lambda q: q["main_role"],
                           make_sub_rng=lambda seed, namespace: Rng(),
                           draw_overhand=lambda rng: (OVER, 191, 0))
    assert [i for i, (a, b) in enumerate(zip(before, p, strict=True)) if a != b] == [6]
    assert forms(p[6]) == (OVER, 191, 0)
    assert {k: v for k, v in p[6].items() if k not in FORM_FIELDS} == {
        k: v for k, v in before[6].items() if k not in FORM_FIELDS}


def test_direct_conversion_draws_valid_overhand_form_tuples():
    import random

    from app import PITCHING_FORM_RANGES, draw_team_overhand_form

    seen = set()
    limit, generic_limit = PITCHING_FORM_RANGES[OVER]
    for seed in range(100):
        form, number, generic = draw_team_overhand_form(random.Random(seed))
        assert form == OVER
        assert 1 <= number <= limit
        assert generic in (0, 1)
        assert (number <= generic_limit) == bool(generic)
        seen.add(generic)
    assert seen == {0, 1}
