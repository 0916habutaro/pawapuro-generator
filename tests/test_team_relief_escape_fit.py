import copy
from collections import Counter
import pytest
import app
from generator import team_relief_escape_fit as fit
from test_team_middle_starter_blue_fit import card as starter


def card(seed, **kw):
    defaults = dict(age=28, position="中継ぎ", archetype="総合", ct=60, sta=49,
                    speed=152, traits=["逃げ球","球持ち○","牽制○","低め○"],
                    breaking_balls=[app.make_breaking_ball("スライダー",3,False,1),
                                    app.make_breaking_ball("フォーク",3,False,2)])
    defaults.update(kw)
    return starter(seed, **defaults)


def apply(players, diag=None):
    fit.adjust(players, app.load_master_data().abilities, make_sub_rng=app.make_sub_rng,
               ability_numeric_value=app.ability_numeric_value, special_count_bounds=app.special_count_bounds,
               is_countable_special=app.is_countable_special, is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals, conflicts=app.FICTIONAL_SPECIAL_CONFLICTS,
               aptitude_keys=app.PITCHER_APTITUDE_KEYS, primary_total_movement=app.primary_total_movement,
               pitch_movement=app.pitch_movement, diagnostics=diag)


def young(seed, **kw):
    params=dict(age=25, ct=50, traits=["リリース○","奪三振"],
                breaking_balls=[app.make_breaking_ball("スライダー",4,False,1),
                                app.make_breaking_ball("フォーク",3,False,2)])
    params.update(kw)
    return card(seed, **params)


def test_transfer_deterministic_and_count_preserved():
    before=[card(i,ct=62) for i in range(60)]+[young(i+100) for i in range(60)]
    p=copy.deepcopy(before);q=copy.deepcopy(before);d=Counter()
    apply(p,d);apply(q)
    assert p==q
    assert sum(d.values()) > 0
    assert Counter(s for v in p for s in v["special_abilities"])==Counter(s for v in before for s in v["special_abilities"])
    for x,y in zip(before,p):
        assert all(x[k]==y[k] for k in x if k!="special_abilities")
        assert set(x["special_abilities"])^set(y["special_abilities"]) <= {"逃げ球"}


@pytest.mark.parametrize("kw",[
    {"position":"抑え"},{"position":"先発"},{"player_class":"スター級"},
    {"age":26},{"age":35},{"category":"ドラフト候補用"},{"roster_origin":"foreign_import"},
    {"ct":54},{"traits":["逃げ球"]}
])
def test_protected_donors(kw):
    p=[card(i,**kw) for i in range(30)] + [young(i+100) for i in range(30)]
    before=copy.deepcopy(p);apply(p)
    assert p==before


@pytest.mark.parametrize("kw",[
    {"special_abilities":["寸前"]},{"weakness_profile":"低制球"},{"ct":38},
    {"batting_throwing":"左投左打"},{"age":22},{"position":"先発"}
])
def test_protected_recipients(kw):
    p=[card(i) for i in range(30)]+[young(i+100,**kw) for i in range(30)]
    before=copy.deepcopy(p);apply(p)
    assert p==before


def test_no_direct_removal():
    p=[card(i) for i in range(30)];before=copy.deepcopy(p);apply(p)
    assert p==before
