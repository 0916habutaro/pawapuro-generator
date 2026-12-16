import copy
import random
import unittest

import app
from generator import shortstop_tenure as ss


def player(year, main, *sub):
    return {"seed": year, "npb_years": year, "position": main,
            "role": "野手", "nationality": "日本", "roster_origin": "domestic",
            "batting_throwing": "右投左打", "age": 19+year, "archetype": "バランス",
            "position_style": "元", "uniform_number": str(year), "abilities": {
                k: app.ability(60) for k in ("走力","肩力","守備力","捕球")},
            "sub_positions": [{"position": p, "aptitude": "○"} for p in sub]}


class TeamShortstopTenureTest(unittest.TestCase):
    def test_exchanges_reciprocal_slots_and_preserves_the_cards(self):
        ps = [player(1,"二塁手","遊撃手","三塁手"), player(12,"遊撃手","二塁手"), player(8,"遊撃手","三塁手")]
        old = copy.deepcopy(ps)
        app.adjust_team_shortstop_tenure(ps,42)
        self.assertEqual([p["position"] for p in ps],["遊撃手","二塁手","遊撃手"])
        self.assertEqual(ps[0]["sub_positions"],[{"position":"二塁手","aptitude":"○"},{"position":"三塁手","aptitude":"○"}])
        self.assertEqual(ps[2],old[2])
        for p,q in zip(ps,old):
            self.assertEqual({k:v for k,v in p.items() if k not in {"position","position_style","sub_positions"}},
                             {k:v for k,v in q.items() if k not in {"position","position_style","sub_positions"}})

    def test_protects_a_year_with_existing_shortstop(self):
        ps = [player(1,"二塁手","遊撃手"), player(1,"遊撃手","二塁手"),
              player(2,"三塁手","遊撃手"),player(12,"遊撃手","二塁手","三塁手")]
        app.adjust_team_shortstop_tenure(ps,42)
        self.assertEqual([p["position"] for p in ps],["二塁手","遊撃手","遊撃手","三塁手"])

    def test_donor_can_only_be_used_once(self):
        ps=[player(1,"二塁手","遊撃手"),player(2,"二塁手","遊撃手"),player(14,"遊撃手","二塁手")]
        app.adjust_team_shortstop_tenure(ps,42)
        self.assertEqual([p["position"] for p in ps],["遊撃手","二塁手","二塁手"])

    def test_rejects_ineligible_and_no_usable_reciprocal_position(self):
        for edit in ("foreign","left","low","mark","donor","other-year"):
            ps=[player(1,"二塁手","遊撃手"),player(14,"遊撃手","二塁手")]
            if edit=="left":ps[0]["batting_throwing"]="左投左打"
            elif edit=="low":ps[0]["abilities"]["肩力"]=app.ability(40)
            elif edit=="mark":
                ps[0]["position"]="外野手"
                ps[0]["sub_positions"][0]["position"]="一塁手"
                ps[1]["sub_positions"][0]["position"]="外野手"
            elif edit=="donor":ps[1]["sub_positions"][0]["position"]="三塁手"
            elif edit=="foreign":ps[1]["nationality"]="米国"
            else:ps[1]["npb_years"]=10
            old=copy.deepcopy(ps)
            app.adjust_team_shortstop_tenure(ps,42)
            self.assertEqual(ps,old,edit)

    def test_qualified_second_baseman_can_add_shortstop(self):
        ps=[player(1,"二塁手","三塁手"),player(14,"遊撃手","二塁手")]
        app.adjust_team_shortstop_tenure(ps,42)
        self.assertEqual(ps[0]["position"],"遊撃手")
        self.assertEqual({s["position"] for s in ps[0]["sub_positions"]},{"二塁手","三塁手"})
        ps=[player(1,"二塁手","一塁手","三塁手","外野手","捕手"),player(14,"遊撃手","二塁手")]
        app.adjust_team_shortstop_tenure(ps,42)
        self.assertEqual(ps[0]["position"],"二塁手")

    def test_plan_is_seeded_and_does_not_mutate(self):
        ps=[player(1,"二塁手","遊撃手"),player(1,"三塁手","遊撃手"),player(11,"遊撃手","二塁手","三塁手")]
        old=copy.deepcopy(ps)
        can=lambda p,pos:any(x["position"]==pos for x in p["sub_positions"])
        a=ss.plan_shortstop_tenure_swaps(ps,can,random.Random(123))
        self.assertTrue(a)
        self.assertEqual(a,ss.plan_shortstop_tenure_swaps(ps,can,random.Random(123)))
        self.assertEqual(ps,old)


    def test_extra_draw_can_allocate_a_second_from_a_year(self):
        ps = [player(1, "遊撃手", "二塁手"), player(1, "二塁手", "遊撃手"),
              player(17, "遊撃手", "二塁手")]
        can_play = lambda p, pos: any(sub["position"] == pos for sub in p["sub_positions"])
        draw = ss.plan_additional_shortstop_slots
        ps[1]["entry_route"] = "高卒"
        self.assertEqual(draw(ps, can_play, random.Random(1)), [(1, 2)])
        ps[1]["sub_positions"] = []
        self.assertEqual(draw(ps, can_play, random.Random(1)), [])

    def test_extra_draw_does_not_push_a_club_past_three_young_shortstops(self):
        ps = [
            player(1, "遊撃手", "二塁手"), player(1, "遊撃手", "二塁手"),
            player(2, "遊撃手", "二塁手"), player(2, "二塁手", "遊撃手"),
            player(16, "遊撃手", "二塁手"),
        ]
        old = copy.deepcopy(ps)
        self.assertEqual(ss.plan_additional_shortstop_slots(ps, lambda *_: True, random.Random(1)), [])
        self.assertEqual(ps, old)


if __name__=="__main__":
    unittest.main()
