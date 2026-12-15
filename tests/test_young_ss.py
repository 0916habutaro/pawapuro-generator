"""開発用の若手遊撃枠。既定の球団生成は変更しない。"""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402


def generated(**kwargs):
    team = app.generate_team(20271001, **kwargs)
    team.pop("elapsed_seconds")
    return team


class YoungShortstopTest(unittest.TestCase):
    def test_soft_targets(self):
        self.assertEqual({app.young_ss_target(s, 5, 6) for s in range(100)}, {0, 1, 2})
        self.assertEqual(app.young_ss_target(20271001, 5, 6), 2)
        self.assertEqual(app.young_ss_target(20271001, 1, 6), 1)
        self.assertEqual(app.young_ss_target(20271001, 5, 0), 0)
        self.assertEqual(app.young_ss_target(20271001, 0, 6), 0)
        with self.assertRaises(ValueError):
            generated(roster_version="unknown")

    def test_legacy_and_zero_goal(self):
        with patch.object(app, "young_ss_target", return_value=0) as target:
            legacy = generated()
            self.assertEqual(legacy, generated(roster_version="v1"))
            target.assert_not_called()
            trial = generated(roster_version="young_ss_v2")
            self.assertEqual(trial.pop("young_ss_goal_apr01"), 0)
            self.assertEqual(trial.pop("roster_version"), "young_ss_v2")
            self.assertEqual(trial, legacy)

    def test_trial_through_team_entrypoint(self):
        legacy = generated()
        trial = generated(roster_version="young_ss_v2")
        for key in ("targets", "class_targets", "type_targets"):
            self.assertEqual(trial[key], legacy[key])
        for key, count in legacy["targets"].items():
            self.assertEqual(trial["actual"][key], count, key)
        for team in (legacy, trial):
            self.assertFalse(team["warnings"])
        foreign_seeds = [[p["seed"] for p in team["players"] if p["roster_origin"] != "domestic"]
                         for team in (legacy, trial)]
        self.assertEqual(*foreign_seeds)
        self.assertEqual(trial["young_ss_goal_apr01"], 2)
        young = [sum(p["roster_origin"] == "domestic" and p["position"] == "遊撃手" and p["age"] <= 21
                     for p in team["players"]) for team in (legacy, trial)]
        self.assertEqual(young, [0, 2])

    def test_youth_preference_is_released_before_existing_relaxations(self):
        original = app.generate_player
        levels = []

        def block_youth(*args, **kwargs):
            options = getattr(kwargs.get("accept"), "keywords", {})
            if getattr(options.get("slot"), "group", None) == "遊撃手":
                levels.append((options["level"], options["prefer_young"]))
                if options["prefer_young"]:
                    return None
            return original(*args, **kwargs)

        with patch.object(app, "generate_player", block_youth):
            generated(roster_version="young_ss_v2")
        n = app.TEAM_ROSTER_DOMESTIC_MAX_ATTEMPTS
        self.assertEqual(levels[:n], [(0, True)] * n)
        self.assertEqual(levels[n], (0, False))
