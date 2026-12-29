"""投手の年齢×役割・先発の上位の判定（scripts/pitcher_profile.py、洗い出し結果_2026-12-27_改修指示.md PR 6）のテスト。"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import pitcher_profile as profile  # noqa: E402
from generator.rating import player_rating  # noqa: E402
from test_team_pitcher_age_role_fit import pitcher  # noqa: E402
from test_team_rookie_spread_fit import fielder  # noqa: E402


def checks(teams):
    return {check.id.removeprefix("x."): check for check in profile.evaluate([profile.team_row(players) for players in teams], "x")[1]}


def test_values_are_measured_per_team():
    first = [pitcher(i, 26, control=40 + i) for i in range(12)] + [fielder(1)]
    first += [pitcher(20, 31, control=81, speed=150, nobi="E"), pitcher(21, 33, control=61, speed=147, nobi="F"), pitcher(22, 34, "抑え", nobi="B")]
    # 外国人は番手・人数だけに数え、年齢の項目には入れない
    second = [pitcher(i, 26, control=50) for i in range(11)] + [pitcher(30, 32, control=80, speed=160, nobi="A", nationality="米国", roster_origin="foreign_import")]
    got = checks([first, second])
    tops = [sorted((player_rating(p) for p in team if p["role"] == "投手"), reverse=True) for team in (first, second)]
    for n in profile.ORDERS:
        assert got[f"rating.order{n}"].value == pytest.approx((tops[0][n - 1] + tops[1][n - 1]) / 2)
    assert got["control.sharp"].value == 1 and got["rating.ace"].value == sum(r >= 425 for top in tops for r in top) / 2
    assert got["starter.age30_33.speed"].value == 148.5 and got["starter.age30_33.control"].value == 71
    assert got["starter.age30_33.nobi"].value == -1.5 and got["relief.age34.nobi"].value == 2


def test_ranges():
    got = checks([[pitcher(i, age, position) for i in range(6) for age, position in ((31, "先発"), (35, "中継ぎ"))]])
    assert len(got) == len(profile.ITEMS) == 11
    for key, _, _, real, before, _ in profile.ITEMS:
        check = got[key]
        if key in ("rating.order5", "rating.order10"):
            assert check.kind == "参考"
        elif key == "rating.ace":
            assert (check.kind, check.low, check.high) == ("実在", 0.6, 1.3)
        else:
            # 改修前の値がちょうど端になる（実在との差が改修前以下）
            assert check.kind == "実在" and before in (pytest.approx(check.low), pytest.approx(check.high)) and check.low < real < check.high


def test_empty_records():
    table, items = profile.evaluate([], "x")
    assert table.empty and len(items) == 0
