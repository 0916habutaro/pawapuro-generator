from copy import deepcopy
import pytest
import app
from generator import team_age_ability_fit as fit
from generator import team_pitcher_age_role_fit, team_special_finish_fit, team_starter_rating_shape_fit


class Rng:
    def random(self): return 0.0
    def randint(self,a,b): return a


def card(age,position,**kw):
    return dict(role="野手", position=position, age=age, birth_month=1, birth_day=1,
                category="架空球団用",roster_origin="domestic",seed=123,weakness_profile="",
                abilities={k:app.ability(v) for k,v in {"守備力":72,"捕球":38,"走力":12,"パワー":40,"肩力":55,"ミート":45}.items()},
                special_abilities=["チャンスメーカー"],uniform_number="23") | kw


def run(players, rng=lambda *a:Rng()):
    fit.adjust(players,make_sub_rng=rng,ability=app.ability,ability_numeric_value=app.ability_numeric_value,
               pitcher_speed_value=app.pitcher_speed_value,set_pitcher_speed=app.set_pitcher_speed)


@pytest.mark.parametrize("age,pos,key,before,after",[
    (19,"外野手","守備力",44,39),
    (19,"捕手","捕球",38,33),
    (22,"遊撃手","パワー",40,45),
    (22,"外野手","肩力",55,59),
    (32,"外野手","守備力",50,54),
    (39,"外野手","守備力",97,73),
    (39,"三塁手","走力",12,30),
    (39,"遊撃手","守備力",78,72),
])
def test_targeted(age,pos,key,before,after):
    p=card(age,pos)
    p["abilities"][key]=app.ability(before)
    old=deepcopy(p)
    run([p])
    assert p["abilities"][key]==app.ability(after)
    assert {k:v for k,v in p.items() if k!="abilities"}=={k:v for k,v in old.items() if k!="abilities"}


def test_foreign_arm_not_other_abilities():
    p=card(28,"外野手",category="助っ人外国人用",roster_origin="foreign_import")
    old=deepcopy(p);run([p])
    assert p==old | {"abilities":old["abilities"] | {"肩力":app.ability(62)}}


def test_displayed_age_and_velocity():
    p=card(33,"先発",role="投手",birth_month=7,abilities={"球速":"161 km/h","スタミナ":app.ability(60)})
    old=deepcopy(p);run([p])
    assert p==old | {"abilities":old["abilities"] | {"球速":"158 km/h"}}


def test_nonteam_and_unsupported_age():
    cards=[card(22,"外野手",category="ドラフト候補用"),card(27,"外野手"),card(30,"外野手",roster_origin="foreign_import",category="助っ人外国人用")]
    old=deepcopy(cards);run(cards);assert cards==old


def test_protect_weak_power():
    p=card(22,"外野手",weakness_profile="低パワー")
    old=deepcopy(p);run([p]);assert p["abilities"]["パワー"]==old["abilities"]["パワー"]


def test_full_team_changes_only_abilities(monkeypatch):
    # 最終段の投手と特能の仕上げは能力・変化量・特能を見て動くので、比べるときは前後とも止める
    for stage in (team_pitcher_age_role_fit, team_starter_rating_shape_fit, team_special_finish_fit):
        monkeypatch.setattr(stage, "adjust", lambda *a, **k: None)
    master=app.load_master_data()
    actual=app.generate_team(21200101,master=master)
    monkeypatch.setattr(fit,"adjust",lambda *a,**kw:None)
    baseline=app.generate_team(21200101,master=master)
    changes=0
    for a,b in zip(actual["players"],baseline["players"],strict=True):
        assert {k:v for k,v in a.items() if k!="abilities"}=={k:v for k,v in b.items() if k!="abilities"}
        for key in a["abilities"]:
            if a["abilities"][key]!=b["abilities"][key]:
                assert key in {"守備力","捕球","走力","パワー","肩力","球速"}
                changes+=1
    assert changes


@pytest.mark.parametrize("age,pos",[(21,"外野手"),(23,"外野手"),(22,"捕手"),(22,"二塁手"),(22,"一塁手")])
def test_power_isolates_age_and_positions(age,pos):
    p=card(age,pos)
    old=deepcopy(p)
    run([p])
    assert p["abilities"]["パワー"]==old["abilities"]["パワー"]


def test_outfield_power_preserves_low_and_upper_tails():
    for value in (30,60,80):
        p=card(22,"外野手")
        p["abilities"]["パワー"]=app.ability(value)
        run([p])
        assert p["abilities"]["パワー"]==app.ability(value)
