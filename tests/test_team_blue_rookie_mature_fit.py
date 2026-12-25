"""Rookie route-sensitive moderation and mature 3B additions."""
import copy

import pytest
import app
from generator import team_blue_rookie_mature_fit as fit
from generator.team_analysis import special_color


class Draw:
    def random(self):
        return 0.0

    def choices(self, values, weights):
        return [values[max(range(len(values)), key=lambda i: weights[i])]]


@pytest.fixture(scope="module")
def master():
    return app.load_master_data()


def card(pos="外野手", years=1, route="社会人", names=(), *, contact=36, power=45, run=60,
         fld=50, catch=45, cls="一軍控え級", foreign=False):
    return {
        "seed": 1, "name": "test", "role": "野手", "position": pos, "entry_route": route,
        "category": "助っ人外国人用" if foreign else "架空球団用",
        "roster_origin": "foreign_import" if foreign else "domestic",
        "nationality": "アメリカ" if foreign else "日本", "npb_years": years,
        "pro_years": years, "age": 24 if years==1 else 30, "uniform_number": "7",
        "player_class": cls, "batting_throwing": "右投左打", "sub_positions": [],
        "special_abilities": list(names),
        "abilities": {**{k: app.ability(v) for k,v in
                        {"ミート": contact, "パワー": power, "走力": run, "肩力": 65,
                         "守備力": fld, "捕球": catch}.items()},
                      "弾道": 2, "ranked_specials": {"回復": "回復D"}},
    }


def apply(players, master):
    fit.adjust(players, master.abilities, make_sub_rng=lambda *_: Draw(),
               ability_numeric_value=app.ability_numeric_value, special_count_bounds=app.special_count_bounds,
               is_countable_special=app.is_countable_special,
               is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals, conflicts=app.FICTIONAL_SPECIAL_CONFLICTS)


def unchanged_except_blue(before, after):
    assert {k:v for k,v in before.items() if k!="special_abilities"}=={
        k:v for k,v in after.items() if k!="special_abilities"}
    changed=set(before["special_abilities"])^set(after["special_abilities"])
    assert all(special_color(n)=="n_blue" for n in changed)
    assert not changed & fit.PRESENCE


@pytest.mark.parametrize("route",["社会人","独立・クラブ"])
def test_rookie_marginal_blue_traits_removed(master,route):
    a=card(route=route,names=["サヨナラ男","満塁男","固め打ち","三振","積極打法"])
    b=copy.deepcopy(a)
    apply([a],master)
    assert len(a["special_abilities"])<len(b["special_abilities"])
    assert "三振" in a["special_abilities"] and "積極打法" in a["special_abilities"]
    unchanged_except_blue(b,a)


def test_high_school_weak_contact_marginal_trait(master):
    a=card(route="高卒",contact=27,names=["サヨナラ男"])
    before=copy.deepcopy(a)
    apply([a],master)
    assert a["special_abilities"]==[]
    unchanged_except_blue(before,a)


def test_rookie_fitting_infield_hit_retained(master):
    a=card(route="高卒",contact=24,run=82,names=["内野安打○"])
    b=copy.deepcopy(a)
    apply([a],master)
    assert a==b


def test_rookie_defensive_specialist_retained(master):
    a=card("捕手",route="社会人",names=["ホーム死守"],fld=66,catch=63)
    b=copy.deepcopy(a)
    apply([a],master)
    assert a==b


def test_mature_third_baseman_can_gain_matching_blue(master):
    a=card("三塁手",9,"大卒",["流し打ち","バント○","固め打ち","粘り打ち"],contact=55,power=65,cls="一軍主力級")
    before=copy.deepcopy(a)
    apply([a],master)
    assert len(a["special_abilities"])>4
    assert len(a["special_abilities"])<=6
    unchanged_except_blue(before,a)


@pytest.mark.parametrize("pos,years,route,foreign,contact",[
    ("外野手",1,"大卒",False,35),("外野手",1,"社会人",False,55),
    ("外野手",2,"社会人",False,35),("三塁手",9,"高卒",False,30),
    ("三塁手",7,"高卒",False,55),("外野手",1,"社会人",True,35)])
def test_untargeted_cards_remain_identical(master,pos,years,route,foreign,contact):
    a=card(pos,years,route,["サヨナラ男","満塁男","固め打ち","初球○"],foreign=foreign,contact=contact)
    before=copy.deepcopy(a)
    apply([a],master)
    assert a==before


def test_lower_bound_and_presence_not_changed(master):
    a=card(names=["死球集中","野手存在感"],cls="一軍主力級")
    b=copy.deepcopy(a)
    apply([a],master)
    assert a==b
