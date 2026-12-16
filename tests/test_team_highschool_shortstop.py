import unittest

from generator.highschool_shortstop import candidate_pairs, pair_weight


def player(year, route, pos, hand="右投右打", apt=False):
    return {"role":"野手","nationality":"日本","roster_origin":"domestic",
            "npb_years":year,"position":pos,"entry_route":route,"batting_throwing":hand,"player_class":"一軍控え級",
            "sub_positions":[{"position":"遊撃手","aptitude":"○"}] if apt else []}


class HighschoolShortstopTest(unittest.TestCase):
    def test_only_right_throwing_year_two_hs_and_no_duplicate_fill(self):
        a=player(2,"高卒","外野手",apt=True)
        b=player(2,"高卒","二塁手",hand="左投左打")
        c=player(1,"高卒","三塁手")
        v=player(15,"大卒","遊撃手")
        self.assertEqual(candidate_pairs([a,b,c,v]), ([(a,v)],[]))
        self.assertEqual(candidate_pairs([a,b,c,v,player(2,"高卒","遊撃手")]), ([],[]))

    def test_preserves_only_non_hs_shortstop_within_year_two(self):
        p=player(2,"高卒","外野手")
        a=player(2,"大卒","遊撃手")
        b=player(2,"社会人","遊撃手")
        self.assertEqual(candidate_pairs([p,a]),([],[]))
        self.assertEqual(candidate_pairs([p,a,b]),([],[ (p,a), (p,b) ]))
        self.assertGreater(pair_weight((player(2,"高卒","外野手",apt=True),a)),pair_weight((p,a)))

    def test_native_year_two_highschool_card_keeps_shortstop_contract(self):
        import app
        m=app.load_master_data()
        t=app.build_team_profile(20285001)
        c=None
        for s in range(1,10):
            c=app.generate_player("野手","架空球団用",m,seed=s,team_profile=t,team_career=(2,"高卒"),
                                  team_fielder_slot=(19,"一軍控え級","遊撃手","右投右打"))
            if c is not None and c["position"]=="遊撃手":
                break
        self.assertIsNotNone(c)
        self.assertEqual((c["position"],c["age"],c["entry_route"],c["npb_years"]),("遊撃手",19,"高卒",2))
        self.assertTrue(c["batting_throwing"].startswith("右投"))
