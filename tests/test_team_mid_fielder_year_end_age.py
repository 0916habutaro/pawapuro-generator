import unittest
from collections import Counter
from unittest.mock import patch

import app
from generator import foreign_names, tenure_floor


class TestTeamMidFielderYearEndAge(unittest.TestCase):
    def test_legacy_seventh_year_boost_does_not_displace_sixth_year_high_school_fielder(self):
        # 外国人名DBによらず、既知の対象球団で球団生成v1の最終結果を確認する。
        with patch.object(foreign_names, "imported_db_ready", return_value=False):
            team = app.generate_team(20318004, master=app.load_master_data())

        players = team["players"]
        years_and_ages = Counter(
            (p["npb_years"], p["age"]) for p in players
            if tenure_floor.is_counted(p) and p["role"] == "野手" and p["entry_route"] == "高卒"
        )
        # 以前はこの2枠をそれぞれ1年進めていた。年末の分布ではその追加補正は不要。
        self.assertGreater(years_and_ages[6, 24], 0)
        self.assertGreater(years_and_ages[7, 25], 0)
        self.assertEqual(years_and_ages[7, 24], 0)
        self.assertFalse(tenure_floor.tenure_shortfall(players))
        self.assertEqual(len(set(p["uniform_number"] for p in players)), len(players))
