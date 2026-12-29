"""投手の年齢×役割の仕上げ（洗い出し結果_2026-12-27_改修指示.md PR 6）のテスト。"""
import copy

import pytest

import app
from generator import team_pitcher_age_role_fit as fit
from test_team_rookie_spread_fit import ball, fielder, pitcher as base_pitcher, value


def pitcher(seed=1, age=27, position="先発", movements=(3, 2, 1), nobi="D", recovery="D", control=50, speed=148, **extra):
    p = base_pitcher(seed, movements, age=age, position=position, npb_years=6, special_abilities=["四球", "テンポ○"], **extra)
    p["abilities"].update({"コントロール": app.ability(control), "ranked_specials": {"ノビ": f"ノビ{nobi}", "回復": f"回復{recovery}"}})
    app.set_pitcher_speed(p["abilities"], speed)
    return p


def apply(players, diagnostics=None):
    fit.adjust(
        players, make_sub_rng=app.make_sub_rng, ability_numeric_value=app.ability_numeric_value, ability=app.ability,
        pitcher_speed_value=app.pitcher_speed_value, set_pitcher_speed=app.set_pitcher_speed,
        primary_breaking_balls=app.primary_breaking_balls, primary_total_movement=app.primary_total_movement,
        pitch_movement=app.pitch_movement, breaking_by_name=app.BREAKING_BY_NAME, diagnostics=diagnostics,
    )
    return players


def ranks(players, group):
    return [p["abilities"]["ranked_specials"][group][-1] for p in players]


def share(flags):
    flags = list(flags)
    return sum(flags) / len(flags)


@pytest.mark.parametrize("age, shift", [(18, 0), (27, 0), (28, 1), (29, 2.5), (30, 4), (33, 4), (34, 3), (35, 2), (40, 1.75), (45, 1.5), (50, 1.5)])
def test_starter_control_by_age(age, shift):
    players = apply([pitcher(seed, age) for seed in range(600)])
    gains = [value(p, "コントロール") - 50 for p in players]
    # 小数の分は確率で切り上げ、平均がずらす量のとおりになる
    assert sum(gains) / 600 == pytest.approx(shift, abs=0.07) and set(gains) <= {int(shift), int(shift) + 1}


def test_starter_control_stops_at_the_maximum():
    players = apply([pitcher(seed, 31, control=control) for seed in range(20) for control in (87, 90, 92, 96)])
    assert [value(p, "コントロール") for p in players[:4]] == [91, 92, 92, 96]


@pytest.mark.parametrize("age, speed, drops", [(29, 152, {0}), (30, 149, {0}), (30, 150, {1, 2}), (33, 157, {1, 2}), (34, 157, {0})])
def test_veteran_starter_speed(age, speed, drops):
    lost = [speed - app.pitcher_speed_value(p["abilities"]) for p in apply([pitcher(seed, age, speed=speed) for seed in range(600)])]
    assert set(lost) == drops
    if len(drops) == 2:
        assert share(x == 2 for x in lost) == pytest.approx(0.7, abs=0.06)


@pytest.mark.parametrize("age, movements, rate", [
    (24, (3, 2, 1), 0), (25, (3, 2, 1), 0.35), (29, (2, 2), 0.35), (30, (3, 2, 1), 0), (27, (2, 1), 0), (27, (3, 2, 2), 0.35), (27, (4, 2, 2), 0),
])
def test_prime_starter_largest_pitch(age, movements, rate):
    players = apply([pitcher(seed, age, movements=movements) for seed in range(800)])
    raised = [p for p in players if app.primary_total_movement(p["breaking_balls"]) != sum(movements)]
    assert len(raised) / 800 == pytest.approx(rate, abs=0.05)
    assert all(sum(b["movement"] for b in p["breaking_balls"]) == sum(movements) + 1 for p in raised)
    # 同じ変化量のときも、変わるのは1球だけ。表示用の level もそろえる
    assert all(b["level"] == b["movement"] for p in players for b in p["breaking_balls"])
    if movements[0] > movements[1]:
        assert all(p["breaking_balls"][0]["movement"] == movements[0] + 1 for p in raised)


