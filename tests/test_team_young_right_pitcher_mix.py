from collections import Counter
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import app
from generator.young_right_pitcher_mix import independent_choices, role_choices
from test_team_starter_year_followup import pitcher


def card(i, y, age, route, pos="中継ぎ", hand="右", **kw):
    return {**pitcher(i, y, age, route, pos, hand), "archetype": "総合", **kw}


class TestYoungRightPitcherMix(TestCase):
    def setUp(self):
        self.hs = card(1, 3, 21, "高卒")
        self.soc = card(2, 1, 25, "社会人", "先発")
        self.rng = SimpleNamespace(random=lambda: 0.0, choices=lambda a, **kw: [next(iter(a))])

    def test_society_exchange_targets_existing_gap_not_closer_or_other_hand(self):
        self.assertEqual(role_choices([self.hs,self.soc]), ([(self.hs,self.soc)], []))
        for p in (dict(self.hs, position="抑え"), dict(self.hs, batting_throwing="左投左打"),
                  dict(self.hs, nationality="米国")):
            self.assertEqual(role_choices([p,self.soc]), ([], []))
        self.assertEqual(role_choices([self.hs,self.soc,card(3,2,26,"社会人")]), ([], []))

    def test_adjacent_exchange_requires_depth_and_preserves_relief_floor(self):
        mids = [card(i, 4, 26, "大卒", "先発") for i in (10,11,12,13)]
        ys = [self.hs,card(3,1,19,"高卒"),card(4,2,23,"大卒"),card(5,2,26,"社会人")]
        self.assertEqual(len(role_choices(mids+ys)[1]),8)
        self.assertFalse(role_choices(mids+ys[:-1])[1])
        self.assertFalse(role_choices(mids[:-1]+ys)[1])

    def test_independent_only_legal_age_year_and_caps(self):
        hs2=card(3,3,20,"高卒")
        others=[card(i,3,22,"高卒","先発","左") for i in (4,5,6)]
        roster=[self.hs,hs2,*others]
        def route(age,year,label):
            return [("独立・クラブ",1)] if (age,year)==(21,2) else []
        self.assertEqual(independent_choices(roster,route), [((self.hs,(2,"独立・クラブ")),0.5)])
        self.assertFalse(independent_choices(roster[:-1],route))
        self.assertFalse(independent_choices(roster,route,excluded=(1,)))
        capped=[card(i,2,23,"大卒","先発","左") for i in range(21,29)]
        self.assertFalse(independent_choices(roster+capped,route))
        self.assertFalse(independent_choices(roster+[card(33,2,24,"独立・クラブ")],route))

    def test_pair_is_atomic_and_keeps_full_aptitude_and_career_multisets(self):
        ps=[self.hs,self.soc]
        sig=lambda cards:Counter((p["position"],p["archetype"],*[p[k] for k in app.PITCHER_APTITUDE_KEYS]) for p in cards)
        keep=("age","npb_years","entry_route","batting_throwing","player_class","roster_index","uniform_number")
        def mock_redraw(spec, master, profile, career, age, label, draw, names,seeds,**kw):
            return spec.copy()
        before=deepcopy(ps)
        with (patch.object(app,"make_sub_rng",return_value=self.rng),
              patch.object(app,"redraw_team_native_slot",side_effect=[self.hs.copy(),None]),
              patch.object(app,"_apply_native_pitcher_slot_adjustments")):
            app.adjust_team_young_right_pitchers(ps, [], None, None, 3)
        self.assertEqual(ps,before)
        with (patch.object(app,"make_sub_rng",return_value=self.rng),
              patch.object(app,"redraw_team_native_slot",side_effect=mock_redraw),
              patch.object(app,"_apply_native_pitcher_slot_adjustments")):
            app.adjust_team_young_right_pitchers(ps, [], None, None, 3)
        self.assertEqual((ps[0]["position"],ps[1]["position"]),("先発","中継ぎ"))
        self.assertEqual(sig(ps),sig(before))
        self.assertEqual([[p[k] for k in keep] for p in before],[[p[k] for k in keep] for p in ps])
