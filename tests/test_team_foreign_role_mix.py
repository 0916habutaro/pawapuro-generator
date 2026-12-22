import collections
import app
from generator import team as t, team_foreign_role_mix as mix


def test_reference_has_audited_totals():
    r=mix.reference_rows()
    assert len(r)==36
    assert len({(x[0],x[1]) for x in r})==36
    assert sum(x[2] for x in r)==131 and sum(x[3] for x in r)==84
    assert sum(x[4] for x in r)==62 and sum(x[5] for x in r)==69
    assert all(x[2]==x[4]+x[5] for x in r)


def test_foreign_target_change_does_not_change_team_template():
    for seed in range(300):
        a=t.build_team_targets(seed,foreign_mix_v2=False)
        b=t.build_team_targets(seed)
        assert a["foreign_targets"]==b["foreign_legacy_targets"]
        assert {k:v for k,v in a.items() if k!="foreign_targets"}=={k:v for k,v in b.items() if k!="foreign_targets"}


def test_starter_target_is_repeatable_and_bounded():
    for seed in range(100):
        for n in range(1,7):
            for k in range(n+1):
                v=mix.role_target(seed,n,k,t.make_sub_rng)
                assert 0<=v<=n
                assert v==mix.role_target(seed,n,k,t.make_sub_rng)


def test_new_roster_preserves_unchanged_slots_and_uses_coherent_roles():
    master=app.load_master_data()
    for seed in (20480101,20480103,20480104,20480108,20480111,20480120):
        target=t.build_team_targets(seed)
        baseline=app.generate_foreign_import_roster(seed,master,composition=target["foreign_legacy_targets"])
        used=set()
        actual=app.generate_team_foreign_roster(seed,master,used,target)
        assert app.foreign_import_role_counts(actual)==target["foreign_targets"]
        assert len(used)==len(actual)==len({p["name"] for p in actual})
        old={p["seed"]:p for p in baseline}
        for p in actual:
            assert p["roster_origin"]=="foreign_import"
            if p["seed"] in old:
                assert p==old[p["seed"]]
            if p["role"]=="投手":
                assert app.primary_pitcher_role(p)==p["position"]
                assert p["abilities"]["starter_aptitude"]==p["starter_aptitude"]
