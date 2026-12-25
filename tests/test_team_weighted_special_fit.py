import copy
from collections import Counter

import app
from generator import team_weighted_special_fit as fit


def card(role="投手", pos="中継ぎ", age=20, years=3, seed=5):
    return {
        "role": role, "position": pos, "age": age, "npb_years": years, "seed": seed,
        "category": "架空球団用", "roster_origin": "domestic", "nationality": "日本",
        "player_class": "一軍控え級", "batting_throwing": "右投左打",
        "abilities": {"コントロール": app.ability(32), "スタミナ": app.ability(41), "球速": 144,
                      "ミート": app.ability(55), "走力": app.ability(79),
                      "ranked_specials": {"回復": "回復E", "ノビ": "ノビD"}},
        "special_abilities": [], "sub_positions": [], "starter_aptitude": "◎",
        "reliever_aptitude": "◎", "closer_aptitude": "-",
    }


def apply(players, stages=None):
    fit.adjust(players, app.load_master_data().abilities, make_sub_rng=app.make_sub_rng,
               ability_numeric_value=app.ability_numeric_value,
               special_count_bounds=app.special_count_bounds, is_countable_special=app.is_countable_special,
               is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals, conflicts=app.FICTIONAL_SPECIAL_CONFLICTS,
               aptitude_keys=app.PITCHER_APTITUDE_KEYS, stages=stages)


def test_three_scopes_and_determinism():
    players = [card(seed=i) for i in range(100)]
    players += [card(pos="先発", age=38, years=17, seed=i) for i in range(100)]
    players += [card(role="野手", pos="遊撃手", age=24, years=5, seed=i) for i in range(100)]
    for p in players[:100]:
        p["abilities"]["球速"]=153
    previous = copy.deepcopy(players)
    same = copy.deepcopy(players)
    apply(players)
    apply(same)
    assert same == players
    for b, a in zip(previous, players):
        assert all(b[k] == a[k] for k in b if k not in ("abilities", "special_abilities"))
        assert all(b["abilities"][k] == a["abilities"][k] for k in b["abilities"] if k != "ranked_specials")
        if fit.cohort(a) == "young_relief":
            assert a["abilities"]["ranked_specials"]["ノビ"] == "ノビD"
            assert set(a["special_abilities"]) <= {"四球", "抜け球"}
        elif fit.cohort(a) == "senior_starter":
            assert a["abilities"]["ranked_specials"]["回復"] == "回復E"
            assert set(a["special_abilities"]) <= {"スロースターター"}
        else:
            assert a["abilities"] == b["abilities"]
            assert set(a["special_abilities"]) <= {"粘り打ち", "流し打ち", "内野安打○"}
    assert any(a!=b for a,b in zip(players[:100],previous[:100]))
    assert any(a!=b for a,b in zip(players[100:200],previous[100:200]))
    assert any(a!=b for a,b in zip(players[200:],previous[200:]))


def test_wrong_cohorts_and_categories_unchanged():
    players = [card(age=23), card(pos="先発", age=22), card(pos="先発", age=34),
               card(role="野手", pos="二塁手", age=24), card(role="野手", pos="遊撃手", age=27)]
    players += [{**card(), "category": "ドラフト候補用"}, {**card(), "roster_origin":"foreign_import"}]
    before = copy.deepcopy(players)
    apply(players)
    assert players == before


def test_preserve_strong_profiles_and_conflicts():
    players = [card(seed=i) for i in range(100)]
    for p in players:
        p["abilities"]["コントロール"] = app.ability(65)
        p["abilities"]["ranked_specials"]["回復"] = "回復C"
        p["special_abilities"] = ["キレ○", "球持ち○"]
    before = copy.deepcopy(players)
    apply(players)
    assert players == before
    low = [card(seed=i) for i in range(100)]
    for p in low:
        p["abilities"]["球速"] = 153
        p["special_abilities"] = ["キレ○", "球持ち○"]
    apply(low)
    assert all("抜け球" not in p["special_abilities"] for p in low)
    assert all("キレ○" in p["special_abilities"] and "球持ち○" in p["special_abilities"] for p in low)


def test_stage_isolation():
    a = [card(seed=i) for i in range(100)] + [card(pos="先発", age=38, seed=i) for i in range(100)]
    b = copy.deepcopy(a)
    apply(a, stages=("young_relief",))
    assert a[100:] == b[100:]
    apply(a, stages=("senior_starter",))
    apply(b, stages=("young_relief","senior_starter"))
    assert a == b


def test_count_limit_and_existing_opposite_preserved():
    p = card(seed=4)
    p["player_class"] = "二軍級"
    p["special_abilities"] = ["キレ○", "球持ち○", "奪三振", "リリース○", "逃げ球"]
    apply([p])
    assert len(p["special_abilities"]) == 5
    starters = [card(pos="先発",age=39,years=18,seed=i) for i in range(100)]
    for a in starters:
        a["abilities"]["コントロール"] = app.ability(70)
        a["special_abilities"]=["立ち上がり○"]
    apply(starters)
    assert all("スロースターター" not in a["special_abilities"] for a in starters)

def test_recovery_pair_preserves_weight_and_donor_scope():
    from generator.rating import ranked_points
    young = [card(seed=i) for i in range(30)]
    adult = [card(age=32, years=10, seed=100+i) for i in range(30)]
    for p in adult:
        p["abilities"]["コントロール"] = app.ability(57)
        p["abilities"]["スタミナ"] = app.ability(48)
    protected = [card(age=26, years=7, seed=220), card(age=35,years=12,seed=221)]
    allp=young+adult+protected
    before=copy.deepcopy(allp)
    apply(allp,stages=("young_relief",))
    score=lambda p: ranked_points({"回復":p["abilities"]["ranked_specials"]["回復"]},"投手")
    weight=lambda p: {"回復D":0,"回復E":.5,"回復F":1}[p["abilities"]["ranked_specials"]["回復"]]
    assert sum(map(weight,allp))==sum(map(weight,before))
    assert sum(map(score,allp))>=sum(map(score,before))
    assert any(p["abilities"]["ranked_specials"]["回復"]=="回復F" for p in young)
    assert any(p["abilities"]["ranked_specials"]["回復"]=="回復D" for p in adult)
    assert protected==before[-2:]
    for a,b in zip(adult,before[30:60]):
        assert all(a[k]==b[k] for k in a if k!="abilities")
        assert all(a["abilities"][k]==b["abilities"][k] for k in a["abilities"] if k!="ranked_specials")
