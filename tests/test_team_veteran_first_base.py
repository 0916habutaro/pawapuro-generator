import collections
import unittest
from unittest.mock import patch

from generator.veteran_first_base import FIRST, options


def fielder(year, position, *, apt=(), origin="domestic"):
    return {
        "role": "野手", "position": position, "npb_years": year,
        "roster_origin": origin, "nationality": "日本" if origin == "domestic" else "米国",
        "sub_positions": [{"position": p, "aptitude": "○"} for p in apt],
    }


class VeteranFirstBaseTest(unittest.TestCase):
    def test_sources_are_different_for_the_two_veteran_bands(self):
        b2 = [fielder(y, "二塁手") for y in (8, 16, 20)]
        b3 = [fielder(y, "三塁手") for y in (8, 18, 19)]
        ss = [fielder(y, "遊撃手") for y in (8, 17, 19)]
        of = fielder(19, "外野手", apt=(FIRST,))
        c = fielder(18, "捕手", apt=(FIRST,))
        result = [p for p, _ in options(b2 + b3 + ss + [of, c], [])]
        self.assertEqual(result, [b2[-1], b3[1], ss[1], ss[2]])

    def test_depth_existing_veteran_and_imports_bound_the_change(self):
        p = fielder(19, "二塁手")
        donors = [p, fielder(3, "二塁手"), fielder(5, "二塁手")]
        self.assertFalse(options(donors[:2], []))
        self.assertTrue(options(donors, []))
        self.assertFalse(options(donors + [fielder(16, FIRST)], []))
        self.assertFalse(options(donors + [fielder(10, FIRST), fielder(11, FIRST)],
                                 [fielder(3, FIRST, origin="foreign_import")]))

    def test_existing_aptitude_is_preferred_but_not_required(self):
        cards = [fielder(16, "三塁手", apt=(FIRST,)), fielder(16, "三塁手"), fielder(5, "三塁手")]
        values = options(cards, [])
        self.assertEqual(len(values), 2)
        self.assertGreater(values[0][1], values[1][1])
        self.assertLess(values[0][1], 1)

    def test_native_generation_changes_only_the_target_slot(self):
        import app
        from generator import foreign_names

        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        no_db = patch.object(foreign_names, "imported_db_ready", return_value=False)
        no_db.start()
        self.addCleanup(no_db.stop)
        master = app.load_master_data()
        for seed, old_pos in ((20300013, "遊撃手"), (20300007, "三塁手"), (20300002, "二塁手")):
            with self.subTest(seed=seed):
                after = app.generate_team(seed, master=master)
                with patch.object(app, "adjust_team_veteran_first_base"):
                    before = app.generate_team(seed, master=master)
                changes = [(x,y) for x,y in zip(before["players"], after["players"], strict=True) if x != y]
                self.assertEqual(len(changes), 1)
                old, new = changes[0]
                self.assertEqual((old["position"], new["position"]), (old_pos, FIRST))
                self.assertTrue(all(old[k] == new[k] for k in (
                    "age", "npb_years", "entry_route", "player_class", "batting_throwing", "uniform_number",
                    "roster_index", "roster_group", "nationality",
                )))
                self.assertGreaterEqual(new["npb_years"], 16)
                for k, value in after["targets"].items():
                    self.assertEqual(after["actual"][k], value)
                diffs = {k: v - before["targets"][k] for k,v in after["targets"].items() if v != before["targets"][k]}
                self.assertEqual(diffs, {"pos_1B": 1, app.POSITION_COLUMNS[old_pos]: -1})
                self.assertFalse(app.tenure_floor.tenure_shortfall(after["players"]))
                self.assertEqual(collections.Counter(x["uniform_number"] for x in before["players"]),
                                 collections.Counter(x["uniform_number"] for x in after["players"]))
