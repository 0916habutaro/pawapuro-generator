"""Mature starter blue-fit must not reroll a player or create conflicts."""
import copy
import pytest

import app
from generator import team_blue_mature_starter_fit as fit
from generator.team_analysis import special_color


class Draw:
    def random(self):
        return 0.0

    def choices(self, values, weights):
        return [values[max(range(len(values)), key=lambda i: weights[i])]]


@pytest.fixture(scope="module")
def master():
    return app.load_master_data()


def card(*, years=9, pos="先発", foreign=False, names=(), speed=153, ct=60,
         sta=65, movement=(4, 3), weak=None):
    return {
        "seed": 42, "name": "test", "role": "投手", "position": pos,
        "category": "助っ人外国人用" if foreign else "架空球団用",
        "roster_origin": "foreign_import" if foreign else "domestic",
        "nationality": "アメリカ" if foreign else "日本", "npb_years": years,
        "pro_years": years, "age": 29, "uniform_number": "18",
        "player_class": "一軍主力級", "batting_throwing": "右投右打",
        "sub_positions": [], "weakness_profile": weak,
        "special_abilities": list(names),
        "abilities": {"球速": speed, "コントロール": app.ability(ct),
                      "スタミナ": app.ability(sta), "ranked_specials": {"回復": "回復C"}},
        "breaking_balls": [{"kind": "breaking", "movement": n, "is_second_pitch": False}
                           for n in movement],
    }


def apply(players, master, **kw):
    fit.adjust(players, master.abilities, make_sub_rng=lambda *_: Draw(),
               ability_numeric_value=app.ability_numeric_value, pitch_movement=app.pitch_movement,
               special_count_bounds=app.special_count_bounds, is_countable_special=app.is_countable_special,
               is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals, conflicts=app.FICTIONAL_SPECIAL_CONFLICTS,
               aptitude_keys=app.PITCHER_APTITUDE_KEYS, **kw)


@pytest.mark.parametrize("years", [8, 9, 10])
def test_one_fitting_trait_only(master, years):
    p = card(years=years, speed=148, ct=52, sta=50, movement=(3,2), names=["リリース○", "四球", "速球中心", "投手存在感"])
    b = copy.deepcopy(p)
    apply([p], master)
    assert p["special_abilities"][:len(b["special_abilities"])] == b["special_abilities"]
    added = set(p["special_abilities"]) - set(b["special_abilities"])
    assert len(added) == 1 and added <= fit.TARGETS
    assert all(special_color(n) == "n_blue" for n in added)
    assert {k:v for k,v in p.items() if k != "special_abilities"} == {
        k:v for k,v in b.items() if k != "special_abilities"}


@pytest.mark.parametrize("kwargs", [{"years":7}, {"years":11}, {"foreign":True},
                                   {"pos":"中継ぎ"}, {"pos":"抑え"},
                                   {"speed":143,"ct":40,"sta":47,"movement":(2,2)}])
def test_outside_scope_or_unfit_unchanged(master, kwargs):
    p=card(**kwargs)
    b=copy.deepcopy(p)
    apply([p],master)
    assert p == b


def test_kire_conflict(master):
    p=card(names=["抜け球"],speed=147,ct=42,sta=60,movement=(4,3))
    b=copy.deepcopy(p)
    apply([p],master)
    assert p == b


def test_no_second_pitch_inflation(master):
    p=card(speed=146,ct=40,sta=60,movement=(3,2))
    p["breaking_balls"].append({"kind":"breaking","movement":6,"is_second_pitch":True})
    b=copy.deepcopy(p)
    apply([p],master)
    assert p == b


def test_preserve_existing_high_tail(master):
    p=card(names=["リリース○","牽制○","球持ち○","内角攻め","緩急○","逃げ球"])
    b=copy.deepcopy(p)
    apply([p],master)
    assert p == b


def test_never_duplicate_targets(master):
    p=card(names=list(fit.TARGETS))
    b=copy.deepcopy(p)
    apply([p],master)
    assert p == b


def test_strikeout_preserves_team_slot(master):
    recipient=card(speed=153,ct=40,sta=50,movement=(3,3),
                   names=["リリース○","牽制○","内角攻め"])
    donor=card(years=16,speed=147,ct=65,sta=68,movement=(3,2),
               names=["奪三振","リリース○","牽制○","逃げ球","球持ち○"])
    donor["seed"]=43
    a,b=copy.deepcopy(recipient),copy.deepcopy(donor)
    apply([recipient,donor],master)
    assert recipient["special_abilities"]==a["special_abilities"]+["奪三振"]
    assert donor["special_abilities"]==[n for n in b["special_abilities"] if n!="奪三振"]
    for current,old in [(recipient,a),(donor,b)]:
        assert {k:v for k,v in current.items() if k!="special_abilities"}=={
            k:v for k,v in old.items() if k!="special_abilities"}


def test_no_new_strikeout_slot(master):
    p=card(speed=153,ct=40,sta=50,movement=(3,3),
           names=["リリース○","牽制○","内角攻め"])
    before=copy.deepcopy(p)
    apply([p],master)
    assert p==before


def test_club_high_tail_not_increased(master):
    p=card(speed=148,ct=52,sta=50,movement=(3,2),
           names=["リリース○","牽制○","緩急○","内角攻め"])
    high_names=["リリース○","牽制○","緩急○","内角攻め","球持ち○"]
    other1=card(years=7,names=high_names)
    other2=card(years=11,names=high_names)
    before=copy.deepcopy([p,other1,other2])
    apply([p,other1,other2],master)
    assert [p,other1,other2]==before


def test_strong_breaking_pitch_donor_kept(master):
    p=card(speed=153,ct=40,sta=50,movement=(3,3),
           names=["リリース○","牽制○","内角攻め"])
    donor=card(years=16,speed=147,ct=65,sta=68,movement=(5,3),
               names=["奪三振","リリース○","牽制○","逃げ球","球持ち○"])
    before=copy.deepcopy([p,donor])
    apply([p,donor],master)
    assert [p,donor]==before
