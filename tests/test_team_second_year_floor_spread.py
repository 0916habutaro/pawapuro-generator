import random
import unittest
from collections import Counter

from generator import tenure_floor as floor


def ps(*groups):
    return [{"npb_years": y, "entry_route": "大卒", "role": "野手",
             "nationality": "日本", "roster_origin": "domestic"}
            for y,n in groups for _ in range(n)]


def spread(players, planned=None, seed=0, weight=lambda p:1):
    return floor.plan_second_year_floor_spread(players, planned or {}, weight, random.Random(seed))


class SecondYearFloorSpreadTest(unittest.TestCase):
    def test_already_above_floor_untouched(self):
        for count in (3,5,6,10):
            self.assertEqual(spread(ps((1,10),(2,count),(3,10),(4,10))), {})

    def test_soft_outcomes_and_protected_reserves(self):
        players=ps((1,7),(2,4),(3,7),(4,8))
        self.assertEqual([len(spread(players,seed=s)) for s in (31,3,0)],[0,1,2])
        result=spread(players)
        self.assertEqual(Counter(players[i]["npb_years"] for i in result),{1:1,3:1})
        self.assertTrue(all(x==(2,"大卒") for x in result.values()))

    def test_fourth_year_is_fallback_only(self):
        players=ps((1,6),(2,4),(3,6),(4,8),(5,20))
        result=spread(players)
        self.assertEqual(len(result),1)
        self.assertTrue(all(players[i]["npb_years"]==4 for i in result))
        self.assertEqual(spread(ps((1,6),(2,4),(3,6),(4,7),(5,20))),{})

    def test_respects_preceding_plans(self):
        players=ps((1,7),(2,4),(3,8),(4,7))
        self.assertEqual(spread(players,{0:(2,"大卒")}),{})
        cursor=11
        result=spread(players,{cursor:(1,"大卒")},weight=lambda p:p["npb_years"]==3)
        self.assertNotIn(cursor,result)
        self.assertEqual(sum(players[i]["npb_years"]==3 for i in result),1)

    def test_foreign_pitchers_and_infeasible_routes_are_skipped(self):
        players=ps((1,7),(2,4),(3,8))
        def weight(p):
            return 0
        self.assertEqual(spread(players,weight=weight),{})
        for i,p in enumerate(players):
            p["role"]="投手" if i%3==0 else "野手"
            if i%3==1:p["nationality"]="米国"
            if i%3==2:p["roster_origin"]="foreign_import"
        self.assertEqual(spread(players),{})
