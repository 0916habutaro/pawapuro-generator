import copy
from collections import Counter
import app
from generator import team_starter_ranchou_fit as fit


def card(age, seed, ct=43, sta=53, speed=152, traits=(), **extra):
    p = dict(role="投手", position="先発", category="架空球団用", roster_origin="domestic",
             nationality="日本", age=age, seed=seed, batting_throwing="右投右打",
             player_class="一軍控え級", special_abilities=list(traits),
             sub_positions=[], abilities={"球速":speed, "コントロール":app.ability(ct),
             "スタミナ":app.ability(sta), "ranked_specials":{"回復":"回復D","ノビ":"ノビD"}})
    p.update(extra)
    return p


def apply(players):
    fit.adjust(players, app.load_master_data().abilities, make_sub_rng=app.make_sub_rng,
               ability_numeric_value=app.ability_numeric_value, special_count_bounds=app.special_count_bounds,
               is_countable_special=app.is_countable_special, is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals, conflicts=app.FICTIONAL_SPECIAL_CONFLICTS,
               aptitude_keys=app.PITCHER_APTITUDE_KEYS)


def test_reallocation_is_deterministic_and_conserves_all_traits():
    ps = [card(24,i, ct=52, sta=53, traits=["乱調","四球"]) for i in range(100)]
    ps += [card(32,100+i,ct=50,sta=65) for i in range(40)]
    ps += [card(28,200+i,ct=62,sta=61) for i in range(60)]
    before=copy.deepcopy(ps); other=copy.deepcopy(ps)
    apply(ps);apply(other)
    assert ps==other
    assert Counter(t for p in ps for t in p["special_abilities"])==Counter(t for p in before for t in p["special_abilities"])
    assert any("乱調" in p["special_abilities"] for p in ps[100:140])
    assert any("乱調" in p["special_abilities"] for p in ps[140:])
    for a,b in zip(ps,before):
        assert all(a[k]==b[k] for k in a if k!="special_abilities")
        assert set(a["special_abilities"]).symmetric_difference(b["special_abilities"]) <= {"乱調"}


def test_protect_realistic_young_holder_and_unrelated_categories():
    protected = [card(24,i,ct=55,sta=68,traits=["乱調"]) for i in range(100)]
    protected += [card(22,101,traits=["乱調"]),card(25,102,position="中継ぎ",traits=["乱調"]),
                  card(24,103,category="ドラフト候補用",traits=["乱調"]),card(24,104,roster_origin="foreign_import",traits=["乱調"])]
    ps = protected + [card(31,200+i,ct=50,sta=65) for i in range(100)]
    before=copy.deepcopy(ps);apply(ps);assert ps==before


def test_incompatible_recipients_and_minimum_count():
    ps=[card(24,i,traits=["乱調"]) for i in range(50)]
    ps += [card(32,101,ct=50,sta=65,traits=["投手調子安定"]),
           card(28,102,ct=38,sta=65),card(32,103,ct=50,sta=45),
           card(32,104,ct=50,sta=65,speed=160),card(32,105,ct=50,sta=65,traits=["四球","抜け球","一発"]),
           card(32,106,ct=50,sta=65,nationality="アメリカ"),card(32,107,ct=50,sta=65,category="ドラフト候補用")]
    before=copy.deepcopy(ps);apply(ps);assert ps==before
    ps=[card(24,i,traits=["乱調"],player_class="スター級") for i in range(50)]
    ps += [card(32,200+i,ct=50,sta=65) for i in range(50)]
    before=copy.deepcopy(ps);apply(ps);assert ps==before


def test_control_difference_guard():
    ps=[card(24,i,ct=31,sta=49,traits=["乱調"]) for i in range(60)]
    ps += [card(32,100+i,ct=55,sta=65) for i in range(60)]
    before=copy.deepcopy(ps);apply(ps);assert ps==before
