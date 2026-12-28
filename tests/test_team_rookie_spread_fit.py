"""1年目・若手の仕上げ（洗い出し結果_2026-12-27_改修指示.md PR 5）のテスト。"""
import copy
from collections import Counter

import pytest

import app
from generator import team_rookie_spread_fit as fit

MASTER = app.load_master_data()
KINDS = {row["name"]: row["kind"] for row in MASTER.abilities}


def ball(name, movement, second=False):
    row = app.BREAKING_BY_NAME[name]
    return {"name": name, "direction_code": str(row["direction_code"]), "movement": movement, "level": movement,
            "is_second_pitch": second, "slot": 2 if second else 1, "kind": "breaking"}


def pitcher(seed=1, movements=(3, 3, 2), **extra):
    p = dict(role="投手", position="先発", category="架空球団用", roster_origin="domestic", nationality="日本", seed=seed, age=22,
             npb_years=1, entry_route="大卒", player_class="一軍控え級", special_abilities=["四球", "速球中心", "テンポ○"],
             breaking_balls=[ball(name, m) for name, m in zip(("スライダー", "カーブ", "フォーク"), movements)],
             abilities={"球速": "148 km/h", "コントロール": app.ability(45), "スタミナ": app.ability(50), "ranked_specials": {}})
    p.update(extra)
    return p


def fielder(seed=1, **extra):
    p = dict(role="野手", position="外野手", category="架空球団用", roster_origin="domestic", nationality="日本", seed=seed, age=22,
             npb_years=1, entry_route="大卒", player_class="一軍控え級", special_abilities=["三振", "エラー", "積極打法", "チャンスメーカー"],
             abilities={key: app.ability(50) for key in ("ミート", "パワー", "走力", "肩力", "守備力", "捕球")} | {"ranked_specials": {}})
    p.update(extra)
    return p


def apply(players, diagnostics=None):
    fit.adjust(
        players, MASTER.abilities, make_sub_rng=app.make_sub_rng, ability_numeric_value=app.ability_numeric_value, ability=app.ability,
        primary_breaking_balls=app.primary_breaking_balls, primary_total_movement=app.primary_total_movement,
        reduce_primary_total_movement=app.reduce_primary_total_movement, remove_extra_primary_pitches=app.remove_extra_primary_pitches,
        enforce_second_pitch_movement_order=app.enforce_second_pitch_movement_order,
        special_count_bounds=app.special_count_bounds, is_countable_special=app.is_countable_special, diagnostics=diagnostics,
    )


def value(p, key):
    return app.ability_numeric_value(p["abilities"], key)


@pytest.mark.parametrize("total, gate, extra, cut", [
    (5, 0, 0, 0), (6, 0.34, 0, 1), (6, 0.36, 0, 0), (7, 0.64, 0.5, 1), (7, 0.64, 0.1, 2), (7, 0.66, 0.1, 0),
    (8, 0.99, 0.5, 2), (8, 0.99, 0.7, 1), (9, 0.99, 0.3, 3), (9, 0.99, 0.5, 2), (10, 0.99, 0, 3), (11, 0.99, 0, 3),
    (12, 0.99, 0, 4), (15, 0.99, 0, 4),
])
def test_movement_cut_table(total, gate, extra, cut):
    assert fit.movement_cut(total, gate, extra) == cut


def test_rookie_pitcher_movement_is_reduced_at_the_top_only():
    players = [pitcher(seed, m) for m in ((2, 2, 1), (4, 3, 2), (5, 4, 4)) for seed in range(200)]
    apply(players)
    totals = [app.primary_total_movement(p["breaking_balls"]) for p in players]
    assert set(totals[:200]) == {5} and set(totals[200:400]) == {6, 7} and set(totals[400:]) == {9}
    assert all(b["movement"] == b["level"] >= 1 for p in players for b in p["breaking_balls"])


@pytest.mark.parametrize("extra", [{"npb_years": 2}, {"entry_route": "高卒"}, {"entry_route": "その他"}])
def test_movement_target(extra):
    players = [pitcher(seed, (5, 4, 4), **extra) for seed in range(30)]
    apply(players)
    assert all(app.primary_total_movement(p["breaking_balls"]) == 13 for p in players)


