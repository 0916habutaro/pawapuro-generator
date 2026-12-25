import copy
from collections import Counter
import app
from generator import team_starter_red_fit as fit


def card(age, rank, seed, ct=50, sta=49, traits=(), **extra):
    p = dict(role="投手", position="先発", category="架空球団用", roster_origin="domestic",
             nationality="日本", age=age, seed=seed, batting_throwing="右投右打",
             archetype="総合", player_class="一軍控え級", special_abilities=list(traits),
             sub_positions=[], abilities={"球速":151, "コントロール":app.ability(ct),
             "スタミナ":app.ability(sta), "ranked_specials":{"回復":"回復"+rank,"ノビ":"ノビD"}})
    p.update(extra)
    return p


def apply(players, stages=None):
    fit.adjust(players, app.load_master_data().abilities, make_sub_rng=app.make_sub_rng,
               ability_numeric_value=app.ability_numeric_value, special_count_bounds=app.special_count_bounds,
               is_countable_special=app.is_countable_special, is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals, conflicts=app.FICTIONAL_SPECIAL_CONFLICTS,
               aptitude_keys=app.PITCHER_APTITUDE_KEYS, stages=stages)


def test_recovery_pair_preserves_every_rank_and_unrelated_attributes():
    players = [card(20,"D",i,sta=43) for i in range(60)] + [card(32,"F",100+i,sta=64) for i in range(60)]
    before = copy.deepcopy(players); other = copy.deepcopy(players)
    apply(players); apply(other)
    assert players == other
    rank = lambda p:p["abilities"]["ranked_specials"]["回復"]
    assert Counter(map(rank,players)) == Counter(map(rank,before))
    assert any(rank(p) == "回復F" for p in players[:60])
    for a,b in zip(players,before):
        assert all(a[k] == b[k] for k in a if k != "abilities")
        assert all(a["abilities"][k] == b["abilities"][k] for k in a["abilities"] if k != "ranked_specials")
        assert a["abilities"]["ranked_specials"]["ノビ"] == b["abilities"]["ranked_specials"]["ノビ"]


def test_fourball_and_slow_transfer_preserve_counts():
    players = [card(20,"D",i,ct=50,traits=["四球"]) for i in range(60)]
    players += [card(21,"E",100+i,ct=38,traits=["スロースターター"]) for i in range(60)]
    players += [card(32,"E",200+i,ct=60,sta=64) for i in range(120)]
    before = copy.deepcopy(players)
    apply(players, ("fourball","slow"))
    assert Counter(t for p in players for t in p["special_abilities"]) == Counter(t for p in before for t in p["special_abilities"])
    assert any("四球" in p["special_abilities"] for p in players[120:])
    assert any("スロースターター" in p["special_abilities"] for p in players[120:])
    assert all(len(p["special_abilities"]) <= 1 for p in players[120:])
    assert all(a["abilities"] == b["abilities"] for a,b in zip(players,before))


def test_excludes_low_control_fourball_and_other_categories():
    players = [card(20,"D",i,ct=34,traits=["四球"]) for i in range(60)]
    players += [card(32,"F",100,position="中継ぎ",sta=64),card(32,"F",101,roster_origin="foreign_import",sta=64),
                card(32,"F",102,category="ドラフト候補用",sta=64),card(35,"F",103,sta=64)]
    before = copy.deepcopy(players); apply(players)
    assert players == before


def test_recovery_protects_high_stamina_youth_and_low_stamina_older():
    players = [card(20,"D",i,sta=65) for i in range(50)] + [card(32,"F",100+i,sta=45) for i in range(50)]
    before = copy.deepcopy(players); apply(players, ("recovery",))
    assert players == before


def test_transfer_conflict_and_count_bounds():
    young = [card(20,"D",i,ct=50,traits=["四球"],player_class="スター級") for i in range(40)]
    older = [card(32,"E",100+i,ct=56,sta=65) for i in range(40)]
    before = copy.deepcopy(young + older); players = copy.deepcopy(before)
    apply(players, ("fourball",))
    assert players == before
    young = [card(20,"D",i,ct=38,traits=["スロースターター"]) for i in range(40)]
    older = [card(32,"E",100+i,ct=63,sta=65,traits=["立ち上がり○"]) for i in range(40)]
    before = copy.deepcopy(young + older); players = copy.deepcopy(before)
    apply(players, ("slow",))
    assert players == before
