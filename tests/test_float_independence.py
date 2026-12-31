"""計算ライブラリの末尾の差（WindowsとLinuxなど）で、同じ seed の選手が変わらないこと。

random.gauss などが使う log・cos・sin・exp は、環境によって結果の末尾の1桁（1ulp）が違うことがある。以前は、日本人の名を選ぶ乱数の種に
乱数の状態（gauss が取り置いた小数を含む）をそのまま使っていて、この1桁の差で名前が丸ごと変わっていた。
ここでは、これらの関数の結果をわざと1ulp ずらして生成し、ずらさないときと1人も変わらないことを確かめる。
"""
from __future__ import annotations

import math
import random
import unittest
from unittest.mock import patch

import app
from generator import foreign_names

MATH_NAMES = ("exp", "log", "log2", "log10", "sin", "cos", "tan", "atan", "tanh", "erf", "erfc")


class Nudge:
    """結果の半分を、上下どちらかに1ulp ずらす。"""

    def __init__(self, seed: int) -> None:
        self.rng = random.Random(seed)
        self.moved = 0

    def wrap(self, function):
        def nudged(*args):
            value = function(*args)
            if not isinstance(value, float) or not math.isfinite(value) or self.rng.random() >= 0.5:
                return value
            self.moved += 1
            return math.nextafter(value, math.inf if self.rng.random() < 0.5 else -math.inf)

        return nudged


class FloatIndependenceTest(unittest.TestCase):
    def setUp(self):
        # 外国人名DBの有無で選手が変わらないように、DBなしに固定する
        no_db = patch.object(foreign_names, "imported_db_ready", return_value=False)
        no_db.start()
        self.addCleanup(no_db.stop)
        self.master = app.load_master_data()

    def nudged(self, make, seed):
        nudge = Nudge(seed)
        targets = [(math, name) for name in MATH_NAMES] + [(random, f"_{name}") for name in ("exp", "log", "cos", "sin")]
        patches = [patch.object(module, name, nudge.wrap(getattr(module, name))) for module, name in targets]
        for patcher in patches:
            patcher.start()
        try:
            return make(), nudge.moved
        finally:
            for patcher in patches:
                patcher.stop()

    def test_individual_players_do_not_change(self):
        for category in ("架空球団用", "ドラフト候補用", "助っ人外国人用"):
            for role in ("投手", "野手"):
                moved = 0
                for seed in range(1, 41):
                    def make():
                        return app.generate_player(role, category, self.master, seed=seed, used_names=set())

                    player, count = self.nudged(make, seed)
                    moved += count
                    self.assertEqual(player, make(), f"{category} {role} seed {seed}")
                self.assertGreater(moved, 0, "計算をずらせていない")

    def test_team_does_not_change(self):
        def make():
            team = app.generate_team(20261016, master=self.master)
            team.pop("elapsed_seconds")
            return team

        team, moved = self.nudged(make, 1)
        self.assertGreater(moved, 0, "計算をずらせていない")
        self.assertEqual(team, make())


if __name__ == "__main__":
    unittest.main()