def test_second_pitch_never_exceeds_the_first():
    players = []
    for seed in range(200):
        p = pitcher(seed, (4, 4, 4))
        p["breaking_balls"].append(ball("カットボール", 4, second=True))
        players.append(p)
    apply(players)
    for p in players:
        first = {b["direction_code"]: b["movement"] for b in app.primary_breaking_balls(p["breaking_balls"])}
        seconds = [b for b in p["breaking_balls"] if b["is_second_pitch"]]
        assert seconds and all(b["movement"] == b["level"] <= first[b["direction_code"]] for b in seconds)


def test_independent_pitcher_loses_the_smallest_pitch_with_its_second():
    players = []
    for seed in range(400):
        p = pitcher(seed, (1, 3, 2), npb_years=5, entry_route="独立・クラブ")
        p["breaking_balls"].append(ball("カットボール", 1, second=True))
        players.append(p)
    apply(players)
    counts = Counter(tuple(b["name"] for b in p["breaking_balls"]) for p in players)
    assert set(counts) == {("スライダー", "カーブ", "フォーク", "カットボール"), ("カーブ", "フォーク")}
    assert counts["カーブ", "フォーク"] / 400 == pytest.approx(fit.INDEPENDENT_PITCH_RATE, abs=0.08)
    two = [pitcher(seed, (3, 2), npb_years=5, entry_route="独立・クラブ") for seed in range(30)]
    apply(two)
    assert all(len(p["breaking_balls"]) == 2 for p in two)


@pytest.mark.parametrize("age, key, before, after", [
    (22, "捕球", 42, 39), (22, "捕球", 62, 56), (22, "捕球", 1, 5), (22, "守備力", 45, 44), (22, "守備力", 65, 62), (22, "ミート", 36, 36), (22, "ミート", 56, 54),
    # 19歳以下の捕球・守備力は縮めずに下げるだけ
    (19, "捕球", 42, 40), (19, "捕球", 62, 60), (19, "守備力", 65, 64), (18, "ミート", 56, 54), (19, "捕球", 2, 1),
])
def test_rookie_fielder_values(age, key, before, after):
    p = fielder(age=age)
    p["abilities"][key] = app.ability(before)
    apply([p])
    assert p["abilities"][key] == app.ability(after)
    assert all(value(p, other) == 50 for other in ("パワー", "走力", "肩力"))


@pytest.mark.parametrize("make, kind, rate", [
    (lambda seed: fielder(seed, age=19, npb_years=2), "red", 0.60), (lambda seed: fielder(seed, age=25, npb_years=3), "red", 0.22),
    (lambda seed: pitcher(seed), "green", 0.45), (lambda seed: fielder(seed, age=26, npb_years=4), None, 0), (lambda seed: pitcher(seed, npb_years=2), None, 0),
])
def test_special_drop_rates(make, kind, rate):
    players = [make(seed) for seed in range(600)]
    before = players[0]["special_abilities"][:]
    apply(players)
    for name in before:
        kept = sum(name in p["special_abilities"] for p in players) / len(players)
        assert kept == pytest.approx(1 - rate if KINDS[name] == kind else 1, abs=0.06), name


def test_minimum_special_count_is_kept():
    # 一軍主力級の下限は2つ。数えない緑特（積極打法など）は下限に関わらない
    players = [fielder(seed, age=19, npb_years=2, player_class="一軍主力級", special_abilities=["三振", "エラー", "積極打法"]) for seed in range(50)]
    apply(players)
    assert all(p["special_abilities"] == ["三振", "エラー", "積極打法"] for p in players)


@pytest.mark.parametrize("extra", [{"roster_origin": "foreign_import"}, {"category": "ドラフト候補用"}, {"category": "助っ人外国人用"}, {"nationality": "米国"}])
def test_scope(extra):
    players = [make(seed, **extra) for seed in range(20) for make in (fielder, pitcher)]
    before = copy.deepcopy(players)
    apply(players)
    assert players == before


def test_deterministic():
    players = [make(seed) for seed in range(50) for make in (fielder, pitcher)]
    again = copy.deepcopy(players)
    apply(players)
    apply(again)
    assert players == again
