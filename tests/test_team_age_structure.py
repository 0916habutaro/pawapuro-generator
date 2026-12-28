"""球団ごとの年齢構成（docs/洗い出し結果_2026-12-27_改修指示.md の PR 3）。"""
import random
import statistics
import sys
from collections import Counter
from pathlib import Path

import pytest

import app
from generator import team as team_lib
from generator import team_foreign_age_tenure_fit as foreign_age

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import validate_team_mode as check  # noqa: E402

BANDS = [band for band, _low, _high in team_lib.AGE_BANDS]
# 最終段で外国人の野手の年齢帯が動く seed（数え直す前は、構成の表と実際の選手がずれていた）
FOREIGN_AGE_SEEDS = (2, 16, 23)


@pytest.fixture(scope="module")
def master():
    return app.load_master_data()


# ---------------------------------------------------------------- 3-1 球団ごとの幅
def test_team_shares_move_from_the_mean_to_one_real_team():
    mean = team_lib.real_age_band_shares()
    assert team_lib.team_age_band_shares(random.Random(1), 0.0) == pytest.approx(mean)
    row = random.Random(1).choice(team_lib.load_real_age_birth()["team_age_bands"])
    whole = team_lib.team_age_band_shares(random.Random(1), 1.0)
    assert whole == pytest.approx({band: row[band] / sum(row[b] for b in BANDS) for band in BANDS})
    half = team_lib.team_age_band_shares(random.Random(1), 0.5)
    assert half == pytest.approx({band: (mean[band] + whole[band]) / 2 for band in BANDS})


def test_team_shares_keep_the_mean_and_the_real_width():
    rng = random.Random(7)
    rows = [team_lib.team_age_band_shares(rng, team_lib.AGE_BAND_TEAM_SPREAD) for _ in range(4000)]
    mean = team_lib.real_age_band_shares()
    for band in BANDS:
        real = [row[band] / sum(row[b] for b in BANDS) for row in team_lib.load_real_age_birth()["team_age_bands"]]
        values = [row[band] for row in rows]
        assert statistics.fmean(values) == pytest.approx(mean[band], abs=0.004)
        assert statistics.pstdev(values) == pytest.approx(team_lib.AGE_BAND_TEAM_SPREAD * statistics.pstdev(real), rel=0.05)


def test_age_band_targets_use_the_given_shares():
    items = app.TEAM_ROSTER_AGE_WEIGHTS
    args = (62, dict.fromkeys(BANDS, 0), items, items)
    base = team_lib.age_band_targets(*args, random.Random(3))
    assert base == team_lib.age_band_targets(*args, random.Random(3), team_lib.real_age_band_shares())
    young = team_lib.real_age_band_shares() | {"age_u22": 0.30}
    moved = team_lib.age_band_targets(*args, random.Random(3), young)
    assert sum(moved.values()) == 62 and moved["age_u22"] > base["age_u22"] + 5


@pytest.mark.parametrize("color,spread", [("守備重視", team_lib.AGE_BAND_TEAM_SPREAD), ("若手育成", team_lib.AGE_BAND_TEAM_SPREAD_TILTED),
                                          ("ベテラン重視", team_lib.AGE_BAND_TEAM_SPREAD_TILTED)])
def test_age_colors_use_the_smaller_spread(monkeypatch, color, spread):
    class Stop(Exception):
        pass

    def spy(_rng, value):
        raise Stop(value)

    monkeypatch.setattr(app, "team_age_band_shares", spy)
    profile = team_lib.build_team_profile(5, color=color, sub_color="")
    with pytest.raises(Stop) as caught:
        app.generate_team(5, profile=profile)
    assert caught.value.args == (spread,)


# ---------------------------------------------------------------- 3-2・3-4 枠の抽選
class FakeRng:
    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value


class Captured(Exception):
    pass


