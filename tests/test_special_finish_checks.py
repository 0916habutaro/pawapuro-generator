"""特能の仕上げの判定（scripts/special_ability_link.py の finish_checks、洗い出し結果_2026-12-27_改修指示.md PR 7）と、
表の p・M の測り方（scripts/build_special_finish_table.py）のテスト。"""
import copy
import math
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import build_special_finish_table as build  # noqa: E402
import special_ability_link as link  # noqa: E402
from checklib import KIND_REAL, Checks  # noqa: E402

TABLE = link.link_table(link.FINISH_PART)


def fielders(rows):
    """rows: (ポジション, 守備力, インコースヒッターを持つか)。ほかの能力は一定。"""
    names = list(TABLE["特能"]["野手"])
    return pd.DataFrame([
        {"role": "野手", "position": position, "prole": None, **dict.fromkeys(link.ABILITIES["野手"], 50.0), "守備力": float(fielding),
         **dict.fromkeys(names, False), "インコースヒッター": held} for position, fielding, held in rows
    ])


def test_difference_ignores_position_averages():
    # 捕手は守備力が10低く、持つ人が多い。ポジションの平均を引くので、差は同じポジションの中の差だけになる
    rows = [("捕手", 40, True), ("捕手", 40, True), ("捕手", 40, False)] + [("遊撃手", 50, True), ("遊撃手", 50, False), ("遊撃手", 50, False)]
    assert link.finish_statistics(fielders(rows), "野手")["インコースヒッター"]["能力の差"]["守備力"] == pytest.approx(0)
    sd = TABLE["平均・SD"]["野手"]["捕手"]["守備力"][1]
    stats = link.finish_statistics(fielders([("捕手", 40, True), ("捕手", 50, False)]), "野手")["インコースヒッター"]
    assert stats["能力の差"]["守備力"] == pytest.approx(-10 / sd, abs=1e-3) and stats["保有率"] == 50


def test_laser_beam_is_counted_among_outfielders():
    frame = fielders([("外野手", 50, False)] * 4 + [("捕手", 50, False)] * 6)
    frame.loc[0, "レーザービーム"] = True
    stats = link.finish_statistics(frame, "野手")
    assert stats["レーザービーム"]["保有率"] == 25


def test_ranges_follow_the_real_values():
    checks = Checks("x")
    link.finish_checks(checks, fielders([("外野手", 40 + i, i % 2 == 0) for i in range(10)]), "x", KIND_REAL, "野手")
    got = {check.id: check for check in checks}
    assert len(got) == len(TABLE["特能"]["野手"]) * (1 + len(link.ABILITIES["野手"]))
    rate, diff = got["x.special_finish.野手_インコースヒッター_rate"], got["x.special_finish.野手_インコースヒッター_守備力_diff"]
    assert (rate.low, rate.high) == pytest.approx((4.4, 10.4)) and rate.value == 50
    assert (diff.low, diff.high) == pytest.approx((-0.692, 0.108))
    errors = link.real_errors("x")
    assert {id for id in got} <= set(errors) and errors[diff.id] == 0.154
    assert errors[rate.id] == pytest.approx(math.sqrt(0.074 * 0.926 / 486) * 100)


def test_measured_rates_and_multipliers():
    stats = TABLE["平均・SD"]["投手"]
    table = copy.deepcopy(TABLE)
    table["特能"] = {"投手": {"尻上がり": table["特能"]["投手"]["尻上がり"]}}
    entry, target = table["特能"]["投手"]["尻上がり"], table["実在"]["投手"]["尻上がり"]["目標の保有率"]
    average = {role: {key: mean for key, (mean, _sd) in stats[role].items()} for role in stats}
    strong = {**average["先発"], "スタミナ": stats["先発"]["スタミナ"][0] + stats["先発"]["スタミナ"][1]}
    rows = [("投手", "先発", average["先発"], ["尻上がり"]), ("投手", "先発", strong, []), ("投手", "救援", average["救援"], []), ("投手", "救援", average["救援"], [])]
    got = build.measure(rows, table)
    step = entry["w"]["スタミナ"] / math.sqrt(sum(w * w for w in entry["w"].values()))
    assert got["投手", "尻上がり", "先発"] == (0.5, pytest.approx((1 + math.exp(entry["b"] * step)) / 2 * 25 / target, abs=1e-3))
    assert got["投手", "尻上がり", "救援"] == (0.0, pytest.approx(25 / target, abs=1e-3))
