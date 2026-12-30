import itertools
import unittest
from unittest.mock import patch

import app
from generator import tenure_floor as floor


def player(year, nationality="日本", origin="domestic"):
    return {"npb_years": year, "nationality": nationality, "roster_origin": origin}


class TenureFloorTests(unittest.TestCase):
    def test_minimums_and_exclusions(self):
        players = [player(year) for year, n in enumerate(floor.TEAM_TENURE_MINIMUMS, 1) for _ in range(n)]
        self.assertEqual(floor.tenure_shortfall(players), {})
        self.assertEqual(max(p["npb_years"] for p in players), 8)
        players.remove(player(2))
        players += [player(2, "米国"), player(2, origin="foreign_import")]
        self.assertEqual(floor.tenure_shortfall(players), {2: 1})

    def test_no_op_when_satisfied(self):
        players = [player(year) for year, n in enumerate(floor.TEAM_TENURE_MINIMUMS, 1) for _ in range(n)]
        with patch("generator.tenure_floor.minimum_assignment") as assign:
            self.assertEqual(floor.plan_tenure_adjustments(players, None), {})
            assign.assert_not_called()

    def test_matching_does_not_empty_a_protected_year(self):
        # The first slot must leave the only viable player for the second slot.
        self.assertEqual(floor.minimum_assignment([[0, 5], [2, None]]), [1, 0])
        with self.assertRaises(floor.TenureMinimumError):
            floor.minimum_assignment([[0, None], [2, None]])

    def test_assignment_minimizes_cost(self):
        costs = [[3, 0, None, 8], [None, 1, 2, 3], [2, None, 5, 0]]
        result = floor.minimum_assignment(costs)
        valid = [sum(costs[i][j] for i, j in enumerate(p)) for p in itertools.permutations(range(4), 3)
                 if all(costs[i][j] is not None for i, j in enumerate(p))]
        self.assertEqual(sum(costs[i][j] for i, j in enumerate(result)), min(valid))

    def test_entry_age_and_class_are_supported(self):
        self.assertIn("高卒", dict(app.team_tenure_routes(19, 2, "一般")))
        self.assertIn("大卒", dict(app.team_tenure_routes(23, 2, "一般")))
        self.assertEqual(app.team_tenure_routes(18, 2, "一般"), [])
        self.assertEqual(app.team_tenure_routes(26, 7, "若手素材型"), [])

    def test_retry_only_domestic_sampling_on_infeasible_draw(self):
        # 最終段は球団のカラー（profile）も見るので、選手のいない球団にも入れておく
        empty = {"players": [], "profile": app.build_team_profile(19)}
        with patch.object(app, "_generate_team_once", side_effect=[floor.TenureMinimumError(), dict(empty)]) as run:
            # 人数は、最終段のあとの選手で数え直す
            self.assertEqual(app.generate_team(19), {**empty, "actual": app.team_composition_counts([])})
        self.assertEqual([c.args[:5] for c in run.call_args_list], [(19, "", None, None, "v1")] * 2)
        self.assertEqual([c.args[5] for c in run.call_args_list], [0, 1])

    def test_live_team_and_development_variant(self):
        master = app.load_master_data()
        for version in ("v1", "young_ss_v2"):
            team = app.generate_team(2, master=master, roster_version=version)
            self.assertEqual(floor.tenure_shortfall(team["players"]), {})
            for p in team["players"]:
                if floor.is_counted(p):
                    self.assertEqual(p["npb_years"], p["age"] - p["pro_entry_age"] + 1)
                    self.assertEqual(p["npb_first_entry_year"], app.NPB_CURRENT_YEAR - p["npb_years"] + 1)


if __name__ == "__main__":
    unittest.main()
