import copy
import pytest
import app
from generator import team_blue_senior_escape_fit as fit


class Draw:
    def random(self):
        return 0.0


@pytest.fixture(scope="module")
def master():
    return app.load_master_data()


def card(*, years=17, pos="先発", origin="domestic", seed=42, traits=(),
         speed=150, ct=70, sta=65, movement=(4,3), weak=None):
    return {
        "seed":seed,"name":"test","role":"投手","position":pos,
        "category":"架空球団用","roster_origin":origin,"nationality":"日本",
        "npb_years":years,"player_class":"一軍主力級","age":36 if years>=11 else 26,
        "uniform_number":"18","batting_throwing":"右投右打","sub_positions":[],
        "starter_aptitude":"◎","reliever_aptitude":"-","closer_aptitude":"-",
        "special_abilities":list(traits),"weakness_profile":weak,
        "abilities":{"球速":speed,"コントロール":app.ability(ct),"スタミナ":app.ability(sta),
                     "ranked_specials":{"回復":"回復C"}},
        "breaking_balls":[{"name":name,"kind":"breaking","movement":n,"is_second_pitch":False}
                          for name,n in zip(("スライダー","フォーク"),movement)],
    }


def donor(**kw):
    return card(traits=["逃げ球","球速安定","奪三振","リリース○","四球"],**kw)


def target(**kw):
    return card(years=5,seed=43,traits=["奪三振","球速安定","四球"],speed=149,ct=58,sta=58,**kw)


def apply(players,master):
    fit.adjust(players,master.abilities,make_sub_rng=lambda *_:Draw(),
               ability_numeric_value=app.ability_numeric_value,pitch_movement=app.pitch_movement,
               special_count_bounds=app.special_count_bounds,is_countable_special=app.is_countable_special,
               is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals,conflicts=app.FICTIONAL_SPECIAL_CONFLICTS,
               aptitude_keys=app.PITCHER_APTITUDE_KEYS)


def test_move_exactly_one(master):
    p,q=donor(),target()
    before=copy.deepcopy([p,q])
    apply([p,q],master)
    assert "逃げ球" not in p["special_abilities"] and "逃げ球" in q["special_abilities"]
    assert set(p["special_abilities"])==set(before[0]["special_abilities"])-{"逃げ球"}
    assert set(q["special_abilities"])==set(before[1]["special_abilities"])|{"逃げ球"}
    for a,b in zip([p,q],before):
        assert {k:v for k,v in a.items() if k!="special_abilities"}=={k:v for k,v in b.items() if k!="special_abilities"}


def test_marginal_11_to_15(master):
    p,q=donor(years=12,ct=60,speed=153,sta=68,movement=(3,3)),target()
    apply([p,q],master)
    assert "逃げ球" not in p["special_abilities"] and "逃げ球" in q["special_abilities"]


@pytest.mark.parametrize("kwargs",[{"years":12,"ct":72,"movement":(4,4)},{"movement":(5,4)},
                                    {"years":10},{"pos":"中継ぎ"},{"origin":"foreign_import"}])
def test_protected_donor(master,kwargs):
    p,q=donor(**kwargs),target(); before=copy.deepcopy([p,q]); apply([p,q],master)
    assert [p,q]==before


@pytest.mark.parametrize("kwargs",[{"movement":(3,3)},{"weak":"低制球"},{"pos":"中継ぎ"},{"origin":"foreign_import"}])
def test_invalid_or_weak_recipient(master,kwargs):
    p,q=donor(),target(**kwargs);before=copy.deepcopy([p,q]);apply([p,q],master)
    assert [p,q]==before


def test_lone_donor_no_deletion(master):
    p=donor();b=copy.deepcopy(p);apply([p],master);assert p==b


def test_no_second_transfer(master):
    p,q=donor(),target();r,s=donor(seed=44),target();s["seed"]=45
    apply([p,q,r,s],master)
    assert sum("逃げ球" in x["special_abilities"] for x in (p,r))==1
    assert sum("逃げ球" in x["special_abilities"] for x in (q,s))==1
