"""Only the name of an eligible primary H sinker may change."""
from copy import deepcopy
import random
import unittest
from unittest.mock import patch

import app


def pitcher(**overrides):
    p = {
        "category": "架空球団用", "roster_origin": "domestic", "role": "投手",
        "position": "先発", "batting_throwing": "右投右打", "npb_years": 2,
        "seed": 77, "abilities": {"球速": "151 km/h"}, "uniform_number": "13",
        "breaking_balls": [
            app.make_breaking_ball("スライダー", 2, False, 1),
            app.make_breaking_ball("Hシンカー", 3, False, 1),
            app.make_breaking_ball("サークルチェンジ", 1, True, 2),
        ],
    }
    p.update(overrides)
    return p


class FixedRoll(random.Random):
    def __init__(self, *values):
        self.values = iter(values)

    def random(self):
        return next(self.values)


class TeamYoungRightStarterHSinkerTest(unittest.TestCase):
    def test_replace_only_eligible_name_and_keep_second(self):
        actual = pitcher()
        expected = deepcopy(actual)
        expected["breaking_balls"][1]["name"] = "シンキングスプリット"
        with patch.object(app, "pitch_type_name_weights", return_value=[
            ("Hシンカー", 1), ("サークルチェンジ", 100), ("シンキングスプリット", 1),
        ]), patch.object(app, "make_sub_rng", return_value=FixedRoll(.2, .8)) as rng:
            app.adjust_team_young_right_starter_h_sinker([actual])
        rng.assert_called_once_with(77, app.FICTIONAL_YOUNG_RIGHT_STARTER_H_SINKER_NAMESPACE)
        self.assertEqual(actual, expected)

    def test_h_sinker_is_retained_if_roll_fails(self):
        actual = pitcher()
        expected = deepcopy(actual)
        with patch.object(app, "make_sub_rng", return_value=FixedRoll(.8)):
            app.adjust_team_young_right_starter_h_sinker([actual])
        self.assertEqual(actual, expected)

    def test_outside_scope_or_h_sinker_only_secondary(self):
        secondary = pitcher(breaking_balls=[
            app.make_breaking_ball("シンカー", 3, False, 1),
            app.make_breaking_ball("Hシンカー", 1, True, 2),
        ])
        players = [secondary] + [pitcher(**overrides) for overrides in (
            {"role": "野手"}, {"npb_years": 4}, {"npb_years": 0}, {"npb_years": None}, {"npb_years": "2"},
            {"position": "中継ぎ"}, {"position": "抑え"}, {"batting_throwing": "左投左打"},
            {"roster_origin": "foreign_import"}, {"category": "ドラフト候補用"}, {"abilities": {}},
        )]
        expected = deepcopy(players)
        with patch.object(app, "make_sub_rng") as rng:
            app.adjust_team_young_right_starter_h_sinker(players)
        rng.assert_not_called()
        self.assertEqual(players, expected)

    def test_no_available_replacement_is_unchanged(self):
        p = pitcher()
        expected = deepcopy(p)
        with patch.object(app, "pitch_type_name_weights", return_value=[("Hシンカー", 3), ("サークルチェンジ", 2)]), patch.object(app, "make_sub_rng") as rng:
            app.adjust_team_young_right_starter_h_sinker([p])
        rng.assert_not_called()
        self.assertEqual(p, expected)


if __name__ == "__main__":
    unittest.main()
