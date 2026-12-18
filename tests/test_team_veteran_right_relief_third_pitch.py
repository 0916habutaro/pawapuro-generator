import copy
import unittest
from unittest.mock import patch

import app


class TeamVeteranRightReliefThirdPitchTest(unittest.TestCase):
    def player(self, **overrides):
        return {
            "role": "投手", "position": "中継ぎ", "roster_origin": "domestic", "nationality": "日本",
            "category": "架空球団用", "npb_years": 11, "batting_throwing": "右投右打",
            "abilities": {"球速": 153}, "weakness_profile": "明確な弱点なし", "seed": 123,
            "breaking_balls": [app.make_breaking_ball("フォーク", 3, False, 1),
                               app.make_breaking_ball("スライダー", 3, False, 1)],
            **overrides,
        }

    @patch.object(app, "TEAM_VETERAN_RIGHT_RELIEF_THIRD_PITCH_CHANCE", 1)
    def test_adds_only_a_legal_third_direction(self):
        p = self.player()
        before = copy.deepcopy(p)
        app.adjust_team_veteran_right_relief_third_pitch([p])
        added = p["breaking_balls"].pop()
        self.assertEqual(p, before)
        self.assertNotIn(added["direction_code"], {"1", "3"})
        self.assertFalse(added["is_second_pitch"])
        self.assertEqual(added["slot"], 1)
        self.assertEqual(added["movement"], 1)
        self.assertEqual(added["level"], 1)
        self.assertIn(added["name"], app.allowed_pitch_names_for_generation(added["direction_code"], "右投右打"))

    @patch.object(app, "TEAM_VETERAN_RIGHT_RELIEF_THIRD_PITCH_CHANCE", 1)
    def test_does_not_change_other_players_or_existing_secondary(self):
        ps = [self.player(npb_years=10), self.player(npb_years=16), self.player(position="先発"),
              self.player(batting_throwing="左投左打"), self.player(roster_origin="foreign"),
              self.player(nationality="米国"), self.player(weakness_profile="球種不足"), self.player(category="ドラフト候補用")]
        for last in (app.make_breaking_ball("SFF", 2, True, 2), {"kind": "second_fastball", "name": "ツーシームファスト"}):
            p = self.player()
            p["breaking_balls"].append(last)
            ps.append(p)
        ps.append(self.player(breaking_balls=[app.make_breaking_ball("フォーク", 5, False, 1),
                                              app.make_breaking_ball("スライダー", 3, False, 1)]))
        old = copy.deepcopy(ps)
        app.adjust_team_veteran_right_relief_third_pitch(ps)
        self.assertEqual(ps, old)
