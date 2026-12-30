"""社会人・独立の仕上げと、PR 5 の3つの処理の球団生成でのつながり（洗い出し結果_2026-12-27_改修指示.md PR 5）のテスト。"""
import copy

import pytest

import app
from generator import (
    team_ability_range_fit, team_catcher_age_curve_fit, team_entry_route_fit as fit, team_pitcher_age_role_fit, team_rookie_spread_fit,
    team_special_finish_fit, team_starter_rating_shape_fit,
)
from test_team_rookie_spread_fit import ball, fielder, pitcher, value

STAGES = (team_rookie_spread_fit, team_catcher_age_curve_fit, fit, team_ability_range_fit)


def apply(players, diagnostics=None):
    fit.adjust(
        players, make_sub_rng=app.make_sub_rng, ability_numeric_value=app.ability_numeric_value, ability=app.ability,
        primary_total_movement=app.primary_total_movement, reduce_primary_total_movement=app.reduce_primary_total_movement,
        enforce_second_pitch_movement_order=app.enforce_second_pitch_movement_order,
        special_count_bounds=app.special_count_bounds, is_countable_special=app.is_countable_special, diagnostics=diagnostics,
    )


TRAITS = ["逃げ球", "奪三振", "負け運", "キレ○"]


@pytest.mark.parametrize("position, rates", [
    ("先発", {"逃げ球": 0.40, "奪三振": 0, "負け運": 0.60, "キレ○": 0}), ("中継ぎ", {"逃げ球": 0.40, "奪三振": 0.25, "負け運": 0.60, "キレ○": 0}),
])
def test_industrial_pitcher_specials(position, rates):
    players = [pitcher(seed, position=position, entry_route="社会人", npb_years=5, special_abilities=TRAITS[:]) for seed in range(800)]
    apply(players)
    for name, rate in rates.items():
        assert sum(name not in p["special_abilities"] for p in players) / 800 == pytest.approx(rate, abs=0.05), name


def test_industrial_fielder_loses_only_full_swing():
    players = [fielder(seed, entry_route="社会人", npb_years=5, special_abilities=["強振多用", "三振"]) for seed in range(800)]
    apply(players)
    assert sum("強振多用" not in p["special_abilities"] for p in players) / 800 == pytest.approx(0.70, abs=0.05)
    assert all("三振" in p["special_abilities"] and all(value(p, key) == 50 for key in ("走力", "パワー")) for p in players)


@pytest.mark.parametrize("years, movements, rate", [(2, (3, 2, 2), 0.25), (9, (3, 2), 0.25), (1, (3, 2, 2), 0), (5, (2, 2), 0)])
def test_industrial_pitcher_movement(years, movements, rate):
    players = [pitcher(seed, movements, entry_route="社会人", npb_years=years, special_abilities=[]) for seed in range(800)]
    apply(players)
    cuts = [sum(movements) - app.primary_total_movement(p["breaking_balls"]) for p in players]
    assert set(cuts) <= {0, 1} and sum(cuts) / 800 == pytest.approx(rate, abs=0.05)


def test_second_pitch_never_exceeds_the_first():
    players = [pitcher(seed, (3, 1, 1), entry_route="社会人", npb_years=5) for seed in range(200)]
    for p in players:
        p["breaking_balls"].append(ball("カットボール", 3, second=True))
    apply(players)
    assert {p["breaking_balls"][0]["movement"] for p in players} == {2, 3}
    assert all(p["breaking_balls"][-1]["movement"] <= p["breaking_balls"][0]["movement"] for p in players)


def test_minimum_special_count_is_kept():
    players = [pitcher(seed, entry_route="社会人", npb_years=5, player_class="一軍主力級", special_abilities=["逃げ球", "負け運"]) for seed in range(50)]
    apply(players)
    assert all(p["special_abilities"] == ["逃げ球", "負け運"] for p in players)


