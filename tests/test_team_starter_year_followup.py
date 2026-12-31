import unittest
from types import SimpleNamespace
from unittest.mock import patch

import app
from generator.starter_year_balance import left_rotation_options, right_college_followup_options
from test_team_starter_year_balance import card


def pitcher(i, year, age, route, pos="中継ぎ", throw="右", number="40"):
    p = card(year, age, route, pos, throw, number)
    p.update(seed=i, roster_index=i, name=f"p{i}", team_seed=3, roster_group="domestic", roster_year=2026,
             starter_aptitude=("◎" if pos=="先発" else "-"),
             reliever_aptitude=("○" if pos=="先発" else "◎"), closer_aptitude="-")
    return p


class TestTeamStarterYearFollowup(unittest.TestCase):
    def setUp(self):
        self.donors=[pitcher(1,4,25,"大卒","先発"),pitcher(2,5,26,"大卒","先発")]
        self.mid=self.donors+[pitcher(3,6,23,"高卒","先発"),pitcher(4,7,24,"高卒","先発")]
        self.y1=pitcher(5,1,18,"高卒",throw="左")
        self.y2=pitcher(6,2,24,"大卒",throw="左")
        self.r1=pitcher(7,1,22,"大卒")
        self.r2=pitcher(8,2,23,"大卒")
        self.extra=pitcher(9,6,24,"高卒")
        self.floor=pitcher(10,6,23,"高卒",throw="左")

    def test_left_plan_only_guarded_role_exchange(self):
        plans=left_rotation_options(self.mid+[self.y1,self.y2])
        self.assertTrue(plans)
        for (((left, lc, rs), (right, rc, ls)), weight) in plans:
            self.assertIs(left,lc);self.assertIs(right,rc)
            self.assertIs(left,ls);self.assertIs(right,rs)
            self.assertEqual((left["position"],right["position"]),("中継ぎ","先発"))
            self.assertGreater(weight,0)
        self.assertFalse(left_rotation_options(self.mid+[self.y1]))
        self.assertFalse(left_rotation_options(self.mid+[self.y1,{**self.y2,"role":"野手"}]))
        self.assertFalse(left_rotation_options(self.mid+[self.y1,{**self.y2,"nationality":"米国"}]))
        more=[pitcher(11,1,22,"大卒","先発","左"),pitcher(12,2,23,"大卒","先発","左")]
        self.assertFalse(left_rotation_options(self.mid+[self.y1,self.y2]+more))

    def right_plan(self, roster, **kwargs):
        return right_college_followup_options(roster,app.team_tenure_routes,lambda age,klass:True,**kwargs)

    def test_right_plan_preserves_young_college_relief_and_year_floor(self):
        roster=self.mid+[self.r1,self.r2,self.extra,self.floor]
        plans=self.right_plan(roster)
        self.assertTrue(plans)
        for (a,b,c),_ in plans:
            self.assertEqual(a[1][2],"大卒")
            self.assertEqual(b[1],(a[0]["age"],a[0]["npb_years"],"大卒"))
            self.assertEqual(c[0],self.extra)
            self.assertEqual(c[1][0],24)
            self.assertIn(c[1][1],(1,2,3))
            self.assertEqual(c[1][2],"社会人")
        self.assertFalse(self.right_plan(self.mid+[self.r1,self.extra,self.floor]))
        self.assertFalse(self.right_plan(self.mid+[self.r1,self.r2,self.extra]))
        self.assertFalse(self.right_plan(roster,excluded_slots=(self.extra["roster_index"],)))
        no_bands=[{**x,"uniform_number":"7"} for x in (self.r1,self.r2)]
        self.assertFalse(self.right_plan(self.mid+no_bands+[self.extra,self.floor]))
        self.assertFalse(right_college_followup_options(roster,app.team_tenure_routes,lambda age,klass:False))

    def test_role_swap_keeps_each_career_and_aptitudes_total(self):
        from collections import Counter
        roster=self.mid+[self.y1,self.y2]
        before=[p.copy() for p in roster]
        def redraw(spec, master, profile, career, age, label, draw, names, seeds, **kwargs):
            return {**spec, "age":age, "npb_years":career[0], "entry_route":career[1]}
        def rng(seed,key):
            return SimpleNamespace(random=lambda:0.0,choices=lambda *args,**kwargs:[0])
        with (patch.object(app,"redraw_team_native_slot",side_effect=redraw),
              patch.object(app,"make_sub_rng",side_effect=rng),
              patch.object(app,"_apply_native_pitcher_slot_adjustments"),
              patch.object(app,"team_class_weights_by_age",return_value={})):
            app.adjust_team_starter_year_followup(roster, [], None, None, 3)
        self.assertEqual(sum(p["position"]=="先発" for p in roster),4)
        self.assertEqual(sum(p["position"]=="先発" and p["batting_throwing"].startswith("左") for p in roster),1)
        for p,q in zip(before,roster):
            self.assertEqual(tuple(p[k] for k in ("age","npb_years","entry_route","uniform_number")),
                             tuple(q[k] for k in ("age","npb_years","entry_route","uniform_number")))
        def signature(ps):return Counter(tuple(p[k] for k in app.PITCHER_APTITUDE_KEYS) for p in ps)
        self.assertEqual(signature(before),signature(roster))

    def test_failed_partner_is_atomic(self):
        roster=self.mid+[self.y1,self.y2]
        before=[p.copy() for p in roster]
        def limited(spec, master, profile, career, age, label, *args, **kwargs):
            return {**spec} if spec["position"]=="先発" else None
        def rng(seed,key):
            return SimpleNamespace(random=lambda:0.0,choices=lambda *args,**kwargs:[0])
        with (patch.object(app,"redraw_team_native_slot",side_effect=limited),
              patch.object(app,"make_sub_rng",side_effect=rng),
              patch.object(app,"_apply_native_pitcher_slot_adjustments") as apply,
              patch.object(app,"team_class_weights_by_age",return_value={})):
            app.adjust_team_starter_year_followup(roster, [], None, None, 3)
        self.assertEqual(roster,before)
        apply.assert_not_called()

    def test_real_team_generation_can_apply_both_without_rerouting_other_players(self):
        from collections import Counter
        from generator import foreign_names
        from generator.tenure_floor import tenure_shortfall
        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        no_db = patch.object(foreign_names, "imported_db_ready", return_value=False)
        no_db.start()
        self.addCleanup(no_db.stop)
        master=app.load_master_data()
        # 年齢帯の目標を2022〜2026年版の年末満年齢にしてから（年齢・年数・入団経路の偏り_2026-12-17.md）、左右の両方が
        # 同じ球団で起きる seed が見つからない（760球団で0）ので、左（役割の入れ替え2人）と右（3人）を別の球団で確かめる。
        # 年齢構成の改修（PR #264）などで選手が入れ替わったので、同じ動きが起きる seed を選び直した。あとの段の
        # 「残った投手の役割・年数」の入れ替えは、この補正のあとの投手を見て別の投手も動かすので、両側で止める。
        for seed,changed,moved in ((20302037,2,2),(20291133,3,0)):
            with self.subTest(seed=seed):
                with (patch.object(app.starter_year_balance,"rotation_depth_options",return_value=([], [])),
                      patch.object(app,"adjust_team_residual_pitcher_mix")):
                    with patch.object(app,"adjust_team_starter_year_followup",return_value=None):
                        before=app.generate_team(seed,master=master)
                    after=app.generate_team(seed,master=master)
                original,updated=before["players"],after["players"]
                self.assertEqual(before["actual"],after["actual"])
                self.assertFalse(tenure_shortfall(updated))
                diff=[(p,q) for p,q in zip(original,updated,strict=True) if p!=q]
                self.assertEqual(len(diff),changed)
                self.assertEqual(sum(p["position"]!=q["position"] for p,q in diff),moved)
                self.assertTrue(all(p["role"]=="投手" and q["role"]=="投手" for p,q in diff))
                self.assertEqual(Counter((p["age"],int(p["uniform_number"])<=10) for p in original),
                                 Counter((p["age"],int(p["uniform_number"])<=10) for p in updated))
                self.assertEqual(len({p["name"] for p in updated}),len(updated))
                for p,q in diff:
                    self.assertEqual(p["uniform_number"],q["uniform_number"])
                    self.assertEqual(p["batting_throwing"],q["batting_throwing"])
                    self.assertEqual(p["player_class"],q["player_class"])
                    native=app.primary_pitcher_role(q)
                    if native=="抑え" and app.make_sub_rng(q["seed"],"fictional_closer_position_v1").random() >= app.FICTIONAL_CLOSER_POSITION_RATE:
                        native="中継ぎ"
                    self.assertEqual(q["position"],native)
