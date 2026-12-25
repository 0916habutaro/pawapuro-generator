"""Regression tests for isolated team blue-trait tail adjustments."""
import copy

import pytest

import app
from generator import team_blue_count_fit as fit
from generator.team_analysis import special_color


class Draw:
    def random(self):
        return 0.0

    def choices(self, values, weights):
        return [values[max(range(len(values)), key=lambda i: weights[i])]]


@pytest.fixture(scope="module")
def master():
    return app.load_master_data()


def apply(players, master):
    fit.adjust(
        players, master.abilities, make_sub_rng=lambda *_: Draw(),
        ability_numeric_value=app.ability_numeric_value, pitch_movement=app.pitch_movement,
        special_count_bounds=app.special_count_bounds, is_countable_special=app.is_countable_special,
        is_special_allowed_for_player=app.is_special_allowed_for_player,
        special_rivals=app.fictional_special_rivals, domestic_conflicts=app.FICTIONAL_SPECIAL_CONFLICTS,
        foreign_pitcher_conflicts=app.FOREIGN_PITCHER_SPECIAL_CONFLICTS,
        foreign_fielder_conflicts=app.FOREIGN_FIELDER_SPECIAL_CONFLICTS,
        aptitude_keys=app.PITCHER_APTITUDE_KEYS,
    )


def card(pos, years, names, *, seed=1, foreign=False, contact=55, power=75, run=77,
         arm=82, control=60, stamina=65, speed=152, cls=None):
    role = "投手" if pos in ("先発", "中継ぎ", "抑え") else "野手"
    return {
        "seed": seed, "name": "test", "role": role, "position": pos,
        "category": "助っ人外国人用" if foreign else "架空球団用",
        "roster_origin": "foreign_import" if foreign else "domestic",
        "nationality": "アメリカ" if foreign else "日本", "npb_years": years,
        "age": 30, "pro_years": years, "uniform_number": "31", "batting_throwing": "右投左打",
        "player_class": cls or ("主力期待級" if foreign else "一軍主力級"),
        "sub_positions": [], "starter_aptitude": "◎" if pos == "先発" else "-",
        "reliever_aptitude": "◎" if pos == "中継ぎ" else "-",
        "special_abilities": list(names),
        "abilities": {**{k: app.ability(v) for k, v in
                        {"ミート": contact, "パワー": power, "走力": run, "肩力": arm,
                         "守備力": 70, "捕球": 50, "コントロール": control, "スタミナ": stamina}.items()},
                      "球速": speed, "弾道": 3, "ranked_specials": {"回復": "回復C"}},
        "breaking_balls": [{"kind": "breaking", "name": "スライダー", "movement": 4},
                           {"kind": "breaking", "name": "フォーク", "movement": 3}],
    }


def blue(p):
    return sum(special_color(n) == "n_blue" for n in p["special_abilities"])


def invariant(b, a):
    assert {k: v for k, v in b.items() if k != "special_abilities"} == {
        k: v for k, v in a.items() if k != "special_abilities"}
    old, new = set(b["special_abilities"]), set(a["special_abilities"])
    assert all(special_color(n) == "n_blue" for n in old ^ new)
    assert not ((old ^ new) & fit.PRESENCE)
    assert not app.special_constraint_violations(a)


@pytest.mark.parametrize("pos,years", [("遊撃手", 5), ("外野手", 12), ("先発", 9), ("中継ぎ", 6)])
def test_adds_only_targeted_blue_traits(master, pos, years):
    names = ["球速安定", "リリース○"] if pos in ("先発", "中継ぎ") else ["サヨナラ男", "満塁男"]
    a = card(pos, years, names)
    b = copy.deepcopy(a)
    apply([a], master)
    assert blue(a) > blue(b)
    assert blue(a) <= blue(b) + 2
    invariant(b, a)


def test_no_new_high_outfielder_tail(master):
    a = card("外野手", 12, ["サヨナラ男", "満塁男", "バント○", "カット打ち", "流し打ち", "内野安打○", "初球○"])
    before = copy.deepcopy(a)
    apply([a], master)
    assert a == before


def test_same_club_no_new_three_high_shortstops(master):
    a = card("遊撃手", 5, ["サヨナラ男", "満塁男", "バント○", "決勝打"], seed=1)
    others = [card("遊撃手", 9, ["サヨナラ男", "満塁男", "バント○", "流し打ち", "初球○"], seed=s) for s in (2, 3)]
    before = copy.deepcopy([a, *others])
    apply([a, *others], master)
    assert [a, *others] == before


def test_veteran_relief_removes_marginal_not_presence(master):
    a = card("中継ぎ", 12, ["球持ち○", "回またぎ○", "リリース○", "球速安定", "牽制○", "投手存在感", "四球"],
             control=47, stamina=46)
    before = copy.deepcopy(a)
    apply([a], master)
    assert blue(a) < blue(before)
    assert "投手存在感" in a["special_abilities"]
    assert "四球" in a["special_abilities"]
    invariant(before, a)


def test_foreign_experienced_corner_and_weak_shortstop(master):
    a = card("一塁手", 3, ["満塁男", "固め打ち", "広角打法"], foreign=True)
    b = card("遊撃手", 3, ["固め打ち", "サヨナラ男", "三振", "積極打法"], foreign=True,
             contact=38, power=60, cls="レギュラー競争級", seed=2)
    before = copy.deepcopy([a, b])
    apply([a, b], master)
    assert blue(a) > blue(before[0])
    assert blue(b) < blue(before[1])
    invariant(before[0], a)
    invariant(before[1], b)


def test_bounds_conflicts_and_non_target(master):
    a = card("先発", 9, ["抜け球", "球速安定"], control=60)
    b = card("遊撃手", 5, ["サヨナラ男", "満塁男", "三振", "併殺", "積極打法", "流し打ち"],
             cls="二軍級", seed=2)
    c = card("二塁手", 5, ["固め打ち"], seed=3)
    d = card("先発", 9, ["球速安定"], foreign=True, seed=4)
    before = copy.deepcopy([a,b,c,d])
    apply([a,b,c,d], master)
    assert "球持ち○" not in a["special_abilities"]
    assert "キレ○" not in a["special_abilities"]
    assert [b,c,d] == before[1:]
    invariant(before[0], a)


def test_individual_and_legacy_category_untouched(master):
    a = card("遊撃手", 5, ["固め打ち"])
    a["category"] = "ドラフト候補用"
    before = copy.deepcopy(a)
    apply([a], master)
    assert a == before
