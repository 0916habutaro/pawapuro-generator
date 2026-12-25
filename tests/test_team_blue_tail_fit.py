"""The low-blue tail is conditional on profile, not a quota."""
import copy

import pytest

import app
from generator import team_blue_tail_fit as fit
from generator.team_analysis import special_color


class Draw:
    def random(self):
        return 0.0

    def choices(self, values, weights):
        return [values[max(range(len(values)), key=lambda i: weights[i])]]


@pytest.fixture(scope="module")
def master():
    return app.load_master_data()


def card(pos="捕手", years=4, names=(), *, contact=34, power=42, run=48, arm=60, fld=45,
         catch=40, cls="二軍級", foreign=False, seed=1):
    return {
        "role": "野手", "position": pos, "seed": seed, "name": "test", "age": 24,
        "category": "助っ人外国人用" if foreign else "架空球団用",
        "roster_origin": "foreign_import" if foreign else "domestic",
        "nationality": "アメリカ" if foreign else "日本", "npb_years": years,
        "pro_years": years, "uniform_number": "42", "batting_throwing": "右投左打",
        "player_class": cls, "sub_positions": [],
        "special_abilities": list(names),
        "abilities": {**{k: app.ability(v) for k, v in
                        {"ミート": contact, "パワー": power, "走力": run, "肩力": arm,
                         "守備力": fld, "捕球": catch}.items()},
                      "弾道": 2, "ranked_specials": {"キャッチャー": "キャッチャーD"}},
    }


def apply(cards, master):
    fit.adjust(cards, master.abilities, make_sub_rng=lambda *_: Draw(),
               ability_numeric_value=app.ability_numeric_value,
               special_count_bounds=app.special_count_bounds, is_countable_special=app.is_countable_special,
               is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals, conflicts=app.FICTIONAL_SPECIAL_CONFLICTS)


def unchanged_except_blue(before, after):
    assert {k: v for k, v in before.items() if k != "special_abilities"} == {
        k: v for k, v in after.items() if k != "special_abilities"}
    diff = set(before["special_abilities"]) ^ set(after["special_abilities"])
    assert all(special_color(t) == "n_blue" for t in diff)
    assert not diff & fit.PRESENCE


def test_low_contact_catcher_can_have_zero_blue(master):
    a = card(names=["死球集中", "三振", "積極打法"])
    before = copy.deepcopy(a)
    apply([a], master)
    assert a["special_abilities"] == ["三振", "積極打法"]
    unchanged_except_blue(before, a)


def test_young_defensive_specialist_keeps_home_defense(master):
    a = card(names=["ホーム死守"], fld=65, catch=61)
    before = copy.deepcopy(a)
    apply([a], master)
    assert a == before


def test_low_ability_third_baseman_removes_marginal_running_trait(master):
    a = card("三塁手", 5, ["内野安打○"])
    before = copy.deepcopy(a)
    apply([a], master)
    assert a["special_abilities"] == []
    unchanged_except_blue(before, a)


def test_speedy_third_baseman_keeps_infield_hit(master):
    a = card("三塁手", 5, ["内野安打○"], run=78)
    before = copy.deepcopy(a)
    apply([a], master)
    assert a == before


def test_strong_catcher_may_gain_one_appropriate_trait(master):
    a = card("捕手", 6, ["固め打ち", "満塁男", "サヨナラ男"], contact=55, power=57,
             run=68, cls="一軍主力級")
    before = copy.deepcopy(a)
    apply([a], master)
    assert len(a["special_abilities"]) == 4
    unchanged_except_blue(before, a)


def test_no_red_green_presence_or_lower_bound_removal(master):
    a = card(names=["死球集中", "野手存在感"], cls="一軍主力級")
    before = copy.deepcopy(a)
    apply([a], master)
    assert a == before


@pytest.mark.parametrize("pos,years,foreign", [("外野手", 4, False), ("捕手", 1, False), ("捕手", 12, False), ("三塁手", 3, False), ("捕手", 5, True)])
def test_other_groups_unchanged(master, pos, years, foreign):
    a = card(pos, years, ["死球集中"], foreign=foreign)
    before = copy.deepcopy(a)
    apply([a], master)
    assert a == before
