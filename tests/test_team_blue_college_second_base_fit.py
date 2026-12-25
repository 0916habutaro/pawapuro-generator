import copy
import pytest
import app
from generator import team_blue_college_second_base_fit as fit


class Draw:
    def random(self):
        return 0.0

    def choices(self, values, weights):
        return [values[max(range(len(values)), key=lambda i: weights[i])]]


@pytest.fixture(scope="module")
def master():
    return app.load_master_data()


def card(*, years=4, route="大卒", pos="二塁手", origin="domestic", traits=(), c=46,
         pw=42, run=82, fld=58, catch=56, weak=None):
    return {
        "seed": 42, "name": "test", "role": "野手", "position": pos, "npb_years": years,
        "category": "架空球団用", "roster_origin": origin, "nationality": "日本",
        "entry_route": route, "age": 25, "uniform_number": "18", "player_class": "一軍主力級",
        "batting_throwing": "右投右打", "sub_positions": [], "special_abilities": list(traits),
        "weakness_profile": weak,
        "abilities": {**{k: app.ability(v) for k,v in zip(
            ["ミート","パワー","走力","守備力","捕球"],[c,pw,run,fld,catch])},
            "肩力":app.ability(63),"ランク特能":{}},
    }


def apply(players, master):
    fit.adjust(players, master.abilities, make_sub_rng=lambda *_: Draw(),
               ability_numeric_value=app.ability_numeric_value,
               special_count_bounds=app.special_count_bounds, is_countable_special=app.is_countable_special,
               is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals, conflicts=app.FICTIONAL_SPECIAL_CONFLICTS)


@pytest.mark.parametrize("years", [4,5,6])
def test_speed_profile_preserves_fields(master, years):
    p=card(years=years,traits=["内野安打○","流し打ち","三振"])
    b=copy.deepcopy(p)
    apply([p],master)
    assert p["special_abilities"] == b["special_abilities"]+["かく乱"]
    assert {k:v for k,v in p.items() if k!="special_abilities"} == {k:v for k,v in b.items() if k!="special_abilities"}


def test_defensive_profile(master):
    p=card(run=64,fld=80,catch=72)
    apply([p],master)
    assert p["special_abilities"]==["守備職人"]


def test_low_fielding_or_catching_not_defensive(master):
    p=card(run=60,fld=80,catch=44)
    apply([p],master)
    assert p["special_abilities"]==[]


def test_contact_profile(master):
    p=card(c=55,pw=59,run=62)
    apply([p],master)
    assert p["special_abilities"]==["カット打ち"]


def test_not_force_slugger_profile(master):
    p=card(c=60,pw=78,run=62,fld=55,catch=55)
    apply([p],master)
    assert p["special_abilities"]==[]


@pytest.mark.parametrize("years,route,pos,origin",[(3,"大卒","二塁手","domestic"),(7,"大卒","二塁手","domestic"),(4,"高卒","二塁手","domestic"),(4,"社会人","二塁手","domestic"),(4,"大卒","遊撃手","domestic"),(4,"大卒","二塁手","foreign_import")])
def test_scope(master,years,route,pos,origin):
    p=card(years=years,route=route,pos=pos,origin=origin); b=copy.deepcopy(p)
    apply([p],master)
    assert p==b


def test_no_duplicate_and_no_lower_bunt(master):
    p=card(c=44,pw=42,run=68,traits=["バント職人"])
    apply([p],master)
    assert p["special_abilities"]==["バント職人"]


def test_no_high_count_clustering(master):
    p=card(traits=["内野安打○","流し打ち","初球○","固め打ち"])
    q=card(years=7,traits=["内野安打○","流し打ち","初球○","固め打ち","守備職人"])
    b=copy.deepcopy([p,q])
    apply([p,q],master)
    assert [p,q]==b
