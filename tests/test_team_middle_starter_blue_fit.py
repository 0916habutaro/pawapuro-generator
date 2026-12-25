import copy
import app
from generator import team_middle_starter_blue_fit as fit


def card(seed, ct=72, sta=64, speed=151, field=47, catch=43, traits=(), **extra):
    p = dict(role="投手", position="先発", category="架空球団用", roster_origin="domestic",
             nationality="日本", age=28, seed=seed, batting_throwing="右投右打",
             archetype="変化球", player_class="一軍控え級", special_abilities=list(traits),
             sub_positions=[], abilities={"球速":speed, "コントロール":app.ability(ct),
             "スタミナ":app.ability(sta), "守備力":app.ability(field), "捕球":app.ability(catch),
             "ranked_specials":{"回復":"回復D","ノビ":"ノビD"}},
             breaking_balls=[app.make_breaking_ball("スライダー",3,False,1),app.make_breaking_ball("フォーク",3,False,2)])
    p.update(extra)
    return p


def apply(players):
    fit.adjust(players, app.load_master_data().abilities, make_sub_rng=app.make_sub_rng,
               ability_numeric_value=app.ability_numeric_value, special_count_bounds=app.special_count_bounds,
               is_countable_special=app.is_countable_special, is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals, conflicts=app.FICTIONAL_SPECIAL_CONFLICTS,
               aptitude_keys=app.PITCHER_APTITUDE_KEYS, primary_total_movement=app.primary_total_movement)


def test_additions_are_deterministic_and_at_most_one():
    players=[card(i) for i in range(100)]
    players += [card(100+i,ct=55,sta=85,speed=157,age=32,traits=["牽制○","奪三振","球持ち○","キレ○"]) for i in range(100)]
    players += [card(200+i,ct=75,sta=75,speed=155,age=36,traits=["リリース○","奪三振","球持ち○","キレ○"]) for i in range(100)]
    before=copy.deepcopy(players);other=copy.deepcopy(players)
    apply(players);apply(other)
    assert players==other
    assert any("牽制○" in p["special_abilities"] for p in players[:100])
    assert any("リリース○" in p["special_abilities"] for p in players[:100])
    from collections import Counter
    b=Counter(n for p in before for n in p["special_abilities"])
    a=Counter(n for p in players for n in p["special_abilities"])
    assert sum(a[n] for n in ("牽制○","リリース○")) == sum(b[n] for n in ("牽制○","リリース○"))
    assert all(a[n] == b[n] for n in a.keys() | b.keys() if n not in ("牽制○","リリース○"))
    for a,b in zip(players,before):
        assert all(a[k]==b[k] for k in a if k!="special_abilities")
        assert abs(len(a["special_abilities"])-len(b["special_abilities"]))<=1


def test_protect_conflicts_and_ineligible_cards():
    players=[card(i,field=32,catch=30,traits=["抜け球"]) for i in range(100)]
    players += [card(101,age=26),card(102,age=31),card(103,position="中継ぎ"),
                card(104,roster_origin="foreign_import"),card(105,category="ドラフト候補用"),
                card(106,ct=55),card(107,sta=48),card(108,breaking_balls=[])]
    before=copy.deepcopy(players);apply(players);assert players==before


def test_preserve_existing_high_blue_tail_and_concentration():
    names=["キレ○","奪三振","逃げ球","球速安定","緩急○","内角攻め"]
    players=[card(1,traits=names),card(2,traits=names)]+[card(i+100,traits=names[:5]) for i in range(100)]
    before=copy.deepcopy(players);apply(players);assert players==before


def test_low_command_requires_pitch_or_defensive_fit():
    players=[card(i,ct=45,sta=54,speed=148,traits=["奪三振"]) for i in range(80)]
    before=copy.deepcopy(players)
    apply(players)
    assert any(a!=b for a,b in zip(players,before))
    assert all(set(a["special_abilities"])-set(b["special_abilities"]) <= {"牽制○","リリース○"}
               for a,b in zip(players,before))
    players=[card(i,ct=45,sta=51,field=33,catch=30,archetype="速球",traits=["抜け球"]) for i in range(80)]
    before=copy.deepcopy(players);apply(players);assert players==before
