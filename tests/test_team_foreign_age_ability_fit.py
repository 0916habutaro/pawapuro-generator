from copy import deepcopy

import app
from generator import team_foreign_age_ability_fit as fit


class Rng:
    def random(self):
        return 0.0

    def randint(self, a, b):
        return a


def player(age, pos, role="野手", hand="右", **kwargs):
    return dict(seed=123, age=age, role=role, position=pos, roster_origin="foreign_import",
                batting_throwing=hand+"投右打", npb_years=1, weakness_profile="明確な弱点なし",
                abilities={key: app.ability(50) for key in ("肩力","捕球","コントロール","スタミナ")},
                breaking_balls=[], uniform_number="99") | kwargs


def adjust(*players):
    fit.adjust(players, ability=app.ability, ability_numeric_value=app.ability_numeric_value,
               make_sub_rng=lambda *args: Rng(), team_pitcher_role=lambda p:p["position"],
               pitch_movement=app.pitch_movement, breaking_by_name=app.BREAKING_BY_NAME)


def test_arm_age_position_and_weakness():
    a=player(26,"外野手")
    b=player(29,"一塁手")
    c=player(28,"遊撃手", weakness_profile="低肩力")
    d=player(30,"外野手")
    e=player(28,"外野手",roster_origin="domestic")
    untouched=deepcopy([b,c,d,e])
    adjust(a,b,c,d,e)
    assert a["abilities"]["肩力"]==app.ability(55)
    assert [b,c,d,e]==untouched


def test_catching_older_first_base_only():
    a=player(35,"一塁手")
    b=player(35,"外野手")
    c=player(36,"一塁手",weakness_profile="低捕球")
    untouched=deepcopy([b,c])
    adjust(a,b,c)
    assert a["abilities"]["捕球"]==app.ability(54)
    assert [b,c]==untouched


def test_control_left_starter_not_reliever_or_weak():
    a=player(29,"先発","投手","左")
    b=player(29,"中継ぎ","投手","左")
    c=player(29,"先発","投手","左",weakness_profile="低制球")
    untouched=deepcopy([b,c])
    adjust(a,b,c)
    assert a["abilities"]["コントロール"]==app.ability(54)
    assert [b,c]==untouched


def test_first_breaking_total_no_pitch_count_or_second_pitch_change():
    a=player(31,"先発","投手")
    a["breaking_balls"]=[
        dict(name="スライダー",kind="breaking",movement=4,level=4),
        dict(name="カーブ",kind="breaking",movement=2,level=2),
        dict(name="カットボール",kind="breaking",movement=1,level=1,is_second_pitch=True)]
    prev=deepcopy(a)
    adjust(a)
    assert a["breaking_balls"][1]["movement"]==4
    assert a["breaking_balls"][1]["level"]==4
    assert a["breaking_balls"][0]==prev["breaking_balls"][0]
    assert a["breaking_balls"][2]==prev["breaking_balls"][2]
    assert len(a["breaking_balls"])==3


def test_recovery_young_right_starter_only():
    a=player(27,"先発","投手"); a["abilities"]["ranked_specials"]={"回復":"回復C","ノビ":"ノビB"}
    b=deepcopy(a); b["age"]=30
    c=deepcopy(a); c["position"]="中継ぎ"
    prev=deepcopy([b,c])
    adjust(a,b,c)
    assert a["abilities"]["ranked_specials"]=={"回復":"回復D","ノビ":"ノビB"}
    assert [b,c]==prev


def test_entrypoint_only_target_fields_change(monkeypatch):
    master=app.load_master_data()
    after=app.generate_team(21800101,master=master)["players"]
    monkeypatch.setattr(fit,"adjust",lambda *a,**kw:None)
    before=app.generate_team(21800101,master=master)["players"]
    assert len(after)==len(before)
    for a,b in zip(before,after):
        if a==b:
            continue
        assert a["roster_origin"]=="foreign_import"
        assert {k for k in a if a[k]!=b[k]} <= {"abilities","breaking_balls"}
        assert {k for k in a["abilities"] if a["abilities"][k]!=b["abilities"][k]} <= {"肩力","捕球","コントロール","ranked_specials"}
        assert a["uniform_number"]==b["uniform_number"]


def test_first_base_shoulder_middle_low_not_rare_extreme():
    a=player(28,"一塁手")
    a["abilities"]["肩力"]=app.ability(58)
    b=player(28,"一塁手");b["abilities"]["肩力"]=app.ability(43)
    prev=deepcopy(b)
    adjust(a,b)
    assert a["abilities"]["肩力"]==app.ability(63)
    assert b==prev


def test_equal_low_movement_has_no_distinct_finisher():
    a=player(31,"先発","投手")
    a["breaking_balls"]=[
        dict(name="スライダー",kind="breaking",movement=3,level=3),
        dict(name="カーブ",kind="breaking",movement=3,level=3)]
    adjust(a)
    assert sum(b["movement"] for b in a["breaking_balls"])==7
    assert len(a["breaking_balls"])==2


def test_mature_right_reliever_recovery_complements_young_starter():
    a=player(31,"中継ぎ","投手");a["abilities"]["ranked_specials"]={"回復":"回復D","ノビ":"ノビC"}
    b=deepcopy(a);b["age"]=29
    c=deepcopy(a);c["weakness_profile"]="スタミナ不足"
    d=deepcopy(a);d["batting_throwing"]="左投左打"
    prev=deepcopy([b,c,d])
    adjust(a,b,c,d)
    assert a["abilities"]["ranked_specials"]=={"回復":"回復C","ノビ":"ノビC"}
    assert [b,c,d]==prev
