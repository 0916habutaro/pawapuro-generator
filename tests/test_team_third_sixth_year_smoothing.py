import random
import unittest
from collections import Counter

from generator import tenure_floor as floor


def players(**kw):
    return [{"npb_years": int(y[1:]), "entry_route": "高卒",
             "nationality": "日本", "roster_origin": "domestic"}
            for y, n in kw.items() for _ in range(n)]


def smooth(ps, planned=None, seed=0, eligible=lambda *_: 1):
    return floor.plan_third_sixth_year_smoothing(ps, planned or {}, eligible, random.Random(seed))


class ThirdSixthYearSmoothingTest(unittest.TestCase):
    def test_middle_is_untouched(self):
        self.assertEqual(smooth(players(y1=12, y2=3, y3=7, y4=10, y5=8, y6=5,
                                        y7=12, y8=1, y9=16)), {})

    def test_low_third_has_soft_targets_and_safe_donors(self):
        ps = players(y1=10, y2=10, y3=4, y4=8, y5=7, y6=5, y7=4, y8=4)
        self.assertEqual([len(smooth(ps, seed=s)) for s in (1, 3, 0)], [0, 0, 2])
        self.assertEqual(len(smooth(ps, seed=5)), 1)
        result = smooth(ps, seed=0)
        self.assertEqual({dest for dest, _ in result.values()}, {3})
        self.assertTrue(all(ps[i]["npb_years"] in (4, 5) for i in result))

    def test_high_third_has_bounded_moves_and_room_limits(self):
        ps = players(y3=16, y4=5, y5=5, y6=5)
        result = smooth(ps)
        self.assertEqual(Counter(y for y, _ in result.values()), {4: 1, 5: 1})
        self.assertTrue(all(ps[i]["npb_years"] == 3 for i in result))

    def test_sixth_uses_only_seventh_eighth(self):
        ps = players(y3=6, y5=3, y6=11, y7=4, y8=2, y9=20)
        result = smooth(ps)
        self.assertEqual(len(result), 3)
        self.assertLessEqual(sum(y == 7 for y, _ in result.values()), 1)
        self.assertTrue(all(y in (7, 8) and ps[i]["npb_years"] == 6 for i, (y, _) in result.items()))
        low = players(y3=6, y6=2, y7=7, y8=7)
        self.assertEqual(list(smooth(low, seed=1).values()), [(6, "高卒")])
        self.assertEqual(smooth(low, seed=0), {})

    def test_existing_choices_are_reserved(self):
        ps = players(y3=10, y4=5, y5=6, y6=5)
        # A previously planned first-year supplement already resolved the high side.
        self.assertEqual(smooth(ps, {0: (1, "高卒")}), {})
        ps = players(y3=12, y4=5, y5=6, y6=5)
        self.assertEqual(smooth(ps, {0: (4, "高卒")}), {})

    def test_third_leaves_pitcher_young_adjustment_intact(self):
        ps = players(y3=4, y4=10, y5=10, y6=9, y7=2, y8=2)
        for p in ps:
            p["role"] = "投手"
        result = smooth(ps)
        self.assertTrue(result)
        self.assertTrue(all(ps[i]["npb_years"] == 6 and y in (7, 8)
                            for i, (y, _route) in result.items()))

    def test_ineligible_foreign_or_age_not_moved(self):
        ps = players(y3=6, y6=9, y7=4, y8=4)
        self.assertEqual(smooth(ps, eligible=lambda *_: 0), {})
        ps[6]["nationality"] = "米国"
        ps[7]["roster_origin"] = "foreign_import"
        self.assertEqual(smooth(ps, eligible=lambda p, _: p is ps[6] or p is ps[7]), {})


if __name__ == "__main__":
    unittest.main()
