import unittest

import app
from generator.starter_year_balance import options


def card(year, age, route, pos="中継ぎ", throw="右", number="40", *, role="投手", foreign=False):
    return {"npb_years": year, "age": age, "entry_route": route, "position": pos,
            "role": role, "batting_throwing": throw+"投右打", "uniform_number": number,
            "player_class": "二軍級", "roster_origin": "foreign_import" if foreign else "domestic",
            "nationality": "米国" if foreign else "日本"}


class TestTeamStarterYearBalance(unittest.TestCase):
    def setUp(self):
        self.star = card(4, 25, "大卒", "先発")
        self.right = card(2, 19, "高卒")
        self.left = card(2, 19, "高卒", throw="左")
        self.replacement = card(6, 24, "高卒")
        self.base = [self.star, card(5, 22, "高卒", "先発"), card(6, 23, "高卒", "先発"),
                     card(7, 24, "高卒", "先発"), card(6, 23, "高卒", "外野手", role="野手")]

    def get(self, addon):
        return options(self.base + addon, app.team_tenure_routes)

    def test_left_career_exchange_leaves_a_young_left_reliever(self):
        left2 = card(1, 24, "社会人", throw="左")
        plans, right = self.get([self.left, left2])
        self.assertFalse(right)
        self.assertTrue(any(x == [(self.star, 19, 2, "高卒"), (self.left, 25, 4, "大卒")] for x in plans))
        self.assertEqual(self.get([self.left]), ([], []))

    def test_right_pair_must_restore_young_right_relief(self):
        self.assertEqual(self.get([self.right]), ([], []))
        left, right = self.get([self.right, self.replacement])
        self.assertFalse(left)
        self.assertTrue(right)
        for plan, weight in right:
            self.assertGreater(weight, 0)
            self.assertEqual(plan[:2], [(self.star, 19, 2, "高卒"), (self.right, 25, 4, "大卒")])
            self.assertEqual(plan[2][:2], (self.replacement, 24))
            self.assertIn(plan[2][2], (1, 2))
            self.assertEqual(plan[2][3], "社会人")

    def test_guard_jersey_floor_and_foreign_cards(self):
        wrong_band = {**self.right, "uniform_number": "8"}
        self.assertEqual(self.get([wrong_band, self.replacement]), ([], []))
        self.assertEqual(self.get([self.right, {**self.replacement, "nationality":"米国", "roster_origin":"foreign_import"}]), ([], []))
        # One remaining pitcher's year-six slot and no year-six fielders cannot be reduced.
        self.base.pop()
        self.base[2] = card(7, 24, "高卒", "先発")
        self.base += [card(6, 24, "高卒", "外野手", role="野手")]
        self.assertEqual(self.get([self.right, self.replacement]), ([], []))

    def test_no_action_when_young_right_rotation_is_already_full(self):
        self.assertEqual(self.get([self.right, self.replacement] + [card(3, 20, "高卒", "先発")]*4), ([], []))
