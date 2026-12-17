import copy
import unittest
from unittest.mock import patch

import app


def fielder(**kw):
    return {**{"seed": 18, "role": "野手", "position": "外野手", "age": 36, "npb_years": 17,
               "category": "架空球団用", "nationality": "日本", "roster_origin": "domestic",
               "weakness_profile": "明確な弱点なし", "uniform_number": "7", "special_abilities": ["積極守備"],
               "abilities": {"肩力": app.ability(54), "守備力": app.ability(48),
                             "ranked_specials": {"送球": "送球D", "回復": "回復B"}}}, **kw}


class TestTeamVeteranThrowing(unittest.TestCase):
    def test_only_throwing_rank_d_to_c(self):
        p = fielder()
        expected = copy.deepcopy(p)
        expected["abilities"]["ranked_specials"]["送球"] = "送球C"
        with patch.object(app, "make_sub_rng") as rng:
            rng.return_value.random.return_value = 0.2
            app.adjust_team_veteran_throwing([p])
            rng.assert_called_once_with(18, "team_veteran_throwing_v1")
        self.assertEqual(p, expected)

    def test_leaves_younger_pitcher_catcher_foreigner_and_specialized_weakness_alone(self):
        b = [fielder(**v) for v in ({"age":33}, {"npb_years":15}, {"role":"投手"}, {"position":"捕手"},
                                   {"nationality":"米国"}, {"roster_origin":"foreign_import"},
                                   {"category":"ドラフト候補用"}, {"weakness_profile":"送球不安"})]
        expected = copy.deepcopy(b)
        with patch.object(app, "make_sub_rng") as rng:
            app.adjust_team_veteran_throwing(b)
            rng.assert_not_called()
        self.assertEqual(b, expected)

    def test_does_not_force_rank_or_improve_e_and_b_grades(self):
        b = [fielder(), fielder(), fielder(), fielder()]
        for p, grade in zip(b[1:3], ["送球E", "送球B"]):
            p["abilities"]["ranked_specials"]["送球"] = grade
        b[-1]["abilities"]["肩力"] = app.ability(49)
        expected = copy.deepcopy(b)
        with patch.object(app, "make_sub_rng") as rng:
            rng.return_value.random.return_value = 0.80
            app.adjust_team_veteran_throwing(b)
            rng.assert_called_once()
        self.assertEqual(b, expected)
