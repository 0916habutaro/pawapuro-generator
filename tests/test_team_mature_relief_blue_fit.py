import copy
from collections import Counter
import pytest
import app
from generator import team_mature_relief_blue_fit as fit
from test_team_middle_starter_blue_fit import card as starter


def card(seed, **kw):
    defaults = dict(age=32, position="中継ぎ", archetype="総合", ct=58, sta=50,
                    speed=152, traits=["球持ち○","逃げ球","牽制○","低め○"])
    defaults.update(kw)
    return starter(seed, **defaults)


def apply(players, diag=None):
    fit.adjust(players, app.load_master_data().abilities, make_sub_rng=app.make_sub_rng,
               ability_numeric_value=app.ability_numeric_value, special_count_bounds=app.special_count_bounds,
               is_countable_special=app.is_countable_special, is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals, conflicts=app.FICTIONAL_SPECIAL_CONFLICTS,
               aptitude_keys=app.PITCHER_APTITUDE_KEYS, primary_total_movement=app.primary_total_movement,
               diagnostics=diag)


def test_deterministic_transfer():
    before=[card(i) for i in range(60)] + [card(i+100, age=21, ct=50, traits=["リリース○"]) for i in range(60)]
    players=copy.deepcopy(before);second=copy.deepcopy(before);d=Counter()
    apply(players,d);apply(second)
    assert second==players
    assert d["transfer","球持ち○"]>0
    for x,y in zip(before,players):
        assert all(x[k]==y[k] for k in x if k!="special_abilities")
        assert (set(x["special_abilities"])^set(y["special_abilities"])) <= set(fit.TARGETS)
        assert abs(len(x["special_abilities"])-len(y["special_abilities"]))<=1


@pytest.mark.parametrize("kw",[
    {"position":"抑え"},{"position":"先発"},{"archetype":"制球","ct":72},{"player_class":"スター級"},
    {"age":30},{"age":35},{"category":"ドラフト候補用"},{"roster_origin":"foreign_import"},
    {"traits":["球持ち○"]},{"traits":["球持ち○","リリース○","緩急○","逃げ球"]}
])
def test_protection(kw):
    players=[card(i,**kw) for i in range(40)]
    before=copy.deepcopy(players);apply(players)
    assert players==before


def test_eligible_high_speed_strikeout_protected():
    players=[card(i,speed=156,ct=50,traits=["奪三振","逃げ球","牽制○","低め○"]) for i in range(40)]
    before=copy.deepcopy(players);apply(players)
    assert players==before


def test_transfer_does_not_force_incompatible_recipient():
    donors=[card(i) for i in range(40)]
    rec=[card(100,age=21,ct=50,batting_throwing="左投左打",traits=[]),
         card(101,age=21,ct=64,traits=[]),
         card(102,age=21,speed=156,ct=50,traits=[])]
    before=copy.deepcopy(rec);apply(donors+rec)
    assert rec==before
