import unittest
from unittest.mock import patch

from generator import mid_position_mix as mix


def fielder(year, pos, *, route="高卒", number="42", hand="右投右打", origin="domestic"):
    return {"position": pos, "uniform_number": number, "npb_years": year,
            "batting_throwing": hand, "role": "野手", "roster_origin": origin,
            "nationality": "日本" if origin == "domestic" else "米国", "entry_route": route}


class ThirdYearCatcherTest(unittest.TestCase):
    def test_requires_no_highschool_year_three_catcher_and_supports_both_donors(self):
        c = fielder(2, mix.CATCHER, route="大卒")
        outfield = fielder(3, mix.OUTFIELD)
        second = fielder(3, mix.SECOND)
        unaffected = [fielder(3, mix.CATCHER, route="社会人"),
                      fielder(4, mix.CATCHER), fielder(3, mix.THIRD)]
        opts = mix.third_year_catcher_pair_options([c,outfield,second,*unaffected])
        self.assertEqual([p for p,w in opts], [(c,outfield),(c,second)])
        self.assertGreater(opts[0][1],opts[1][1])
        self.assertFalse(mix.third_year_catcher_pair_options([c,outfield,fielder(3,mix.CATCHER)]))

    def test_excludes_wrong_route_tenure_throwing_jersey_and_imports(self):
        c = fielder(1,mix.CATCHER,route="大卒")
        bad = [fielder(3,mix.OUTFIELD,route="大卒"), fielder(4,mix.OUTFIELD),
               fielder(3,mix.OUTFIELD,number="09"), fielder(3,mix.OUTFIELD,hand="左投左打"),
               fielder(3,mix.OUTFIELD,origin="foreign_import"), fielder(3,mix.SHORT)]
        self.assertFalse(mix.third_year_catcher_pair_options([c,*bad]))
        self.assertFalse(mix.third_year_catcher_pair_options([fielder(3,mix.CATCHER,route="大卒"),fielder(3,mix.OUTFIELD)]))
        self.assertFalse(mix.third_year_catcher_pair_options([fielder(2,mix.CATCHER),fielder(3,mix.OUTFIELD)]))

    def test_opt_in_rule_uses_independent_half_rate_and_reapplies_arm_rule(self):
        import app

        domestic=[fielder(1,mix.CATCHER,route="大卒"),fielder(3,mix.OUTFIELD)]
        with patch.object(app,"adjust_team_native_career_pairs") as draw:
            app.adjust_team_third_year_catcher(domestic,[],None,None,42)
        self.assertEqual(draw.call_args.kwargs,{"rng_key":"team_third_year_catcher_pair",
                                               "rate":0.50,"apply_young_college_arm":True})
        self.assertEqual(draw.call_args.args[5],[(tuple(domestic),1.5)])

    def test_roster_generation_changes_only_the_two_selected_slots(self):
        from collections import Counter
        import app
        from generator import foreign_names

        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        no_db = patch.object(foreign_names, "imported_db_ready", return_value=False)
        no_db.start()
        self.addCleanup(no_db.stop)
        master=app.load_master_data()
        # 年齢構成の改修（PR #264）などで選手が入れ替わったので、同じ動きが起きる seed を選び直した
        for seed,year in ((20303297,1),(20291018,2)):
            # Isolate this stage; the subsequent age-balancing rule has its own integration test.
            with self.subTest(seed=seed), patch.object(app,"adjust_team_catcher_age_balance"):
                with patch.object(app,"adjust_team_third_year_catcher"):
                    before=app.generate_team(seed,master=master)
                after=app.generate_team(seed,master=master)
                pairs=[(p,q) for p,q in zip(before["players"],after["players"],strict=True) if p!=q]
                self.assertEqual(len(pairs),2)
                self.assertEqual({(p["position"],p["npb_years"],q["npb_years"]) for p,q in pairs},
                                 {(mix.CATCHER,year,3),(mix.OUTFIELD,3,year)})
                self.assertEqual(before["targets"],after["targets"])
                self.assertEqual(before["actual"],after["actual"])
                for p,q in pairs:
                    self.assertTrue(all(p[k]==q[k] for k in ("position","uniform_number","batting_throwing","roster_index")))
                    self.assertEqual(p["nationality"],"日本")
                    self.assertEqual(q["nationality"],"日本")
                career=lambda p:(p["age"],p["npb_years"],p["entry_route"],p["player_class"])
                self.assertEqual(Counter(career(p) for p,q in pairs), Counter(career(q) for p,q in pairs))
                high=next(q for p,q in pairs if q["position"]==mix.CATCHER)
                self.assertEqual((high["entry_route"],high["npb_years"]),("高卒",3))
                self.assertFalse(app.tenure_floor.tenure_shortfall(after["players"]))