def first_slot_accept(monkeypatch, group):
    """group の枠の、いちばん最初の候補に渡される accept を取り出す。"""
    def spy(role, category, *_args, accept=None, **_kwargs):
        if category == "架空球団用" and accept is not None and accept.keywords["slot"].group == group:
            raise Captured(accept)
        return original(role, category, *_args, accept=accept, **_kwargs)

    original = app.generate_player
    monkeypatch.setattr(app, "generate_player", spy)
    with pytest.raises(Captured) as caught:
        app.generate_team(1)
    return caught.value.args[0]


def test_tenure_soft_cap_rejects_only_before_the_hand_is_relaxed(monkeypatch):
    accept = first_slot_accept(monkeypatch, "捕手")
    info = {"stage": "position", "roster_origin": "domestic", "role": "野手", "position": "捕手", "age": 28, "npb_years": 10,
            "batting_throwing": "右投右打", "player_class": "一軍控え級", "nationality": "日本"}
    level = app.TEAM_MODE_RELAX_CLASS  # 選手格の残りに左右されないように、格はゆるめた段階で見る
    assert accept(info, level=level)
    monkeypatch.setattr(app, "TEAM_TENURE_SOFT_CAPS", ((9, 11, 0),))
    assert not accept(info, level=level)
    assert accept(info | {"npb_years": 8}, level=level) and accept(info | {"npb_years": 12}, level=level)
    assert accept(info | {"stage": "early"}, level=level)
    assert accept(info, level=level, final=True)
    assert accept(info, level=app.TEAM_MODE_RELAX_HAND)


def test_slot_age_tilt_lowers_the_early_rate(monkeypatch):
    accept = first_slot_accept(monkeypatch, "捕手")
    slot_accepts = accept.func
    closure = dict(zip(slot_accepts.__code__.co_freevars, slot_accepts.__closure__, strict=True))
    info = {"stage": "early", "roster_origin": "domestic", "role": "野手", "age": 28, "player_class": "一軍控え級"}
    # 先読みを止め、残り人数による間引き（1倍以下）を通る乱数の中で、枠の倍率だけで採否が変わることを見る
    monkeypatch.setitem(closure["lookahead"].cell_contents, "cells", None)
    closure["accept_rng"].cell_contents = FakeRng(0.0)
    assert accept(info, level=0)
    monkeypatch.setattr(app, "TEAM_SLOT_AGE_TILT", {"野手": {"age_26_29": 0.0}})
    assert not accept(info, level=0)
    monkeypatch.setattr(app, "TEAM_SLOT_AGE_TILT", {"野手": {"age_u22": 0.0}, "先発": {"age_26_29": 0.0}})
    assert accept(info, level=0)


def test_dev_roster_keeps_the_old_age_bands(monkeypatch):
    called = []
    monkeypatch.setattr(app, "team_age_band_shares", lambda *a: called.append(a))
    app.generate_team(1, roster_version="young_ss_v2")
    assert not called


# ---------------------------------------------------------------- 3-3 一塁手の投打
class CountingRng(random.Random):
    calls = 0

    def random(self):
        self.calls += 1
        return super().random()


def hands(category, position, n=20000):
    rng = CountingRng(11)
    counts = Counter(app.generate_batting_throwing(rng, "野手", position, category) for _ in range(n))
    return {key: value / n for key, value in counts.items()}, rng.calls / n


def test_first_base_hands_for_fictional_teams():
    share, calls = hands("架空球団用", "一塁手")
    left = sum(v for k, v in share.items() if k.startswith("左投"))
    assert left == pytest.approx(0.03, abs=0.005)
    assert set(share) == {"左投左打", "右投右打", "右投左打"}
    assert share["右投左打"] / (1 - left) == pytest.approx(0.27, abs=0.012)
    # 乱数を引く回数はほかのポジションと同じ
    assert calls == hands("架空球団用", "外野手")[1]


def test_outfield_and_draft_hands_stay():
    outfield, _ = hands("架空球団用", "外野手")
    assert outfield["左投左打"] == pytest.approx(0.145, abs=0.01)
    draft, _ = hands("ドラフト候補用", "一塁手")
    assert draft["左投左打"] == pytest.approx(0.14, abs=0.01)
    assert draft["右投左打"] / (1 - draft["左投左打"]) == pytest.approx(0.17, abs=0.012)
    assert draft["右投両打"] > 0


