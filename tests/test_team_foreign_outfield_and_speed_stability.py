from collections import Counter
from copy import deepcopy
from types import SimpleNamespace
import app
from generator import team_foreign_outfield_fit as of, team_foreign_speed_stability as stability
from generator.rating import special_points

def f(seed,field,speed,rank="C",**kw):
    return dict(seed=seed,role="野手",position="外野手",roster_origin="foreign_import",weakness_profile="明確な弱点なし",
        abilities={"守備力":app.ability(field),"走力":app.ability(speed),"ranked_specials":{"走塁":"走塁"+rank}},**kw)
def rng(*args):return SimpleNamespace(random=lambda:.0)
def test_fielding_and_baserunning_scope():
    xs=[f(1,49,65),f(2,36,80),f(3,50,79,"B"),f(4,33,65,"D"),
        {**f(5,49,65),"roster_origin":"domestic"},{**f(6,49,65),"position":"一塁手"},
        {**f(7,49,79),"weakness_profile":"低守備"}]
    old=deepcopy(xs)
    of.adjust_fielding(xs,ability=app.ability,ability_numeric_value=app.ability_numeric_value,make_sub_rng=rng)
    of.adjust_baserunning(xs,ability_numeric_value=app.ability_numeric_value,make_sub_rng=rng)
    old[0]["abilities"]["守備力"]=app.ability(54)
    old[0]["abilities"]["ranked_specials"]["走塁"]="走塁D"
    old[1]["abilities"]["守備力"]=app.ability(33)
    old[6]["abilities"]["ranked_specials"]["走塁"]="走塁D"
    assert xs==old

def p(seed,position,speed,names,**extra):
    return dict(seed=seed,role="投手",roster_origin="foreign_import",position=position,age=28,handedness="右投",
        abilities={"球速":f"{speed} km/h","コントロール":app.ability(57)},
        special_abilities=names,**extra)
def adj(xs):
    stability.adjust(xs,app.load_master_data().abilities,pitcher_speed_value=app.pitcher_speed_value,
        ability_numeric_value=app.ability_numeric_value,conflicts=app.FOREIGN_PITCHER_SPECIAL_CONFLICTS,
        is_special_allowed_for_player=app.is_special_allowed_for_player,aptitude_keys=app.PITCHER_APTITUDE_KEYS)
def test_speed_stability_same_team_pair_preserves_counts_and_scores():
    xs=[p(1,"先発",150,["球速安定","四球"]),p(2,"中継ぎ",154,["牽制○","一発"]),
        p(3,"抑え",159,["打球反応○"],weakness_profile="安定性不安"),
        p(4,"中継ぎ",149,["リリース○"])]
    old=deepcopy(xs);adj(xs)
    assert xs[0]["special_abilities"]==["牽制○","四球"]
    assert xs[1]["special_abilities"]==["球速安定","一発"]
    assert xs[2:]==old[2:]
    assert Counter(n for x in xs for n in x["special_abilities"])==Counter(n for x in old for n in x["special_abilities"])
    assert all(special_points(x["special_abilities"],"投手")==special_points(y["special_abilities"],"投手") for x,y in zip(xs,old))
    for x,y in zip(xs,old):
        assert {k:v for k,v in x.items() if k!="special_abilities"}=={k:v for k,v in y.items() if k!="special_abilities"}
