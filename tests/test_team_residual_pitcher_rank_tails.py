from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import app
from test_team_pitcher_tenure_traits import card


class TestResidualPitcherRankTails(TestCase):
    def adjust(self, ps):
        with patch.object(app, "make_sub_rng") as rng:
            rng.return_value.random.return_value = 0.0
            app.adjust_team_residual_pitcher_rank_tails(ps)

    def test_quick_uses_one_step_and_leaves_other_ranks(self):
        a = card(1, 12, "中継ぎ", control=55, ranks={"クイック": "D", "ノビ": "B"})
        before = deepcopy(a)
        self.adjust([a])
        before["abilities"]["ranked_specials"]["クイック"] = "クイックC"
        self.assertEqual(a, before)

    def test_tenure_role_control_and_domestic_guards(self):
        ps = [card(1, 10, "中継ぎ", ranks={"クイック":"D"}),
              card(2, 16, "中継ぎ", ranks={"クイック":"D"}),
              card(3, 12, "中継ぎ", hand="左", ranks={"クイック":"D"}),
              card(4, 12, "中継ぎ", control=45, ranks={"クイック":"D"}),
              card(5, 12, "中継ぎ", ranks={"クイック":"E"}),
              card(6, 12, "中継ぎ", nationality="米国", ranks={"クイック":"D"}),
              card(7, 12, "先発", control=48, ranks={"回復":"D"})]
        old = deepcopy(ps)
        self.adjust(ps)
        self.assertEqual(ps, old)

    def test_recovery_runs_one_step_in_opposite_directions(self):
        ps=[card(1,12,ranks={"回復":"D"}),card(2,17,ranks={"回復":"C"}),
            card(3,18,ranks={"回復":"B"}),card(4,19,ranks={"回復":"A"})]
        self.adjust(ps)
        self.assertEqual([p["abilities"]["ranked_specials"]["回復"] for p in ps],
                         ["回復C","回復D","回復C","回復A"])
