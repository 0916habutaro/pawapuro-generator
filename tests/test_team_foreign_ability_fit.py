import copy,random
import app
from generator import team_foreign_ability_fit as fit


class Always:
    def random(self):return 0.0
    def randint(self,a,b):return b


def run(players,draw=lambda *_:Always()):
    fit.adjust(players,ability=app.ability,ability_numeric_value=app.ability_numeric_value,
               make_sub_rng=draw,special_count_bounds=lambda *_:(0,6),
               is_countable_special=lambda _:True)


def fielder(seed=1,position="一塁手",origin="foreign_import",speed=45,traits=None):
    return {"seed":seed,"role":"野手","position":position,"roster_origin":origin,"player_class":"主力期待級",
            "abilities":{"走力":app.ability(speed),"ミート":app.ability(50),"パワー":app.ability(72),
                         "ranked_specials":{"チャンス":"チャンスD","対左投手":"対左投手D","走塁":"走塁D"}},
            "special_abilities":list(traits or []),"uniform_number":"7"}


def pitcher(seed=2,position="中継ぎ",control=62,weakness="明確な弱点なし"):
    return {"seed":seed,"role":"投手","position":position,"roster_origin":"foreign_import","player_class":"主力期待級",
            "archetype":"制球","weakness_profile":weakness,"abilities":{"コントロール":app.ability(control),
            "球速":"155 km/h","スタミナ":app.ability(45),"ranked_specials":{"ノビ":"ノビD"}},
            "special_abilities":["四球","奪三振"],"uniform_number":"42"}


def test_fielder_eligible_only_and_no_conflict():
    a=fielder();b=fielder(2,traits=["プルヒッター"]);c=fielder(3,speed=38)
    d=fielder(4,position="外野手");e=fielder(5,origin="domestic")
    before=copy.deepcopy([d,e])
    run([a,b,c,d,e])
    assert a["special_abilities"]==["併殺","広角打法"]
    assert "広角打法" not in b["special_abilities"]
    assert "併殺" not in c["special_abilities"]
    assert a["abilities"]["ranked_specials"]=={"チャンス":"チャンスC","対左投手":"対左投手C","走塁":"走塁D"}
    assert [d,e]==before and a["uniform_number"]=="7"


def test_pitcher_only_control_and_walk_change():
    a=pitcher();b=pitcher(3,position="先発");c=pitcher(4,weakness="低制球")
    before=copy.deepcopy([a,b,c]);run([a,b,c])
    assert a["abilities"]["コントロール"]==app.ability(67)
    assert a["special_abilities"]==["奪三振"]
    assert b==before[1]
    assert c["abilities"]==before[2]["abilities"]
    assert all(a["abilities"][k]==before[0]["abilities"][k] for k in ("球速","スタミナ","ranked_specials"))
    assert a["uniform_number"]=="42"


def test_special_count_cap_preserved():
    a=fielder(traits=["a","b","c","d","e","f"])
    run([a]);assert len(a["special_abilities"])==6
