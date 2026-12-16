import unittest
from generator.catcher_tenure import candidate_pairs,pair_weight


def player(year, position, age, cls="一軍控え級", hand="右投右打"):
    return {"role": "野手","nationality":"日本","roster_origin":"domestic","npb_years":year,
            "position":position,"age":age,"player_class":cls,"batting_throwing":hand}


class CatcherTenureTest(unittest.TestCase):
    def test_matches_only_eligible_positions_and_prefers_same_class(self):
        a=player(1,"捕手",23);b=player(2,"捕手",20)
        p=player(9,"外野手",28)
        others=[player(10,"投手",28),player(11,"遊撃手",30),player(9,"二塁手",29,hand="左投左打"),
                player(11,"三塁手",32,cls="スター級")]
        self.assertEqual(candidate_pairs([a,b,p,*others]),[(a,p),(a,others[-1]),(b,p),(b,others[-1])])
        self.assertGreater(pair_weight((a,p)),pair_weight((b,p)))
        self.assertGreater(pair_weight((a,p)),pair_weight((a,others[-1])))

    def test_keeps_a_young_catcher_and_avoids_adding_to_midcareer_depth(self):
        a=player(1,"捕手",23);b=player(2,"捕手",20);p=player(9,"二塁手",27)
        self.assertEqual(candidate_pairs([a,p]),[])
        self.assertEqual(candidate_pairs([a,b,p,player(8,"捕手",29),player(12,"捕手",31)]),[])
