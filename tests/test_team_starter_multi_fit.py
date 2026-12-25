import copy
import app
from generator import team_starter_multi_fit as fit


def card(seed, ct=55, sta=55, speed=148, traits=(), **extra):
    p = dict(role="投手", position="先発", category="架空球団用", roster_origin="domestic",
             nationality="日本", age=28, seed=seed, batting_throwing="右投右打",
             archetype="変化球", player_class="一軍控え級", special_abilities=list(traits),
             sub_positions=[], reliever_aptitude="◎", closer_aptitude="-",
             abilities={"球速":speed, "コントロール":app.ability(ct),
                       "スタミナ":app.ability(sta)},
             ranked_specials={"回復":"回復D","ノビ":"ノビD"},
             breaking_balls=[app.make_breaking_ball("スライダー",3,False,1),
                             app.make_breaking_ball("フォーク",3,False,2)])
    p.update(extra)
    return p


def apply(players):
    fit.adjust(players, app.load_master_data().abilities, make_sub_rng=app.make_sub_rng,
               ability_numeric_value=app.ability_numeric_value,
               special_count_bounds=app.special_count_bounds,
               is_countable_special=app.is_countable_special,
               is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals, conflicts=app.FICTIONAL_SPECIAL_CONFLICTS,
               aptitude_keys=app.PITCHER_APTITUDE_KEYS, primary_total_movement=app.primary_total_movement)


def test_same_team_transfers_and_determinism():
    players=[card(i,traits=["奪三振"]) for i in range(32)]
    players += [card(100+i,age=36,ct=65,sta=74,speed=154,
                     traits=[fit.TRAIT,"奪三振","球持ち○","キレ○"]) for i in range(32)]
    before=copy.deepcopy(players); other=copy.deepcopy(players)
    apply(players); apply(other)
    assert players==other
    assert any(fit.TRAIT in p["special_abilities"] for p in players[:32])
    assert sum(fit.TRAIT in p["special_abilities"] for p in players)==32
    for a,b in zip(players,before):
        assert all(a[k]==b[k] for k in a if k!="special_abilities")
        assert set(a["special_abilities"])^set(b["special_abilities"]) <= {fit.TRAIT}


def test_exclusion_and_appropriate_existing_holders():
    players=[card(1,reliever_aptitude="-"),card(2,sta=62),card(3,sta=49),
             card(4,age=26),card(5,age=31),card(6,category="ドラフト候補用"),
             card(7,roster_origin="foreign_import"),card(8,position="中継ぎ"),
             card(9,traits=[fit.TRAIT]), card(10,ct=40),card(11,breaking_balls=[]),
             card(12,age=25,traits=[fit.TRAIT,"奪三振","球持ち○"])]
    before=copy.deepcopy(players);apply(players);assert players==before


def test_high_blue_tail_not_increased():
    names=["キレ○","奪三振","逃げ球","球速安定","緩急○"]
    players=[card(i,traits=names) for i in range(50)]
    before=copy.deepcopy(players);apply(players);assert players==before


def test_eligible_low_stamina_additions():
    players=[card(i,ct=54,sta=54,speed=148,traits=["奪三振","キレ○"]) for i in range(60)]
    before=copy.deepcopy(players);apply(players)
    assert any(a!=b for a,b in zip(players,before))
    for a,b in zip(players,before):
        assert all(a[k]==b[k] for k in a if k!="special_abilities")
        assert set(a["special_abilities"])-set(b["special_abilities"]) <= {fit.TRAIT}
