from collections import Counter
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import app
from generator.residual_pitcher_mix import middle_relief_companion_careers, middle_right_relief_careers, rotation_pairs
from test_team_starter_year_followup import pitcher


class TestResidualPitcherMix(TestCase):
    def setUp(self):
        self.mid = [pitcher(i, 4, 25, "大卒", "先発") for i in range(1, 5)]
        self.left = [pitcher(i, 2, 23, "大卒", throw="左") for i in range(5, 7)]
        self.rng = SimpleNamespace(random=lambda: 0, choices=lambda *a, **k: [0])

    def test_never_uses_only_young_left_reliever_or_closer(self):
        self.assertFalse(rotation_pairs(self.mid + self.left[:1]))
        self.assertTrue(rotation_pairs(self.mid + self.left))
        self.assertFalse(rotation_pairs(self.mid + self.left[:1]
                                        + [{**self.left[1], "position": "抑え", "nationality": "米国"}]))
        self.assertFalse(rotation_pairs(self.mid + [{**x, "position": "抑え"} for x in self.left]))

    def test_pair_rebuild_preserves_fixed_career_coordinates_and_aptitudes(self):
        players = self.mid + self.left
        before = [p.copy() for p in players]

        def redraw(spec, _master, _profile, career, age, label, *args, **kwargs):
            return {**spec, "npb_years": career[0], "entry_route": career[1], "age": age, "player_class": label}

        with (patch.object(app, "redraw_team_native_slot", side_effect=redraw),
              patch.object(app, "make_sub_rng", return_value=self.rng),
              patch.object(app, "_apply_native_pitcher_slot_adjustments")):
            app.adjust_team_residual_pitcher_mix(players, [], None, None, 17)
        fields = ("age", "npb_years", "entry_route", "batting_throwing", "uniform_number", "player_class")
        self.assertEqual([[p[k] for k in fields] for p in before], [[p[k] for k in fields] for p in players])
        signature = lambda rows: Counter((p["position"], *(p[k] for k in app.PITCHER_APTITUDE_KEYS)) for p in rows)
        self.assertEqual(signature(before), signature(players))
        self.assertEqual(sum(p["position"] == "先発" for p in self.left), 1)

    def test_native_redraw_is_atomic(self):
        players = self.mid + self.left
        before = [p.copy() for p in players]
        def redraw(spec, *a, **k):
            return spec.copy() if spec["position"] == "先発" else None
        with (patch.object(app, "redraw_team_native_slot", side_effect=redraw),
              patch.object(app, "make_sub_rng", return_value=self.rng)):
            app.adjust_team_residual_pitcher_mix(players, [], None, None, 17)
        self.assertEqual(players, before)

    def test_career_move_checks_floor_cap_and_protects_other_relief_band(self):
        donor = pitcher(1, 7, 25, "高卒")
        peers = [pitcher(i, 5, 26, "大卒") for i in range(2, 6)]
        extra = [pitcher(i, 7, 25, "高卒", pos="先発") for i in (10, 11)]
        cap = [pitcher(i, 8, 25, "高卒", pos="先発") for i in range(20, 26)]
        route = lambda age, years, label: [("高卒", 1)] if (age, years) == (25, 8) else []
        combined = [donor] + peers + extra
        self.assertEqual(middle_right_relief_careers(combined, route), [((donor, 8, "高卒"), 1.7)])
        self.assertFalse(middle_right_relief_careers(combined + cap, route))
        self.assertFalse(middle_right_relief_careers([donor] + peers, route))
        self.assertFalse(middle_right_relief_careers([donor] + peers[:-1] + extra, route))
        self.assertFalse(middle_right_relief_careers(combined, route, excluded=(donor["roster_index"],)))


    def test_companion_option_is_legal_and_never_breaks_counts(self):
        donor = pitcher(1, 5, 26, "大卒", "先発")
        peers = [pitcher(i, 5, 26, "大卒") for i in range(2, 5)]
        route = lambda age, years, label: [("高卒", 1)] if (age, years) == (26, 8) else []
        self.assertEqual(middle_relief_companion_careers([donor]+peers, donor, route),
                         [((8, "高卒"), 1/3)])
        self.assertFalse(middle_relief_companion_careers([donor]+peers[:2], donor, route))
        cap = [pitcher(i, 8, 26, "高卒", "先発") for i in range(20, 26)]
        self.assertFalse(middle_relief_companion_careers([donor]+peers+cap, donor, route))

    def test_companion_targets_only_surplus_and_keeps_closer_and_relief_depth(self):
        from generator.residual_pitcher_mix import overfull_right_rotation_companions

        # A legal age-26 move from year 5 to year 8. All other peers stay in
        # their original years, including the closer.
        donor = pitcher(11, 5, 26, "大卒", "先発")
        mids = [*self.mid[:3], donor]
        floor = [pitcher(i, 5, 26, "大卒") for i in (40, 41, 42)]
        young = [pitcher(i, 2, 20, "高卒") for i in (51, 52)]
        closer = pitcher(53, 3, 21, "高卒", "抑え")
        options = lambda cards, excluded=(): overfull_right_rotation_companions(
            cards, lambda age, y, label: [("高卒", 1)] if (age, y) == (26, 8) else [], excluded,
        )
        roster = [*mids, *floor, *young, closer]
        self.assertEqual([x[0] for x in options(roster)],
                         [(p, donor, (8, "高卒")) for p in young])
        self.assertFalse(options(roster, (donor["roster_index"],)))
        self.assertFalse(options(roster[:-1]))  # leave at least two young right relievers
        self.assertFalse(options([*mids[1:], *floor, *young, closer]))  # leave middle starter depth
        self.assertFalse(options([*mids, *floor[:-1], *young, closer]))  # year 5 floor
        self.assertFalse(options([*roster, *[pitcher(i, 9, 27, "高卒") for i in (61, 62, 63)]]))