def test_independent_fielder():
    players = [fielder(seed, entry_route="独立・クラブ", npb_years=5) for seed in range(300)]
    apply(players)
    assert {value(p, "走力") for p in players} == {53, 54, 55, 56} and {value(p, "パワー") for p in players} == {46, 47, 48}
    # 走力は93で止め、もともと93より高い選手は下げない。パワーは20で止め、もともと低い選手は上げない
    ends = [fielder(seed, entry_route="独立・クラブ") for seed in range(40)]
    for i, p in enumerate(ends):
        p["abilities"].update({"走力": app.ability(91 if i % 2 else 96), "パワー": app.ability(21 if i % 2 else 15)})
    apply(ends)
    assert {(value(p, "走力"), value(p, "パワー")) for p in ends} == {(93, 20), (96, 15)}


@pytest.mark.parametrize("extra", [
    {"entry_route": "大卒"}, {"entry_route": "高卒"}, {"roster_origin": "foreign_import"}, {"nationality": "米国"}, {"category": "ドラフト候補用"},
])
def test_scope(extra):
    players = [make(seed, **{"entry_route": route, "npb_years": 5, "special_abilities": TRAITS + ["強振多用"], **extra})
               for seed in range(20) for make in (fielder, pitcher) for route in ("社会人", "独立・クラブ")]
    before = copy.deepcopy(players)
    apply(players)
    assert players == before


def changeable(p):
    """指示書の PR 5 の対象から決まる、動いてよい項目。"""
    if p["roster_origin"] != "domestic" or p["nationality"] != "日本":
        return set()
    years, route, keys = p["npb_years"], p["entry_route"], set()
    if p["role"] == "投手":
        if route in ("社会人", "独立・クラブ") or (years == 1 and route == "大卒"):
            keys.add("breaking_balls")
        if years == 1 or route == "社会人":
            keys.add("special_abilities")
        return keys
    if years == 1:
        keys |= {"捕球", "守備力", "ミート"}
    if p["position"] == "捕手" and p["age"] >= 22:
        keys |= {"捕球", "守備力"}
    if route == "独立・クラブ":
        keys |= {"走力", "パワー"}
    if p["age"] <= 19 or years in (2, 3) or route == "社会人":
        keys.add("special_abilities")
    return keys


def test_generate_team_changes_only_the_targets(monkeypatch):
    """球団生成では、3つの処理が上限・下限の前に順番に動き、対象の選手の対象の項目だけが変わる。"""
    master = app.load_master_data()
    called = []
    originals = {module: module.adjust for module in STAGES}

    def spy(module, run):
        def adjust(*args, **kwargs):
            called.append(module)
            if run:
                originals[module](*args, **kwargs)
        return adjust

    # PR 6・7 の3つの処理は能力・変化量・特能・査定を見て動くので、比べるときは前後とも止める
    for module in (team_pitcher_age_role_fit, team_starter_rating_shape_fit, team_special_finish_fit):
        monkeypatch.setattr(module, "adjust", lambda *args, **kwargs: None)
    changed = 0
    for seed in range(1, 4):
        teams = {}
        for run in (True, False):
            called.clear()
            for module in STAGES:
                monkeypatch.setattr(module, "adjust", spy(module, run or module is team_ability_range_fit))
            teams[run] = app.generate_team(seed, master=master)
            assert called == list(STAGES)
        assert teams[True]["actual"] == teams[False]["actual"]
        for new, old in zip(teams[True]["players"], teams[False]["players"], strict=True):
            keys = {key for key in old if key != "abilities" and new[key] != old[key]}
            keys |= {key for key in old["abilities"] if new["abilities"][key] != old["abilities"][key]}
            assert keys <= changeable(old), (seed, old["name"], keys)
            assert not app.special_constraint_violations(new)
            changed += bool(keys)
    assert changed


def test_dev_roster_is_untouched(monkeypatch):
    called = []
    for module in STAGES[:3]:
        monkeypatch.setattr(module, "adjust", lambda *a, **k: called.append(1))
    app.generate_team(1, roster_version="young_ss_v2")
    assert not called
