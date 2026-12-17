import unittest

import app
from generator.seventh_year_fielder import options


def player(year, age, role="野手", *, foreign=False, route="高卒", grade="二軍級"):
    return {"npb_years": year, "age": age, "role": role, "entry_route": route,
            "player_class": grade, "nationality": "米国" if foreign else "日本",
            "roster_origin": "foreign_import" if foreign else "domestic"}


class TestTeamSeventhYearFielder(unittest.TestCase):
    @staticmethod
    def base():
        return [player(6, 24), player(6, 27, route="大卒"), player(6, 29, "投手", route="社会人"),
                player(7, 25), player(5, 22), player(5, 26, route="大卒")]

    def test_pair_picks_only_valid_highschool_age_and_role(self):
        candidates = self.base() + [player(6, 24, "投手"), player(6, 24, grade="若手素材型"),
                                    player(6, 24, foreign=True), player(7, 25, foreign=True)]
        self.assertEqual(options(candidates, app.team_tenure_routes), ([0], [3]))

    def test_keep_existing_year_floor_and_young_presence(self):
        candidates = self.base()
        self.assertEqual(options(candidates[:2] + candidates[3:], app.team_tenure_routes), ([], []))
        self.assertEqual(options(candidates + [player(7, 24)], app.team_tenure_routes), ([], []))

    def test_single_is_only_allowed_with_two_or_fewer_seventh_year_fielders(self):
        candidates = [p for i,p in enumerate(self.base()) if i != 3]
        candidates += [player(7, 28, route="大卒"), player(7, 30, route="社会人")]
        self.assertEqual(options(candidates, app.team_tenure_routes), ([0], []))
        self.assertEqual(options(candidates + [player(7, 28, route="大卒")], app.team_tenure_routes), ([], []))

    def test_pair_selection_does_not_require_fifth_year_career_donor(self):
        candidates = [p for p in self.base() if p["npb_years"] != 5]
        self.assertEqual(options(candidates, app.team_tenure_routes), ([0], [3]))
