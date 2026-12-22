from copy import deepcopy
import app
from generator import team_position_coverage_fit as fit


class Always:
    def random(self):
        return 0.0


def adjust(p):
    fit.adjust([p], make_sub_rng=lambda *a: Always(),
               ability_numeric_value=app.ability_numeric_value,
               special_constraint_violations=app.special_constraint_violations)


def player(main, field, subs, origin="domestic"):
    return dict(role="野手", position=main, roster_origin=origin, seed=1,
                batting_throwing="右投右打", abilities={"守備力": app.ability(field)},
                sub_positions=[{"position": pos, "aptitude": mark} for pos, mark in subs])


def test_weak_only_and_first_base_strength():
    p = player(fit.SS, 72, [(fit.B2,"◎"), (fit.B3,"○"), (fit.OF,"△"), (fit.B1,"◎")])
    adjust(p)
    assert p["sub_positions"] == [{"position":fit.B2,"aptitude":"◎"},
                                  {"position":fit.B3,"aptitude":"○"},
                                  {"position":fit.B1,"aptitude":"○"}]
    assert app.ability_numeric_value(p["abilities"],"守備力") == 72


def test_keep_single_and_foreign():
    for p in (player(fit.B2,50,[(fit.OF,"△")]),
              player(fit.SS,72,[(fit.B1,"◎"),(fit.OF,"△")],"foreign_import"),
              player(fit.SS,59,[(fit.B1,"◎")])):
        old=deepcopy(p)
        adjust(p)
        assert p==old


def test_seeded_team_preserves_unchanged_fields(monkeypatch):
    master=app.load_master_data()
    after=app.generate_team(21000101,master=master)
    monkeypatch.setattr(fit,"adjust",lambda *a,**k:None)
    before=app.generate_team(21000101,master=master)
    for a,b in zip(after["players"],before["players"],strict=True):
        assert {k:v for k,v in a.items() if k!="sub_positions"}=={k:v for k,v in b.items() if k!="sub_positions"}
        assert app.player_rating(a)==app.player_rating(b)
        if a!=b:
            assert a["role"]=="野手" and a["roster_origin"]=="domestic"
            assert not app.special_constraint_violations(a)
            assert all(s["aptitude"] in ("△","○","◎") for s in a["sub_positions"])
