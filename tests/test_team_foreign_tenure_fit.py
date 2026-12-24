from copy import deepcopy
import app
from generator import team_foreign_tenure_fit as fit


class Always:
    def random(self):
        return 0.0
    def randint(self, a, b):
        return a


def run(*players):
    fit.adjust(
        players, ability=app.ability, ability_numeric_value=app.ability_numeric_value,
        make_sub_rng=lambda *_: Always(), pitch_movement=app.pitch_movement,
        breaking_by_name=app.BREAKING_BY_NAME, pitcher_speed_value=app.pitcher_speed_value,
        ability_rows=app.load_master_data().abilities, special_count_bounds=app.special_count_bounds,
        is_countable_special=app.is_countable_special, is_special_allowed_for_player=app.is_special_allowed_for_player,
        special_rivals=app.fictional_special_rivals, pitcher_conflicts=app.FOREIGN_PITCHER_SPECIAL_CONFLICTS,
        fielder_conflicts=app.FOREIGN_FIELDER_SPECIAL_CONFLICTS, aptitude_keys=app.PITCHER_APTITUDE_KEYS)


def ball(name, direction, level, second=False):
    return dict(name=name, direction=direction, kind="breaking", movement=level, level=level, is_second_pitch=second)


def pitcher(year=1, pos="中継ぎ", ct=52, **kw):
    return dict(seed=123, npb_years=year, role="投手", position=pos, roster_origin="foreign_import",
                category="助っ人外国人用", player_class="主力期待級", uniform_number="99",
                weakness_profile="明確な弱点なし", reliever_aptitude="◎", starter_aptitude="○",
                abilities={"球速":"156 km/h","コントロール":app.ability(ct),
                           "スタミナ":app.ability(62),
                           "ranked_specials":{"打たれ強さ":"打たれ強さD","回復":"回復D"}},
                breaking_balls=[ball("スライダー","スライダー方向",4),ball("カーブ","カーブ方向",3)],
                special_abilities=["奪三振","リリース○","球速安定"]) | kw


def fielder(year=1, pos="外野手", **kw):
    return dict(seed=123, npb_years=year, role="野手", position=pos, roster_origin="foreign_import",
                category="助っ人外国人用", player_class="主力期待級", uniform_number="99",
                weakness_profile="明確な弱点なし", abilities={"ミート":app.ability(50),
                "パワー":app.ability(73),"走力":app.ability(45),
                "ranked_specials":{"チャンス":"チャンスD","対左投手":"対左投手D"}},
                special_abilities=["三振","積極打法"], sub_positions=[]) | kw


def test_relief_command_tenure_and_weakness():
    a,b,c=pitcher(),pitcher(2),pitcher(2,weakness_profile="低制球")
    run(a,b,c)
    assert a["abilities"]["コントロール"]["value"]==47
    assert b["abilities"]["コントロール"]["value"]==55
    assert c["abilities"]["コントロール"]["value"]==52
    assert b["abilities"]["ranked_specials"]["打たれ強さ"]=="打たれ強さC"
    assert b["abilities"]["ranked_specials"]["回復"]=="回復C"


def test_starter_stamina_and_pitch_count_preservation():
    a,b=pitcher(pos="先発",special_abilities=["リリース○","球速安定"]),pitcher(2,pos="先発")
    run(a,b)
    assert a["abilities"]["スタミナ"]["value"]==60
    assert b["abilities"]["スタミナ"]["value"]==64
    assert sum(x["movement"] for x in a["breaking_balls"])==6
    assert sum(x["movement"] for x in b["breaking_balls"])==8
    assert len(a["breaking_balls"])==len(b["breaking_balls"])==2


def test_paired_direction_and_explicit_weakness_unchanged():
    a=pitcher(2)
    a["breaking_balls"].append(ball("カットボール","スライダー方向",2,True))
    b=pitcher(2,weakness_profile="変化量不足")
    before=deepcopy([a,b])
    run(a,b)
    assert a["breaking_balls"][0]==before[0]["breaking_balls"][0]
    assert a["breaking_balls"][2]==before[0]["breaking_balls"][2]
    assert b["breaking_balls"]==before[1]["breaking_balls"]


def test_fielder_contact_position_and_conflict():
    a,b,c,d=fielder(),fielder(2),fielder(2,pos="遊撃手"),fielder(2,special_abilities=["プルヒッター","三振"])
    run(a,b,c,d)
    assert a["abilities"]["ミート"]["value"]==47
    assert b["abilities"]["ミート"]["value"]==54
    assert c["abilities"]["ミート"]["value"]==50
    assert "広角打法" in b["special_abilities"]
    assert "広角打法" not in d["special_abilities"]


def test_missing_tenure_and_domestic_untouched():
    a,b,c=pitcher(None),fielder(0),pitcher(2,roster_origin="domestic")
    before=deepcopy([a,b,c])
    run(a,b,c)
    assert [a,b,c]==before


def test_presence_and_min_count():
    a=pitcher(special_abilities=["投手存在感","逃げ球"])
    run(a)
    assert "投手存在感" in a["special_abilities"]
    assert len(a["special_abilities"])>=2


def test_real_entrypoint_keeps_roster_and_other_players(monkeypatch):
    master=app.load_master_data()
    actual=app.generate_team(24001,master=master)["players"]
    monkeypatch.setattr(fit,"adjust",lambda *a,**kw:None)
    previous=app.generate_team(24001,master=master)["players"]
    assert len(actual)==len(previous)
    assert actual!=previous
    for a,b in zip(actual,previous,strict=True):
        if a==b:
            continue
        assert a["roster_origin"]=="foreign_import"
        assert {k for k in a if a[k]!=b[k]}<={"abilities","special_abilities","breaking_balls"}
        assert a["uniform_number"]==b["uniform_number"]
        assert not app.special_constraint_violations(a)


def test_returnee_with_first_stint_year_uses_experienced_fit():
    a=pitcher(1,is_returnee=True)
    run(a)
    assert a["abilities"]["コントロール"]["value"]==55
