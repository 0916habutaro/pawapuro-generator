from copy import deepcopy

import pytest

import app
from generator.team_stealing_fit import adjust


def card(seed, run, grade, pos="捕手", years=4, **extra):
    return {"seed": seed, "position": pos, "role": "野手", "category": "架空球団用",
            "npb_years": years, "roster_origin": "domestic", "nationality": "日本",
            "abilities": {"走力": app.ability(run), "ranked_specials": {"盗塁": "盗塁"+grade, "走塁": "走塁C"}},
            "special_abilities": ["積極盗塁"], **extra}


def grade(p):
    return p["abilities"]["ranked_specials"]["盗塁"]


def run(players):
    adjust(players, ability_numeric_value=app.ability_numeric_value)


def test_only_eligible_d_rank_in_same_position_receives_transfer():
    ps = [card(1,42,"C"), card(2,52,"D",pos="遊撃手"), card(3,57,"D"), card(4,44,"D"),
          card(5,70,"E"), card(6,52,"D",nationality="米国"), card(7,52,"D",weakness_profile="低走力")]
    before = deepcopy(ps)
    run(ps)
    assert [grade(p) for p in ps] == ["盗塁D","盗塁D","盗塁C","盗塁D","盗塁E","盗塁D","盗塁D"]
    for x,y in zip(ps,before,strict=True):
        y["abilities"]["ranked_specials"]["盗塁"]=grade(x)
        assert x==y


def test_stronger_rank_requires_speed_55_and_c_covers_45():
    ps=[card(1,42,"B"), card(2,54,"D"), card(3,55,"D"), card(4,45,"C"), card(5,40,"A",years=1)]
    run(ps)
    assert [grade(p) for p in ps] == ["盗塁D","盗塁D","盗塁A","盗塁C","盗塁D"]


def test_no_duplicate_destination_and_order_is_deterministic():
    players=[card(1,42,"C"), card(2,41,"C"), card(6,52,"D"), card(4,52,"D",years=20)]
    a,b=deepcopy(players),list(reversed(deepcopy(players)))
    run(a);run(b)
    assert a==list(reversed(b))
    assert [grade(p) for p in a]==["盗塁D","盗塁D","盗塁C","盗塁D"]
    c=deepcopy(a);run(a);assert a==c


@pytest.mark.parametrize("extra",[{"role":"投手"},{"nationality":"米国"},{"roster_origin":"foreign_import"},
                                  {"category":"ドラフト候補用"},{"npb_years":0}])
def test_outside_scope_not_affected(extra):
    ps=[card(1,30,"B",**extra),card(2,55,"D")]
    before=deepcopy(ps)
    run(ps)
    assert ps==before


def test_softening_affects_only_some_e_grades_below_50():
    from types import SimpleNamespace
    from generator.team_stealing_fit import soften_low_speed_stealing_e

    ps = [card(1,49,"E"), card(2,49,"E"), card(3,50,"E"), card(4,48,"F"), card(5,47,"C"), card(6,49,"E",pos="外野手")]
    soften_low_speed_stealing_e(ps, ability_numeric_value=app.ability_numeric_value,
                               make_sub_rng=lambda seed, _salt: SimpleNamespace(random=lambda: .7 if seed==2 else .4))
    assert [grade(p) for p in ps] == ["盗塁D","盗塁E","盗塁E","盗塁F","盗塁C","盗塁E"]
