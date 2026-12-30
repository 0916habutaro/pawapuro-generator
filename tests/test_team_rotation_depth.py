import unittest

import app
from generator.starter_year_balance import rotation_depth_options
from test_team_starter_year_followup import pitcher


class TestTeamRotationDepth(unittest.TestCase):
    def setUp(self):
        self.right = [
            pitcher(1,4,25,"大卒","先発"),
            pitcher(2,5,26,"大卒","先発"),
            pitcher(3,6,23,"高卒","先発"),
            pitcher(4,7,24,"高卒","先発"),
        ]
        self.mid = pitcher(5,6,24,"高卒",throw="左")
        self.guard = pitcher(6,5,25,"大卒",throw="左")
        self.floor = pitcher(7,6,24,"高卒")
        self.young = pitcher(8,2,19,"高卒",throw="左")

    def options(self, more, excluded=()):
        return rotation_depth_options(self.right+more,app.team_tenure_routes,excluded)

    def test_can_supply_a_young_left_starter_at_fixed_age_even_without_young_relief(self):
        plans,_ = self.options([self.mid,self.guard,self.floor])
        self.assertTrue(plans)
        for ((slot, role, (age,year,route)), (peer, other_role, current)), w in plans:
            self.assertEqual((slot["age"],slot["position"],role["position"]),(age,"中継ぎ","先発"))
            self.assertEqual(route,"社会人")
            self.assertIn(year,(1,2,3))
            self.assertEqual(peer["position"],"先発")
            self.assertEqual(other_role["position"],"中継ぎ")
            self.assertEqual(current,(peer["age"],peer["npb_years"],peer["entry_route"]))
            self.assertGreater(w,0)

    def test_protects_source_year_and_other_left_reliever(self):
        self.assertEqual(self.options([self.mid]),([],[]))
        guard_too_young={**self.guard,"age":22}
        self.assertEqual(self.options([self.mid,guard_too_young]),([],[]))
        self.assertEqual(self.options([self.mid,guard_too_young,self.floor],excluded=(self.mid["roster_index"],)),([],[]))

    def test_only_young_left_reliever_is_never_used_without_replacement(self):
        self.assertEqual(self.options([self.young,self.mid]),([],[]))
        plans,_ = self.options([self.young,self.mid,self.guard,self.floor])
        pairs=[p for p,_ in plans if p[0][0] is self.young]
        self.assertTrue(pairs)
        for plan in pairs:
            self.assertEqual(len(plan),3)
            slot, role, (_,year,route)=plan[-1]
            self.assertIs(slot,role)
            self.assertEqual((slot["position"],route),("中継ぎ","社会人"))
            self.assertIn(year,(1,2,3))

    def test_middle_exchange_does_not_change_any_career_or_closer(self):
        extra=pitcher(9,7,24,"高卒",throw="左")
        self.assertFalse(self.options([self.mid,self.guard,self.floor])[1])
        _,plans=self.options([self.mid,self.guard,self.floor,extra])
        self.assertTrue(plans)
        for plan,_ in plans:
            self.assertEqual(len(plan),2)
            for slot,role,career in plan:
                self.assertEqual(career,(slot["age"],slot["npb_years"],slot["entry_route"]))
                self.assertNotEqual(slot["position"],role["position"])
                self.assertNotEqual(slot["position"],"抑え")

    def test_live_roster_refills_only_young_left_reliever(self):
        from collections import Counter
        from unittest.mock import patch
        from generator import foreign_names
        from generator.tenure_floor import tenure_shortfall
        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        no_db = patch.object(foreign_names, "imported_db_ready", return_value=False)
        no_db.start()
        self.addCleanup(no_db.stop)
        # 年齢構成の改修（PR #264）などで選手が入れ替わったので、同じ動きが起きる seed を選び直した
        seed=20302622
        master=app.load_master_data()
        with patch.object(app.starter_year_balance,"rotation_depth_options",return_value=([], [])):
            before=app.generate_team(seed,master=master)
        after=app.generate_team(seed,master=master)
        self.assertEqual(before["actual"],after["actual"])
        self.assertFalse(tenure_shortfall(after["players"]))
        self.assertEqual(len({p["name"] for p in after["players"]}),len(after["players"]))
        diff=[(p,q) for p,q in zip(before["players"],after["players"],strict=True) if p!=q]
        self.assertEqual(len(diff),3)
        self.assertEqual(sum(p["position"]!=q["position"] for p,q in diff),2)
        for p,q in diff:
            self.assertEqual((p["role"],q["role"]),("投手","投手"))
            self.assertTrue(all(p[k]==q[k] for k in ("age","uniform_number","batting_throwing","player_class")))
        def young_relief(team):
            return sum(p["role"]=="投手" and p["position"]!="先発" and p["batting_throwing"].startswith("左投")
                       and 1<=p["npb_years"]<=3 and p["roster_origin"]=="domestic" for p in team["players"])
        self.assertEqual(young_relief(before),1)
        self.assertEqual(young_relief(after),1)
        def aptitudes(team):
            return Counter(tuple(p[k] for k in app.PITCHER_APTITUDE_KEYS) for p in team["players"] if p["role"]=="投手")
        self.assertEqual(aptitudes(before),aptitudes(after))
