import random
import unittest
from collections import Counter

from generator import tenure_floor as floor


def players(years):
    return [{"npb_years": y, "entry_route": "大卒",
             "roster_origin": "domestic", "nationality": "日本"} for y in years]


def smooth(ps, planned=None, seed=0, weight=lambda *_: 1):
    return floor.plan_veteran_tenure_smoothing(ps, planned or {}, weight, random.Random(seed))


class VeteranTenureSmoothingTest(unittest.TestCase):
    def test_small_cohort_is_unchanged(self):
        self.assertEqual(smooth(players([16, 17, 18, 19, 13])), {})

    def test_threshold_is_soft(self):
        ps = players([16, 16, 17, 18, 19])
        self.assertEqual(smooth(ps, seed=1), {})
        self.assertEqual(len(smooth(ps, seed=0)), 1)

    def test_moves_are_bounded_and_leave_oldest_untouched(self):
        ps = players([16, 16, 16, 17, 18, 19, 20, 21, 22, 23])
        changes = smooth(ps)
        self.assertEqual(len(changes), 3)
        self.assertTrue(all(13 <= age <= 15 and 1 <= ps[i]["npb_years"] - age <= 3
                            and route == "大卒" for i, (age, route) in changes.items()))

    def test_receiver_capacity_is_enforced(self):
        ps = players([16] * 8 + [13] * 3 + [14] + [15])
        changes = smooth(ps)
        self.assertEqual(len(changes), 1)
        self.assertEqual(smooth(ps + players([13])), {})
        out = Counter(ps[i]["npb_years"] if i not in changes else changes[i][0] for i in range(len(ps)))
        self.assertEqual(sum(out[y] for y in range(13, 16)), 6)

    def test_foreign_or_incompatible_candidates_stay_unchanged(self):
        ps = players([16] * 5 + [17])
        ps[-1]["nationality"] = "米国"
        ps[-2]["roster_origin"] = "foreign_import"
        self.assertEqual(smooth(ps), {})
        ps = players([16] * 8)
        self.assertEqual(smooth(ps, weight=lambda *_: 0), {})

    def test_earlier_assignments_are_preserved(self):
        ps = players([16, 16, 17, 18, 19, 15])
        self.assertEqual(smooth(ps, {0: (3, "大卒")}), {})
        changes = smooth(ps, {4: (18, "大卒")})
        self.assertNotIn(4, changes)


if __name__ == "__main__":
    unittest.main()
