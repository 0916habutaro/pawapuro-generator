import unittest
from unittest.mock import patch

import app
from generator import foreign_names
from generator.tenure_floor import tenure_shortfall


def card(year, *, route="大卒", shirt="15", position="二塁手"):
    return {"role": "野手", "position": position, "entry_route": route,
            "npb_years": year, "age": year + (22 if route == "大卒" or year == 7 else 23),
            "pro_entry_age": 23 if route == "大卒" or year == 7 else 24,
            "roster_origin": "domestic", "nationality": "日本", "uniform_number": shirt,
            "batting_throwing": "右投右打", "player_class": "一軍控え級",
            "archetype": "総合", "position_style": "標準", "name": str(year), "seed": year}


class SocietySameTenureSecondBaseTest(unittest.TestCase):
    def test_years_are_independent_and_adoption_preserves_year(self):
        players = [card(6), card(7)]
        proposals = [(i, p.copy(), card(p["npb_years"], route="社会人")) for i, p in enumerate(players)]
        app.finalize_team_same_tenure_society_second_base(players, proposals)
        self.assertEqual([(p["npb_years"],p["age"],p["entry_route"]) for p in players],
                         [(6,29,"社会人"),(7,29,"社会人")])

    def test_final_guards(self):
        players = [card(6, shirt="00"), card(7), card(7, route="社会人")]
        proposals = [(i, p.copy(), card(p["npb_years"], route="社会人")) for i,p in enumerate(players[:2])]
        app.finalize_team_same_tenure_society_second_base(players, proposals)
        self.assertEqual([p["entry_route"] for p in players], ["大卒","大卒","社会人"])
        players = [card(6), card(6, route="社会人"), card(7)]
        proposals = [(i, p.copy(), card(p["npb_years"], route="社会人")) for i,p in enumerate(players) if i != 1]
        app.finalize_team_same_tenure_society_second_base(players, proposals)
        self.assertEqual([p["entry_route"] for p in players], ["大卒","社会人","社会人"])

    def test_only_supported_initial_slots_reach_native_generation(self):
        p = card(6)
        with patch.object(app, "generate_player", return_value=card(6,route="社会人")) as draw, \
                patch.object(app, "team_class_weights_by_age", return_value={29:[("一軍控え級",1)]}), \
                patch.object(app, "team_tenure_routes", return_value=[("社会人",1)]), \
                patch.dict(app.TEAM_SOCIETY_2B_SAME_TENURE_RATES, {6:1.0}):
            for outsider in (card(5), card(8), card(6,position="三塁手"), card(6,route="社会人"),
                             {**p,"pro_entry_age":22}, {**p,"batting_throwing":"左投左打"}):
                self.assertIsNone(app.draw_team_same_tenure_society_second_base(outsider,None,None,1,set()))
            draw.assert_not_called()
            q=app.draw_team_same_tenure_society_second_base(p,None,None,1,set())
            self.assertEqual(q["npb_years"], p["npb_years"])
            self.assertEqual(draw.call_args.kwargs["team_career"],(6,"社会人"))
            self.assertEqual(draw.call_args.kwargs["team_fielder_slot"][0],29)

    def test_team_generation_keeps_all_tenures_and_other_slots(self):
        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        no_db = patch.object(foreign_names, "imported_db_ready", return_value=False)
        no_db.start()
        self.addCleanup(no_db.stop)
        master = app.load_master_data()
        # 年齢構成の改修（PR #264）などで選手が入れ替わったので、同じ動きが起きる seed を選び直した
        for seed, year in ((20291126, 6), (20291062, 7)):
            after = app.generate_team(seed, master=master)["players"]
            with patch.dict(app.TEAM_SOCIETY_2B_SAME_TENURE_RATES, {6:0.0,7:0.0}):
                before = app.generate_team(seed, master=master)["players"]
            self.assertEqual([p["npb_years"] for p in before], [p["npb_years"] for p in after])
            self.assertFalse(tenure_shortfall(after))
            diff = [(p,q) for p,q in zip(before,after,strict=True) if p != q]
            self.assertEqual(len(diff),1)
            a,b=diff[0]
            self.assertEqual((a["npb_years"],a["entry_route"],b["entry_route"]),(year,"大卒","社会人"))
            for k in ("position","name","seed","uniform_number","batting_throwing","roster_index"):
                self.assertEqual(a[k],b[k])
