"""捕手の年齢の仕上げ（洗い出し結果_2026-12-27_改修指示.md PR 5）のテスト。"""
import copy

import pytest

import app
from generator import team_catcher_age_curve_fit as fit


def catcher(seed=1, age=28, fielding=50, catching=50, **extra):
    p = dict(role="野手", position="捕手", category="架空球団用", roster_origin="domestic", nationality="日本", seed=seed, age=age,
             npb_years=5, special_abilities=[], abilities={"守備力": app.ability(fielding), "捕球": app.ability(catching), "肩力": app.ability(70)})
    p.update(extra)
    return p


def apply(players):
    fit.adjust(players, make_sub_rng=app.make_sub_rng, ability_numeric_value=app.ability_numeric_value, ability=app.ability)


def mean(players, key):
    return sum(p["abilities"][key]["value"] for p in players) / len(players)


@pytest.mark.parametrize("key, age, shift", [
    ("守備力", 22, 0), ("守備力", 23, -2.6), ("守備力", 25, -2.6), ("守備力", 26, -1.3), ("守備力", 27, 0), ("守備力", 29, 0),
    ("守備力", 30, 1.8), ("守備力", 33, 2.4), ("守備力", 34, 2.6), ("守備力", 41, 2.6),
    ("捕球", 23, -2.8), ("捕球", 25, -2.8), ("捕球", 27, 0), ("捕球", 28, 0.3), ("捕球", 29, 0.6), ("捕球", 30, 2.8),
    ("捕球", 33, 3.4), ("捕球", 34, 1.2), ("捕球", 41, 1.2),
])
def test_age_shift(key, age, shift):
    assert fit.age_shift(key, age) == pytest.approx(shift)


@pytest.mark.parametrize("age", [22, 24, 28, 31, 36])
def test_mean_moves_by_the_shift(age):
    players = [catcher(seed, age) for seed in range(1500)]
    apply(players)
    for key in ("守備力", "捕球"):
        assert mean(players, key) == pytest.approx(fit.adjusted(key, age, 50), abs=0.06)
    assert all(p["abilities"]["肩力"] == app.ability(70) for p in players)


def test_young_spread_is_narrowed():
    for age, scale in ((24, 0.85), (27, 1.0)):
        wide = fit.adjusted("守備力", age, 70) - fit.adjusted("守備力", age, 30)
        assert wide == pytest.approx(40 * scale)


def test_values_stay_in_range():
    players = [catcher(seed, age, v, v) for seed in range(40) for age, v in ((24, 1), (31, 100))]
    apply(players)
    assert all(1 <= p["abilities"][key]["value"] <= 100 for p in players for key in ("守備力", "捕球"))


@pytest.mark.parametrize("extra", [
    {"age": 21}, {"position": "一塁手"}, {"roster_origin": "foreign_import"}, {"nationality": "米国"}, {"category": "ドラフト候補用"}, {"category": "助っ人外国人用"},
])
def test_scope(extra):
    players = [catcher(seed, **{"age": 31, **extra}) for seed in range(20)]
    before = copy.deepcopy(players)
    apply(players)
    assert players == before
