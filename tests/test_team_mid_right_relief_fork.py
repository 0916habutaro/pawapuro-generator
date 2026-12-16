"""A narrow fork top-up leaves B03's second pitch and every other field intact."""
from copy import deepcopy
import unittest
from unittest.mock import patch

import app


def relief(**updates):
    p = dict(category="架空球団用", roster_origin="domestic", role="投手", position="中継ぎ",
             batting_throwing="右投右打", npb_years=4, seed=7241, uniform_number="22",
             abilities={"球速": "154 km/h"}, special_abilities=["キレ○"],
             breaking_balls=[app.make_breaking_ball("Vスライダー", 3, False, 1),
                             app.make_breaking_ball("SFF", 1, True, 2),
                             app.make_breaking_ball("カーブ", 2, False, 1)])
    return {**p, **updates}


class TeamMidRightReliefForkTest(unittest.TestCase):
    def test_changes_only_selected_primary_name(self):
        players = [relief(), relief(position="抑え", npb_years=7, abilities={"球速": "159 km/h"}, seed=7242)]
        expected = deepcopy(players)
        for p in expected:
            p["breaking_balls"][0]["name"] = "フォーク"
        with patch.object(app, "make_sub_rng") as rng:
            rng.return_value.random.return_value = 0
            app.adjust_team_mid_right_relief_fork(players)
        self.assertEqual(players, expected)
        self.assertEqual([a.args for a in rng.call_args_list],
                         [(p["seed"], app.TEAM_MID_RIGHT_RELIEF_FORK_NAMESPACE) for p in players])

    def test_excluded_cohorts_do_not_draw(self):
        players = [relief(**updates) for updates in (
            dict(npb_years=3), dict(npb_years=8), dict(npb_years=None), dict(npb_years="4"),
            dict(abilities={"球速": "153 km/h"}), dict(abilities={}),
            dict(position="先発"), dict(batting_throwing="左投左打"),
            dict(roster_origin="foreign_import"), dict(category="ドラフト候補用"), dict(role="野手"),
        )]
        expected = deepcopy(players)
        with patch.object(app, "make_sub_rng") as rng:
            app.adjust_team_mid_right_relief_fork(players)
        self.assertEqual(players, expected)
        rng.assert_not_called()

    def test_keeps_existing_fork_and_other_primary_types(self):
        players = [
            relief(breaking_balls=[app.make_breaking_ball("Vスライダー", 3, False, 1),
                                  app.make_breaking_ball("フォーク", 1, True, 2)]),
            relief(breaking_balls=[app.make_breaking_ball("SFF", 3, False, 1),
                                  app.make_breaking_ball("Vスライダー", 1, True, 2)]),
            relief(breaking_balls=[app.make_breaking_ball("カーブ", 2, False, 1)]),
        ]
        expected = deepcopy(players)
        with patch.object(app, "make_sub_rng") as rng:
            app.adjust_team_mid_right_relief_fork(players)
        self.assertEqual(players, expected)
        rng.assert_not_called()

    def test_movement_limit_and_failed_draw(self):
        corrupt = relief()
        corrupt["breaking_balls"][0].update(movement=7, level=7)
        players = [corrupt, relief()]
        expected = deepcopy(players)
        with patch.object(app, "make_sub_rng") as rng:
            rng.return_value.random.return_value = 0.9
            app.adjust_team_mid_right_relief_fork(players)
        self.assertEqual(players, expected)
        rng.assert_called_once()


if __name__ == "__main__":
    unittest.main()
