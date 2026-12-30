import copy
import random

import pytest

import app
from generator import foreign_names, team_pitcher_age_role_fit, team_special_finish_fit, team_starter_rating_shape_fit


def test_first_draw_favors_the_decisive_pitch_without_consuming_shared_rng():
    master = app.load_master_data()
    assert app.sharp_breaking_ball_link_rate(0.14, 3) == pytest.approx(0.035)
    assert app.sharp_breaking_ball_link_rate(0.14, 4) == 0.14
    assert app.sharp_breaking_ball_link_rate(0.14, 5) > 0.40
    matches = []
    for seed in range(20):
        rng = random.Random(seed)
        before = rng.getstate()
        args = (master, "投手", "一軍控え級", [], {"球速": 150, "コントロール":58}, lambda n: True, "右|先発")
        base = app._fictional_adjust_specials(app.clone_rng(rng), *args, app.FICTIONAL_NOT_REAL_SPECIALS["投手"])
        new = app._fictional_adjust_specials(app.clone_rng(rng), *args, app.FICTIONAL_NOT_REAL_SPECIALS["投手"], primary_breaking_peak=5)
        assert rng.getstate() == before
        matches.append("キレ○" not in base and "キレ○" in new)
    assert any(matches)


def draft_card(*, level=5, specials=(), before=False, after=True, player_class="一軍控え級", weakness="", original_role="先発", original_seed=100):
    return {
        "role":"投手","position":"先発","roster_origin":"domestic","nationality":"日本","seed":100,
        "player_class":player_class,"weakness_profile":weakness,"special_abilities":list(specials),
        "breaking_balls":[{"kind":"breaking","movement":level},
                         {"kind":"breaking","movement":7,"is_second_pitch":True}],
        app._TEAM_SHARP_PROPOSAL:(original_seed,original_role,before,after),
    }


@pytest.mark.parametrize("card,expected",[
    (draft_card(), ["キレ○"]),
    (draft_card(specials=["抜け球"]), ["抜け球"]),
    (draft_card(level=3), []),
    (draft_card(level=3,specials=["キレ○"],before=True,after=False), []),
    (draft_card(level=3,specials=["キレ○"],before=True,after=False,player_class="一軍主力級"), ["キレ○"]),
    (draft_card(weakness="変化量不足"), []),
    (draft_card(original_role="中継ぎ"), []),
    (draft_card(original_seed=99), []),
    (draft_card(specials=["キレ○","牽制○"]), ["キレ○","牽制○"]),
])
def test_finalize_only_changes_eligible_kire(card, expected):
    p = copy.deepcopy(card)
    app.finalize_team_sharp_draw([p],app.load_master_data())
    states = {k:v for k,v in card.items() if k != app._TEAM_SHARP_PROPOSAL}
    assert p == states | {"special_abilities":expected}


def test_roster_is_equal_with_early_plan_enabled_or_disabled(monkeypatch):
    # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
    monkeypatch.setattr(foreign_names, "imported_db_ready", lambda *a, **k: False)
    # 最終段の投手と特能の仕上げは能力・変化量・特能を見て動くので、比べるときは前後とも止める
    for stage in (team_pitcher_age_role_fit, team_starter_rating_shape_fit, team_special_finish_fit):
        monkeypatch.setattr(stage, "adjust", lambda *a, **k: None)
    master = app.load_master_data()
    active = app.generate_team(20376002, master=master)
    monkeypatch.setattr(app,"sharp_breaking_ball_link_rate",lambda rate, peak:rate)
    baseline = app.generate_team(20376002, master=master)
    assert set(active)==set(baseline)
    assert {k:v for k,v in active.items() if k not in {"elapsed_seconds","players"}} == {
        k:v for k,v in baseline.items() if k not in {"elapsed_seconds","players"}}
    flips = 0
    for a,b in zip(active["players"],baseline["players"],strict=True):
        different = set(a["special_abilities"]) ^ set(b["special_abilities"])
        if not different:
            assert a == b
            continue
        assert different == {"キレ○"}
        assert a["role"] == "投手" and app.tenure_floor.is_counted(a)
        assert a == b | {"special_abilities":a["special_abilities"]}
        flips+=1
    assert flips


def test_individual_does_not_prepare_team_proposal():
    p = app.generate_player("投手","架空球団用",app.load_master_data(),seed=20376001)
    assert app._TEAM_SHARP_PROPOSAL not in p
    assert app._team_sharp_draw_enabled.get() is False
