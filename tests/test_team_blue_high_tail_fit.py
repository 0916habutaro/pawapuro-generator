"""No global blue cap: remove only marginal traits on target cards."""
import copy

import pytest
import app
from generator import team_blue_high_tail_fit as fit
from generator.team_analysis import special_color


class Draw:
    def random(self):
        return 0.0

    def choices(self, values, weights):
        return [values[max(range(len(values)), key=lambda i: weights[i])]]


@pytest.fixture(scope="module")
def master():
    return app.load_master_data()


def card(pos, years, names, *, contact=43, power=52, run=60, control=53, stamina=55, speed=148,
         peak=3, cls="一軍主力級", foreign=False, seed=1):
    pitching = pos in ("先発", "中継ぎ", "抑え")
    return {
        "seed": seed, "name": "test", "position": pos, "role": "投手" if pitching else "野手",
        "category": "助っ人外国人用" if foreign else "架空球団用",
        "roster_origin": "foreign_import" if foreign else "domestic",
        "nationality": "アメリカ" if foreign else "日本", "npb_years": years,
        "pro_years": years, "age": 36 if years >= 16 else 30, "uniform_number": "8",
        "player_class": cls, "batting_throwing": "左投右打",
        "starter_aptitude": "◎" if pos == "先発" else "-",
        "reliever_aptitude": "○" if pos == "先発" else "◎",
        "closer_aptitude": "-", "sub_positions": [],
        "special_abilities": list(names),
        "abilities": {**{k: app.ability(v) for k, v in
                        {"ミート": contact, "パワー": power, "走力": run,
                         "コントロール": control, "スタミナ": stamina}.items()},
                      "球速": speed, "弾道": 2, "ranked_specials": {"回復": "回復D"}},
        "breaking_balls": [{"kind": "breaking", "name": "スライダー", "movement": peak},
                           {"kind": "breaking", "name": "フォーク", "movement": 2}],
    }


def apply(cards, master):
    fit.adjust(cards, master.abilities, make_sub_rng=lambda *_: Draw(),
               ability_numeric_value=app.ability_numeric_value, pitch_movement=app.pitch_movement,
               special_count_bounds=app.special_count_bounds, is_countable_special=app.is_countable_special)


def unchanged_except_blue(before, after):
    assert {k: v for k, v in before.items() if k != "special_abilities"} == {
        k: v for k, v in after.items() if k != "special_abilities"}
    diff = set(before["special_abilities"]) ^ set(after["special_abilities"])
    assert all(special_color(n) == "n_blue" for n in diff)
    assert not diff & fit.PRESENCE


def test_veteran_starter_removes_marginal_traits_preserving_presence(master):
    a = card("先発", 16, ["回またぎ○", "球速安定", "奪三振", "牽制○", "キレ○", "球持ち○", "逃げ球", "投手存在感", "負け運"], control=76, stamina=70, peak=4)
    before = copy.deepcopy(a)
    apply([a], master)
    assert len(a["special_abilities"]) == len(before["special_abilities"]) - 2
    assert "投手存在感" in a["special_abilities"] and "負け運" in a["special_abilities"]
    unchanged_except_blue(before, a)


def test_lower_overall_skill_veteran_is_not_automatically_trimmed(master):
    a = card("先発", 16, ["回またぎ○", "球速安定", "奪三振", "牽制○", "キレ○", "球持ち○", "逃げ球"])
    before = copy.deepcopy(a)
    apply([a], master)
    assert a == before


def test_veteran_with_no_marginal_trait_is_not_capped(master):
    a = card("先発", 12, ["球速安定", "奪三振", "キレ○", "球持ち○", "逃げ球", "牽制○", "リリース○", "低め○"],
             control=80, stamina=78, speed=155, peak=6)
    before = copy.deepcopy(a)
    apply([a], master)
    assert a == before


def test_outfielder_keeps_high_speed_infield_hit_and_reduces_marginal_traits(master):
    a = card("外野手", 9, ["内野安打○", "プルヒッター", "死球集中", "ヘッドスライディング", "サヨナラ男", "満塁男", "カット打ち"],
             run=86)
    before = copy.deepcopy(a)
    apply([a], master)
    assert "内野安打○" in a["special_abilities"]
    assert len(a["special_abilities"]) < len(before["special_abilities"])
    unchanged_except_blue(before, a)


def test_low_contact_second_baseman_may_shed_excess(master):
    a = card("二塁手", 9, ["サヨナラ男", "満塁男", "固め打ち", "決勝打", "流し打ち"])
    before = copy.deepcopy(a)
    apply([a], master)
    assert 3 <= len(a["special_abilities"]) < len(before["special_abilities"])
    unchanged_except_blue(before, a)


@pytest.mark.parametrize("pos,years,foreign,contact", [("二塁手", 9, False, 55), ("外野手", 11, False, 43),
                                                        ("二塁手", 6, False, 43), ("先発", 9, False, 43),
                                                        ("外野手", 9, True, 43)])
def test_other_groups_untouched(master, pos, years, foreign, contact):
    a = card(pos, years, ["サヨナラ男", "満塁男", "固め打ち", "決勝打", "流し打ち", "死球集中", "プルヒッター"],
             foreign=foreign, contact=contact)
    before = copy.deepcopy(a)
    apply([a], master)
    assert a == before


def test_escape_slot_transfer_to_eligible_midcareer_starter(master):
    donor = card("先発", 16, ["逃げ球", "牽制○", "低め○", "内角攻め", "球持ち○", "リリース○", "ポーカーフェイス", "投手存在感"],
                 control=80, stamina=75, speed=154, peak=3)
    dest = card("先発", 5, ["牽制○", "緩急○"], control=55, stamina=60, speed=150, peak=4, seed=2)
    blocked = card("先発", 5, ["一発", "緩急○"], control=65, stamina=60, speed=150, peak=4, seed=3)
    originals = copy.deepcopy([donor, dest, blocked])
    apply([donor, dest, blocked], master)
    assert "逃げ球" not in donor["special_abilities"]
    assert "逃げ球" in dest["special_abilities"]
    assert blocked == originals[2]
    for b, a in zip(originals, (donor, dest, blocked)):
        unchanged_except_blue(b, a)
