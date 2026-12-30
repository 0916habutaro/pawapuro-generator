from copy import deepcopy
import pytest
import app
from generator import team_role_stamina_fit as fit
from generator import team_pitcher_age_role_fit, team_special_finish_fit, team_starter_rating_shape_fit


class Rng:
    def random(self): return 0.0
    def randint(self, a, b): return a


def player(stamina, age=28, years=6, position="先発", foreign=False, **kwargs):
    return dict(role="投手", position=position, category="助っ人外国人用" if foreign else "架空球団用",
                roster_origin="foreign_import" if foreign else "domestic", age=age, npb_years=years,
                seed=1, weakness_profile="", archetype="バランス", special_abilities=["キレ○"],
                abilities={"スタミナ":app.ability(stamina),"コントロール":app.ability(55)}, uniform_number="11",
                breaking_balls=[app.make_breaking_ball("カーブ",3,False,1)]) | kwargs


def run(cards):
    fit.adjust(cards, make_sub_rng=lambda *args:Rng(), ability=app.ability,
               ability_numeric_value=app.ability_numeric_value)


@pytest.mark.parametrize("value,age,years,expected",[
    (85,21,3,60), (82,25,3,65), (50,20,2,44),
    (40,21,3,39), (35,19,1,35),
    (50,26,6,53), (65,26,6,69),
    (58,28,9,61), (65,30,10,69),
    (55,30,7,55), (55,30,8,55),
    (55,33,12,58), (62,33,12,64),
    (78,39,16,63), (55,39,16,55),
])
def test_domestic_starter_values(value,age,years,expected):
    p=player(value,age,years)
    old=deepcopy(p)
    run([p])
    assert p==old | {"abilities":old["abilities"]|{"スタミナ":app.ability(expected)}}


@pytest.mark.parametrize("value,age,foreign,expected", [
    (50,23,False,48), (42,24,False,40), (46,32,False,48),
    (50,29,False,50), (54,31,True,51), (54,29,True,54),
])
def test_middle(age,value,foreign,expected):
    p=player(value,age,position="中継ぎ",foreign=foreign)
    run([p]);assert p["abilities"]["スタミナ"]==app.ability(expected)


@pytest.mark.parametrize("value,foreign,expected",[(25,False,39),(37,False,40),(43,False,45),(54,False,52),
                                                    (54,True,50),(48,True,47),(39,True,41)])
def test_closer(value,foreign,expected):
    p=player(value,position="抑え",foreign=foreign)
    run([p]);assert p["abilities"]["スタミナ"]==app.ability(expected)


@pytest.mark.parametrize("kw",[
    {"foreign":True},
    {"role":"野手"},
    {"sub_positions":[{"position":"外野手"}]},
    {"category":"ドラフト候補用"},
    {"weakness_profile":"スタミナ不足"},
])
def test_starter_guard(kw):
    p=player(50,**kw);old=deepcopy(p);run([p]);assert p==old


def test_foreign_long_relief_not_compressed():
    p=player(60,age=31,position="中継ぎ",foreign=True,position_style="ロングリリーフ型")
    old=deepcopy(p);run([p]);assert p==old


def test_full_team_hook_changes_only_stamina(monkeypatch):
    # 最終段の投手と特能の仕上げは能力・変化量・特能を見て動くので、比べるときは前後とも止める
    for stage in (team_pitcher_age_role_fit, team_starter_rating_shape_fit, team_special_finish_fit):
        monkeypatch.setattr(stage, "adjust", lambda *a, **k: None)
    master=app.load_master_data()
    active=app.generate_team(20620101,master=master)
    monkeypatch.setattr(fit,"adjust",lambda *a,**k:None)
    baseline=app.generate_team(20620101,master=master)
    altered=0
    for a,b in zip(active["players"],baseline["players"],strict=True):
        if a!=b:
            altered+=1
            assert a["role"]=="投手"
            assert {k:v for k,v in a.items() if k!="abilities"}=={k:v for k,v in b.items() if k!="abilities"}
            assert {k:v for k,v in a["abilities"].items() if k!="スタミナ"}=={k:v for k,v in b["abilities"].items() if k!="スタミナ"}
    assert altered


class RareRng(Rng):
    def random(self): return 0.99


@pytest.mark.parametrize("value,age,years,expected",[(88,24,2,65),(90,40,17,63),(85,37,12,63)])
def test_exceptional_young_and_old_upper_tails_are_compressed(value,age,years,expected):
    assert fit.starter_value(value,age,years,False,RareRng())==expected
