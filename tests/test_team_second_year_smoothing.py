import random
import unittest

from generator import tenure_floor as floor


def p(year, route="大卒", nationality="日本", origin="domestic", eligible=True):
    return {"npb_years": year, "nationality": nationality, "roster_origin": origin,
            "entry_route": route, "eligible": eligible}


def weight(player):
    return 1.0 if player["eligible"] else 0.0


class SecondYearSmoothingTest(unittest.TestCase):
    def test_never_moves_an_original_four_player_cohort(self):
        players = [p(2) for _ in range(4)] + [p(1) for _ in range(10)]
        self.assertEqual(floor.plan_second_year_smoothing(players, {}, weight, random.Random(1)), {})

    def test_same_route_and_no_more_than_six(self):
        players = [p(2) for _ in range(3)] + [p(1) for _ in range(10)] + [p(3,"高卒") for _ in range(10)]
        required = {3: (2, "大卒")}
        extra = floor.plan_second_year_smoothing(players, required, weight, random.Random(1))
        self.assertEqual(len(extra), 2)
        self.assertNotIn(3, extra)
        self.assertTrue(all(c == (2, players[i]["entry_route"]) for i, c in extra.items()))
        self.assertEqual(required, {3: (2, "大卒")})

    def test_can_stay_at_five_and_returns_deterministically(self):
        players = [p(2) for _ in range(3)] + [p(3) for _ in range(10)]
        required = {3: (2,"大卒")}
        a = floor.plan_second_year_smoothing(players, required, weight, random.Random(2))
        b = floor.plan_second_year_smoothing(players, required, weight, random.Random(2))
        self.assertEqual(a, b)
        self.assertEqual(len(a), 1)

    def test_reserves_donors_and_does_not_consume_other_years(self):
        players = [p(2) for _ in range(3)] + [p(1) for _ in range(7)] + [p(3) for _ in range(7)] + [p(4) for _ in range(9)]
        extra = floor.plan_second_year_smoothing(players, {3: (2,"大卒")}, weight, random.Random(1))
        self.assertEqual(len(extra), 1)  # 1年目は必須補正で6人。3年目も6人まで。
        self.assertEqual(players[next(iter(extra))]["npb_years"], 3)

    def test_never_uses_foreign_or_incompatible_donors(self):
        players = [p(2) for _ in range(3)] + [p(2,nationality="米国")] + [p(1,eligible=False) for _ in range(7)]
        players += [p(1,nationality="米国"),p(1,origin="foreign_import")]
        self.assertEqual(floor.plan_second_year_smoothing(players, {4: (2,"大卒")}, weight, random.Random(1)), {})


if __name__ == "__main__":
    unittest.main()
