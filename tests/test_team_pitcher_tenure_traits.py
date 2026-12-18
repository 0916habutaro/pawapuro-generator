from collections import Counter
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import app


def card(seed, years, pos="先発", hand="右", speed=151, control=57, ranks=None, specials=(), **kw):
    return {
        "seed": seed, "role": "投手", "npb_years": years, "position": pos, "nationality": "日本",
        "roster_origin": "domestic", "category": "架空球団用", "player_class": "一軍主力級",
        "batting_throwing": hand + "投右打", "abilities": {"球速": speed, "コントロール": control,
        "スタミナ": 56, "ranked_specials": {k: k + v for k, v in (ranks or {}).items()}},
        "special_abilities": list(specials), **kw,
    }


class TestTeamPitcherTenureTraits(TestCase):
    def adjust(self, ps):
        class RNG:
            def random(self): return 0.0
            def choices(self, a, **kw): return a[:1]
        with patch.object(app, "make_sub_rng", return_value=RNG()):
            app.adjust_team_pitcher_tenure_traits(ps, 3)

    def test_rank_distribution_by_role_and_hand_stays_exact(self):
        a = card(1, 2, ranks={"ノビ": "D"})
        b = card(2, 12, ranks={"ノビ": "C", "回復": "D", "対ピンチ": "B"})
        c = card(3, 17, ranks={"回復": "C"})
        d = card(4, 6, "中継ぎ", ranks={"クイック": "C"})
        e = card(5, 12, "中継ぎ", ranks={"クイック": "D"})
        ps = [a,b,c,d,e]
        before = deepcopy(ps)
        def rank(p,k): return p["abilities"]["ranked_specials"][k]
        def signature(rows):
            return Counter((p["position"],p["batting_throwing"][0],k,v)
                           for p in rows for k,v in p["abilities"]["ranked_specials"].items())
        self.adjust(ps)
        self.assertEqual([rank(a,"ノビ"),rank(b,"ノビ"),rank(b,"回復"),rank(c,"回復"),rank(d,"クイック"),rank(e,"クイック")],
                         ["ノビC","ノビD","回復C","回復D","クイックD","クイックC"])
        self.assertEqual(signature(ps),signature(before))
        for p,q in zip(ps,before):
            self.assertEqual({k:v for k,v in p.items() if k!="abilities"},{k:v for k,v in q.items() if k!="abilities"})
            self.assertEqual({k:v for k,v in p["abilities"].items() if k!="ranked_specials"},
                             {k:v for k,v in q["abilities"].items() if k!="ranked_specials"})

    def test_rejects_different_hand_speed_and_weakness(self):
        a=card(1,1,speed=149,ranks={"ノビ":"D"})
        for b in (card(2,12,hand="左",ranks={"ノビ":"C"}),card(3,12,speed=157,ranks={"ノビ":"C"})):
            ps=[a,b]; before=deepcopy(ps); self.adjust(ps); self.assertEqual(ps,before)
        ps=[{**a,"weakness_profile":"球速不足"},card(4,12,ranks={"ノビ":"C"})]
        before=deepcopy(ps); self.adjust(ps); self.assertEqual(ps,before)

    def test_only_removes_escape_above_control_and_skill_floor(self):
        s=["逃げ球","球持ち○","根性"]
        a=card(1,11,"中継ぎ",specials=s)
        ps=[a,card(2,11,"中継ぎ",control=55,specials=s),card(3,11,"中継ぎ",nationality="米国",specials=s),
            card(4,11,"中継ぎ",specials=s[:2]),card(5,10,"中継ぎ",specials=s),card(6,12,"先発",specials=s)]
        before=deepcopy(ps)
        self.adjust(ps)
        self.assertEqual(a["special_abilities"],s[1:])
        self.assertEqual(ps[1:],before[1:])
