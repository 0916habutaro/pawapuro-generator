"""Target limits and invariants of the narrow recovery rank change."""
from copy import deepcopy
from types import SimpleNamespace

import pytest

from generator import team_mid_right_starter_recovery as rule


def card(rank="回復E", stamina=55, **overrides):
    return {
        "seed": 77, "role": "投手", "position": "先発", "category": "架空球団用",
        "nationality": "日本", "roster_origin": "domestic", "batting_throwing": "右投右打",
        "npb_years": 9, "uniform_number": "38",
        "abilities": {"スタミナ": {"value": stamina}, "コントロール": {"value": 56},
                      "ranked_specials": {"回復": rank, "ノビ": "ノビD"}},
        "special_abilities": ["尻上がり"], "breaking_balls": [{"name": "カーブ", "movement": 3}],
        **overrides,
    }


def run(*cards, rng_value=0):
    def rng(seed, namespace):
        assert seed == 77
        assert namespace == rule.NAMESPACE
        return SimpleNamespace(random=lambda: rng_value)

    rule.adjust(cards, make_sub_rng=rng,
                ability_numeric_value=lambda a, k: a.get(k, {}).get("value"))


@pytest.mark.parametrize("year", [8, 9, 10])
@pytest.mark.parametrize("stamina", [50, 55, 64])
def test_only_recovery_rank_changes(year, stamina):
    p = card(stamina=stamina, npb_years=year)
    before = deepcopy(p)
    before["abilities"]["ranked_specials"]["回復"] = "回復D"
    run(p)
    assert p == before


@pytest.mark.parametrize("overrides", [
    {"npb_years": 7}, {"npb_years": 11}, {"npb_years": None},
    {"role": "野手"}, {"position": "中継ぎ"}, {"position": "抑え"},
    {"batting_throwing": "左投左打"}, {"category": "ドラフト候補用"},
    {"roster_origin": "foreign_import"}, {"nationality": "米国"},
    {"stamina": 49}, {"stamina": 65}, {"stamina": None},
    {"rank": "回復C"}, {"rank": "回復D"}, {"rank": "回復F"}, {"rank": "回復G"},
    {"rank": None},
])
def test_outside_target_unchanged(overrides):
    p = card(**overrides)
    before = deepcopy(p)
    run(p)
    assert p == before


def test_probability_does_not_change_all_eligible_cards():
    p = card()
    before = deepcopy(p)
    run(p, rng_value=rule.PROMOTE_PROBABILITY)
    assert p == before


def test_another_cards_rank_dict_is_not_mutated():
    p = card()
    j = card(batting_throwing="左投左打", abilities=p["abilities"])
    unchanged = deepcopy(j)
    run(p,j)
    assert p["abilities"]["ranked_specials"]["回復"] == "回復D"
    assert j == unchanged
