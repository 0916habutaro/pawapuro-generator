"""先発の上位の仕上げと、PR 6 の2つの処理の球団生成でのつながり（洗い出し結果_2026-12-27_改修指示.md PR 6）のテスト。"""
import copy

import pytest

import app
from generator import (
    team_ability_range_fit, team_entry_route_fit, team_pitcher_age_role_fit, team_rookie_spread_fit, team_special_finish_fit,
    team_starter_rating_shape_fit as fit,
)
from generator.rating import pitcher_rating
from test_team_pitcher_age_role_fit import pitcher as base_pitcher
from test_team_rookie_spread_fit import fielder, value

STAGES = (team_rookie_spread_fit, team_pitcher_age_role_fit, fit, team_entry_route_fit, team_ability_range_fit)


def pitcher(seed=1, control=60, stamina=60, speed=150, **extra):
    p = base_pitcher(seed, **{"age": 26, "control": control, "speed": speed, "starter_aptitude": "◎", **extra})
    p["abilities"]["スタミナ"] = app.ability(stamina)
    return p


def apply(players, diagnostics=None):
    fit.adjust(
        players, make_sub_rng=app.make_sub_rng, pitcher_rating=pitcher_rating,
        ability_numeric_value=app.ability_numeric_value, ability=app.ability,
        pitcher_speed_value=app.pitcher_speed_value, set_pitcher_speed=app.set_pitcher_speed,
        primary_breaking_balls=app.primary_breaking_balls, primary_total_movement=app.primary_total_movement,
        pitch_movement=app.pitch_movement, breaking_by_name=app.BREAKING_BY_NAME, diagnostics=diagnostics,
    )
    return players


def sample(**extra):
    """査定をなるべく広く（250〜500）ならべた先発。"""
    return [pitcher(seed, 35 + seed % 50, 40 + seed * 7 % 46, 142 + seed * 3 % 17, movements=(2 + seed % 4, 1 + seed % 3, 1 + seed % 2), **extra)
            for seed in range(400)]


@pytest.mark.parametrize("rating, age, shift", [
    (200, 26, 0), (285, 26, 0), (300, 26, -3), (340, 26, -3), (350, 26, 0), (357, 26, 3.5), (364, 26, 7), (379, 26, 17), (401, 26, 29),
    (425, 26, 29), (460, 26, 20), (500, 26, 8), (560, 26, 8), (410, 31, 29), (410, 32, 14.5), (320, 35, -3),
])
def test_rating_shift_table(rating, age, shift):
    assert fit.rating_shift(rating, age) == pytest.approx(shift)


def test_rating_moves_by_the_table():
    players = sample()
    before = [pitcher_rating(p) for p in players]
    apply(players)
    moved = {True: 0, False: 0}
    for old, p in zip(before, players):
        goal, change = fit.rating_shift(old, 26), pitcher_rating(p) - old
        if abs(goal) < fit.TOLERANCE:
            assert change == 0
            continue
        # 1ずつ動かすので、目標の手前か、1回分だけ行き過ぎて止まる
        assert goal - fit.TOLERANCE < change <= goal + 8 if goal > 0 else goal - 6 <= change < goal + fit.TOLERANCE, (old, goal, change)
        moved[goal > 0] += 1
    assert min(moved.values()) >= 30


def test_limits():
    # 高くそろった投手でも、コントロール90・スタミナ86・球速158・1球6・総変化量12 を超えて上げない
    players = [pitcher(seed, control, stamina, speed, movements=movements) for seed in range(20)
               for control, stamina, speed, movements in ((89, 85, 158, (6, 3, 3)), (90, 86, 157, (5, 5, 1)), (95, 92, 150, (3, 2, 1)))]
    old = copy.deepcopy(players)
    apply(players)
    assert any(p != q for p, q in zip(players, old))
    for p, q in zip(players, old):
        for key, limit in (("コントロール", 90), ("スタミナ", 86)):
            assert value(p, key) <= max(limit, value(q, key))
        assert app.pitcher_speed_value(p["abilities"]) <= 158
        assert max(b["movement"] for b in p["breaking_balls"]) <= 6 and app.primary_total_movement(p["breaking_balls"]) <= 12


