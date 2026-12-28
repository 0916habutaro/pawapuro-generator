import unittest
from unittest.mock import patch

from generator import foreign_names
from generator import mid_position_mix as mm


def fielder(year, pos, *, route="大卒", number="35", hand="右投右打", apt=(), origin="domestic"):
    return {
        "position": pos, "uniform_number": number, "npb_years": year,
        "batting_throwing": hand, "role": "野手", "roster_origin": origin,
        "nationality": "日本" if origin == "domestic" else "米国", "entry_route": route,
        "sub_positions": [{"position": p, "aptitude": a} for p, a in apt],
    }


class MidPositionMixTest(unittest.TestCase):
    def setUp(self):
        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        no_db = patch.object(foreign_names, "imported_db_ready", return_value=False)
        no_db.start()
        self.addCleanup(no_db.stop)

    def test_mid_college_second_keeps_route_and_aptitude(self):
        candidate = fielder(8, mm.THIRD, apt=((mm.SECOND, "○"),))
        not_fit = fielder(9, mm.THIRD, apt=((mm.SECOND, "△"),))
        not_college = fielder(10, mm.THIRD, route="社会人", apt=((mm.SECOND, "◎"),))
        other_year = fielder(11, mm.THIRD, apt=((mm.SECOND, "◎"),))
        unprotected_short = fielder(10, mm.SHORT, apt=((mm.SECOND, "◎"),))
        pool = [candidate, not_fit, not_college, other_year, unprotected_short]
        self.assertEqual([p for p,_ in mm.college_second_options(pool, [])], [candidate])
        self.assertFalse(mm.college_second_options(pool + [fielder(8, mm.SECOND)], []))
        self.assertEqual(len(mm.college_second_options(pool + [fielder(8, mm.SHORT, route="高卒")], [])), 2)

    def test_year11_outfield_does_not_remove_other_years(self):
        other = fielder(10, mm.OUTFIELD, apt=((mm.FIRST, "◎"),))
        left = fielder(11, mm.OUTFIELD, hand="左投左打", apt=((mm.FIRST, "○"), (mm.SHORT, "○")))
        right = fielder(11, mm.OUTFIELD, apt=((mm.SHORT, "○"),))
        result = mm.year11_outfield_options([other,left,right], [])
        self.assertIn(left, [p for p,_ in result[mm.FIRST]])
        self.assertEqual([p for p,w in result[mm.SHORT]], [right])
        self.assertFalse(mm.year11_outfield_options([right, fielder(11, mm.SHORT)], [])[mm.SHORT])

    def test_young_college_and_year12_catcher_are_coupled(self):
        c1, c2 = fielder(1, mm.CATCHER), fielder(2, mm.CATCHER)
        off = fielder(12, mm.OUTFIELD)
        n2 = fielder(12, mm.SECOND)
        pool = [c1,c2,off,n2,fielder(1, mm.CATCHER, route="高卒"), fielder(11, mm.OUTFIELD),
                fielder(12, mm.OUTFIELD, hand="左投左打"), fielder(12, mm.OUTFIELD, number="07"),
                fielder(12, mm.OUTFIELD, origin="foreign_import"), fielder(12, mm.THIRD)]
        options = mm.catcher_pair_options(pool)
        self.assertEqual([p for p,w in options],[(c1,off),(c1,n2),(c2,off),(c2,n2)])
        self.assertGreater(options[0][1], options[1][1])
        self.assertFalse(mm.catcher_pair_options(pool+[fielder(12, mm.CATCHER)]))

    def test_roster_entry_point_combines_three_adjustments_without_touching_veterans(self):
        from collections import Counter
        import app

        m = app.load_master_data()
        # 入団経路を役割・ポジションに合わせてから（年齢・年数・入団経路の偏り_2026-12-17.md の3）、捕手の組と
        # 中堅の守備位置の振り替え（ここでは11年目の外野手→一塁手）が同じ球団で起きる seed にした。
        seed = 20301238
        with patch.object(app, "adjust_team_mid_position_mix"):
            before = app.generate_team(seed, master=m)
        after = app.generate_team(seed, master=m)
        changes = [(p,q) for p,q in zip(before["players"],after["players"],strict=True) if p != q]
        self.assertEqual({(p["position"],q["position"],p["npb_years"],q["npb_years"]) for p,q in changes},
                         {(mm.CATCHER,mm.CATCHER,2,12),(mm.OUTFIELD,mm.OUTFIELD,12,2),(mm.OUTFIELD,mm.FIRST,11,11)})
        self.assertEqual(len(changes), 3)
        for p,q in changes:
            self.assertEqual((p["uniform_number"],p["batting_throwing"]),(q["uniform_number"],q["batting_throwing"]))
            self.assertEqual(p["roster_index"],q["roster_index"])
        career = lambda p: (p["age"],p["npb_years"],p["entry_route"],p["player_class"])
        self.assertEqual(Counter(career(p) for p,q in changes),Counter(career(q) for p,q in changes))
        self.assertEqual(after["actual"]["pos_C"],before["actual"]["pos_C"])
        self.assertEqual(after["targets"]["pos_1B"],before["targets"]["pos_1B"]+1)
        self.assertTrue(all(after["actual"][k]==v for k,v in after["targets"].items()))

    def test_roster_entry_point_can_reallocate_year11_outfield_to_first(self):
        import app

        m=app.load_master_data()
        seed=20300023
        with patch.object(app, "adjust_team_mid_position_mix"):
            before = app.generate_team(seed, master=m)
        after = app.generate_team(seed, master=m)
        changes=[(p,q) for p,q in zip(before["players"], after["players"], strict=True) if p!=q]
        self.assertEqual(len(changes),1)
        p,q=changes[0]
        self.assertEqual((p["position"],q["position"]),(mm.OUTFIELD,mm.FIRST))
        self.assertEqual((p["npb_years"],q["npb_years"]),(11,11))
        self.assertEqual(p["uniform_number"],q["uniform_number"])
        self.assertEqual(after["actual"]["pos_OF"],before["actual"]["pos_OF"]-1)
