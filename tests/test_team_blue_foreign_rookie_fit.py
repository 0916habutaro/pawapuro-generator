"""Foreign first-year blue fit must not change other fields or later arrivals."""
import copy
import pytest
import app
from generator import team_blue_foreign_rookie_fit as fit


class Draw:
    def random(self):
        return 0.0

    def choices(self, values, weights):
        return [values[max(range(len(values)), key=lambda i: weights[i])]]


@pytest.fixture(scope="module")
def master():
    return app.load_master_data()


def card(*, pos="中継ぎ", years=1, returnee=False, traits=(), speed=158,
         ct=46, sta=46, movement=(4, 3), relief="◎", weak=None, origin="foreign_import"):
    return {
        "seed": 42, "name": "sample", "role": "投手", "position": pos,
        "category": "助っ人外国人用", "roster_origin": origin, "nationality": "アメリカ",
        "npb_years": years, "is_returnee": returnee, "age": 29,
        "player_class": "主力期待級", "uniform_number": "18",
        "batting_throwing": "右投右打", "sub_positions": [],
        "starter_aptitude": "◎" if pos == "先発" else "-",
        "reliever_aptitude": relief, "closer_aptitude": "-",
        "weakness_profile": weak, "special_abilities": list(traits),
        "abilities": {"球速": speed, "コントロール": app.ability(ct),
                      "スタミナ": app.ability(sta), "ranked_specials": {"回復": "回復C"}},
        "breaking_balls": [{"name": name, "kind": "breaking", "movement": n,
                            "is_second_pitch": False}
                           for name, n in zip(("スライダー", "フォーク"), movement)],
    }


def apply(players, master):
    fit.adjust(players, master.abilities, make_sub_rng=lambda *_: Draw(),
               ability_numeric_value=app.ability_numeric_value, pitch_movement=app.pitch_movement,
               special_count_bounds=app.special_count_bounds, is_countable_special=app.is_countable_special,
               is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals, conflicts=app.FOREIGN_PITCHER_SPECIAL_CONFLICTS,
               aptitude_keys=app.PITCHER_APTITUDE_KEYS)


@pytest.mark.parametrize("pos", ["中継ぎ", "抑え"])
def test_sharp_breaker(master, pos):
    p=card(pos=pos,traits=["球速安定","四球"])
    before=copy.deepcopy(p)
    apply([p], master)
    assert p["special_abilities"] == before["special_abilities"]+["キレ○"]
    assert {k:v for k,v in p.items() if k!="special_abilities"} == {
        k:v for k,v in before.items() if k!="special_abilities"}


def test_weak_breaker_is_not_sharp(master):
    p=card(movement=(2,3))
    apply([p],master)
    assert p["special_abilities"]==["真っスラ"]


def test_no_sharp_conflict(master):
    p=card(traits=["抜け球"])
    apply([p],master)
    assert "キレ○" not in p["special_abilities"]
    assert "抜け球" in p["special_abilities"]


@pytest.mark.parametrize("years,returnee,origin",[(2,False,"foreign_import"),(1,True,"foreign_import"),(1,False,"domestic")])
def test_scope(master,years,returnee,origin):
    p=card(years=years,returnee=returnee,origin=origin)
    before=copy.deepcopy(p)
    apply([p],master)
    assert p==before


def test_starter_must_have_relief_aptitude(master):
    p=card(pos="先発",ct=55,sta=57,relief="-")
    apply([p],master)
    assert "回またぎ○" not in p["special_abilities"]
    assert p["special_abilities"]==["球持ち○"]


def test_starter_eligible_for_multiple_innings(master):
    p=card(pos="先発",ct=48,sta=57,relief="◎")
    apply([p],master)
    assert p["special_abilities"]==["回またぎ○"]


def test_low_control_starter_not_ball_holding(master):
    p=card(pos="先発",ct=35,sta=57,relief="-",weak="低制球")
    apply([p],master)
    assert p["special_abilities"]==[]


def test_upper_bound_and_presence(master):
    p=card(traits=["存在感","奪三振","球速安定","ナチュラルシュート","リリース○"])
    before=copy.deepcopy(p)
    apply([p],master)
    assert p==before


def test_does_not_create_third_high_count_pitcher(master):
    p=card(traits=["奪三振","球速安定","リリース○","ナチュラルシュート"])
    q=card(years=3,traits=["奪三振","球速安定","リリース○","キレ○","ナチュラルシュート"])
    r=copy.deepcopy(q)
    before=copy.deepcopy([p,q,r])
    apply([p,q,r],master)
    assert [p,q,r]==before
