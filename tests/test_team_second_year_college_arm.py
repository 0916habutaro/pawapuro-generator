"""C02: limited shoulder correction after team selection and numbering."""
import copy
import unittest
from unittest.mock import patch

import app
from generator import foreign_names


def fielder(**fields):
    row = {
        "category": "架空球団用", "roster_origin": "domestic", "role": "野手",
        "age": 22, "npb_years": 2, "pro_years": 5, "entry_route": "大卒",
        "seed": 123, "uniform_number": "17", "special_abilities": ["送球○"],
        "abilities": {"肩力": app.ability(71), "守備力": app.ability(54), "ranked_specials": {"送球": "送球C"}},
    }
    row.update(fields)
    return row


class TeamSecondYearCollegeArmTest(unittest.TestCase):
    def test_only_arm_and_its_rank_change(self):
        player = fielder()
        expected = copy.deepcopy(player)
        expected["abilities"]["肩力"] = {"value": 68, "rank": "C"}
        app.adjust_team_second_year_college_arm([player])
        self.assertEqual(player, expected)

    def test_scope_uses_npb_years_age_and_college_route(self):
        players = [fielder(**fields) for fields in (
            {"age": 21}, {"age": None}, {"npb_years": 1}, {"npb_years": 3, "pro_years": 2},
            {"npb_years": None}, {"entry_route": "社会人"}, {"entry_route": "独立・クラブ"},
            {"entry_route": "高卒"}, {"entry_route": "その他"}, {"entry_route": None},
            {"role": "投手"}, {"roster_origin": "foreign_import"}, {"category": "ドラフト候補用"},
        )]
        original = copy.deepcopy(players)
        app.adjust_team_second_year_college_arm(players)
        self.assertEqual(players, original)

    def test_bounds_and_missing_arm(self):
        low = fielder(abilities={"肩力": app.ability(2)})
        floor = fielder(abilities={"肩力": app.ability(1)})
        missing = fielder(abilities={})
        app.adjust_team_second_year_college_arm([low, floor, missing])
        self.assertEqual(low["abilities"], floor["abilities"])
        self.assertEqual(low["abilities"]["肩力"], app.ability(1))
        self.assertEqual(missing["abilities"], {})

    def test_actual_team_generation_changes_only_eligible_arms(self):
        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        no_db = patch.object(foreign_names, "imported_db_ready", return_value=False)
        no_db.start()
        self.addCleanup(no_db.stop)
        master = app.load_master_data()
        with patch.object(app, "adjust_team_second_year_college_arm"):
            before = app.generate_team(20340204, master=master)
        after = app.generate_team(20340204, master=master)
        for team in (before, after):
            team.pop("elapsed_seconds")
        eligible = [p for p in before["players"] if (
            p.get("role") == "野手" and p.get("roster_origin") == "domestic"
            and p.get("npb_years") == 2 and p.get("age") >= 22 and p.get("entry_route") == "大卒"
        )]
        self.assertTrue(eligible)
        for row in eligible:
            row["abilities"]["肩力"] = app.ability(max(1, row["abilities"]["肩力"]["value"] - 3))
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
