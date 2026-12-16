import unittest

from generator.corner_tenure import candidate_pairs, pair_weight


def fielder(year, position, aptitude=None, hand="右投右打"):
    return {"npb_years":year,"position":position,"role":"野手","roster_origin":"domestic",
            "nationality":"日本","batting_throwing":hand,"player_class":"一軍控え級",
            "sub_positions":[{"position":aptitude,"aptitude":"○"}] if aptitude else []}


class CornerTenureTest(unittest.TestCase):
    def test_young_candidate_requires_depth_missing_first_and_same_arm(self):
        mid=fielder(5,"一塁手","外野手")
        a=fielder(1,"外野手","一塁手")
        b=fielder(2,"外野手")
        c=fielder(3,"外野手",hand="左投左打")
        old=fielder(13,"外野手","一塁手")
        self.assertEqual(candidate_pairs([mid,a,b,old]),[])
        self.assertEqual(candidate_pairs([mid,a,b,c,old]),[(mid,a),(mid,b)])
        self.assertEqual(candidate_pairs([mid,a,b,c,old,fielder(3,"一塁手")]),[])
        self.assertEqual(candidate_pairs([mid,a,b,c],reciprocal_only=True),[(mid,a)])
        self.assertGreater(pair_weight((mid,a)),pair_weight((mid,b)))


class NativeSlotTest(unittest.TestCase):
    def test_slot_is_team_only_and_keeps_supplied_card_group(self):
        import app
        master = app.load_master_data()
        requested = (22,"一軍控え級","一塁手","右投右打")
        kwargs = {"team_career":(1,"大卒"),"team_fielder_slot":requested}
        with self.assertRaises(ValueError):
            app.generate_player("野手","架空球団用",master,seed=1,**kwargs)
        profile = app.build_team_profile(20283001)
        card = None
        for seed in (1,2,3,4,5):
            card = app.generate_player("野手","架空球団用",master,seed=seed,team_profile=profile,**kwargs)
            if card:
                break
        self.assertIsNotNone(card)
        self.assertEqual(tuple(card[k] for k in ("age","player_class","position","batting_throwing")),requested)
        self.assertEqual((card["npb_years"],card["entry_route"]),(1,"大卒"))
