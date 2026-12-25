"""Young blue-count adjustment: scope, suitability, bounds and isolation."""
import copy

import pytest
import app
from generator import team_blue_young_fit as fit
from generator.team_analysis import special_color


class Draw:
    def random(self):
        return 0.0

    def choices(self, values, weights):
        return [values[max(range(len(values)), key=lambda i: weights[i])]]


@pytest.fixture(scope="module")
def master():
    return app.load_master_data()


def card(pos, years, names=(), *, hand="右投右打", route="大卒", contact=42, power=51, run=71,
         control=46, stamina=50, speed=149, cls="一軍控え級", foreign=False):
    role = "投手" if pos in ("先発", "中継ぎ", "抑え") else "野手"
    return {
        "seed": 1, "name": "test", "position": pos, "role": role, "entry_route": route,
        "category": "助っ人外国人用" if foreign else "架空球団用",
        "roster_origin": "foreign_import" if foreign else "domestic",
        "nationality": "アメリカ" if foreign else "日本", "npb_years": years,
        "pro_years": years, "age": 24, "uniform_number": "55", "player_class": cls,
        "batting_throwing": hand, "starter_aptitude": "◎" if pos == "先発" else "-",
        "reliever_aptitude": "-", "closer_aptitude": "-", "sub_positions": [],
        "special_abilities": list(names),
        "abilities": {**{k: app.ability(v) for k, v in
                        {"ミート": contact, "パワー": power, "走力": run, "守備力": 60,
                         "コントロール": control, "スタミナ": stamina}.items()},
                      "球速": speed, "弾道": 2, "ranked_specials": {"回復": "回復D"}},
        "breaking_balls": [{"kind": "breaking", "name": "スライダー", "movement": 3},
                           {"kind": "breaking", "name": "フォーク", "movement": 2}],
    }


def apply(players, master):
    fit.adjust(players, master.abilities, make_sub_rng=lambda *_: Draw(),
               ability_numeric_value=app.ability_numeric_value, pitch_movement=app.pitch_movement,
               special_count_bounds=app.special_count_bounds, is_countable_special=app.is_countable_special,
               is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals, conflicts=app.FICTIONAL_SPECIAL_CONFLICTS,
               aptitude_keys=app.PITCHER_APTITUDE_KEYS)


def unchanged_except_blue(before, after):
    assert {k: v for k, v in before.items() if k != "special_abilities"} == {
        k: v for k, v in after.items() if k != "special_abilities"}
    diff = set(before["special_abilities"]) ^ set(after["special_abilities"])
    assert all(special_color(t) == "n_blue" for t in diff)
    assert not diff & fit.PRESENCE
    assert not app.special_constraint_violations(after)


def test_young_right_starter_can_gain_a_suitable_trait(master):
    a = card("先発", 2, ["四球"])
    before = copy.deepcopy(a)
    apply([a], master)
    assert "リリース○" in a["special_abilities"]
    assert "四球" in a["special_abilities"]
    assert "回またぎ○" not in a["special_abilities"]
    unchanged_except_blue(before, a)


def test_low_count_young_shortstop(master):
    a = card("遊撃手", 3, [])
    before = copy.deepcopy(a)
    apply([a], master)
    assert len(a["special_abilities"]) == 1
    unchanged_except_blue(before, a)


@pytest.mark.parametrize("route", ["大卒", "高卒"])
def test_second_baseman_targets_three_not_high_tail(master, route):
    a = card("二塁手", 5, ["流し打ち", "満塁男"], route=route)
    before = copy.deepcopy(a)
    apply([a], master)
    assert len(a["special_abilities"]) == 3
    unchanged_except_blue(before, a)


def test_bad_skill_is_not_granted_arbitrarily(master):
    a = card("先発", 2, ["四球"], speed=141, control=25, stamina=35)
    b = card("遊撃手", 3, [], contact=24, power=30, run=40)
    before = copy.deepcopy([a,b])
    apply([a,b], master)
    assert [a,b] == before


@pytest.mark.parametrize("pos,years,hand,route,foreign", [
    ("先発", 2, "左投左打", "大卒", False), ("先発", 1, "右投右打", "大卒", False),
    ("先発", 4, "右投右打", "大卒", False), ("遊撃手", 4, "右投右打", "高卒", False),
    ("二塁手", 7, "右投右打", "大卒", False), ("二塁手", 5, "右投右打", "社会人", False),
    ("遊撃手", 2, "右投右打", "大卒", True)])
def test_other_groups_untouched(master, pos, years, hand, route, foreign):
    a = card(pos,years,[],hand=hand,route=route,foreign=foreign)
    before = copy.deepcopy(a)
    apply([a], master)
    assert a == before


def test_total_count_upper_bound_not_changed(master):
    a = card("二塁手", 5, ["流し打ち", "満塁男", "三振", "併殺", "エラー"], cls="二軍級")
    before = copy.deepcopy(a)
    apply([a], master)
    assert a == before


def test_preserve_same_club_shortstop_high_tail_limit(master):
    a = card("遊撃手", 3, ["固め打ち", "バント○", "満塁男", "サヨナラ男"],
             contact=51, hand="右投左打", route="大卒")
    others = [card("遊撃手", 9, ["固め打ち", "バント○", "満塁男", "サヨナラ男", "流し打ち"])
              for _ in range(2)]
    before = copy.deepcopy([a, *others])
    apply([a, *others], master)
    assert [a, *others] == before
