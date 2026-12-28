from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import app
from generator.young_right_pitcher_mix import relief_route_choices, relief_route_gap_choices
from test_team_young_right_pitcher_mix import card


class TestYoungReliefRoutes(TestCase):
    def setUp(self):
        self.player = card(1, 3, 21, "高卒")
        self.right = [card(2, 1, 22, "大卒"),card(3, 1, 23, "社会人")]
        self.fill = [card(i, 3, 20, "高卒", "先発", "左") for i in range(10,18)]
        self.ps = [self.player, *self.right, *self.fill]
        self.band = app.age_band_of
        self.legal = lambda age, y, label: [("大卒", 1.)] if (age,y)==(24,3) else []

    def test_keeps_pro_year_and_excludes_starters_closers_left_and_foreign(self):
        opts = relief_route_choices(self.ps,self.legal,self.band,lambda *a: True)
        self.assertEqual(len(opts),1)
        self.assertEqual(opts[0][0],(self.player,24,(3,"大卒")))
        for p in (dict(self.player, position="先発"),dict(self.player, position="抑え"),
                  dict(self.player, batting_throwing="左投左打"),dict(self.player, nationality="米国")):
            self.assertFalse(relief_route_choices([p,*self.ps[1:]],self.legal,self.band,lambda *a: True))

    def test_requires_age_and_class_room(self):
        for ps,allow in ((self.ps,False),(self.ps[:4],True),
                         ([*self.ps,card(21,3,24,"社会人"),card(22,3,25,"社会人")],True)):
            self.assertFalse(relief_route_choices(ps,self.legal,self.band,lambda *a:allow))

    def test_native_rebuild_changes_one_slot_and_updates_only_its_age_targets(self):
        ages = {"age_u22":10,"age_23_25":2}
        before=deepcopy(self.ps)
        draw=SimpleNamespace(random=lambda:0,choices=lambda a,**k:[next(iter(a))])
        with (patch.object(app,"team_tenure_routes",side_effect=self.legal),
              patch.object(app,"team_class_weights_by_age",return_value={24:[(self.player["player_class"],1.)]}),
              patch.object(app,"make_sub_rng",return_value=draw),
              patch.object(app,"redraw_team_native_slot",return_value=None) as rebuild,
              patch.object(app,"_apply_native_pitcher_slot_adjustments"),
              patch.object(app,"apply_linked_birthday")):
            app.adjust_team_young_right_relief_routes(self.ps,[],None,None,3,ages)
            self.assertEqual(self.ps,before)
            self.assertEqual(ages,{"age_u22":10,"age_23_25":2})
            rebuild.return_value={**self.player,"age":24,"entry_route":"大卒"}
            app.adjust_team_young_right_relief_routes(self.ps,[],None,None,3,ages)
        self.assertEqual(self.ps[1:],before[1:])
        self.assertEqual(self.player,{**before[0],"age":24,"entry_route":"大卒"})
        self.assertEqual(ages,{"age_u22":9,"age_23_25":3})


    def test_gap_keeps_same_year_and_only_uses_a_legal_scarce_route(self):
        hs = card(1, 2, 19, "高卒")
        ps = [hs, *self.right, *self.fill]
        def valid(age, year, _class):
            return [("独立・クラブ", 1.), ("社会人", 1.)] if age in (21, 26) else []
        opts = relief_route_gap_choices(ps, valid, self.band, lambda *a: True)
        self.assertEqual([opt for opt, _ in opts], [(hs, 21, (2, "独立・クラブ"))])
        self.assertFalse(relief_route_gap_choices(ps, valid, self.band, lambda *a: False))
        self.assertFalse(relief_route_gap_choices(
            [*ps, card(21, 1, 23, "独立・クラブ")], valid, self.band, lambda *a: True
        ))

    def test_gap_can_fill_an_empty_older_society_slice_without_changing_year(self):
        ps = [self.player, *self.right, *self.fill]
        def valid(age, year, _class):
            return [("社会人", 1.)] if (age, year) == (27, 3) else []
        opts = relief_route_gap_choices(ps, valid, self.band, lambda *a: True)
        self.assertEqual([opt for opt, _ in opts], [(self.player, 27, (3, "社会人"))])
        self.assertFalse(relief_route_gap_choices(
            [*ps, card(21, 2, 26, "大卒")], valid, self.band, lambda *a: True
        ))

    def test_additional_pass_is_only_a_fallback_and_can_preserve_age_targets(self):
        ages = {"age_u22": 10, "age_23_25": 2}
        draw = SimpleNamespace(random=lambda: 0, choices=lambda a, **k: [next(iter(a))])
        def legal(age, year, label):
            return [("独立・クラブ", 1.)] if (age, year) == (21, 3) else []
        with (patch.object(app, "team_tenure_routes", side_effect=legal),
              patch.object(app, "team_class_weights_by_age", return_value={21: [(self.player["player_class"], 1.)]}),
              patch.object(app, "make_sub_rng", return_value=draw),
              patch.object(app, "redraw_team_native_slot",
                           return_value={**self.player, "entry_route": "独立・クラブ"}) as rebuild,
              patch.object(app, "_apply_native_pitcher_slot_adjustments"),
              patch.object(app, "apply_linked_birthday")):
            app.adjust_team_young_right_relief_routes(self.ps, [], None, None, 3, ages)
        self.assertEqual(rebuild.call_count, 1)
        self.assertEqual(self.player["entry_route"], "独立・クラブ")
        self.assertEqual(self.player["npb_years"], 3)
        self.assertEqual(ages, {"age_u22": 10, "age_23_25": 2})


    def test_team_generation_adds_one_same_year_relief_career_and_no_other_changes(self):
        from generator import foreign_names, young_right_pitcher_mix
        from generator.tenure_floor import tenure_excess, tenure_shortfall

        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        pinned = patch.object(foreign_names, "imported_db_ready", return_value=False)
        pinned.start()
        self.addCleanup(pinned.stop)
        master = app.load_master_data()
        with patch.object(young_right_pitcher_mix, "relief_route_gap_choices", return_value=[]):
            before = app.generate_team(20323022, master=master)
        after = app.generate_team(20323022, master=master)
        changed = [(p, q) for p, q in zip(before["players"], after["players"], strict=True) if p != q]
        self.assertEqual(len(changed), 1)
        old, new = changed[0]
        self.assertEqual(old["entry_route"], "高卒")
        self.assertEqual(new["entry_route"], "社会人")
        self.assertEqual(new["position"], "中継ぎ")
        for key in ("npb_years", "position", "batting_throwing", "uniform_number",
                    "roster_index", "player_class", "archetype", *app.PITCHER_APTITUDE_KEYS):
            self.assertEqual(old[key], new[key], key)
        self.assertFalse(tenure_shortfall(after["players"]))
        self.assertFalse(tenure_excess(after["players"]))
        for key in ("name", "seed", "uniform_number"):
            self.assertEqual(len({p[key] for p in after["players"]}), len(after["players"]))
        self.assertTrue(all(after["actual"][k] == v for k, v in after["targets"].items()))
