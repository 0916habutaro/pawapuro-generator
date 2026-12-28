"""C01: fill only a legal second curve slot in young domestic left starters."""
import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app  # noqa: E402
from generator import foreign_names  # noqa: E402


def pitch(name, val=3, second=False):
    return app.make_breaking_ball(name, val, second, 2 if second else 1)


def mod(balls, **opts):
    values = dict(npb_years=2, position="先発", batting_throwing="左投左打", speed=148,
                  age=22, weakness_profile="", seed=298)
    return app.fictional_young_left_starter_second_pitch(balls, **(values | opts))


class YoungLeftSecondPitchTest(unittest.TestCase):
    def guaranteed(self, balls, **opts):
        with patch.object(app, "FICTIONAL_YOUNG_LEFT_STARTER_CURVE_CHANCE", 2.0):
            return mod(balls, **opts)

    def test_only_append_legal_second_curve_below_same_direction_primary(self):
        for first in ("カーブ", "スローカーブ", "スラーブ", "ドロップカーブ"):
            for val in (2, 3, 4):
                for seed in range(8):
                    for age in (18, 25):
                        with self.subTest(first=first, val=val, seed=seed, age=age):
                            p = [pitch(first, val), pitch("SFF")]
                            original = copy.deepcopy(p)
                            out = self.guaranteed(p, age=age, seed=seed)
                            self.assertEqual(p, original)
                            self.assertEqual(out[:2], p)
                            self.assertEqual(len(out), 3)
                            b = out[2]
                            self.assertNotIn(b["name"], {t["name"] for t in p})
                            self.assertTrue(b["is_second_pitch"])
                            self.assertEqual((b["direction_code"], b["slot"], b["kind"]), ("2", 2, "breaking"))
                            self.assertEqual(b["movement"], b["level"])
                            self.assertTrue(1 <= b["movement"] <= 2 and b["movement"] < p[0]["movement"])
                            self.assertTrue(app.is_pitch_allowed_for_generation("2", b["name"], "左投左打"))
                            self.assertTrue(app.BREAKING_BY_NAME[b["name"]]["second_pitch_allowed"])

    def test_1_and_3_are_included_without_chronological_age_gate(self):
        p = [pitch("カーブ"), pitch("フォーク")]
        for y in (1, 2, 3):
            self.assertEqual(len(self.guaranteed(p, npb_years=y, age=29)), 3)

    def test_other_years_roles_hands_and_weakness(self):
        p = [pitch("カーブ"), pitch("フォーク")]
        for k in (
            {"npb_years": 0}, {"npb_years": 4}, {"npb_years": None}, {"npb_years": "2"},
            {"position": "中継ぎ"}, {"position": "抑え"}, {"batting_throwing": "右投右打"},
            {"weakness_profile": "球種不足"},
        ):
            self.assertIs(self.guaranteed(p, **k), p)

    def test_primary_count_no_curve_and_existing_second_slots(self):
        a, b = pitch("カーブ"), pitch("フォーク")
        for vals in ([a], [a, b, pitch("スライダー")], [a, b, pitch("スラーブ", 1, True)],
                     [a, b, {"kind": "second_fastball", "name": "ツーシームファスト"}],
                     [pitch("カーブ", 1), b], [pitch("チェンジアップ"), pitch("カットボール")]):
            self.assertIs(self.guaranteed(vals), vals)

    def test_roll_namespace_candidate_uniqueness_and_disabled_position(self):
        p = [pitch("カーブ"), pitch("フォーク")]
        with patch.object(app, "make_sub_rng", wraps=app.make_sub_rng) as sub_rng:
            one = self.guaranteed(p, seed=19)
            sub_rng.assert_called_once_with(19, app.FICTIONAL_YOUNG_LEFT_STARTER_SECOND_NAMESPACE)
        self.assertEqual(one, self.guaranteed(p, seed=19))
        with patch.object(app, "PHASE4_SECONDARY_SLOTS_ENABLED", False):
            self.assertIs(self.guaranteed(p), p)

    def test_actual_team_changes_only_second_curve(self):
        md = app.load_master_data()
        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        pinned = patch.object(foreign_names, "imported_db_ready", return_value=False)
        pinned.start()
        self.addCleanup(pinned.stop)
        with patch.object(app, "adjust_team_young_left_starter_second_pitches"):
            before = app.generate_team(20330200, master=md)
        with patch.object(app, "FICTIONAL_YOUNG_LEFT_STARTER_CURVE_CHANCE", 2.0):
            after = app.generate_team(20330200, master=md)
        changed = 0
        for p, q in zip(before.pop("players"), after.pop("players"), strict=True):
            first, final = p.pop("breaking_balls"), q.pop("breaking_balls")
            self.assertEqual(p, q)
            if first != final:
                changed += 1
                self.assertEqual(final[:2], first)
                self.assertEqual((p["category"], p["role"], p["position"], p["roster_origin"]), ("架空球団用", "投手", "先発", "domestic"))
                self.assertTrue(p["batting_throwing"].startswith("左投") and 1 <= p["npb_years"] <= 3)
                self.assertEqual(final[-1]["direction_code"], "2")
        self.assertGreater(changed, 0)
        before.pop("elapsed_seconds")
        after.pop("elapsed_seconds")
        self.assertEqual(before, after)

    def test_individual_generator_does_not_call_the_team_hook(self):
        md = app.load_master_data()
        with patch.object(app, "adjust_team_young_left_starter_second_pitches") as hook:
            for model in ("架空球団用", "助っ人外国人用", "ドラフト候補用"):
                for seed in range(8):
                    app.generate_player("投手", model, md, seed)
            hook.assert_not_called()
