import unittest
from generator import role_years_mix as mix


def card(year,pos,*,role="投手",hand="左投左打",number="42",route="高卒",origin="domestic",apt=()):
    return {"role":role,"position":pos,"npb_years":year,"batting_throwing":hand,
            "uniform_number":number,"entry_route":route,"roster_origin":origin,
            "nationality":"日本" if origin=="domestic" else "米国",
            "sub_positions":[{"position":p,"aptitude":"○"} for p in apt]}


class RoleYearsMixTest(unittest.TestCase):
    def test_young_left_starter_uses_only_matching_older_slot(self):
        young=card(2,mix.RELIEF)
        old=card(14,mix.START)
        pool=[young,old,card(8,mix.START),card(15,mix.START,number="03"),
              card(14,mix.START,hand="右投右打"),card(2,mix.RELIEF,origin="foreign_import")]
        self.assertEqual([p for p,w in mix.young_left_starter_options(pool)],[(old,young)])
        self.assertFalse(mix.young_left_starter_options(pool+[card(1,mix.START),card(3,mix.START)]))

    def test_mid_right_reliever_favors_oldest_ordinary_reliever(self):
        r=lambda y,p:card(y,p,hand="右投右打")
        a,b=r(8,mix.START),r(10,mix.START)
        v=r(20,mix.RELIEF)
        no=[r(20,"抑え"),r(15,mix.RELIEF),r(17,mix.RELIEF),card(20,mix.RELIEF)]
        self.assertFalse(mix.mid_right_reliever_options([a,v,*no]))
        self.assertEqual([p for p,w in mix.mid_right_reliever_options([a,b,v,*no])],[(v,a),(v,b)])
        self.assertFalse(mix.mid_right_reliever_options([a,b,v,*[r(9,mix.RELIEF) for _ in range(3)]]))

    def test_shortstop_does_not_move_catchers_or_create_another_same_year(self):
        y=card(1,mix.OUTFIELD,role="野手",hand="右投右打",apt=(mix.SHORT,))
        old=card(4,mix.SHORT,role="野手",hand="右投右打")
        other=card(7,mix.SHORT,role="野手",hand="右投右打",number="04")
        c=card(1,"捕手",role="野手",hand="右投右打")
        self.assertEqual([p for p,w in mix.young_shortstop_options([y,old,other,c])],[(y,old)])
        self.assertFalse(mix.young_shortstop_options([y,old,other,c,card(1,mix.SHORT,role="野手",hand="右投右打")]))

    def test_roster_entry_point_keeps_jobs_aptitude_and_roster_totals(self):
        from collections import Counter
        from unittest.mock import patch
        import app
        from generator import foreign_names
        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        no_db = patch.object(foreign_names, "imported_db_ready", return_value=False)
        no_db.start()
        self.addCleanup(no_db.stop)
        m=app.load_master_data()
        seed=20302369
        # この比較は前段の補正単独の動きを確認する。後段の補正は両側で止める。
        with (patch.object(app, "adjust_team_residual_pitcher_mix"),
              patch.object(app, "adjust_team_veteran_right_relief_third_pitch"),
              patch.object(app, "adjust_team_veteran_cautious_stealing")):
            with patch.object(app, "adjust_team_role_years_mix"):
                before = app.generate_team(seed, master=m)
            after = app.generate_team(seed, master=m)
        ch=[(p,q) for p,q in zip(before["players"],after["players"],strict=True) if p!=q]
        # 年齢帯の目標を2022〜2026年版の年末満年齢にしてから（年齢・年数・入団経路の偏り_2026-12-17.md）、左の先発・救援と
        # 野手の組が同じ球団で起きる seed にした（右の先発・救援の組は、この seed では起きない）。年齢構成の改修（PR #264）などで
        # 選手が入れ替わったので、同じ条件の seed を選び直した。
        self.assertEqual(len(ch),4)
        def key(p):return (p["position"],p["batting_throwing"][:2],p["npb_years"])
        self.assertEqual({(key(p),key(q)) for p,q in ch if p["role"]=="投手"},{
            (("先発","左投",11),("先発","左投",1)), (("中継ぎ","左投",1),("中継ぎ","左投",11)),
        })
        self.assertEqual({(p["position"],p["npb_years"],q["npb_years"]) for p,q in ch if p["role"]=="野手"},
                         {("遊撃手",7,1),("外野手",1,7)})
        self.assertEqual(before["actual"],after["actual"])
        self.assertEqual(before["targets"],after["targets"])
        for p,q in ch:
            self.assertTrue(all(p[k]==q[k] for k in ("uniform_number","roster_index","batting_throwing","position")))
            if p["role"]=="投手":
                self.assertTrue(all(p[k]==q[k] for k in app.PITCHER_APTITUDE_KEYS))
        career=lambda p:(p["role"],p["age"],p["npb_years"],p["entry_route"],p["player_class"])
        self.assertEqual(Counter(career(p) for p,q in ch),Counter(career(q) for p,q in ch))
        self.assertFalse(app.tenure_floor.tenure_shortfall(after["players"]))
