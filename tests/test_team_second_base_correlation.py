"""The C04 correction removes only the two direct 2B cross terms."""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app  # noqa: E402


def transformed(speed, fielding, *, pos="二塁手", age=27, enabled=True, rng=None):
    x = {k: app.ability(v) for k, v in zip(app.FICTIONAL_FIELDER_ABILITY_KEYS, (45, 53, speed, 60, fielding, 51))}
    return app.fictional_fielder_abilities(rng or random.Random(19), x, pos, age, "右投右打", team_second_base=enabled)


class TeamSecondBaseCorrelationTest(unittest.TestCase):
    def test_direct_cross_terms_are_removed_for_both_age_groups(self):
        for age in (19, 21, 22, 32):
            with self.subTest(age=age):
                self.assertEqual(transformed(63, 33, age=age)["走力"], transformed(63, 74, age=age)["走力"])
                self.assertEqual(transformed(43, 56, age=age)["守備力"], transformed(83, 56, age=age)["守備力"])
                self.assertNotEqual(transformed(63, 33, age=age, enabled=False)["走力"], transformed(63, 74, age=age, enabled=False)["走力"])
                self.assertNotEqual(transformed(43, 56, age=age, enabled=False)["守備力"], transformed(83, 56, age=age, enabled=False)["守備力"])

    def test_own_ability_is_still_monotonic_and_bounded(self):
        for age in (19, 27):
            for key, vals in (("走力", [(v, 55) for v in range(1, 101)]), ("守備力", [(55, v) for v in range(1, 101)])):
                out = [transformed(*v, age=age)[key]["value"] for v in vals]
                self.assertEqual(out, sorted(out))
                self.assertTrue(1 <= min(out) < max(out) <= 100)

    def test_other_positions_are_unchanged(self):
        for pos in ("捕手", "一塁手", "三塁手", "遊撃手", "外野手"):
            for age in (20, 29):
                self.assertEqual(transformed(62, 47, pos=pos, age=age), transformed(62, 47, pos=pos, age=age, enabled=False))

    def test_only_two_base_abilities_change_and_rng_is_unchanged(self):
        for age in (18, 21, 22, 26, 39):
            for speed, field in ((45, 52), (63, 45), (92, 85), (72, 61)):
                ra, rb = random.Random(1234), random.Random(1234)
                a, b = transformed(speed, field, age=age, enabled=False, rng=ra), transformed(speed, field, age=age, rng=rb)
                self.assertEqual(ra.getstate(), rb.getstate())
                self.assertEqual({k:v for k,v in a.items() if k not in {"走力", "守備力"}}, {k:v for k,v in b.items() if k not in {"走力", "守備力"}})

    def test_public_team_entry_preserves_identity_and_other_positions(self):
        from unittest.mock import patch
        from generator import foreign_names
        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        pinned = patch.object(foreign_names, "imported_db_ready", return_value=False)
        pinned.start()
        self.addCleanup(pinned.stop)
        master = app.load_master_data()
        base_transform = app.fictional_fielder_abilities

        def legacy(*args, **kwargs):
            kwargs["team_second_base"] = False
            return base_transform(*args, **kwargs)

        seed = 20310801
        with patch.object(app, "fictional_fielder_abilities", legacy):
            before = app.generate_team(seed, master=master)
        after = app.generate_team(seed, master=master)
        self.assertEqual(before["actual"], after["actual"])
        self.assertEqual([p["seed"] for p in before["players"]], [p["seed"] for p in after["players"]])
        changed = 0
        for a, b in zip(before["players"], after["players"]):
            for k in a.keys() | b.keys():
                if k in {"uniform_number", "special_abilities", "abilities"}:
                    continue
                self.assertEqual(a.get(k), b.get(k), k)
            if a["position"] != "二塁手" or a["roster_origin"] != "domestic":
                self.assertEqual(a["abilities"], b["abilities"])
                self.assertEqual(a["special_abilities"], b["special_abilities"])
            else:
                changed += a["abilities"] != b["abilities"]
        self.assertGreater(changed, 0)

    def test_single_player_is_unchanged(self):
        from unittest.mock import patch
        master = app.load_master_data()
        f = app.fictional_fielder_abilities
        traced = []
        def trace(*args, **kwargs):
            traced.append(kwargs.get("team_second_base", False))
            return f(*args, **kwargs)
        with patch.object(app, "fictional_fielder_abilities", trace):
            for seed in range(24):
                app.generate_player("野手", "架空球団用", master, seed=seed)
        self.assertTrue(traced)
        self.assertFalse(any(traced))
