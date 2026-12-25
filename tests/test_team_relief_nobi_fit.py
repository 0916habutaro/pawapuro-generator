import copy
from collections import Counter
import app
from generator import team_relief_nobi_fit as fit


def card(age, grade, seed, speed=152, **overrides):
    p = {
        "role":"投手","position":"中継ぎ","category":"架空球団用","roster_origin":"domestic",
        "nationality":"日本","age":age,"seed":seed,"batting_throwing":"右投右打",
        "archetype":"総合","player_class":"一軍控え級","special_abilities":[],
        "abilities":{"球速":speed,"コントロール":app.ability(52),"ranked_specials":{"ノビ":"ノビ"+grade,"回復":"回復D"}},
    }
    p.update(overrides)
    return p


def apply(players):
    fit.adjust(players, app.load_master_data().abilities, make_sub_rng=app.make_sub_rng,
               ability_numeric_value=app.ability_numeric_value)


def test_swaps_are_deterministic_and_preserve_rank_histogram():
    players=[card(20,"C",i) for i in range(50)]+[card(32,"B",100+i) for i in range(50)]+[card(21,"D",200+i) for i in range(50)]+[card(33,"C",300+i) for i in range(50)]
    before=copy.deepcopy(players)
    same=copy.deepcopy(players)
    apply(players)
    apply(same)
    assert players==same
    rank=lambda p:p["abilities"]["ranked_specials"]["ノビ"]
    assert Counter(map(rank,before))==Counter(map(rank,players))
    assert any(rank(p)=="ノビB" for p in players[:50])
    assert any(rank(p)=="ノビC" for p in players[100:150])
    for b,a in zip(before,players):
        assert all(b[k]==a[k] for k in b if k!="abilities")
        assert all(b["abilities"][k]==a["abilities"][k] for k in b["abilities"] if k!="ranked_specials")
        assert b["abilities"]["ranked_specials"]["回復"]==a["abilities"]["ranked_specials"]["回復"]


def test_protected_donors_and_incompatible_recipients():
    protected=[
        card(32,"B",10,speed=155),card(32,"B",11,archetype="速球"),
        card(32,"B",12,special_abilities=["奪三振","球速安定"]),
        card(35,"B",13),card(32,"B",14,position="先発"),
        card(32,"B",15,roster_origin="foreign_import"),
        card(32,"A",16),card(32,"B",17,batting_throwing="左投左打")]
    young=[card(20,"C",i+100) for i in range(100)]
    before=copy.deepcopy(protected+young);players=copy.deepcopy(before)
    apply(players)
    assert players==before
    donors=[card(32,"B",i+1000) for i in range(100)]
    bad=[card(20,"C",1,speed=149),card(20,"C",2,speed=158),
         card(20,"C",3,special_abilities=["軽い球"]),card(23,"C",4),
         card(20,"C",5,category="ドラフト候補用"),
         card(20,"C",6,batting_throwing="左投左打"),
         card(20,"D",7),card(20,"E",8)]
    before=copy.deepcopy(donors+bad);players=copy.deepcopy(before)
    apply(players)
    assert players==before


def test_better_speed_and_same_hand():
    young=[card(20,"C",i,speed=151) for i in range(100)]
    bad=[card(32,"B",200,speed=152),card(32,"B",201,speed=145)]
    players=young+bad;before=copy.deepcopy(players)
    apply(players)
    assert players==before