def test_lowering_uses_only_control_and_stamina():
    players = [p for p in sample() if 290 <= pitcher_rating(p) <= 344]
    old = copy.deepcopy(players)
    apply(players)
    assert len(players) >= 30 and any(p != q for p, q in zip(players, old))
    for p, q in zip(players, old):
        assert p["breaking_balls"] == q["breaking_balls"] and p["abilities"]["球速"] == q["abilities"]["球速"]
        assert value(p, "コントロール") <= value(q, "コントロール") and value(p, "スタミナ") <= value(q, "スタミナ")
        assert all(value(p, key) >= min(fit.MINIMUM, value(q, key)) for key in ("コントロール", "スタミナ"))


def test_speed_is_raised_only_for_high_ratings():
    players = sample()
    old = copy.deepcopy(players)
    apply(players)
    raised = {pitcher_rating(q) >= fit.SPEED_MIN_RATING for p, q in zip(players, old) if p["abilities"]["球速"] != q["abilities"]["球速"]}
    assert raised == {True}


@pytest.mark.parametrize("extra", [
    {"age": 21}, {"position": "中継ぎ"}, {"roster_origin": "foreign_import"}, {"nationality": "米国"}, {"category": "ドラフト候補用"},
])
def test_scope(extra):
    players = sample(**extra)[:120] + [fielder(1)]
    before = copy.deepcopy(players)
    assert apply(players) == before


def test_result_depends_only_on_the_player_seed():
    players = sample()[:80]
    alone = [apply([copy.deepcopy(p)])[0] for p in players]
    assert apply(copy.deepcopy(players)[::-1])[::-1] == alone


def changeable(p):
    """指示書の PR 6 の対象から決まる、動いてよい項目。"""
    if p["roster_origin"] != "domestic" or p["nationality"] != "日本" or p["role"] != "投手":
        return set()
    if p["position"] != "先発":
        return ({"コントロール"} if 26 <= p["age"] <= 29 else set()) | ({"ノビ"} if p["age"] >= 34 else set())
    keys = {"コントロール", "スタミナ", "球速", "breaking_balls"} if p["age"] >= 22 else set()
    return keys | ({"ノビ"} if p["age"] <= 22 or p["age"] >= 30 else set()) | ({"回復"} if 26 <= p["age"] <= 29 else set())


def test_generate_team_changes_only_the_targets(monkeypatch):
    """球団生成では、2つの処理が捕手の年齢のあと・社会人と独立の前に順番に動き、対象の投手の対象の項目だけが変わる。"""
    master = app.load_master_data()
    called = []
    originals = {module: module.adjust for module in STAGES}

    def spy(module, run):
        def adjust(*args, **kwargs):
            called.append(module)
            if run:
                originals[module](*args, **kwargs)
        return adjust

    # 特能の仕上げ（PR 7）は能力を見て動くので、比べるときは前後とも止める
    monkeypatch.setattr(team_special_finish_fit, "adjust", lambda *args, **kwargs: None)
    changed = 0
    for seed in range(1, 4):
        teams = {}
        for run in (True, False):
            called.clear()
            for module in STAGES:
                monkeypatch.setattr(module, "adjust", spy(module, run or module not in (team_pitcher_age_role_fit, fit)))
            teams[run] = app.generate_team(seed, master=master)
            assert called == list(STAGES)
        assert teams[True]["actual"] == teams[False]["actual"]
        for new, old in zip(teams[True]["players"], teams[False]["players"], strict=True):
            keys = {key for key in old if key != "abilities" and new[key] != old[key]}
            keys |= {key for key in old["abilities"] if key != "ranked_specials" and new["abilities"][key] != old["abilities"][key]}
            keys |= {key for key, rank in old["abilities"]["ranked_specials"].items() if new["abilities"]["ranked_specials"][key] != rank}
            assert keys <= changeable(old), (seed, old["name"], keys)
            assert not app.special_constraint_violations(new)
            changed += bool(keys)
    assert changed
