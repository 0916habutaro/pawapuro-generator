from copy import deepcopy

import app
from generator.team_left_three_quarter_fit import OVERHAND, THREE_QUARTER, adjust
from generator.team_underhand_form_fit import FORM_FIELDS


def card(seed, form=OVERHAND, hand="左", main="先発", **changes):
    return dict(seed=seed, role="投手", category="架空球団用", batting_throwing=hand+"投右打",
                roster_origin="domestic", nationality="日本", main=main, pitching_form_type=form,
                pitching_form_number=2, pitching_form_is_generic=1, uniform_number=str(seed),
                abilities={"球速": 149}, special_abilities=["キレ○"]) | changes


def apply(players, roll):
    class Rng:
        def random(self):
            return roll

    names = []
    def rng(seed, namespace):
        names.append((seed, namespace))
        return Rng()

    adjust(players, team_pitcher_role=lambda p: p["main"], make_sub_rng=rng,
           draw_three_quarter=lambda r: (THREE_QUARTER, 50, 0))
    return names


def test_only_normal_domestic_left_overhand_pitchers_change():
    players = [card(1), card(2, main="中継ぎ"), card(3, main="抑え"), card(4, hand="右"),
               card(5, "サイドスロー"), card(6, "アンダースロー"), card(7, THREE_QUARTER),
               card(8, roster_origin="foreign"), card(9, sub_positions=["外野"]),
               card(10, category="ドラフト候補用"), card(11, role="野手"), card(12, main="その他")]
    before = deepcopy(players)
    names = apply(players, 0.0)
    assert names == [(i, "team_left_three_quarter_form_v1") for i in (1, 2, 3)]
    assert players[3:] == before[3:]
    for a, b in zip(players[:3], before[:3], strict=True):
        assert tuple(a[key] for key in FORM_FIELDS) == (THREE_QUARTER, 50, 0)
        assert {k: v for k, v in a.items() if k not in FORM_FIELDS} == {
            k: v for k, v in b.items() if k not in FORM_FIELDS}


def test_relief_more_likely_than_starters_but_neither_is_forced():
    players = [card(1), card(2, main="中継ぎ"), card(3, main="抑え")]
    apply(players, 0.24)
    assert [p["pitching_form_type"] for p in players] == [OVERHAND, THREE_QUARTER, THREE_QUARTER]
    players = [card(1), card(2, main="中継ぎ"), card(3, main="抑え")]
    apply(players, 0.99)
    assert all(p["pitching_form_type"] == OVERHAND for p in players)


def test_actual_application_draws_valid_three_quarter_forms():
    import random
    limit, generic_limit = app.PITCHING_FORM_RANGES[THREE_QUARTER]
    for i in range(100):
        form, number, generic = app.draw_team_three_quarter_form(random.Random(i))
        assert form == THREE_QUARTER and 1 <= number <= limit
        assert generic == int(number <= generic_limit)