# ---------------------------------------------------------------- 構成の表と実際の選手
@pytest.mark.parametrize("seed", FOREIGN_AGE_SEEDS)
def test_composition_matches_the_final_players(master, seed):
    team = app.generate_team(seed, master=master)
    counts = team_lib.team_composition_counts(team["players"])
    assert team["actual"] == counts
    assert not any(team["relaxed"].values())
    assert {key: counts[key] for key in team["targets"]} == team["targets"]


def test_fitted_age_is_what_the_final_step_gives(master):
    changed = 0
    for seed in range(1, 40):
        players = app.generate_foreign_import_roster(seed, master)
        planned = [foreign_age.fitted_age(p, app.make_sub_rng) for p in players]
        before = [p["age"] for p in players]
        foreign_age.adjust_age(players, make_sub_rng=app.make_sub_rng, ability=app.ability, ability_numeric_value=app.ability_numeric_value)
        assert [p["age"] for p in players] == planned
        changed += before != planned
    assert changed


# ---------------------------------------------------------------- 判定
def record(ages, **extra):
    row = {f"comp_{key}": 1 for key, _label in team_lib.COMPOSITION_ITEMS} | {f"comp_{b}": n for b, n in zip(BANDS, ages, strict=True)}
    return row | {"color": "守備重視", "sub_color": "", "u22_pitchers": 5, "u22_relievers": 1, "mid_relievers": 6,
                  "avg_age": 27.0, "first_base_hands": ["右投右打", "右投左打", "左投左打", "右投右打"]} | extra


def test_check_finds_a_too_narrow_age_structure():
    real = [[row[b] for b in BANDS] for row in team_lib.load_real_age_birth()["team_age_bands"]]
    ids = {f"validate_team_mode.composition.{band}.{side}_real" for band in BANDS for side in ("p10", "p90")}

    def verdicts(records):
        _table, checks = check.composition_compare(records)
        return {c.id: c.low <= c.value <= c.high for c in checks.items if c.id in ids or ("relief_age" in c.id and c.kind != "参考")}

    wide = verdicts([record(ages, u22_relievers=1 + i % 2) for i, ages in enumerate(real)])
    assert ids < set(wide) and len(wide) == len(ids) + 2 and all(wide.values())
    # 全球団が平均のままだと、両端の判定が落ちる（これまでの「実在の最小〜最大の中」の判定では合格になっていた）
    narrow = verdicts([record((11, 17, 21, 13, 7), u22_relievers=3, mid_relievers=4.8)] * 60)
    assert not any(narrow[f"validate_team_mode.composition.{band}.p10_real"] for band in BANDS)
    assert not narrow["validate_team_mode.composition.relief_age.u22_share"]
    assert not narrow["validate_team_mode.composition.relief_age.26-29.mean"]


def test_check_leaves_out_the_age_colors():
    normal = [record((11, 17, 21, 13, 7))] * 10
    tilted = [record((25, 25, 10, 5, 4), color="若手育成"), record((25, 25, 10, 5, 4), sub_color="ベテラン重視")] * 10
    _table, checks = check.composition_compare(normal + tilted)
    values = {c.id: c.value for c in checks.items}
    assert values["validate_team_mode.composition.age_u22.p90_real"] == 11


def test_check_reports_reference_values():
    _table, checks = check.composition_compare([record((11, 17, 21, 13, 7), avg_age=26.0), record((11, 17, 21, 13, 7), avg_age=28.0),
                                                record((11, 17, 21, 13, 7), avg_age=32.0, color="ベテラン重視")])
    values = {c.id.removeprefix("validate_team_mode.composition."): c.value for c in checks.items if c.kind == "参考"}
    assert values == pytest.approx({"relief_age.u22_count": 1, "average_age.sd_plain": statistics.stdev((26, 28)),
                                    "average_age.sd_all": statistics.stdev((26, 28, 32)), "first_base.throw_left": 0.25, "first_base.bat_left": 0.5})
