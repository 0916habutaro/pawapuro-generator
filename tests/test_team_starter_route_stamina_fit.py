from copy import deepcopy
import pytest
import app
from generator import foreign_names
from generator import team_starter_route_stamina_fit as fit
from generator import team_pitcher_age_role_fit, team_special_finish_fit, team_starter_rating_shape_fit


class Rng:
    def random(self): return 0.0
    def randint(self,a,b): return a


def player(stamina, route="大卒", years=2, **kwargs):
    return dict(role="投手", position="先発", category="架空球団用", roster_origin="domestic",
                age=24, npb_years=years, seed=1, entry_route=route, weakness_profile="",
                archetype="バランス", abilities={"スタミナ":app.ability(stamina),"コントロール":app.ability(55)},
                special_abilities=["キレ○"], uniform_number="12", breaking_balls=[app.make_breaking_ball("フォーク",4,False,1)]) | kwargs


def run(cards):
    fit.adjust(cards,make_sub_rng=lambda *args:Rng(),ability=app.ability,
               ability_numeric_value=app.ability_numeric_value)


@pytest.mark.parametrize("route,value,weak,expected",[
    ("大卒",31,False,44),("社会人",36,False,44),("大卒",35,True,41),
    ("社会人",40,True,41),("大卒",47,False,52),("社会人",47,False,52),
    ("大卒",50,False,51),("大卒",60,False,60),("大卒",45,True,45),
    ("高卒",34,False,34),("高卒",48,False,48),
])
def test_young_route_floor_and_mid_band(route,value,weak,expected):
    p=player(value,route,weakness_profile="スタミナ不足" if weak else "")
    old=deepcopy(p);run([p])
    assert p==old | {"abilities":old["abilities"]|{"スタミナ":app.ability(expected)}}


@pytest.mark.parametrize("route,value,expected",[
    ("大卒",35,46),("大卒",48,53),("大卒",52,55),("大卒",66,71),("大卒",76,76),
    ("社会人",85,68),("社会人",75,63),("社会人",67,58),("社会人",61,55),("社会人",51,51),
    ("高卒",51,48),("高卒",61,55),("高卒",67,58),("高卒",73,73),
])
def test_middle_route_bands(route,value,expected):
    p=player(value,route,years=6)
    run([p]);assert p["abilities"]["スタミナ"]==app.ability(expected)


@pytest.mark.parametrize("kw",[
    {"years":8},{"years":0},{"route":"独立・クラブ"},{"position":"中継ぎ"},
    {"roster_origin":"foreign_import"},{"category":"ドラフト候補用"},{"role":"野手"},
    {"sub_positions":[{"position":"外野手"}]},
])
def test_other_cohorts_unchanged(kw):
    p=player(35,**kw);before=deepcopy(p);run([p]);assert p==before


def test_full_team_only_stamina_changes(monkeypatch):
    # 最終段の投手と特能の仕上げは能力・変化量・特能を見て動くので、比べるときは前後とも止める
    for stage in (team_pitcher_age_role_fit, team_starter_rating_shape_fit, team_special_finish_fit):
        monkeypatch.setattr(stage, "adjust", lambda *a, **k: None)
    # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
    monkeypatch.setattr(foreign_names,"imported_db_ready",lambda *a,**k:False)
    master=app.load_master_data()
    active=app.generate_team(20261016,master=master)
    monkeypatch.setattr(fit,"adjust",lambda *a,**k:None)
    baseline=app.generate_team(20261016,master=master)
    flips=0
    for a,b in zip(active["players"],baseline["players"],strict=True):
        if a!=b:
            flips+=1
            assert a["position"]=="先発" and a["roster_origin"]=="domestic"
            assert {k:v for k,v in a.items() if k!="abilities"}=={k:v for k,v in b.items() if k!="abilities"}
            assert {k:v for k,v in a["abilities"].items() if k!="スタミナ"}=={k:v for k,v in b["abilities"].items() if k!="スタミナ"}
    assert flips


@pytest.mark.parametrize("route,years,value,expected",[
    ("高卒",6,65,53),("高卒",6,53,46),("社会人",2,34,41),
    ("社会人",2,65,54),("大卒",2,47,52),("大卒",6,65,70),
])
def test_left_starter_distinguishes_route_and_year(route,years,value,expected):
    p=player(value,route,years,batting_throwing="左投左打")
    run([p]);assert p["abilities"]["スタミナ"]==app.ability(expected)
