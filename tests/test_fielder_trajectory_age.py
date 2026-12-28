"""架空球団用の日本人野手の、弾道とパワーの年齢（洗い出し結果_2026-12-27_改修指示.md PR 4）のテスト。

分布の判定は scripts/check_fielder_position.py（球団生成300球団）で行う。ここでは式・向き・乱数の引く回数・動く範囲を見る。
"""
import random
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import app  # noqa: E402
import check_fielder_position as check  # noqa: E402

POSITIONS = ("捕手", "一塁手", "二塁手", "三塁手", "遊撃手", "外野手")


def run(position, age, seed=1, speed=55, power=55):
    """(結果, 次に引く乱数)。次の乱数が同じなら、引いた回数も同じ。"""
    rng = random.Random(seed)
    base = {key: app.ability(55) for key in app.FICTIONAL_FIELDER_ABILITY_KEYS} | {"走力": app.ability(speed), "パワー": app.ability(power)}
    return app.fictional_fielder_abilities(rng, base, position, age, "右投右打"), rng.random()


def neutral(monkeypatch):
    """改修前と同じ状態にする。"""
    monkeypatch.setattr(app, "FICTIONAL_POWER_AGE_SHIFTS", [(21, 0.0)])
    monkeypatch.setattr(app, "fictional_trajectory_link_shift", lambda position, age, speed: 0.0)


@pytest.mark.parametrize("age, expected", [(0, 0), (18, 0), (21, 0), (22, 1), (23, 2), (25, 2), (26, 1), (27, 0), (29, 0), (30, -1.3), (33, -1.3), (34, 0), (40, 0)])
def test_power_shift_by_age(age, expected):
    assert app.interpolate_age_chance(age, app.FICTIONAL_POWER_AGE_SHIFTS) == pytest.approx(expected)


def test_trajectory_shift_formula():
    shift = app.fictional_trajectory_link_shift
    # 中心（26.5歳・走力65）との差に傾きをかけ、ポジションの分を足す
    assert shift("外野手", 28, 75) == pytest.approx(-0.55 * 1.5 - 0.27 * 10 + 0.8)
    assert shift("捕手", 24, 45) == pytest.approx(0.55 * 2.5 + 0.27 * 20 - 5.7)
    # 年齢は20.5〜34.5歳で止める
    assert shift("一塁手", 18, 65) == pytest.approx(0.55 * 6 - 2.5) == shift("一塁手", 20, 65)
    assert shift("一塁手", 35, 65) == pytest.approx(-0.55 * 8 - 2.5) == shift("一塁手", 41, 65)
    # 年齢がわからないときは何も足さない
    assert all(shift(position, 0, 90) == 0 for position in POSITIONS)
    assert set(app.FICTIONAL_TRAJECTORY_LINK_SHIFTS) == set(POSITIONS)


def test_only_power_and_trajectory_move_and_draw_count_is_kept(monkeypatch):
    cases = [(position, age, seed) for position in POSITIONS for age in (0, 19, 24, 28, 31, 36) for seed in range(12)]
    after = {case: run(*case) for case in cases}
    neutral(monkeypatch)
    moved = 0
    for case in cases:
        before, draw = run(*case)
        now, now_draw = after[case]
        assert draw == now_draw, case
        shift = {24: 2, 31: -1.3}.get(case[1], 0)
        assert abs(now["パワー"]["value"] - before["パワー"]["value"] - shift) < 1, case  # 丸めの差
        assert {k: v for k, v in now.items() if k not in ("パワー", "弾道")} == {k: v for k, v in before.items() if k not in ("パワー", "弾道")}, case
        if case[1] == 0:
            assert now == before
        moved += now["弾道"] != before["弾道"]
    assert moved


def test_young_and_slow_fielders_get_higher_trajectory():
    def mean(age, speed):
        return sum(run("外野手", age, seed, speed)[0]["弾道"] for seed in range(300)) / 300

    # 28歳と35歳はパワーのずらしが同じ（0）なので、差は弾道の年齢の分だけ
    assert mean(28, 55) > mean(35, 55) + 0.1
    assert mean(28, 40) > mean(28, 75) + 0.2


def test_draft_and_foreign_players_do_not_use_the_shifts(monkeypatch):
    master = app.load_master_data()
    keys = [(category, seed) for category in ("ドラフト候補用", "助っ人外国人用") for seed in range(1, 25)]
    after = {key: app.generate_player("野手", key[0], master, seed=key[1]) for key in keys}
    neutral(monkeypatch)
    assert after == {key: app.generate_player("野手", key[0], master, seed=key[1]) for key in keys}


def test_checks_for_age_band_and_speed():
    rows = [dict(position=position, age=age, 弾道=trajectory, 走力=speed, rating=250.0, team_key="t", **{name: 50 for name in check.ABILITIES})
            for position in check.POSITIONS for age, trajectory, speed in ((24, 3, 60), (25, 2, 60), (31, 2, 60), (33, 3, 80), (28, 2, 75))]
    values = {c.id.removeprefix("check_fielder_position.traj_group."): c for c in check.evaluate(pd.DataFrame(rows)).items if ".traj_group." in c.id}
    assert {key: c.value for key, c in values.items()} == {"age_23_25": 2.5, "age_30_33": 2.5, "speed_70": 2.5}
    assert {key: (round(c.low, 2), round(c.high, 2)) for key, c in values.items()} == {"age_23_25": (2.51, 2.81), "age_30_33": (2.33, 2.63), "speed_70": (2.14, 2.44)}
    # 走力の列が無い表（個別生成）では、走力の判定を出さない
    ids = {c.id for c in check.evaluate(pd.DataFrame(rows).drop(columns="走力")).items}
    assert "check_fielder_position.traj_group.speed_70" not in ids and "check_fielder_position.traj_group.age_23_25" in ids
