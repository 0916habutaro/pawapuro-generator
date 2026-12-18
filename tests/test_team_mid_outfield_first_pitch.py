"""C06 affects only one ordinary blue trait in eligible club outfielders."""
import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app  # noqa: E402


def player(**kw):
    base = dict(seed=314, category="架空球団用", role="野手", position="外野手", roster_origin="domestic",
                npb_years=5, pro_years=10, player_class="一軍控え級", batting_throwing="右投右打",
                special_abilities=["固め打ち", "選球眼"], abilities={"ミート": app.ability(54)},
                uniform_number="22", sub_positions=[{"position": "三塁手", "aptitude": "○"}])
    base.update(kw)
    return base


def rolled(value):
    class Roll:
        def random(self):
            return value
    return Roll()


class TeamMidOutfieldFirstPitchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.master = app.load_master_data()

    def run_hook(self, *players, roll=0):
        with patch.object(app, "make_sub_rng", return_value=rolled(roll)):
            app.adjust_team_mid_outfield_first_pitch(list(players), self.master)

    def test_eligible_only_adds_first_pitch_and_keeps_order(self):
        a = player()
        b = copy.deepcopy(a)
        b["special_abilities"].append("初球○")
        with patch.object(app, "make_sub_rng", return_value=rolled(0)) as rng:
            app.adjust_team_mid_outfield_first_pitch([a], self.master)
            rng.assert_called_once_with(a["seed"], "team_mid_outfield_first_pitch_v1")
        self.assertEqual(a, b)

    def test_scope_checks_npb_years_not_professional_years_or_subposition(self):
        eligible = [player(npb_years=y) for y in (4, 5, 6, 7)]
        excluded = [
            player(npb_years=y, pro_years=5) for y in (None, 0, 3, 8, "5")
        ] + [
            player(position="一塁手", sub_positions=[{"position": "外野手", "aptitude": "◎"}]),
            player(roster_origin="foreign_import"), player(category="ドラフト候補用"),
            player(category="助っ人外国人用"), player(role="投手"),
        ]
        frozen = copy.deepcopy(excluded)
        self.run_hook(*eligible, *excluded)
        self.assertTrue(all("初球○" in p["special_abilities"] for p in eligible))
        self.assertEqual(excluded, frozen)

    def test_preserves_max_count_and_existing_tag(self):
        at_cap = player(player_class="二軍級", special_abilities=["固め打ち","選球眼","粘り打ち","代打○","カット打ち"])
        present = player(special_abilities=["初球○", "固め打ち"])
        before = copy.deepcopy([at_cap, present])
        self.run_hook(at_cap, present)
        self.assertEqual([at_cap, present], before)

    def test_addition_uses_existing_conflict_check_without_replacement(self):
        a = player()
        b = copy.deepcopy(a)
        with patch.object(app, "FICTIONAL_SPECIAL_CONFLICTS", [("初球○", "固め打ち")]):
            self.run_hook(a)
        self.assertEqual(a, b)

    def test_rate_boundary_batting_side_and_unknown(self):
        right, left, switch, unknown = [player(batting_throwing=b) for b in ("右投右打", "右投左打", "右投両打", "")]
        self.run_hook(right, left, switch, unknown, roll=0.08)
        self.assertEqual(["初球○" in a["special_abilities"] for a in (right, left, switch, unknown)], [True, False, True, False])
        exact = player()
        self.run_hook(exact, roll=app.TEAM_MID_OUTFIELD_FIRST_PITCH_RATES["右"])
        self.assertNotIn("初球○", exact["special_abilities"])

    def test_public_roster_path_changes_only_this_trait(self):
        master = self.master
        with patch.object(app, "adjust_team_mid_outfield_first_pitch") as hook:
            before = app.generate_team(20320204, master=master)
            # 球団全体に1回。ほかは年数の上限で年数を移した選手だけに掛け直す1人ずつの呼び出し
            self.assertGreater(len(hook.call_args_list[0].args[0]), 1)
            self.assertTrue(all(len(call.args[0]) == 1 for call in hook.call_args_list[1:]))
        with patch.dict(app.TEAM_MID_OUTFIELD_FIRST_PITCH_RATES, {"右": 1., "左": 1., "両": 1.}):
            after = app.generate_team(20320204, master=master)
        changes = 0
        for a, b in zip(before.pop("players"), after.pop("players"), strict=True):
            sa, sb = a.pop("special_abilities"), b.pop("special_abilities")
            self.assertEqual(a, b)
            if sa != sb:
                changes += 1
                self.assertEqual(sb, sa+["初球○"])
                self.assertEqual((a["roster_origin"], a["position"]), ("domestic", "外野手"))
                self.assertTrue(4 <= a["npb_years"] <= 7)
        self.assertGreater(changes, 0)
        before.pop("elapsed_seconds")
        after.pop("elapsed_seconds")
        self.assertEqual(before, after)

    def test_individual_generation_does_not_invoke_cluster_hook(self):
        with patch.object(app, "adjust_team_mid_outfield_first_pitch") as hook:
            for model in ("架空球団用", "ドラフト候補用", "助っ人外国人用"):
                for seed in range(8):
                    app.generate_player("野手", model, self.master, seed)
            hook.assert_not_called()
