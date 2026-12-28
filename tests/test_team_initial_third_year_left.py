import unittest
from copy import deepcopy
from unittest.mock import patch

import app
from generator import foreign_names
from generator.tenure_floor import tenure_excess, tenure_shortfall
from generator.young_left_starter_slots import left_starter_slot_options


def starter(throw="右投右打", year=4, age=22, **kw):
    return {"role":"投手","position":"先発","batting_throwing":throw,"npb_years":year,"age":age,
            "nationality":"日本","roster_origin":"domestic","player_class":"若手素材型",**kw}


class InitialThirdYearLeftTests(unittest.TestCase):
    def setUp(self):
        self.card=starter()
        self.history=[starter(),starter(year=5,age=23)]+[starter(year=9,age=31) for _ in range(4)]

    def opts(self, card=None, history=None, remaining=4, total=15, allowed=None, gate=0.0):
        return left_starter_slot_options(
            self.card if card is None else card, self.history if history is None else history,
            remaining,total,app.team_tenure_routes,app.age_band_of,
            allowed if allowed is not None else lambda age,label: True,gate)

    def test_highschool_options_are_legal_in_current_age_band(self):
        self.assertEqual(self.opts(),[(20,(3,"高卒")),(21,(3,"高卒"))])
        self.assertEqual(self.opts(allowed=lambda age,label: age==21),[(21,(3,"高卒"))])
        self.assertEqual(self.opts(card=starter(age=24)),[(24,(3,"大卒")),(25,(3,"大卒"))])
        self.assertEqual(self.opts(card=starter(age=26)),[(26,(3,"社会人")),(27,(3,"社会人"))])
        self.assertFalse(self.opts(card=starter(age=26),gate=0.35))

    def test_requires_spare_handedness_depth_and_never_uses_other_roles_or_foreigners(self):
        self.assertFalse(self.opts(history=self.history[:5]))
        self.assertFalse(self.opts(history=self.history[1:]+[starter(year=8,age=29)]))
        self.assertFalse(self.opts(history=self.history+[starter(throw="左投左打",year=3,age=21)]))
        self.assertFalse(self.opts(remaining=2))
        self.assertFalse(self.opts(remaining=4,total=5))
        self.assertFalse(self.opts(card={**self.card,"position":"中継ぎ"}))
        self.assertFalse(self.opts(card={**self.card,"nationality":"米国","roster_origin":"foreign_import"}))
        self.assertFalse(self.opts(card={**self.card,"npb_years":8}))

    def test_does_not_add_to_two_young_left_starters_already_in_the_rotation(self):
        young=[starter(throw="左投左打",year=y,age=19+y-1) for y in (1,2)]
        self.assertTrue(self.opts(history=self.history+young[:1]))
        self.assertFalse(self.opts(history=self.history+young))
        self.assertFalse(self.opts(card=starter(age=24),gate=0.31))
        self.assertTrue(self.opts(card=starter(age=22),gate=0.60))

    def test_candidate_is_generated_as_starter_and_team_still_meets_targets(self):
        master=app.load_master_data()
        hits=[]
        real=app.draw_team_third_year_left_starter_slot
        def record(original,*args,**kw):
            new=real(original,*args,**kw)
            if new is not None:
                hits.append((deepcopy(original),deepcopy(new)))
            return new
        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        with (patch.object(foreign_names,"imported_db_ready",return_value=False),
              patch.object(app,"draw_team_third_year_left_starter_slot",side_effect=record)):
            team=app.generate_team(20300008,master=master)
        self.assertEqual(len(hits),1)
        p,q=hits[0]
        self.assertEqual(q["npb_years"],3)
        self.assertTrue(q["batting_throwing"].startswith("左投"))
        self.assertEqual(q["position"],"先発")
        self.assertEqual(app.age_band_of(p["age"]),app.age_band_of(q["age"]))
        for k in ("player_class","archetype"):
            self.assertEqual(p[k],q[k],k)
        natural=app.generate_player(
            "投手","架空球団用",master,seed=q["seed"],
            team_profile=app.build_team_profile(20300008),
            team_career=(q["npb_years"],q["entry_route"]),
        )
        for k in ("age","nationality","batting_throwing","npb_years","position","entry_route",
                  "player_class","archetype",*app.PITCHER_APTITUDE_KEYS):
            self.assertEqual(q[k],natural[k],k)
        ps=team["players"]
        self.assertFalse(tenure_shortfall(ps))
        self.assertFalse(tenure_excess(ps))
        self.assertTrue(all(team["actual"][k]==v for k,v in team["targets"].items()))
        for key in ("name","seed","uniform_number"):
            self.assertEqual(len({x[key] for x in ps}),len(ps))


    def test_initial_preference_does_not_break_later_tenure_rebuilds(self):
        master=app.load_master_data()
        for seed in (20327119,20327120,20328033,20328034):
            with self.subTest(seed=seed):
                team=app.generate_team(seed,master=master)
                self.assertTrue(all(team["actual"][k]==v for k,v in team["targets"].items()))
                self.assertFalse(tenure_shortfall(team["players"]))
                self.assertFalse(tenure_excess(team["players"]))
