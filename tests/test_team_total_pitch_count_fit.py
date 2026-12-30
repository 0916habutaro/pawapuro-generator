from copy import deepcopy

import pytest
import app
from generator import team_total_pitch_count_fit as fit
from generator import team_pitcher_age_role_fit, team_special_finish_fit, team_starter_rating_shape_fit


def ball(name, movement, second=False):
    return app.make_breaking_ball(name, movement, second, 2 if second else 1)


def pitcher(balls, *, position="先発", foreign=False, **kw):
    return dict(role="投手", position=position, seed=100, category="助っ人外国人用" if foreign else "架空球団用",
                roster_origin="foreign_import" if foreign else "domestic",
                batting_throwing="右投右打", age=27, weakness_profile="",
                abilities={"球速": "152 km/h", "コントロール": {"value": 55}}, special_abilities=["キレ○"],
                uniform_number="12", breaking_balls=balls) | kw


class Rng:
    def random(self): return 0.0


def run(cards, add=None):
    if add is None:
        add = lambda p, first, level, rng: ball("カーブ", level)
    fit.adjust(cards, make_sub_rng=lambda *a:Rng(), team_pitcher_role=lambda p:p["position"],
               pitch_movement=app.pitch_movement, breaking_by_name=app.BREAKING_BY_NAME,
               add_pitch=add)


@pytest.mark.parametrize("position", ["先発", "中継ぎ", "抑え"])
@pytest.mark.parametrize("extra", [ball("カットボール",1,True), {"kind":"second_fastball","name":"ツーシームファスト"}])
def test_trim_only_fourth_secondary(position,extra):
    p=pitcher([ball("スライダー",4),ball("カーブ",3),ball("フォーク",3),extra],position=position)
    before=deepcopy(p);run([p])
    assert p==before | {"breaking_balls":before["breaking_balls"][:3]}


def test_trim_weak_unpaired_primary_preserves_secondary_and_peak():
    p=pitcher([ball("スライダー",4),ball("カーブ",1),ball("フォーク",3),ball("カットボール",1,True)])
    run([p])
    assert p["breaking_balls"]==[ball("スライダー",4),ball("フォーク",4),ball("カットボール",1,True)]


def test_foreign_shallow_repertoire_adds_only_level_one():
    p=pitcher([ball("スライダー",4),ball("フォーク",2)],foreign=True,weakness_profile="球種不足")
    run([p])
    assert p["breaking_balls"][-1]==ball("カーブ",1)


def test_four_primary_pitches_untouched():
    p=pitcher([ball("スライダー",4),ball("カーブ",2),ball("フォーク",3),ball("Hシュート",2)])
    before=deepcopy(p);run([p]);assert p==before


@pytest.mark.parametrize("position",["中継ぎ","抑え"])
def test_one_pitch_relief_keeps_decisive_pitch(position):
    p=pitcher([ball("スライダー",4)],position=position,weakness_profile="球種不足",age=19)
    before=deepcopy(p);run([p]);assert p==before | {"breaking_balls":[*before["breaking_balls"],ball("カーブ",1)]}


def test_dual_relief_aptitude_is_same_cohort_for_one_pitch_floor():
    p=pitcher([ball("フォーク",3)],position="中継ぎ")
    fit.adjust([p],make_sub_rng=lambda *a:Rng(),team_pitcher_role=lambda p:"抑え",
               pitch_movement=app.pitch_movement,breaking_by_name=app.BREAKING_BY_NAME,
               add_pitch=lambda p,first,level,rng:ball("カーブ",level))
    assert len(p["breaking_balls"])==2


def test_domestic_right_starter_adds_and_transfers_only_non_peak():
    p=pitcher([ball("スライダー",4),ball("フォーク",2)])
    run([p]);assert p["breaking_balls"]==[ball("スライダー",4),ball("フォーク",1),ball("カーブ",1)]


def test_foreign_starter_adds_new_direction_without_reducing_decisive_pitch():
    p=pitcher([ball("スライダー",4),ball("フォーク",2)],foreign=True)
    before=deepcopy(p);run([p]);assert p==before | {"breaking_balls":[*before["breaking_balls"],ball("カーブ",2)]}


@pytest.mark.parametrize("kw",[
    {"foreign":True,"position":"中継ぎ"},
    {"batting_throwing":"左投左打"},
    {"weakness_profile":"球種不足"},
    {"category":"ドラフト候補用"},
    {"sub_positions":[{"position":"外野手"}]},
    {"role":"野手"},
    {"age":19},
])
def test_noneligible_cards_not_changed(kw):
    p=pitcher([ball("スライダー",4),ball("フォーク",2)],**kw)
    before=deepcopy(p);run([p]);assert p==before


@pytest.mark.parametrize("hand",["右投右打","左投左打"])
@pytest.mark.parametrize("foreign",[False,True])
def test_real_pitch_tables_only_choose_legal_new_direction(hand,foreign):
    p=pitcher([ball("スライダー",4),ball("フォーク",2)],foreign=foreign,batting_throwing=hand)
    for seed in range(20):
        new=app.team_total_pitch_count_add(p,p["breaking_balls"],1,app.make_sub_rng(seed,"test"))
        assert new is not None
        assert new["direction_code"] not in {"1","3"}
        assert app.is_pitch_allowed_for_generation(new["direction_code"],new["name"],hand)
        assert new["movement"]==1


def test_full_team_hook_changes_only_pitches(monkeypatch):
    # 最終段の投手と特能の仕上げは能力・変化量・特能を見て動くので、比べるときは前後とも止める
    for stage in (team_pitcher_age_role_fit, team_starter_rating_shape_fit, team_special_finish_fit):
        monkeypatch.setattr(stage, "adjust", lambda *a, **k: None)
    master=app.load_master_data()
    active=app.generate_team(20530101,master=master)
    monkeypatch.setattr(fit,"adjust",lambda *a,**k:None)
    baseline=app.generate_team(20530101,master=master)
    altered=0
    for a,b in zip(active["players"],baseline["players"],strict=True):
        if a!=b:
            altered+=1
            assert a["role"]=="投手"
            assert {k:v for k,v in a.items() if k!="breaking_balls"}=={k:v for k,v in b.items() if k!="breaking_balls"}
    assert altered
