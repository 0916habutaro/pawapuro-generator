import copy
import unittest
from unittest.mock import patch

import app


def player(speed=55, **overrides):
    return dict({
        "seed": 18, "role": "野手", "category": "架空球団用", "nationality": "日本",
        "roster_origin": "domestic", "npb_years": 16, "uniform_number": "7",
        "special_abilities": ["積極守備", "積極走塁", "粘り打ち"],
        "abilities": {"走力": app.ability(speed), "ranked_specials": {"盗塁": "盗塁D"}},
    }, **overrides)


class TestTeamVeteranCautiousStealing(unittest.TestCase):
    def test_only_adds_usage_and_is_idempotent(self):
        p = player()
        expect = copy.deepcopy(p)
        expect["special_abilities"].append("慎重盗塁")
        with patch.object(app, "make_sub_rng") as rng:
            rng.return_value.random.return_value = 0.20
            app.adjust_team_veteran_cautious_stealing([p])
            app.adjust_team_veteran_cautious_stealing([p])
            rng.assert_called_once_with(18, "team_veteran_cautious_stealing_v1")
        self.assertEqual(p, expect)
        self.assertFalse(app.is_countable_special("慎重盗塁"))

    def test_excludes_ineligible_and_preserves_existing_stealing_preferences(self):
        players = [player(**v) for v in (
            {"npb_years": 15}, {"role": "投手"}, {"nationality": "米国"},
            {"roster_origin": "foreign_import"}, {"category": "ドラフト候補用"},
            {"special_abilities": ["積極盗塁"]}, {"special_abilities": ["慎重盗塁"]},
            {"abilities": {}},
        )]
        expect = copy.deepcopy(players)
        with patch.object(app, "make_sub_rng") as rng:
            app.adjust_team_veteran_cautious_stealing(players)
            rng.assert_not_called()
        self.assertEqual(players, expect)

    def test_correction_is_largest_at_midrange_running_ability(self):
        p = [player(speed=v) for v in (49, 50, 64, 65)]
        with patch.object(app, "make_sub_rng") as rng:
            rng.return_value.random.return_value = 0.20
            app.adjust_team_veteran_cautious_stealing(p)
        self.assertEqual(["慎重盗塁" in x["special_abilities"] for x in p],
                         [False, True, True, False])
