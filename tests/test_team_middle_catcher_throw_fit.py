import copy
import app
from generator import team_middle_catcher_throw_fit as fit


def card(seed, rank="D", arm=77, field=60, catch=54, **extra):
    p=dict(role="野手",position="捕手",category="架空球団用",roster_origin="domestic",
           nationality="日本",age=28,seed=seed,batting_throwing="右投右打",
           player_class="一軍控え級",special_abilities=["サヨナラ男"],sub_positions=[],
           abilities={**{k:app.ability(v) for k,v in zip(("肩力","守備力","捕球"),(arm,field,catch))},
                      "ranked_specials":{"送球":"送球"+rank,"回復":"回復D","キャッチャー":"キャッチャーD"}})
    p.update(extra)
    return p


def apply(players):
    fit.adjust(players,app.load_master_data().abilities,make_sub_rng=app.make_sub_rng,
               ability_numeric_value=app.ability_numeric_value)


def test_single_adjacent_change_and_determinism():
    players=[card(i,rank=g) for g,k in [('E',0),('D',100),('C',200)] for i in range(k,k+100)]
    before=copy.deepcopy(players);other=copy.deepcopy(players)
    apply(players);apply(other)
    assert players==other
    for group in range(3):
        assert any(a!=b for a,b in zip(players[group*100:(group+1)*100],before[group*100:(group+1)*100]))
    for a,b in zip(players,before):
        assert all(a[k]==b[k] for k in a if k!="abilities")
        assert all(a["abilities"][k]==b["abilities"][k] for k in a["abilities"] if k!="ranked_specials")
        assert all(a["abilities"]["ranked_specials"][k]==b["abilities"]["ranked_specials"][k]
                   for k in a["abilities"]["ranked_specials"] if k!="送球")
        assert "ABCDEFG".index(b["abilities"]["ranked_specials"]["送球"][-1])-"ABCDEFG".index(a["abilities"]["ranked_specials"]["送球"][-1]) in (0,1)


def test_protect_weakness_and_non_targets():
    players=[card(i,rank="E",arm=90,field=40,catch=35) for i in range(20)]
    players += [card(21,weakness_profile="送球不安"),card(22,age=26),card(23,age=31),
                card(24,position="外野手"),card(25,roster_origin="foreign_import"),
                card(26,category="ドラフト候補用"),card(27,rank="B"),card(28,rank="F"),
                card(29,arm=63)]
    before=copy.deepcopy(players);apply(players);assert players==before


def test_low_arm_only_with_defensive_fit():
    players=[card(i,arm=67,field=60,catch=53) for i in range(60)]
    apply(players)
    assert any(p["abilities"]["ranked_specials"]["送球"]=="送球C" for p in players)
    weak=[card(i,arm=67,field=49,catch=45) for i in range(60)]
    before=copy.deepcopy(weak);apply(weak);assert weak==before
