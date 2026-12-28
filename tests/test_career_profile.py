"""1年目・捕手の年齢・社会人と独立の判定（scripts/career_profile.py、洗い出し結果_2026-12-27_改修指示.md PR 5）のテスト。"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import app  # noqa: E402
import career_profile as profile  # noqa: E402
from test_team_rookie_spread_fit import ball, fielder, pitcher  # noqa: E402


def values(players):
    rows = [row for row in map(profile.player_row, players) if row]
    return {check.id: check for check in profile.evaluate(rows, "x")[1]}


def test_items_are_measured_from_the_target_players():
    rookie = pitcher(1, (4, 3), special_abilities=["四球", "速球中心", "テンポ○", "投手調子極端"])
    rookie["breaking_balls"].append(ball("カットボール", 2, second=True))
    independent = pitcher(2, (3, 2, 1), entry_route="独立・クラブ", npb_years=4)
    teen = fielder(3, age=19, special_abilities=["三振", "死球集中", "積極打法"])
    third_year = fielder(4, age=25, npb_years=3, entry_route="独立・クラブ", special_abilities=["三振", "エラー"])
    catchers = [fielder(10 + i, position="捕手", age=age, npb_years=8, special_abilities=["三振"]) for i, age in enumerate((24, 31, 38))]
    for p, v in zip(catchers, (40, 50, 60)):
        p["abilities"]["守備力"] = p["abilities"]["捕球"] = app.ability(v)
    got = values([rookie, independent, teen, third_year, *catchers])
    # 第2球種・緑特に数えない特能・死球集中は数えない
    expected = {
        "rookie_pitcher.movement.mean": 7, "rookie_pitcher.green": 2, "rookie_fielder.catch.mean": 50, "young_fielder.red.teen": 1, "young_fielder.red.year2_3": 2,
        "catcher.age23_25.field": 40, "catcher.age30_33.catch": 50, "catcher.age_corr.field": 1, "route.independent_pitcher.pitches": 3, "route.independent_fielder.run": 50,
    }
    assert {key: got[f"x.{key}"].value for key in expected} == pytest.approx(expected)
    assert len(got) == len(profile.ITEMS) == 16


@pytest.mark.parametrize("extra", [{"roster_origin": "foreign_import"}, {"nationality": "米国"}])
def test_only_japanese_players_are_used(extra):
    assert profile.player_row(pitcher(**extra)) is None and profile.player_row(fielder(**extra)) is None
    # 判定に使わない選手（4年目以降の大卒の外野手・投手）は行にしない
    assert profile.player_row(fielder(npb_years=4, age=26)) is None and profile.player_row(pitcher(npb_years=2)) is None


def test_ranges_are_closer_to_real_than_before():
    checks = {key: (check, real, before, se) for (key, _, real, before, se, _), check in zip(profile.ITEMS, profile.evaluate([profile.player_row(pitcher())] * 3 + [profile.player_row(fielder(position="捕手"))] * 3, "x")[1])}
    for key, (check, real, before, se) in checks.items():
        assert check.kind == "実在" and (check.low + check.high) / 2 == pytest.approx(real, abs=0.001), key
        assert check.low <= before <= check.high or se, key
    # 実在側の誤差がわかる項目は z ±3 も守る（独立の投手は 1.88±0.35 で、改修前の 2.49 は外）
    check = checks["route.independent_pitcher.pitches"][0]
    assert (check.low, check.high) == pytest.approx((1.535, 2.225), abs=0.001)


def test_empty_records():
    table, checks = profile.evaluate([], "x")
    assert table.empty and len(checks) == 0
