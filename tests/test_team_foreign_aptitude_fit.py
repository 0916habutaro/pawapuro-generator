import copy
from collections import Counter

import pandas as pd
import pytest

import app
from generator import team_foreign_aptitude_fit as fit
from generator.team import team_composition_counts

KEYS = app.PITCHER_APTITUDE_KEYS


def pitcher(seed=1, position="先発", marks="◎--", **extra):
    values = dict(zip(KEYS, marks, strict=True))
    return {"role": "投手", "position": position, "category": "助っ人外国人用", "roster_origin": "foreign_import", "seed": seed,
            "special_abilities": ["四球"], "uniform_number": "42", **values,
            "abilities": {"球速": "155 km/h", "スタミナ": app.ability(60), **values}, **extra}


def marks(p):
    return "".join(p[key] for key in KEYS)


def apply(players):
    counters = Counter()
    fit.adjust(players, make_sub_rng=app.make_sub_rng, diagnostics=counters)
    return counters


@pytest.mark.parametrize("position,before,draw,after", [
    # 先発: 69% は中継ぎも◎、11% は中継ぎ・抑えとも◎、20% はそのまま
    ("先発", "◎--", 0.0, "◎◎-"), ("先発", "◎○-", 0.68, "◎◎-"), ("先発", "◎○-", 0.70, "◎◎◎"),
    ("先発", "◎--", 0.79, "◎◎◎"), ("先発", "◎○-", 0.81, "◎○-"), ("先発", "◎--", 0.99, "◎--"),
    # 救援: 抑えが◎でない投手の 30% を抑え◎に
    ("中継ぎ", "-◎-", 0.0, "-◎◎"), ("中継ぎ", "○◎○", 0.29, "○◎◎"), ("中継ぎ", "-◎○", 0.31, "-◎○"),
    ("抑え", "-◎◎", 0.0, "-◎◎"), ("抑え", "○◎◎", 0.99, "○◎◎"),
])
def test_marks(position, before, draw, after):
    p = pitcher(position=position, marks=before)

    class Fixed:
        def random(self):
            return draw

    fit.adjust([p], make_sub_rng=lambda seed, name: Fixed())
    assert marks(p) == after
    assert "".join(p["abilities"][key] for key in KEYS) == after


def test_rates():
    starters = [pitcher(seed) for seed in range(20000)]
    relievers = [pitcher(seed, "中継ぎ", "-◎○") for seed in range(20000)]
    apply(starters + relievers)
    share = {key: count / 20000 for key, count in Counter(map(marks, starters)).items()}
    assert share == pytest.approx({"◎◎-": 0.69, "◎◎◎": 0.11, "◎--": 0.20}, abs=0.015)
    assert sum(marks(p) == "-◎◎" for p in relievers) / 20000 == pytest.approx(0.30, abs=0.015)


@pytest.mark.parametrize("extra", [{"roster_origin": "domestic", "category": "架空球団用"}, {"role": "野手", "position": "外野手"}])
def test_scope(extra):
    players = [pitcher(seed, **extra) for seed in range(50)]
    before = copy.deepcopy(players)
    assert not apply(players)
    assert players == before


def test_only_marks_change_and_result_is_deterministic():
    players = [pitcher(seed, position, m) for seed, (position, m) in enumerate([("先発", "◎○-"), ("中継ぎ", "-◎-"), ("抑え", "-◎◎")] * 30)]
    before, again = copy.deepcopy(players), copy.deepcopy(players)
    counters = apply(players)
    # 並び順によらず、同じ選手は同じ結果になる
    apply(again[::-1])
    assert players == again and counters
    for p, q in zip(players, before, strict=True):
        assert {k: v for k, v in p.items() if k not in (*KEYS, "abilities")} == {k: v for k, v in q.items() if k not in (*KEYS, "abilities")}
        assert {k: v for k, v in p["abilities"].items() if k not in KEYS} == {k: v for k, v in q["abilities"].items() if k not in KEYS}


def test_generate_team_changes_only_foreign_pitcher_marks(monkeypatch):
    """球団生成で、外国人投手の適性の印と、球団の抑え適性ありの人数だけが動く（seed 1〜3）。"""
    master = app.load_master_data()
    raised = 0
    for seed in range(1, 4):
        after = app.generate_team(seed, master=master)
        with monkeypatch.context() as m:
            m.setattr(fit, "adjust", lambda *a, **k: None)
            before = app.generate_team(seed, master=master)
        assert after["actual"]["closer_aptitude"] == team_composition_counts(after["players"])["closer_aptitude"]
        for team in (before, after):
            team.pop("elapsed_seconds")
        assert {k: v for k, v in after["actual"].items() if k != "closer_aptitude"} == {k: v for k, v in before["actual"].items() if k != "closer_aptitude"}
        assert {k: v for k, v in after.items() if k not in ("players", "actual")} == {k: v for k, v in before.items() if k not in ("players", "actual")}
        for p, q in zip(after["players"], before["players"], strict=True):
            if p == q:
                continue
            raised += 1
            assert fit.eligible(p)
            for key in KEYS:
                assert p[key] == p["abilities"][key] and p[key] in (q[key], "◎")
                p[key] = p["abilities"][key] = q[key]
            assert p == q
            assert not app.special_constraint_violations(p)
    assert raised


def test_starters_with_every_mark_stay_starters_in_team_analysis():
    p = pitcher(marks="◎◎◎")
    assert app.team_pitcher_role(p) == "先発"
    # ほかは今までどおり適性の印で決める
    assert app.team_pitcher_role(pitcher(marks="○◎-")) == "中継ぎ"
    assert app.team_pitcher_role(pitcher(position="中継ぎ", marks="-◎-")) == "中継ぎ"
    assert app.team_pitcher_role(pitcher(position="中継ぎ", marks="○◎◎")) == "抑え"


def test_dev_roster_is_untouched(monkeypatch):
    called = []
    monkeypatch.setattr(fit, "adjust", lambda *a, **k: called.append(1))
    app.generate_team(1, roster_version="young_ss_v2")
    assert not called


def test_check_counts_the_mark_sets():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import check_foreign_balance as check

    sets = ["◎○-"] * 2 + ["◎◎-"] * 3 + ["◎◎◎"] + ["○◎○"] * 2 + ["-◎◎"] * 2
    result = check.Result("x")
    check.aptitude_rows(result, pd.DataFrame([dict(zip(KEYS, m, strict=True)) for m in sets]))
    assert {c.id.rsplit(".", 1)[1]: c.value for c in result.checks} == {"先": 0.2, "先中": 0.3, "先中抑": 0.1, "中": 0.2, "中抑": 0.2}
