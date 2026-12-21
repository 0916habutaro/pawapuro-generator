from copy import deepcopy
from types import SimpleNamespace

import pytest

from generator import team_low_speed_baserunning_fit as fit


def player(speed, **kwargs):
    return {"seed": 81, "role": "野手", "position": "捕手", "category": "架空球団用",
            "nationality": "日本", "roster_origin": "domestic", "npb_years": 7, "age": 26,
            "uniform_number": "31", "special_abilities": ["ホーム死守"],
            "abilities": {"走力": speed, "ranked_specials": {"走塁": "走塁E", "盗塁": "盗塁D"}}, **kwargs}


@pytest.mark.parametrize(("speed", "base", "link", "other", "landed", "random", "restored"), [
    (49, "D", -1, 0, "E", .49, True),
    (49, "D", -1, 0, "E", .50, False),
    (50, "D", -1, 0, "E", .01, False),
    (45, "D", 0, -1, "E", .01, False),
    (45, "E", -1, 0, "F", .01, False),
    (45, "E", 0, 0, "E", .01, False),
    (45, "C", -1, 0, "D", .01, False),
])
def test_changes_only_verified_speed_induced_d_to_e(speed, base, link, other, landed, random, restored):
    p=player(speed)
    token=fit.draws.set({})
    try:
        observe=fit.observer(p, speed, lambda *_: SimpleNamespace(random=lambda: random))
        if observe:
            observe(base, link, other, landed, "走塁"+base, "走塁"+landed)
        want=deepcopy(p)
        if restored:
            want["abilities"]["ranked_specials"]["走塁"]="走塁D"
        fit.finalize([p], ability_numeric_value=dict.get)
        assert p==want
    finally:
        fit.draws.reset(token)


@pytest.mark.parametrize("changed", ["position","npb_years","走力","走塁","nationality"])
def test_finalization_requires_same_final_card(changed):
    p=player(48)
    token=fit.draws.set({})
    try:
        fit.observer(p, 48, lambda *_: SimpleNamespace(random=lambda: .01))("D",-1,0,"E","走塁D","走塁E")
        if changed=="走力":
            p["abilities"][changed]=47
        elif changed=="走塁":
            p["abilities"]["ranked_specials"][changed]="走塁F"
        else:
            p[changed]={"position":"一塁手","npb_years":8,"nationality":"米国"}[changed]
        want=deepcopy(p)
        fit.finalize([p], ability_numeric_value=dict.get)
        assert p==want
    finally:
        fit.draws.reset(token)


def test_no_observer_outside_team_scope():
    assert fit.observer(player(45),45,lambda *_:None) is None
