import unittest
from unittest.mock import patch
from generator import tenure_source_mix as mix


def c(year,pos,*,role="投手",route="高卒",hand="右投右打",number="42",label="一軍控え級",age=31):
    return {"role":role,"position":pos,"npb_years":year,"entry_route":route,"batting_throwing":hand,
            "uniform_number":number,"player_class":label,"age":age,
            "roster_origin":"domestic","nationality":"日本"}


class TenureSourceMixTest(unittest.TestCase):
    def test_source_options_preserve_young_position_depth_and_same_class(self):
        f=c(2,mix.OUTFIELD,role="野手")
        p=c(13,mix.START)
        extra=[c(1,mix.OUTFIELD,role="野手",route="大卒"),c(3,mix.OUTFIELD,role="野手",route="社会人")]
        bad=[c(13,mix.START,label="一軍主力級"),c(13,mix.START,number="09"),c(13,mix.START,route="大卒")]
        self.assertFalse(mix.young_right_starter_source_options([f,p]))
        self.assertEqual(mix.young_right_starter_source_options([f,p,*extra,*bad]),[((f,p),1.0)])
        self.assertFalse(mix.young_right_starter_source_options([f,p,*extra,*[c(2,mix.START) for _ in range(4)]]))

    def test_relief_uses_only_positive_legal_later_entry_and_no_existing_society_option(self):
        a=c(12,mix.RELIEF,route="大卒",age=33)
        b=c(14,mix.RELIEF,age=31)
        bad=[c(13,mix.START),c(14,mix.RELIEF,hand="左投左打"),c(14,mix.RELIEF,route="社会人")]
        def legal(age,year,label):
            return [("社会人",0.5)] if (age,year) in ((33,10),(31,8)) else []
        self.assertEqual(mix.mid_right_relief_source_options([a,b,*bad],legal),
                         [((a,(10,"社会人")),0.5),((b,(8,"社会人")),0.5)])
        self.assertFalse(mix.mid_right_relief_source_options([a,b,c(9,mix.RELIEF,route="社会人")],legal))

    def test_entry_point_keeps_slot_and_age_for_right_reliever(self):
        import app
        from generator import foreign_names
        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        no_db = patch.object(foreign_names, "imported_db_ready", return_value=False)
        no_db.start()
        self.addCleanup(no_db.stop)
        # 年齢構成の改修（PR #264）などで選手が入れ替わったので、同じ動きが起きる seed を選び直した
        m=app.load_master_data(); seed=20291025
        # この比較は前段の補正単独の動きを確認する。後段の補正は両側で止める。
        with (patch.object(app, "adjust_team_residual_pitcher_mix"),
              patch.object(app, "adjust_team_veteran_right_relief_third_pitch"),
              patch.object(app, "adjust_team_veteran_cautious_stealing")):
            with patch.object(app, "adjust_team_tenure_source_mix"):
                before = app.generate_team(seed, master=m)
            after = app.generate_team(seed, master=m)
        pairs=[(p,q) for p,q in zip(before["players"],after["players"],strict=True) if p!=q]
        self.assertEqual(len(pairs),1)
        p,q=pairs[0]
        self.assertEqual((p["position"],q["position"]),("中継ぎ","中継ぎ"))
        self.assertEqual((p["entry_route"],p["npb_years"],q["entry_route"],q["npb_years"]),("大卒",11,"社会人",9))
        self.assertTrue(all(p[k]==q[k] for k in ("age","player_class","uniform_number","batting_throwing",*app.PITCHER_APTITUDE_KEYS)))
        self.assertEqual(before["actual"],after["actual"])
        self.assertFalse(app.tenure_floor.tenure_shortfall(after["players"]))

    def test_cross_role_swap_preserves_exact_career_multiset(self):
        from collections import Counter
        import app
        from generator import foreign_names
        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        no_db = patch.object(foreign_names, "imported_db_ready", return_value=False)
        no_db.start()
        self.addCleanup(no_db.stop)
        # 年齢構成の改修（PR #264）などで選手が入れ替わったので、同じ動きが起きる seed を選び直した
        m=app.load_master_data(); seed=20302551
        with patch.object(app,"adjust_team_tenure_source_mix"):
            before=app.generate_team(seed,master=m)
        after=app.generate_team(seed,master=m)
        pairs=[(p,q) for p,q in zip(before["players"],after["players"],strict=True) if p!=q]
        self.assertEqual({(p["role"],p["position"],p["npb_years"],q["npb_years"]) for p,q in pairs},
                         {("投手","先発",4,3),("野手","二塁手",3,4)})
        self.assertEqual(len(pairs),2)
        career=lambda p:(p["age"],p["npb_years"],p["entry_route"],p["player_class"])
        self.assertEqual(Counter(career(p) for p,q in pairs),Counter(career(q) for p,q in pairs))
        self.assertTrue(all(p["uniform_number"]==q["uniform_number"] and p["batting_throwing"]==q["batting_throwing"] for p,q in pairs))
        self.assertEqual(before["targets"],after["targets"])
        self.assertEqual(before["actual"],after["actual"])

    def test_declines_a_new_fielder_in_the_30_plus_age_band(self):
        import app
        from generator import foreign_names
        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        no_db = patch.object(foreign_names, "imported_db_ready", return_value=False)
        no_db.start()
        self.addCleanup(no_db.stop)
        # 前の seed（20308028）は、選手が入れ替わって候補が1つもなくなり、断ることを確かめられていなかった。候補があって、
        # 年齢の上限だけで断られる seed を選び、上限を外せば入れ替わることも確かめる
        m=app.load_master_data(); seed=20308002
        with patch.object(app,"adjust_team_tenure_source_mix"):
            before=app.generate_team(seed,master=m)
        after=app.generate_team(seed,master=m)
        self.assertEqual(before["players"],after["players"])
        native=app.adjust_team_native_career_pairs
        def without_age_limit(*args,**kwargs):
            kwargs.pop("max_new_fielder_age",None)
            return native(*args,**kwargs)
        with patch.object(app,"adjust_team_native_career_pairs",side_effect=without_age_limit):
            unlimited=app.generate_team(seed,master=m)
        new=[q for p,q in zip(before["players"],unlimited["players"],strict=True) if p!=q and q["role"]=="野手"]
        self.assertTrue(any(q["age"]>=30 for q in new))
