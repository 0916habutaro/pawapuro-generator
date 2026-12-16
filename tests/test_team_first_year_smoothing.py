import random
import unittest

from generator import tenure_floor as floor


def p(y, route="高卒", nation="日本", origin="domestic"):
    return {"npb_years": y, "entry_route": route, "nationality": nation, "roster_origin": origin}


def routes(p, years):
    return {p["entry_route"]: 2.0}


class FirstYearSmoothingTest(unittest.TestCase):
    def test_normal_range_is_unchanged(self):
        for n in range(5,9):
            self.assertEqual(floor.plan_first_year_smoothing([p(1)]*n+[p(3)]*10,{},routes,random.Random(5)),{})

    def test_thin_year_uses_surplus_and_preserves_second_year(self):
        players=[p(1)]*4+[p(2)]*9+[p(3)]*7+[p(4)]*6+[p(5)]*5
        extra=floor.plan_first_year_smoothing(players,{},routes,random.Random(3))
        self.assertEqual(len(extra),1)
        i,career=next(iter(extra.items()))
        self.assertEqual((players[i]["npb_years"],career),(3,(1,"高卒")))
        self.assertEqual(floor.plan_first_year_smoothing(players,{13:(2,"高卒")},routes,random.Random(3)),{})

    def test_high_year_receives_no_more_than_two_moves(self):
        players=[p(1)]*12+[p(2)]*4+[p(3)]*6+[p(4)]*7+[p(5)]*4
        changes=floor.plan_first_year_smoothing(players,{},routes,random.Random(1))
        self.assertEqual(len(changes),2)
        dest=[v[0] for v in changes.values()]
        self.assertLessEqual(dest.count(3),1)
        self.assertTrue(all(y in (3,5) for y in dest))
        self.assertTrue(all(players[i]["npb_years"]==1 for i in changes))

    def test_gaps_prioritize_the_same_route(self):
        players=[p(1)]*4+[p(3)]*6+[p(3,"社会人")]+[p(4)]*10
        def pick(player,year):
            return {"社会人":1.0} if player["entry_route"]=="社会人" else {"大卒":100.0}
        self.assertEqual(floor.plan_first_year_smoothing(players,{},pick,random.Random(3)), {10:(1,"社会人")})

    def test_soft_targets_avoid_a_new_pile_up(self):
        players=[p(1)]*4+[p(3)]*10
        outcomes=[len(floor.plan_first_year_smoothing(players,{},routes,random.Random(seed)))
                  for seed in (1,3,2)]
        self.assertEqual(outcomes,[0,1,2])
        players=[p(1)]*9+[p(3)]*4
        outcomes=[len(floor.plan_first_year_smoothing(players,{},routes,random.Random(seed)))
                  for seed in (1,2)]
        self.assertEqual(outcomes,[2,1])

    def test_cutoffs_do_not_force_implausible_or_foreign_moves(self):
        players=[p(1)]*4+[p(3)]*6+[p(3,nation="米国"),p(3,origin="foreign_import")]+[p(2)]*10
        self.assertEqual(floor.plan_first_year_smoothing(players,{},routes,random.Random(3)),{})
        players=[p(1)]*9+[p(3)]*6
        self.assertEqual(floor.plan_first_year_smoothing(players,{},lambda *_:{"その他":4.0,"大卒":0.1},random.Random(1)),{})


if __name__=="__main__":
    unittest.main()
