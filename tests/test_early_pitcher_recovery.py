"""架空球団の国内投手に限り、回復の引き直しにNPB年数を反映する。"""
import random

import pytest

import app


MASTER = app.load_master_data()


def test_recovery_uses_npb_tenure_and_preserves_tail_weights_and_order():
    for role in ("先発", "救援"):
        base = app.FICTIONAL_PITCHER_RANKED_WEIGHTS[f"回復_{role}"].copy()
        original = base.copy()
        for year in (None, 0, 4, 8, 17):
            assert app.early_pitcher_recovery_weights(base, year, reliever=role == "救援") == original
        for year in range(1, 4):
            adjusted = app.early_pitcher_recovery_weights(base, year, reliever=role == "救援")
            assert list(adjusted) == list(original)
            assert base == original
            assert all(value >= 0 for value in adjusted.values())
            assert sum(adjusted.values()) == pytest.approx(sum(original.values()))
            assert all(adjusted[k] == original[k] for k in "AFG")
            following = app.early_pitcher_recovery_weights(base, year + 1, reliever=role == "救援")
            for letters in ("BC", "BCD"):
                assert 0 < sum(adjusted[k] for k in letters) < sum(following[k] for k in letters)


def test_recovery_tilt_stays_ordered_even_for_very_strong_pitchers():
    for role in ("先発", "救援"):
        base = app.FICTIONAL_PITCHER_RANKED_WEIGHTS[f"回復_{role}"]
        for year in (1, 2, 3):
            previous = (0.0, 0.0)
            for tilt in (-3, -1, 0, 0.5, 1.0, 2.0, 3.0):
                weights = app.early_pitcher_recovery_weights(
                    app.fictional_ability_rank_weights(base, tilt), year, reliever=role == "救援",
                )
                current = tuple(sum(weights[k] for k in letters) / sum(weights.values()) for letters in ("ABC", "ABCD"))
                assert all(x > y for x, y in zip(current, previous))
                previous = current


def test_reliever_scale_softens_both_cumulative_reductions():
    base = app.FICTIONAL_PITCHER_RANKED_WEIGHTS["回復_救援"]
    for year in (1, 2, 3):
        full = app.early_pitcher_recovery_weights(base, year)
        softened = app.early_pitcher_recovery_weights(base, year, reliever=True)
        for ranks in ("BC", "BCD"):
            a, b, c = (sum(weights[k] for k in ranks) for weights in (full, softened, base))
            assert a < b < c
            assert (c - b) / (c - a) == pytest.approx(app.FICTIONAL_EARLY_RELIEVER_RECOVERY_SCALE)


@pytest.mark.parametrize("position", ("先発", "中継ぎ", "抑え"))
def test_recovery_changes_only_its_own_rank_and_consumes_no_extra_randomness(position):
    def draw(year):
        rng = random.Random(77)
        result = app.fictional_ranked_specials(
            rng, MASTER, ["回復", "打たれ強さ"], app.FICTIONAL_PITCHER_RANKED_WEIGHTS,
            "一軍主力級", {}, lambda group: 0,
            weights_key=lambda group: app.fictional_pitcher_ranked_weights_key(group, position, "右投右打"),
            role="投手", age=24, npb_years=year,
        )
        return result["打たれ強さ"], rng.getstate()

    assert draw(1) == draw(2) == draw(3) == draw(4) == draw(None)


def test_single_player_scope_and_unchanged_non_recovery_data(monkeypatch):
    def sample():
        return [app.generate_player("投手", "架空球団用", MASTER, seed=seed) for seed in range(1, 101)] + [
            app.generate_player(role, category, MASTER, seed=seed)
            for role, category in (("野手", "架空球団用"), ("投手", "ドラフト候補用"), ("投手", "助っ人外国人用"))
            for seed in range(1, 6)
        ]

    after = sample()
    monkeypatch.setattr(app, "FICTIONAL_EARLY_PITCHER_RECOVERY", {})
    before = sample()
    changed = set()
    for old, new in zip(before, after):
        if old == new:
            continue
        assert old["role"] == "投手" and old["category"] == "架空球団用"
        assert old["roster_origin"] == "domestic"
        changed.add(old["npb_years"])
        previous = old["abilities"]["ranked_specials"].pop("回復")
        current = new["abilities"]["ranked_specials"].pop("回復")
        assert previous[-1] < current[-1]
        assert old == new
    assert changed == {1, 2, 3}



def test_softening_only_changes_early_domestic_relief_recovery(monkeypatch):
    cases = (
        ("投手", "架空球団用", range(1, 181)),
        ("野手", "架空球団用", range(1, 6)),
        ("投手", "ドラフト候補用", range(1, 6)),
        ("投手", "助っ人外国人用", range(1, 6)),
    )

    def sample():
        return [app.generate_player(role, category, MASTER, seed=seed) for role, category, seeds in cases for seed in seeds]

    after = sample()
    monkeypatch.setattr(app, "FICTIONAL_EARLY_RELIEVER_RECOVERY_SCALE", 1.0)
    before = sample()
    changed_positions = set()
    for old, new in zip(before, after):
        if old == new:
            continue
        assert old["role"] == "投手" and old["category"] == "架空球団用"
        assert old["roster_origin"] == "domestic" and old["npb_years"] in (1, 2, 3)
        assert old["position"] in ("中継ぎ", "抑え")
        changed_positions.add(old["position"])
        previous = old["abilities"]["ranked_specials"].pop("回復")
        current = new["abilities"]["ranked_specials"].pop("回復")
        assert current[-1] < previous[-1]
        assert old == new
    assert "中継ぎ" in changed_positions
