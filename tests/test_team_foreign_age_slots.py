from collections import Counter
from copy import deepcopy
import app
from generator import team_foreign_age_slots as fit


class Rng:
    def random(self):return 0.0


def mock_player(seed,age,position,role,**kw):
    return dict(seed=seed,age=age,position=position,role=role,roster_origin="foreign_import",
                batting_throwing="右投右打",archetype="バランス",starter_aptitude="○",reliever_aptitude="○",
                sub_positions=[],abilities={},name=str(seed)) | kw


def run(players,**kw):
    def pitcher(a,b):return a | {"position":b["position"]}
    def field(a,pos):return a | {"position":pos}
    fit.adjust(players,make_sub_rng=lambda *a:Rng(),rebuild_pitcher=pitcher,rebuild_fielder=field,
               exchange_domestic=field,value=app.ability_numeric_value,**kw)


def test_pitcher_swaps_same_club_age_role_not_age():
    p=[mock_player(1,28,"中継ぎ","投手"),mock_player(2,31,"先発","投手"),
       mock_player(3,29,"抑え","投手"),mock_player(4,31,"先発","投手",batting_throwing="左投左打")]
    old=deepcopy(p);run(p)
    assert [x["position"] for x in p]==["先発","中継ぎ","抑え","先発"]
    assert [x["age"] for x in p]==[x["age"] for x in old]


def test_fielder_swap_veteran_and_young():
    p=[mock_player(1,35,"外野手","野手"),mock_player(2,31,"一塁手","野手")]
    run(p);assert [x["position"] for x in p]==["一塁手","外野手"]


def test_no_left_throwing_shortstop_swap():
    p=[mock_player(1,35,"遊撃手","野手"),mock_player(2,31,"一塁手","野手",batting_throwing="左投左打")]
    old=deepcopy(p);run(p);assert p==old


def test_domestic_existing_secondary_only():
    old=mock_player(1,35,"外野手","野手")
    partner=mock_player(2,29,"一塁手","野手",roster_origin="domestic",sub_positions=[{"position":"外野手","aptitude":"○"}],
        abilities={"走力":app.ability(55),"守備力":app.ability(45)})
    p=[old,partner];run(p);assert [x["position"] for x in p]==["一塁手","外野手"]


def test_no_domestic_exchange_if_foreign_firstbase_present():
    p=[mock_player(1,35,"外野手","野手"),mock_player(2,35,"一塁手","野手"),
       mock_player(3,29,"一塁手","野手",roster_origin="domestic",sub_positions=[{"position":"外野手","aptitude":"○"}],
        abilities={"走力":app.ability(55),"守備力":app.ability(45)})]
    old=deepcopy(p);run(p);assert p==old


def test_team_entrypoint_preserves_counts_and_years(monkeypatch):
    master=app.load_master_data()
    a=app.generate_team(21200102,master=master)["players"]
    monkeypatch.setattr(fit,"adjust",lambda *a,**kw:None)
    b=app.generate_team(21200102,master=master)["players"]
    assert Counter((x["role"],x["position"]) for x in a)==Counter((x["role"],x["position"]) for x in b)
    f=lambda x: sorted((p["seed"],p["age"],p["npb_years"],p["uniform_number"]) for p in x)
    assert f(a)==f(b)


def test_presence_side_effect_isolated(monkeypatch):
    a=mock_player(1,28,"中継ぎ","投手",category="助っ人外国人用",player_class="保険・バックアップ級",special_abilities=[])
    b=mock_player(2,32,"先発","投手",category="助っ人外国人用",player_class="保険・バックアップ級",special_abilities=[])
    c=mock_player(3,30,"外野手","野手",roster_origin="domestic",special_abilities=[])
    p=[a,b,c]
    def swap(players,master):
        players[0]["position"],players[1]["position"]=players[1]["position"],players[0]["position"]
    def tail(players,master):
        if players[0]["position"]=="先発":
            players[0]["special_abilities"]=["投手存在感"]
            players[2]["special_abilities"]=["野手存在感"]
        else:
            players[1]["special_abilities"]=["投手存在感"]
    monkeypatch.setattr(app,"adjust_team_foreign_age_slots",swap)
    monkeypatch.setattr(app,"finalize_team_foreign_age_tail",tail)
    app.finalize_team_foreign_age_slots(p,None)
    assert [x["position"] for x in p]==["先発","中継ぎ","外野手"]
    assert [x["special_abilities"] for x in p]==[[],["投手存在感"],[]]
