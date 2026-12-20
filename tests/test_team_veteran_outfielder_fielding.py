from copy import deepcopy
from types import SimpleNamespace

import pytest

from generator import team_veteran_outfielder_fielding as rule


def ability(value):
    return {"value": value}


def card(fielding=57, **kw):
    return {
        "seed": 8, "role": "野手", "position": "外野手", "category": "架空球団用",
        "nationality": "日本", "roster_origin": "domestic", "npb_years": 12,
        "age": 31, "birth_month": 10, "birth_day": 2, "uniform_number": "18",
        "special_abilities": ["レーザービーム"], "weakness_profile": "",
        "abilities": {"守備力": ability(fielding), "捕球": ability(51), "肩力": ability(75),
                      "ranked_specials": {"送球": "送球C"}},
        **kw,
    }


def apply(*players, random_value=0.0, change=5):
    def rng(seed, namespace):
        assert seed == 8 and namespace == rule.NAMESPACE
        def addition(lo, hi):
            assert (lo, hi) == (4, 6)
            return change
        return SimpleNamespace(random=lambda: random_value, randint=addition)

    rule.adjust(players, make_sub_rng=rng, ability=ability,
                ability_numeric_value=lambda a,k: a.get(k, {}).get("value"))


@pytest.mark.parametrize("year", [11, 13, 15])
@pytest.mark.parametrize("fielding,delta", [(56,4), (57,5), (59,6)])
def test_only_fielding_changes_in_permitted_band(year, fielding, delta):
    p=card(fielding, npb_years=year)
    expected=deepcopy(p)
    expected["abilities"]["守備力"]=ability(fielding+delta)
    apply(p, change=delta)
    assert p == expected


@pytest.mark.parametrize("kw", [
    {"npb_years":10}, {"npb_years":16}, {"npb_years":None},
    {"age":32, "birth_month":4, "birth_day":2}, {"age":33,"birth_month":1},
    {"age":None}, {"birth_month":None}, {"birth_day":0},
    {"position":"捕手"}, {"position":"二塁手"}, {"role":"投手"}, {"category":"ドラフト候補用"},
    {"nationality":"米国"}, {"roster_origin":"foreign_import"}, {"fielding":50}, {"fielding":55},
    {"fielding":60}, {"fielding":81}, {"fielding":None},
    {"weakness_profile":"低守備"}, {"weakness_profile":"低捕球"}, {"weakness_profile":"送球不安"},
    {"special_abilities":["エラー"]},
])
def test_outside_target_and_weaknesses_are_unchanged(kw):
    p=card(**kw)
    before=deepcopy(p)
    apply(p)
    assert p == before


def test_april_first_birthday_is_still_32_and_partial_draw_works():
    p=card(59,age=32,birth_month=4,birth_day=1)
    before=deepcopy(p)
    apply(p,random_value=0.70)
    assert p == before
    apply(p,random_value=0.699,change=6)
    assert p['abilities']['守備力']==ability(65)


def test_fielding_dict_is_not_shared_after_change():
    p=card()
    q=card(position="捕手",abilities=p["abilities"])
    before=deepcopy(q)
    apply(p,q)
    assert q == before
