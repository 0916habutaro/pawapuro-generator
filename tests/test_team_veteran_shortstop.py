import unittest

from generator.veteran_shortstop import OUTFIELD, SHORT, THIRD, options


def fielder(year, pos, *, no="35", hand="右投右打", apt=()):
    return {
        "position": pos, "uniform_number": no, "npb_years": year,
        "batting_throwing": hand, "role": "野手", "roster_origin": "domestic", "nationality": "日本",
        "sub_positions": [{"position": p, "aptitude": "○"} for p in apt],
    }


class VeteranShortstopTest(unittest.TestCase):
    def test_band_specific_pairs_preserve_low_jersey_band_and_throwing_fit(self):
        ss17, ss20 = fielder(17, SHORT), fielder(20, SHORT)
        of11, of12 = fielder(11, OUTFIELD), fielder(12, OUTFIELD)
        b3_15, b3_12 = fielder(15, THIRD), fielder(12, THIRD)
        missed = [fielder(11, OUTFIELD, no="04"), fielder(11, OUTFIELD, hand="左投左打")]
        a, singles = options([ss17, ss20, of11, of12, b3_15, b3_12, *missed], [])
        self.assertEqual([p for p, _ in a], [(of11, ss17), (b3_15, ss20)])
        self.assertFalse(any(singles.values()))

    def test_fallback_requires_ss_depth_and_absent_destination(self):
        ss = [fielder(y, SHORT) for y in (4, 6, 13, 17)]
        self.assertFalse(options(ss[:2] + [ss[-1]], [])[1][OUTFIELD])
        self.assertTrue(options(ss, [])[1][OUTFIELD])
        self.assertFalse(options(ss + [fielder(16, OUTFIELD)], [])[1][OUTFIELD])
        self.assertFalse(options(ss + [fielder(4+y, OUTFIELD) for y in range(12)], [])[1][OUTFIELD])

    def test_third_base_fallback_respects_all_club_third_basemen(self):
        ss = [fielder(y, SHORT) for y in (4, 6, 13, 20)]
        third = [fielder(y, THIRD) for y in (4, 6, 10)]
        self.assertTrue(options(ss + third, [])[1][THIRD])
        self.assertFalse(options(ss + third, [fielder(2, THIRD)])[1][THIRD])

    def test_sub_position_fit_changes_lottery_weight_not_eligibility(self):
        slot = fielder(11, OUTFIELD, apt=(SHORT,))
        fit, other = fielder(16, SHORT, apt=(OUTFIELD,)), fielder(17, SHORT)
        a, _ = options([slot, fit, other], [])
        self.assertEqual(len(a), 2)
        self.assertGreater(a[0][1], a[1][1])

    def test_roster_entry_point_updates_the_target_only(self):
        from unittest.mock import patch
        import app
        from generator import foreign_names

        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        no_db = patch.object(foreign_names, "imported_db_ready", return_value=False)
        no_db.start()
        self.addCleanup(no_db.stop)
        master = app.load_master_data()
        # 年齢構成の改修（PR #264）などで選手が入れ替わったので、同じ動きが起きる seed を選び直した
        seed = 20291087
        with patch.object(app, "adjust_team_veteran_shortstop"):
            before = app.generate_team(seed, master=master)
        after = app.generate_team(seed, master=master)
        delta = [(a, b) for a, b in zip(before["players"], after["players"], strict=True) if a != b]
        self.assertEqual(len(delta), 1)
        a, b = delta[0]
        self.assertEqual((a["position"], b["position"]), (SHORT, OUTFIELD))
        self.assertTrue(16 <= b["npb_years"] <= 18)
        self.assertTrue(all(a[k] == b[k] for k in (
            "age", "npb_years", "entry_route", "player_class", "batting_throwing", "uniform_number", "roster_index"
        )))
        self.assertEqual(after["targets"]["pos_SS"], before["targets"]["pos_SS"] - 1)
        self.assertEqual(after["targets"]["pos_OF"], before["targets"]["pos_OF"] + 1)
        self.assertTrue(all(after["actual"][k] == v for k, v in after["targets"].items()))

    def test_roster_entry_point_prefers_a_pair_without_changing_position_totals(self):
        from collections import Counter
        from unittest.mock import patch
        import app
        from generator import foreign_names

        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        no_db = patch.object(foreign_names, "imported_db_ready", return_value=False)
        no_db.start()
        self.addCleanup(no_db.stop)
        master = app.load_master_data()
        # 年齢構成の改修（PR #264）などで選手が入れ替わったので、同じ動きが起きる seed を選び直した
        seed = 20302439
        with patch.object(app, "adjust_team_veteran_shortstop"):
            before = app.generate_team(seed, master=master)
        after = app.generate_team(seed, master=master)
        delta = [(a, b) for a, b in zip(before["players"], after["players"], strict=True) if a != b]
        self.assertEqual(len(delta), 2)
        self.assertEqual({(a["position"], b["position"]) for a, b in delta}, {(SHORT, SHORT), (THIRD, THIRD)})
        self.assertEqual({(a["npb_years"], b["npb_years"]) for a, b in delta}, {(14, 20), (20, 14)})
        self.assertEqual(after["actual"], before["actual"])
        self.assertEqual(after["targets"], before["targets"])
        for a,b in delta:
            self.assertEqual(a["uniform_number"], b["uniform_number"])
            self.assertEqual(a["batting_throwing"], b["batting_throwing"])
        self.assertEqual(Counter(a["entry_route"] for a,b in delta), Counter(b["entry_route"] for a,b in delta))
