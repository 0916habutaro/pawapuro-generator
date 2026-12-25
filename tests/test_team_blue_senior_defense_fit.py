import copy
from collections import Counter
import pytest
import app
from generator import team_blue_senior_defense_fit as fit


class Draw:
    def random(self):
        return 0.0


@pytest.fixture(scope="module")
def master():
    return app.load_master_data()


def card(*, years=17, pos="先発", origin="domestic", field=51, catch=46,
         ct=70, speed=145, sta=58, relief="-", hand="右投右打",
         traits=("回またぎ○","緩急○","球持ち○","四球"), category="架空球団用"):
    return {
        "seed":42,"name":"test","role":"投手","position":pos,
        "category":category,"roster_origin":origin,"nationality":"日本",
        "npb_years":years,"player_class":"一軍主力級","age":37,
        "uniform_number":"18","batting_throwing":hand,"sub_positions":[],
        "starter_aptitude":"◎","reliever_aptitude":relief,"closer_aptitude":"-",
        "special_abilities":list(traits),
        "abilities":{"球速":speed,"コントロール":app.ability(ct),"スタミナ":app.ability(sta),
                     "守備力":app.ability(field),"捕球":app.ability(catch)},
    }


def apply(players,master):
    d=Counter()
    fit.adjust(players,master.abilities,make_sub_rng=lambda *_:Draw(),
               ability_numeric_value=app.ability_numeric_value,
               special_count_bounds=app.special_count_bounds,
               is_countable_special=app.is_countable_special,
               is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals,conflicts=app.FICTIONAL_SPECIAL_CONFLICTS,
               aptitude_keys=app.PITCHER_APTITUDE_KEYS,diagnostics=d)
    return d


def test_reaction_one_for_one(master):
    p=card()
    before=copy.deepcopy(p)
    assert apply([p],master)=={("回またぎ○","打球反応○"):1}
    assert p["special_abilities"]==["打球反応○","緩急○","球持ち○","四球"]
    assert {k:v for k,v in p.items() if k!="special_abilities"}=={k:v for k,v in before.items() if k!="special_abilities"}


def test_pickoff_when_lower_fielding(master):
    p=card(field=37)
    assert apply([p],master)=={("回またぎ○","牽制○"):1}


@pytest.mark.parametrize("kwargs",[
    {"years":15},{"pos":"中継ぎ"},{"origin":"foreign_import"},{"category":"ドラフト候補用"},
    {"ct":55},{"speed":155},{"sta":66},{"relief":"◎"},
    {"traits":("内角攻め","緩急○","打球反応○","牽制○")},
    {"traits":("内角攻め","緩急○","球持ち○"),"ct":84},
    {"traits":("力配分","緩急○","球持ち○"),"sta":67},
])
def test_protected(master,kwargs):
    p=card(**kwargs)
    before=copy.deepcopy(p)
    assert not apply([p],master)
    assert p==before


def test_existing_reaction_retained(master):
    p=card(traits=("打球反応○","回またぎ○","緩急○","存在感"))
    assert apply([p],master)=={("回またぎ○","牽制○"):1}
    assert p["special_abilities"]==["打球反応○","牽制○","緩急○","存在感"]
