import unittest
from unittest.mock import patch

from generator import mid_position_mix as mix


def fielder(year, pos, *, route="大卒", number="42", hand="右投右打", origin="domestic"):
    return {"position": pos, "uniform_number": number, "npb_years": year,
            "batting_throwing": hand, "role": "野手", "roster_origin": origin,
            "nationality": "日本" if origin == "domestic" else "米国", "entry_route": route}


class CatcherAgeBalanceTest(unittest.TestCase):
    def test_two_young_catchers_and_no_existing_destination_are_required(self):
        young = fielder(1, mix.CATCHER)
        keep = fielder(3, mix.CATCHER, route="高卒")
        peer = fielder(11, mix.OUTFIELD)
        self.assertFalse(mix.catcher_age_balance_pair_options([young,peer]))
        self.assertFalse(mix.catcher_age_balance_pair_options([young,keep,peer,fielder(11,mix.CATCHER)]))
        self.assertEqual([pair for pair,w in mix.catcher_age_balance_pair_options([young,keep,peer])],[(young,peer)])

    def test_permitted_sources_and_preservation_of_year12_and_highschool(self):
        y2,y3=fielder(2,mix.CATCHER),fielder(3,mix.CATCHER)
        of11,b11,b13=fielder(11,mix.OUTFIELD),fielder(11,mix.SECOND),fielder(13,mix.SECOND)
        banned=[fielder(3,mix.CATCHER,route="高卒"),fielder(12,mix.OUTFIELD),
                fielder(13,mix.OUTFIELD),fielder(11,mix.OUTFIELD,number="01"),
                fielder(11,mix.OUTFIELD,hand="左投左打"),
                fielder(13,mix.SECOND,origin="foreign_import"),fielder(13,mix.THIRD)]
        options=mix.catcher_age_balance_pair_options([y2,y3,of11,b11,b13,*banned])
        self.assertEqual([pair for pair,w in options],[(y2,of11),(y3,of11),(y2,b11),(y2,b13)])
        self.assertGreater(options[1][1],options[0][1])

    def test_gate_and_the_new_young_college_card_use_existing_generation_rules(self):
        import app

        y3,keep,peer=fielder(3,mix.CATCHER),fielder(3,mix.CATCHER,route="高卒"),fielder(11,mix.OUTFIELD)
        with patch.object(app,"adjust_team_native_career_pairs") as draw:
            app.adjust_team_catcher_age_balance([y3,keep,peer],[],None,None,42)
        self.assertEqual(draw.call_args.args[5],[((y3,peer),1.75)])
        self.assertEqual(draw.call_args.kwargs,{"rng_key":"team_catcher_age_balance_pair","rate":0.80,"apply_young_college_arm":True})

    def test_native_roster_keeps_catcher_count_and_reserves_young_depth(self):
        from collections import Counter
        import app
        from generator import foreign_names

        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        no_db = patch.object(foreign_names, "imported_db_ready", return_value=False)
        no_db.start()
        self.addCleanup(no_db.stop)
        m = app.load_master_data()
        # 年齢構成の改修（PR #264）などで選手が入れ替わったので、同じ動きが起きる seed を選び直した
        for seed,young_year,pos in ((20302071,1,mix.SECOND),(20304108,1,mix.OUTFIELD)):
            with self.subTest(seed=seed):
                with patch.object(app,"adjust_team_catcher_age_balance"):
                    before=app.generate_team(seed,master=m)
                after=app.generate_team(seed,master=m)
                changes=[(p,q) for p,q in zip(before["players"],after["players"],strict=True) if p!=q]
                self.assertEqual(len(changes),2)
                self.assertEqual({(p["position"],p["npb_years"],q["npb_years"]) for p,q in changes},
                                 {(mix.CATCHER,young_year,11),(pos,11,young_year)})
                self.assertEqual(before["targets"],after["targets"])
                self.assertEqual(before["actual"],after["actual"])
                for p,q in changes:
                    self.assertTrue(all(p[k]==q[k] for k in ("uniform_number","batting_throwing","roster_index","position")))
                career=lambda p:(p["age"],p["npb_years"],p["entry_route"],p["player_class"])
                self.assertEqual(Counter(career(p) for p,q in changes),Counter(career(q) for p,q in changes))
                self.assertTrue(any(p["position"]==mix.CATCHER and p["npb_years"]<=3
                                    and app.tenure_floor.is_counted(p) for p in after["players"]))
                self.assertFalse(app.tenure_floor.tenure_shortfall(after["players"]))
