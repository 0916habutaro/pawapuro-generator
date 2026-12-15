"""国内の右救援の第二変化球枠と、4〜7年目のフォークの抽選。"""
import copy
import random

import pytest

import app


def adjust(balls, seed=1, year=2, position="中継ぎ", hand="右投左打", weakness="", age=24):
    return app.fictional_right_relief_pitches(
        balls, npb_years=year, position=position, batting_throwing=hand,
        speed=151, age=age, weakness_profile=weakness, seed=seed,
    )


def pair():
    return [app.make_breaking_ball("カットボール", 1, False, 1),
            app.make_breaking_ball("Vスライダー", 4, False, 1)]


@pytest.mark.parametrize("overrides", [
    {"position": "先発"}, {"hand": "左投左打"}, {"year": None}, {"year": 0}, {"year": 8},
])
def test_outside_target_is_unchanged(monkeypatch, overrides):
    monkeypatch.setattr(app, "FICTIONAL_RELIEF_SECOND_CHANCE", 1)
    original = pair()
    assert adjust(original, **overrides) is original


def test_only_an_empty_second_slot_is_filled(monkeypatch):
    monkeypatch.setattr(app, "FICTIONAL_RELIEF_SECOND_CHANCE", 1)
    original = pair()
    assert adjust(original, weakness="球種不足") is original
    for balls in (
        original[:1], [*original, app.make_breaking_ball("カーブ", 2, False, 1)],
        [*original, app.make_breaking_ball("SFF", 1, True, 2)],
        [*original, app.select_second_fastball_type(random.Random(1))],
    ):
        assert adjust(balls) is balls
    monkeypatch.setattr(app, "FICTIONAL_PITCH_TYPE_SPEED_OVERRIDE", {})
    assert adjust(original) is original


def test_new_second_matches_direction_movement_and_hand_without_touching_primaries():
    original = pair()
    expected = copy.deepcopy(original)
    primary = {b["direction_code"]: b for b in expected}
    changed = 0
    for seed in range(500):
        result = adjust(original, seed, year=1, position="抑え")
        assert result == adjust(original, seed, year=1, position="抑え")
        assert result[:2] == expected and len(result) in (2, 3)
        if len(result) == 3:
            changed += 1
            b = result[2]
            base = primary[b["direction_code"]]
            master = app.BREAKING_BY_NAME[b["name"]]
            assert b["is_second_pitch"] and b["slot"] == 2 and master["second_pitch_allowed"]
            assert b["name"] != base["name"] and b["direction"] == base["direction"]
            assert app.is_pitch_allowed_for_generation(b["direction_code"], b["name"], "右投左打")
            assert master["min_movement"] <= b["movement"] <= min(master["max_movement"], base["movement"])
            assert b["level"] == b["movement"]
    assert original == expected and 0 < changed < 500


def test_new_second_keeps_the_non_finisher_age_cap(monkeypatch):
    monkeypatch.setattr(app, "FICTIONAL_RELIEF_SECOND_CHANCE", 1)
    original = [pair()[0], app.make_breaking_ball("Vスライダー", 3, False, 1)]
    for age in (18, 19, 20):
        movements = [adjust(original, seed, year=1, age=age)[2]["movement"] for seed in range(200)]
        assert max(movements) == (2 if age <= 19 else 3)


def test_fork_is_conditional_not_a_fixed_swap_and_does_not_shift_the_second_draw():
    for name in ("Vスライダー", "SFF"):
        original = [pair()[0], app.make_breaking_ball(name, 3, False, 1)]
        expected = copy.deepcopy(original)
        outcomes = set()
        for seed in range(300):
            young = adjust(original, seed, year=3)
            mid = adjust(original, seed, year=4)
            assert young[:2] == expected and mid[0] == expected[0]
            assert len(mid) == len(young)
            assert {**mid[1], "name": name} == expected[1]
            outcomes.add(mid[1]["name"])
            assert len({b["name"] for b in mid}) == len(mid)
        assert outcomes == {name, "フォーク"}
        assert expected == original
    occupied = [*pair(), app.make_breaking_ball("フォーク", 2, True, 2)]
    assert all(adjust(occupied, seed, year=7) == occupied for seed in range(100))


def test_generated_players_change_only_in_targeted_pitches(monkeypatch):
    master = app.load_master_data()
    seeds = range(1, 201)
    current = [app.generate_player("投手", "架空球団用", master, seed=i) for i in seeds]
    monkeypatch.setattr(app, "fictional_right_relief_pitches", lambda balls, **kw: balls)
    baseline = [app.generate_player("投手", "架空球団用", master, seed=i) for i in seeds]
    changed = 0
    for old, new in zip(baseline, current, strict=True):
        before, after = old.pop("breaking_balls"), new.pop("breaking_balls")
        assert old == new
        if before != after:
            changed += 1
            assert old["roster_origin"] == "domestic" and 1 <= old["npb_years"] <= 7
            assert old["batting_throwing"].startswith("右投") and old["position"] in ("中継ぎ", "抑え")
            assert len(app.primary_breaking_balls(before)) == len(app.primary_breaking_balls(after))
            assert app.primary_total_movement(before) == app.primary_total_movement(after)
    assert changed
