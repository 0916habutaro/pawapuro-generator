import copy
from collections import Counter
import pytest
import app
from generator import team_blue_senior_outfield_fit as fit


class Draw:
    def random(self):
        return 0.0


@pytest.fixture(scope="module")
def master():
    return app.load_master_data()


def card(*, years=17, age=39, pos="外野手", origin="domestic", hand="右投左打",
         c=46,pw=55,run=61,traj=2,traits=("いぶし銀","流し打ち","サヨナラ男"),
         category="架空球団用",weak=None):
    return {"seed":42,"name":"test","role":"野手","position":pos,"category":category,
            "roster_origin":origin,"nationality":"日本","npb_years":years,"age":age,
            "player_class":"一軍主力級","uniform_number":"18","batting_throwing":hand,
            "sub_positions":[],"special_abilities":list(traits),"weakness_profile":weak,
            "abilities":{"ミート":app.ability(c),"パワー":app.ability(pw),"走力":app.ability(run),
                         "弾道":traj,"守備力":app.ability(51),"捕球":app.ability(49),
                         "肩力":app.ability(55)}}


def apply(players,master):
    d=Counter()
    fit.adjust(players,master.abilities,make_sub_rng=lambda *_:Draw(),
               ability_numeric_value=app.ability_numeric_value,
               special_count_bounds=app.special_count_bounds,
               is_countable_special=app.is_countable_special,
               is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals,conflicts=app.FICTIONAL_SPECIAL_CONFLICTS,
               diagnostics=d)
    return d


def test_contact_veteran(master):
    p=card()
    b=copy.deepcopy(p)
    assert apply([p],master)=={("+","粘り打ち"):1}
    assert p["special_abilities"]==b["special_abilities"]+["粘り打ち"]
    assert {k:v for k,v in p.items() if k!="special_abilities"}=={k:v for k,v in b.items() if k!="special_abilities"}


def test_pull_hitter(master):
    p=card(age=35,pw=65,run=70)
    assert apply([p],master)=={("+","プルヒッター"):1}


def test_cut(master):
    p=card(age=36,pw=45)
    assert apply([p],master)=={("+","カット打ち"):1}


def test_infield_hit(master):
    p=card(age=36,hand="右投右打",c=47,pw=47,run=76)
    assert apply([p],master)=={("+","内野安打○"):1}


def test_third_strike_conflict_respected(master):
    p=card(traits=("流し打ち","バント○","三振"))
    apply([p],master)
    assert "粘り打ち" not in p["special_abilities"] and "三振" in p["special_abilities"]


@pytest.mark.parametrize("kwargs",[{"years":15},{"origin":"foreign_import"},{"pos":"一塁手"},
                                   {"category":"ドラフト候補用"},{"hand":"右投両打"},
                                   {"traits":("流し打ち",)},{"c":25,"pw":35,"run":45}])
def test_protected(master,kwargs):
    p=card(**kwargs);b=copy.deepcopy(p);assert not apply([p],master);assert p==b


def test_no_new_high_cluster(master):
    p=card(traits=("いぶし銀","流し打ち","サヨナラ男","固め打ち"))
    q=card(years=8,traits=("いぶし銀","流し打ち","サヨナラ男","固め打ち","存在感"))
    b=copy.deepcopy([p,q]);assert not apply([p,q],master);assert [p,q]==b


def test_exchange_no_count_increase(master):
    p=card(c=43,traits=("いぶし銀","流し打ち","サヨナラ男","対変化球○","固め打ち","存在感"))
    assert apply([p],master)=={("対変化球○","粘り打ち"):1}
    assert len(p["special_abilities"])==6 and "存在感" in p["special_abilities"]


def test_audit_color_count_prevents_clustering(master):
    p=card(traits=("いぶし銀","流し打ち","サヨナラ男","固め打ち"))
    q=card(years=8,traits=("対変化球○","守備職人","マルチ弾","満塁男","内野安打○"))
    b=copy.deepcopy([p,q]);assert not apply([p,q],master);assert [p,q]==b
