import copy
import app
from generator import team_middle_catcher_blue_fit as fit


def card(seed, c=36, pw=59, run=51, arm=72, fld=57, catch=53, traits=(), **extra):
    p=dict(role="野手",position="捕手",category="架空球団用",roster_origin="domestic",
           nationality="日本",age=28,seed=seed,batting_throwing="右投右打",
           archetype="バランス",player_class="一軍控え級",special_abilities=list(traits),
           sub_positions=[],ranked_specials={"送球":"送球D"},
           abilities={k:app.ability(v) for k,v in zip(("ミート","パワー","走力","肩力","守備力","捕球"),
                                                   (c,pw,run,arm,fld,catch))})
    p.update(extra)
    return p


def apply(players):
    fit.adjust(players,app.load_master_data().abilities,make_sub_rng=app.make_sub_rng,
               ability_numeric_value=app.ability_numeric_value,special_count_bounds=app.special_count_bounds,
               is_countable_special=app.is_countable_special,is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals,conflicts=app.FICTIONAL_SPECIAL_CONFLICTS,
               aptitude_keys=app.PITCHER_APTITUDE_KEYS)


def test_profile_specific_additions_deterministic():
    players=[card(i,traits=["固め打ち","流し打ち"]) for i in range(120)]
    other=copy.deepcopy(players);before=copy.deepcopy(players)
    apply(players);apply(other)
    assert players==other
    for name in fit.TARGETS:
        assert any(name in p["special_abilities"] for p in players)
    for a,b in zip(players,before):
        assert all(a[k]==b[k] for k in a if k!="special_abilities")
        assert set(a["special_abilities"])-set(b["special_abilities"]) <= set(fit.TARGETS)
        assert len(a["special_abilities"])<=len(b["special_abilities"])+1


def test_preserve_weak_and_ineligible():
    players=[card(i,c=20,pw=30,fld=35,catch=30,traits=["固め打ち"]) for i in range(30)]
    players+=[card(31,age=26),card(32,age=31),card(33,position="外野手"),
              card(34,category="ドラフト候補用"),card(35,roster_origin="foreign_import"),
              card(36,traits=[]),card(37,traits=["固め打ち","流し打ち","粘り打ち","チャンスメーカー","初球○","いぶし銀"])]
    before=copy.deepcopy(players);apply(players);assert players==before


def test_defensive_low_contact_bunt():
    players=[card(i,c=32,pw=46,run=44,arm=75,fld=60,catch=55,traits=["ホーム死守"]) for i in range(120)]
    apply(players)
    assert any("バント○" in p["special_abilities"] for p in players)
    assert all(set(p["special_abilities"]) <= {"ホーム死守","バント○"} for p in players)


def test_marginal_older_holder_transfer_only():
    players=[card(i,c=47,pw=62,traits=["固め打ち","流し打ち"]) for i in range(30)]
    players+=[card(100+i,age=35,c=30,pw=49,traits=["サヨナラ男","固め打ち","流し打ち"]) for i in range(30)]
    before=copy.deepcopy(players);apply(players)
    assert any("サヨナラ男" in p["special_abilities"] for p in players[:30])
    assert sum("サヨナラ男" in p["special_abilities"] for p in players)==30
    assert all(a["ranked_specials"]==b["ranked_specials"] for a,b in zip(players,before))
