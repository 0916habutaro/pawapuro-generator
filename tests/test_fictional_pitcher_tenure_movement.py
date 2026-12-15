"""NPB在籍年数ごとの第一変化量再配分。不用意な球種変更・第二の削除を防ぐ。"""
import copy

import pytest

import app


def balls(*items):
    return [app.make_breaking_ball(name, value, second, 2 if second else 1) for name, value, second in items]


def first(*items):
    return balls(*[(name, value, False) for name, value in items])


def adjust(repertoire, year, *, age=25, position="先発", seed=0):
    return app.fictional_tenure_pitch_movement(
        repertoire, age=age, npb_years=year, position=position, seed=seed,
    )


def fixed_draw(monkeypatch, draw):
    class Fixed:
        def random(self):
            return draw

    def make_rng(seed, namespace):
        assert namespace == "fictional_pitcher_tenure_movement_v1"
        return Fixed()

    monkeypatch.setattr(app, "make_sub_rng", make_rng)


def values(repertoire):
    return [app.pitch_movement(ball) for ball in repertoire]


def assert_invariants(before, after):
    assert len(after) == len(before)
    assert app.primary_total_movement(after) == app.primary_total_movement(before)
    for old, new in zip(before, after, strict=True):
        if old.get("kind") != "breaking" or old.get("is_second_pitch"):
            assert old == new
        assert {k: v for k, v in old.items() if k not in {"movement", "level"}} == {
            k: v for k, v in new.items() if k not in {"movement", "level"}
        }
        assert new["level"] == new["movement"]
        if new.get("kind") == "breaking":
            limits = app.BREAKING_BY_NAME[new["name"]]
            assert int(limits.get("min_movement", 1)) <= new["movement"] <= int(limits.get("max_movement", 7))
    checked = copy.deepcopy(after)
    app.enforce_second_pitch_movement_order(checked)
    assert checked == after


@pytest.mark.parametrize("year", [1, 2])
def test_young_moves_exactly_four_to_three(monkeypatch, year):
    fixed_draw(monkeypatch, 0)
    original = first(("フォーク", 4), ("カーブ", 2), ("スライダー", 2))
    after = adjust(original, year)
    assert values(after) == [3, 3, 2]
    assert values(original) == [4, 2, 2]
    assert_invariants(original, after)


def test_young_respects_secondary_and_high_peaks(monkeypatch):
    fixed_draw(monkeypatch, 0)
    limited = balls(("フォーク", 4, False), ("Vスライダー", 4, True), ("カーブ", 2, False))
    strong = first(("フォーク", 5), ("カーブ", 2), ("スライダー", 2))
    no_room = first(("フォーク", 4), ("スライダー", 3))
    for original in (limited, strong, no_room):
        assert adjust(original, 1) == original
    ordinary = balls(("フォーク", 4, False), ("Vスライダー", 3, True), ("カーブ", 2, False))
    after = adjust(ordinary, 2)
    assert values(after) == [3, 3, 3]
    assert_invariants(ordinary, after)


def test_young_can_transfer_two_peaks_without_creating_another(monkeypatch):
    fixed_draw(monkeypatch, 0)
    original = first(("フォーク", 4), ("スライダー", 4), ("カーブ", 1))
    after = adjust(original, 2)
    assert values(after) == [3, 3, 3]
    assert_invariants(original, after)


@pytest.mark.parametrize("year", [4, 5, 6, 7])
def test_mid_career_creates_four_without_changing_repertoire(monkeypatch, year):
    fixed_draw(monkeypatch, 0)
    original = balls(("フォーク", 3, False), ("スライダー", 3, False), ("Hスライダー", 3, True), ("カーブ", 2, False))
    after = adjust(original, year)
    assert values(after) == [4, 3, 3, 1]
    assert_invariants(original, after)


def test_lower_limit_blocks_mid_career_transfer(monkeypatch):
    fixed_draw(monkeypatch, 0)
    original = balls(("フォーク", 3, False), ("スライダー", 1, False))
    assert adjust(original, 4) == original


@pytest.mark.parametrize("age,year", [(18, 1), (19, 2), (25, 3), (25, 8), (39, 20), (25, None), (25, 0)])
def test_untargeted_age_and_tenure_are_exactly_unchanged(age, year):
    original = first(("フォーク", 4), ("カーブ", 2), ("スライダー", 2))
    assert adjust(original, year, age=age) is original


def test_mature_rates_differ_by_role_and_tenure(monkeypatch):
    fixed_draw(monkeypatch, 0.18)
    original = first(("フォーク", 3), ("カーブ", 2), ("スライダー", 2))
    assert adjust(original, 4, position="先発") == original
    assert adjust(original, 6, position="先発") != original
    assert adjust(original, 4, position="中継ぎ") != original
    assert adjust(original, 4, position="抑え") != original


def test_domestic_generation_changes_only_first_movement(monkeypatch):
    master = app.load_master_data()
    seeds = range(1, 151)
    current = [app.generate_player("投手", "架空球団用", master, seed=seed) for seed in seeds]
    monkeypatch.setattr(app, "fictional_tenure_pitch_movement", lambda balls, **kw: balls)
    baseline = [app.generate_player("投手", "架空球団用", master, seed=seed) for seed in seeds]
    changed = 0
    for old, new in zip(baseline, current, strict=True):
        assert {k: v for k, v in old.items() if k != "breaking_balls"} == {
            k: v for k, v in new.items() if k != "breaking_balls"
        }
        if old["breaking_balls"] != new["breaking_balls"]:
            changed += 1
            assert old["roster_origin"] == "domestic"
            assert old["age"] >= 20 and old["npb_years"] in (1, 2, 4, 5, 6, 7)
            assert_invariants(old["breaking_balls"], new["breaking_balls"])
    assert changed
