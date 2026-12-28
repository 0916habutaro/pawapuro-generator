import unittest

from generator.college_second_base import candidate_pairs, can_cover_second


def player(year, route, pos, shirt="51", apt=None, hand="右投右打"):
    return {"role": "野手", "nationality": "日本", "roster_origin": "domestic",
            "npb_years": year, "entry_route": route, "position": pos,
            "uniform_number": shirt, "batting_throwing": hand, "player_class": "一軍控え級",
            "sub_positions": [] if apt is None else [{"position": "二塁手", "aptitude": apt}]}


class CollegeSecondBaseTest(unittest.TestCase):
    def test_only_college_third_baseman_with_proven_second_base_aptitude(self):
        third = player(8, "大卒", "三塁手", apt="○")
        dual = player(10, "大卒", "三塁手", apt="◎")
        donor = player(12, "高卒", "二塁手")
        outsiders = [player(9, "大卒", "三塁手"),
                     player(9, "大卒", "三塁手", apt="△"),
                     player(9, "大卒", "三塁手", apt="○", hand="左投左打"),
                     player(9, "大卒", "捕手", apt="○"),
                     player(9, "高卒", "三塁手", apt="○"),
                     player(6, "大卒", "三塁手", apt="○"),
                     player(10, "高卒", "二塁手"),
                     player(13, "大卒", "二塁手", shirt="00")]
        self.assertEqual(candidate_pairs([third, dual, donor, *outsiders]), [(donor, third), (donor, dual)])
        self.assertFalse(can_cover_second(outsiders[1]))
        self.assertEqual(candidate_pairs([third, donor, player(9, "大卒", "二塁手")]), [])

    def test_compatible_pair_keeps_both_jerseys_and_catcher_cards(self):
        import app
        from unittest.mock import patch
        from collections import Counter
        from generator import foreign_names

        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        pinned = patch.object(foreign_names, "imported_db_ready", return_value=False)
        pinned.start()
        self.addCleanup(pinned.stop)
        master = app.load_master_data()
        seed = 20301106  # Verified positive pair.
        # Isolate the original pair: the later mix has its own integration tests
        # and reacts to the result of this stage.
        with patch.object(app, "adjust_team_mid_position_mix"):
            after = app.generate_team(seed, master=master)["players"]
            with patch.object(app, "adjust_team_mid_college_second_base"):
                before = app.generate_team(seed, master=master)["players"]
        pairs = [(p, q) for p, q in zip(before, after) if p != q]
        self.assertEqual(len(before), len(after))
        self.assertEqual(len(pairs), 2)
        for a, b in pairs:
            for key in ("role", "position", "batting_throwing", "roster_index", "uniform_number"):
                self.assertEqual(a[key], b[key])
        career = lambda p: tuple(p[k] for k in ("age", "npb_years", "entry_route", "player_class"))
        self.assertEqual(Counter(map(career, before)), Counter(map(career, after)))
        a, b = next((p, q) for p, q in pairs if p["position"] == "二塁手")
        self.assertGreaterEqual(a["npb_years"], 11)
        self.assertIn(b["npb_years"], (8, 9, 10))
        self.assertEqual(b["entry_route"], "大卒")
        self.assertTrue(can_cover_second(next(p for p, q in pairs if p["position"] == "三塁手")))
        self.assertEqual([p for p in before if p["position"] == "捕手"],
                         [p for p in after if p["position"] == "捕手"])