def test_prime_starter_pitch_respects_the_limits():
    # 5の球は上げず次に大きい球を上げる。球種の上限（シンカー3）も守り、第2球種は選ばない
    players = [pitcher(seed, 27, movements=(5, 1)) for seed in range(100)]
    limited = [pitcher(seed, 27) for seed in range(100)]
    for p in limited:
        p["breaking_balls"] = [ball("シンカー", 3), ball("スライダー", 2), ball("カットボール", 2, second=True)]
    apply(players), apply(limited)
    assert {tuple(b["movement"] for b in p["breaking_balls"]) for p in players} == {(5, 1), (5, 2)}
    assert {tuple(b["movement"] for b in p["breaking_balls"]) for p in limited} == {(3, 2, 2), (3, 3, 2)}


@pytest.mark.parametrize("age, drops", [(25, {0}), (26, {1, 2}), (29, {1, 2}), (30, {0})])
def test_relief_control(age, drops):
    players = apply([pitcher(seed, age, "中継ぎ") for seed in range(600)])
    lost = [50 - value(p, "コントロール") for p in players]
    assert set(lost) == drops and all(p["breaking_balls"] == pitcher(movements=(3, 2, 1))["breaking_balls"] for p in players)
    if len(drops) == 2:
        assert share(x == 2 for x in lost) == pytest.approx(0.4, abs=0.06)
    low = apply([pitcher(seed, age, "抑え", control=control) for seed in range(20) for control in (20, 15)])
    assert [value(p, "コントロール") for p in low[:2]] == [20, 15]


@pytest.mark.parametrize("age, position, rate, step", [
    (22, "先発", 0.28, -1), (23, "先発", 0, 0), (29, "先発", 0, 0), (30, "先発", 0.45, 1), (38, "先発", 0.45, 1),
    (20, "中継ぎ", 0, 0), (33, "中継ぎ", 0, 0), (34, "中継ぎ", 0.60, 1), (36, "抑え", 0.60, 1),
])
def test_nobi_rank(age, position, rate, step):
    moved = ranks(apply([pitcher(seed, age, position) for seed in range(800)]), "ノビ")
    assert set(moved) <= {"D", "DE"[step] if step > 0 else "DC"[-step]}
    assert share(rank != "D" for rank in moved) == pytest.approx(rate, abs=0.05)


@pytest.mark.parametrize("age, kept, results", [
    (20, "ABG", {"C": {"C", "B"}, "F": {"F", "E"}}), (32, "AFG", {"B": {"B", "C"}, "E": {"E", "F"}}),
])
def test_a_and_g_are_neither_moved_nor_created(age, kept, results):
    for rank in kept:
        assert set(ranks(apply([pitcher(seed, age, nobi=rank) for seed in range(60)]), "ノビ")) == {rank}
    for rank, expected in results.items():
        assert set(ranks(apply([pitcher(seed, age, nobi=rank) for seed in range(60)]), "ノビ")) == expected


@pytest.mark.parametrize("age, position, rank, rate", [
    (25, "先発", "D", 0), (26, "先発", "D", 0.30), (29, "先発", "F", 0.30), (27, "先発", "C", 0), (27, "先発", "G", 0), (30, "先発", "D", 0), (27, "中継ぎ", "D", 0),
])
def test_recovery_rank(age, position, rank, rate):
    moved = ranks(apply([pitcher(seed, age, position, recovery=rank) for seed in range(800)]), "回復")
    assert set(moved) <= {rank, {"D": "C", "F": "E"}.get(rank, rank)}
    assert share(new != rank for new in moved) == pytest.approx(rate, abs=0.05)


def test_missing_ranked_special_is_not_created():
    players = [pitcher(seed, age) for seed in range(60) for age in (20, 27, 33)]
    for p in players:
        p["abilities"]["ranked_specials"] = {}
    assert all(p["abilities"]["ranked_specials"] == {} for p in apply(players))


@pytest.mark.parametrize("extra", [{"roster_origin": "foreign_import"}, {"nationality": "米国"}, {"category": "ドラフト候補用"}])
def test_scope(extra):
    players = [pitcher(seed, age, position, speed=152, **extra) for seed in range(10) for age in (20, 27, 31, 36) for position in ("先発", "中継ぎ")]
    players += [fielder(seed) for seed in range(5)]
    before = copy.deepcopy(players)
    assert apply(players) == before


def test_result_depends_only_on_the_player_seed():
    players = [pitcher(seed, age, speed=152) for seed in range(30) for age in (20, 27, 31)]
    alone = [apply([copy.deepcopy(p)])[0] for p in players]
    assert apply(copy.deepcopy(players)[::-1])[::-1] == alone
