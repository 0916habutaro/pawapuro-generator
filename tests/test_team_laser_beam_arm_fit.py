from copy import deepcopy

import pytest

import app
from generator.team_laser_beam_arm_fit import adjust


def player(arm, special=True, **extra):
    return {"role": "野手", "category": "架空球団用", "roster_origin": "domestic", "nationality": "日本",
            "npb_years": 4, "uniform_number": "33", "position": "外野手",
            "abilities": {"肩力": app.ability(arm), "ranked_specials": {"送球": "送球B"}},
            "special_abilities": ["初球○","レーザービーム"] if special else ["初球○"], **extra}


@pytest.mark.parametrize("arm,holder,expected", [(64,True,False),(65,True,True),(70,True,True),(70,False,False)])
def test_threshold_and_no_addition(arm,holder,expected):
    p=player(arm,holder)
    old=deepcopy(p)
    adjust([p],ability_numeric_value=app.ability_numeric_value)
    if holder and not expected:
        old["special_abilities"].remove("レーザービーム")
    assert p==old


@pytest.mark.parametrize("extra",[{"role":"投手"},{"category":"ドラフト候補用"},{"npb_years":0},
                                  {"roster_origin":"foreign_import","nationality":"米国"},{"abilities":{}}])
def test_excluded_contexts_stay_unchanged(extra):
    p=player(20,**extra);old=deepcopy(p)
    adjust([p],ability_numeric_value=app.ability_numeric_value)
    assert p==old
