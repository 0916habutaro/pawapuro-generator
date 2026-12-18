from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import app


MASTER = SimpleNamespace(abilities=[{
    "name": "ホーム死守", "kind": "blue", "group": "u156", "power": "normal", "role": "野手",
}])
HOME = "ホーム死守"


def card(seed, years, speed=55, **overrides):
    return {
        "seed": seed, "role": "野手", "category": "架空球団用", "roster_origin": "domestic",
        "nationality": "日本", "npb_years": years, "position": "外野手", "player_class": "一軍主力級",
        "special_abilities": [], "abilities": {"走力": app.ability(speed)}, **overrides,
    }


class TestTeamMatureFielderSpecials(TestCase):
    def test_only_same_season_speed_band_and_no_stolen_base_conflict(self):
        eligible = [card(1, 11), card(2, 15, 65)]
        protected = [card(3, 10), card(4, 16), card(5, 13, 49),
                     card(6, 12, special_abilities=["積極盗塁"]),
                     card(7, 14, special_abilities=["慎重盗塁"]), card(8, 13, nationality="米国"),
                     card(9, 12, category="ドラフト候補用")]
        before = deepcopy(protected)
        with patch.object(app, "make_sub_rng") as draw:
            draw.return_value.random.return_value = 0.20
            app.adjust_team_mature_fielder_specials(eligible + protected, MASTER, 1)
            app.adjust_team_mature_fielder_specials(eligible + protected, MASTER, 1)
            self.assertEqual(draw.call_count, 2)
        self.assertEqual(protected, before)
        self.assertEqual([p["special_abilities"] for p in eligible], [["慎重盗塁"], ["慎重盗塁"]])
        self.assertFalse(app.is_countable_special("慎重盗塁"))

    def test_catcher_transfer_conserves_existing_share_and_skips_non_main_catcher(self):
        donor_specials = [HOME, "代打○", "粘り打ち"]
        src = card(1, 5, 49, position="捕手", special_abilities=donor_specials.copy())
        dst = card(2, 13, 49, position="捕手", special_abilities=["キャッチャー○", "固め打ち"])
        other = card(3, 13, 49, sub_positions=["捕手"])
        before = deepcopy([src, dst, other])
        app.adjust_team_mature_fielder_specials([src, dst, other], MASTER, 3)
        before[0]["special_abilities"].remove(HOME)
        before[1]["special_abilities"].append(HOME)
        self.assertEqual([src, dst, other], before)

    def test_respects_minimum_maximum_and_conflict(self):
        src = card(1, 7, 49, position="捕手", special_abilities=[HOME, "代打○"])
        dst = card(2, 13, 49, position="捕手", player_class="二軍級",
                   special_abilities=["悪球打ち", "悪球打ち", "粘り打ち", "代打○", "固め打ち"])
        p = [src, dst]
        baseline = deepcopy(p)
        app.adjust_team_mature_fielder_specials(p, MASTER, 3)
        self.assertEqual(p, baseline)
        src["special_abilities"].append("固め打ち")
        baseline = deepcopy(p)
        app.adjust_team_mature_fielder_specials(p, MASTER, 3)
        self.assertEqual(p, baseline)
        dst["special_abilities"] = ["ブロッキング"]
        baseline = deepcopy(p)
        with patch.object(app, "FICTIONAL_SPECIAL_CONFLICTS", [(HOME, "ブロッキング")]):
            app.adjust_team_mature_fielder_specials(p, MASTER, 3)
        self.assertEqual(p, baseline)

    def test_second_transfer_uses_young_donor_not_edition_sensitive_years(self):
        youth = card(1, 2, 49, position="捕手", special_abilities=[HOME, "代打○", "粘り打ち"])
        mid = card(2, 6, 49, position="捕手", special_abilities=[HOME, "代打○", "固め打ち"])
        excluded = card(3, 9, 49, position="捕手", special_abilities=[HOME, "代打○", "固め打ち"])
        receiver = [card(i, y, 49, position="捕手") for i, y in ((4, 11), (5, 16), (6, 17))]
        app.adjust_team_mature_fielder_specials([youth, mid, excluded, *receiver], MASTER, 22)
        self.assertNotIn(HOME, youth["special_abilities"])
        self.assertNotIn(HOME, mid["special_abilities"])
        self.assertIn(HOME, excluded["special_abilities"])
        self.assertEqual(sum(HOME in p["special_abilities"] for p in receiver), 2)

    def test_donorless_addition_is_low_rate_and_never_modifies_existing_traits(self):
        receiver = card(1, 13, 49, position="捕手", special_abilities=["固め打ち"])
        other = card(2, 12, 49, position="捕手")
        younger = card(3, 9, 49, position="捕手")
        with patch.object(app, "make_sub_rng") as draw:
            rng = draw.return_value
            rng.random.return_value = 0.14
            app.adjust_team_mature_fielder_specials([receiver, other, younger], MASTER, 22)
            self.assertEqual(receiver["special_abilities"], ["固め打ち"])
            rng.random.return_value = 0.139
            rng.choice.side_effect = lambda options: options[0]
            app.adjust_team_mature_fielder_specials([receiver, other, younger], MASTER, 22)
        self.assertEqual(receiver["special_abilities"], ["固め打ち", HOME])
        self.assertEqual(other["special_abilities"], [])
        self.assertEqual(younger["special_abilities"], [])
