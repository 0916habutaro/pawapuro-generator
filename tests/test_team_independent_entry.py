"""B04: 球団生成における独立・クラブ経由の入団経歴。"""
from collections import Counter

import pytest

import app
from generator import foreign_names


def career(age, seed, *, team_mode=False, player_class="", role="野手", category="架空球団用"):
    return app.generate_career_history(
        category=category, role=role, age=age, seed=seed,
        player_class=player_class, team_mode=team_mode,
    )


def test_team_independent_route_reaches_later_entry_ages_without_reassigning_other_routes():
    old, revised = Counter(), Counter()
    for seed in range(5_000):
        before, after = career(24, seed), career(24, seed, team_mode=True)
        # 経路は個別生成と同じ（実在の年齢ごとの割合）。球団生成で変わるのは独立・クラブの入団年齢だけ。
        assert before["entry_route"] == after["entry_route"]
        if before != after:
            assert after["entry_route"] == "独立・クラブ"
        if before["entry_route"] == "独立・クラブ":
            old[before["pro_entry_age"]] += 1
        if after["entry_route"] == "独立・クラブ":
            revised[after["pro_entry_age"]] += 1
    assert set(old) == {20, 21, 22}
    assert set(revised) == {20, 21, 22, 23, 24}
    # 旧仕様では24歳の独立・クラブ経由からNPB2年目が作れなかった。
    assert revised[23] >= 80
    # 実在（2022〜2026年版）の野手の24〜25歳の独立・クラブは約6.7%。
    assert 0.05 <= sum(revised.values()) / 5_000 <= 0.08


@pytest.mark.parametrize("category", ["ドラフト候補用", "助っ人外国人用"])
def test_team_independent_calibration_does_not_affect_other_categories(category):
    for role in ("投手", "野手"):
        for seed in range(100):
            old = career(25, seed, category=category, role=role)
            assert career(25, seed, category=category, role=role, team_mode=True) == old


def test_team_entry_age_cannot_exceed_current_age_or_remove_class_limit():
    for age in (18, 19, 20, 22, 23, 24, 25, 26, 35, 40):
        for seed in range(600):
            data = career(age, seed, team_mode=True)
            assert 1 <= data["pro_years"] == age - data["pro_entry_age"] + 1
            if data["entry_route"] == "独立・クラブ":
                assert 20 <= data["pro_entry_age"] <= min(age, 26)
            if age <= 26:
                young = career(age, seed, team_mode=True, player_class="若手素材型")
                assert 1 <= young["pro_years"] <= 6


def test_team_b04_does_not_change_roster_selection_or_core_abilities(monkeypatch):
    # B04単体の差を測る。編成後の年数別下限は専用テストで検証する。
    # 年数の人数の上限も止める（年数で採否が決まるので、年数が変わると選手も変わる。test_team_age_structure で検証する）。
    monkeypatch.setattr(app, "TEAM_TENURE_SOFT_CAPS", ())
    monkeypatch.setattr(app, "adjust_team_tenure_minimums", lambda *_args: None)
    monkeypatch.setattr(app, "adjust_team_tenure_caps", lambda *_args, **_kwargs: None)
    # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
    monkeypatch.setattr(foreign_names, "imported_db_ready", lambda *_args, **_kwargs: False)
    master = app.load_master_data()
    seed = 20280810
    after = app.generate_team(seed, master=master)
    amended = app.generate_career_history

    def standalone_history(**kwargs):
        return amended(**{**kwargs, "team_mode": False})

    monkeypatch.setattr(app, "generate_career_history", standalone_history)
    before = app.generate_team(seed, master=master)
    for key in ("targets", "actual", "class_targets", "type_targets", "warnings", "relaxed", "name_retries"):
        assert before[key] == after[key], key
    origin = ("entry_route", "pro_entry_age", "pro_years", "npb_years", "npb_first_entry_year", "npb_stint_start_year")
    tenure_effects = {*origin, "abilities", "breaking_balls", "special_abilities", "uniform_number"}
    assert len(before["players"]) == len(after["players"])
    changed = 0
    for p, q in zip(before["players"], after["players"]):
        if p["roster_origin"] != "domestic" or not any(p[k] != q[k] for k in origin):
            assert {k: v for k, v in p.items() if k != "uniform_number"} == {
                k: v for k, v in q.items() if k != "uniform_number"
            }
            continue
        changed += 1
        assert q["entry_route"] == "独立・クラブ"
        assert q["npb_years"] == q["age"] - q["pro_entry_age"] + 1 == q["pro_years"]
        assert {k: v for k, v in p.items() if k not in tenure_effects} == {
            k: v for k, v in q.items() if k not in tenure_effects
        }
        assert {k: v for k, v in p["abilities"].items() if k != "ranked_specials"} == {
            k: v for k, v in q["abilities"].items() if k != "ranked_specials"
        }
        assert {k: v for k, v in p["abilities"]["ranked_specials"].items() if k != "回復"} == {
            k: v for k, v in q["abilities"]["ranked_specials"].items() if k != "回復"
        }
    assert changed
