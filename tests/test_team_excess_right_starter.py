from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import app
from generator.residual_pitcher_mix import extra_right_starter_to_middle_relief
from test_team_starter_year_followup import pitcher


class TestTeamExcessRightStarter(TestCase):
    def setUp(self):
        self.donor = pitcher(1, 5, 26, "大卒", "先発")
        self.donor["archetype"] = "速球"
        self.mid = [pitcher(i, 4, 25, "大卒", "先発") for i in (2, 3, 4)]
        self.starters = [pitcher(i, 3, 21, "高卒", "先発", "左") for i in range(10, 23)]
        self.relief = [pitcher(i, 5, 26, "大卒") for i in (5, 6, 7)]
        self.roster = [self.donor, *self.mid, *self.starters, *self.relief]
        self.route = lambda age, y, label: [("高卒", 1)] if (age, y) == (26, 8) else []

    def test_guardrails(self):
        self.assertEqual([x[0] for x in extra_right_starter_to_middle_relief(self.roster, self.route)],
                         [(self.donor, (8, "高卒"))])
        # Need both surplus starter thresholds, legal career and source/destination years.
        for missing in (self.mid[0], self.starters[0], self.relief[0]):
            self.assertFalse(extra_right_starter_to_middle_relief(
                [p for p in self.roster if p is not missing], self.route))
        self.assertFalse(extra_right_starter_to_middle_relief(self.roster, lambda *a: []))
        self.assertFalse(extra_right_starter_to_middle_relief(
            [*self.roster, *[pitcher(i, 8, 26, "高卒", "先発") for i in range(40, 46)]], self.route))
        self.assertFalse(extra_right_starter_to_middle_relief(
            [*self.roster, *[pitcher(i, 9, 27, "高卒") for i in (51, 52, 53)]], self.route))

    def test_role_and_type_targets_change_only_on_valid_rebuild(self):
        self.mid[0]["archetype"] = self.mid[1]["archetype"] = self.mid[2]["archetype"] = "総合"
        slots = {"先発": 17, "救援": 3}
        types = {"速球": 1, "総合": 16}
        original = self.donor.copy()
        rng = SimpleNamespace(random=lambda: 0, choices=lambda *a, **k: [0], randrange=lambda _: 541)
        with (patch.object(app, "team_tenure_routes", side_effect=self.route),
              patch.object(app, "make_sub_rng", return_value=rng),
              patch.object(app, "_apply_native_pitcher_slot_adjustments"),
              patch.object(app, "generate_player", return_value=None) as draw):
            self.assertFalse(app.adjust_team_excess_right_starter(self.roster, [], None, None, 7, slots, types))
            self.assertEqual(self.donor, original)
            self.assertEqual((slots["先発"], slots["救援"], types["速球"]), (17, 3, 1))
            draw.return_value = {**self.donor, "name": "new", "seed": 541, "npb_years": 8,
                                 "position": "中継ぎ", "entry_route": "高卒"}
            self.assertTrue(app.adjust_team_excess_right_starter(self.roster, [], None, None, 7, slots, types))
        self.assertEqual((slots["先発"], slots["救援"], types["速球"]), (16, 4, 0))
        kept = "age", "batting_throwing", "player_class", "roster_index", "uniform_number"
        self.assertEqual([self.donor[k] for k in kept], [original[k] for k in kept])
