import unittest

from generator.highschool_shortstop import candidate_pairs, pair_weight, rookie_outfield_retry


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


class RookieHighschoolShortstopTest(unittest.TestCase):
    def test_only_rookie_hs_second_base_or_outfield_and_veteran_slot(self):
        of = player(1, "高卒", "外野手")
        sb = player(1, "高卒", "二塁手")
        tb = player(1, "高卒", "三塁手")
        left = player(1, "高卒", "外野手", hand="左投左打")
        college = player(1, "大卒", "外野手")
        sophomore = player(2, "高卒", "外野手")
        rookie_ss = player(1, "大卒", "遊撃手")
        recent_ss = player(10, "高卒", "遊撃手")
        veteran_ss = player(11, "高卒", "遊撃手")
        fielders = [of, sb, tb, left, college, sophomore, rookie_ss, recent_ss]
        self.assertEqual(candidate_pairs(fielders, year=1), ([], []))
        self.assertEqual(candidate_pairs(fielders + [veteran_ss], year=1),
                         ([(of, veteran_ss), (sb, veteran_ss)], []))
        self.assertEqual(candidate_pairs(fielders + [veteran_ss, player(1, "高卒", "遊撃手")], year=1),
                         ([], []))
        self.assertGreater(pair_weight((of, veteran_ss), year=1), pair_weight((sb, veteran_ss), year=1))

    def test_rookie_pass_preserves_positions_and_career_bundles(self):
        from collections import Counter
        from unittest.mock import patch
        import app
        from generator import foreign_names

        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        pinned = patch.object(foreign_names, "imported_db_ready", return_value=False)
        pinned.start()
        self.addCleanup(pinned.stop)
        master = app.load_master_data()
        native = app.adjust_team_highschool_shortstop

        def without_rookie(*args, year=2):
            if year == 2:
                native(*args)

        def career(p):
            return tuple(p[k] for k in ("age", "npb_years", "entry_route", "player_class"))

        changed = False
        for seed in range(20286009, 20286033):
            # Isolate the original pass; the later mix can respond to its result.
            with patch.object(app, "adjust_team_role_years_mix"):
                with patch.object(app, "adjust_team_highschool_shortstop", without_rookie):
                    before = app.generate_team(seed, master=master)["players"]
                after = app.generate_team(seed, master=master)["players"]
            if before == after:
                continue
            pairs = [(a, b) for a, b in zip(before, after) if a != b]
            self.assertEqual(len(before), len(after))
            self.assertEqual(len(pairs), 2)
            self.assertEqual(Counter(map(career, before)), Counter(map(career, after)))
            self.assertTrue(all(a["role"] == b["role"] == "野手" for a, b in pairs))
            self.assertEqual(Counter(a["age"] for a in before if a["role"] == "野手" and int(a["uniform_number"]) <= 10),
                             Counter(b["age"] for b in after if b["role"] == "野手" and int(b["uniform_number"]) <= 10))
            for a, b in pairs:
                for k in ("uniform_number", "position", "batting_throwing", "roster_index"):
                    self.assertEqual(a[k], b[k])
            a, b = next((a, b) for a, b in pairs if b["position"] == "遊撃手")
            self.assertGreaterEqual(a["npb_years"], 11)
            self.assertEqual((b["entry_route"], b["npb_years"]), ("高卒", 1))
            changed = True
            break
        self.assertTrue(changed)


    def test_rookie_retry_only_keeps_outfield_pairs_in_the_same_number_band(self):
        def numbered(pos, number):
            return {**player(1 if pos != "遊撃手" else 13, "高卒", pos), "uniform_number": number}

        pairs = [
            (numbered("外野手", "00"), numbered("遊撃手", "10")),
            (numbered("外野手", "11"), numbered("遊撃手", "10")),
            (numbered("二塁手", "51"), numbered("遊撃手", "14")),
            (numbered("外野手", "51"), numbered("遊撃手", "14")),
        ]
        self.assertEqual(rookie_outfield_retry(pairs), [pairs[0], pairs[3]])
