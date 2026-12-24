from copy import deepcopy
from types import SimpleNamespace
from collections import Counter

import app
from generator import team_foreign_origin_tenure_fit as fit


def card(seed, origin, yrs, role="野手", route=fit.NORTH, **kwargs):
    return dict(seed=seed, name=f"Name {seed}", nationality=origin, actual_nationality=origin,
                nationality_code="", name_group_id=0, name_group_name="", skin_color=2,
                name_generation_fallback=True, birthplace=origin, age=29, npb_years=yrs,
                is_returnee=False, role=role, foreign_route=route, roster_origin="foreign_import",
                player_class="主力期待級", uniform_number=str(seed),
                abilities={"ミート":app.ability(50)}, special_abilities=["三振"],
                breaking_balls=[], sub_positions=[]) | kwargs


def fake_identity(_rng, seed, country, names):
    return {k: v for k, v in card(seed, country, 1, name=f"New {seed}").items() if k in fit.IDENTITY}


def run(*cards, draw=fake_identity, random=0.0, include_additions=False):
    fit.adjust(cards, make_sub_rng=lambda *args: SimpleNamespace(random=lambda: random),
               draw_identity=draw, include_additions=include_additions)


def assert_only_bundle(old, new):
    assert {k for k in old if old[k] != new[k]} <= set(fit.BUNDLE)


def test_fielder_pair_preserves_complete_identity_and_role_counts():
    a=card(1,fit.CUBA,1,route=fit.CUBA_ROUTE)
    b=card(2,fit.US,3)
    before=deepcopy([a,b])
    run(a,b)
    assert a["nationality"]==fit.US and b["nationality"]==fit.CUBA
    assert a["foreign_route"]==fit.NORTH and b["foreign_route"]==fit.CUBA_ROUTE
    assert all(a[k]==before[1][k] and b[k]==before[0][k] for k in fit.BUNDLE)
    assert_only_bundle(before[0],a);assert_only_bundle(before[1],b)
    assert Counter(x["nationality"] for x in [a,b])==Counter(x["nationality"] for x in before)


def test_pitcher_panama_swap_stays_in_same_route():
    a=card(1,fit.PANAMA,1,"投手")
    b=card(2,fit.US,4,"投手")
    before=deepcopy([a,b])
    run(a,b)
    assert a["nationality"]==fit.US and b["nationality"]==fit.PANAMA
    assert a["foreign_route"]==b["foreign_route"]==fit.NORTH
    assert_only_bundle(before[0],a);assert_only_bundle(before[1],b)


def test_cuban_pitcher_newcomer_and_veteran_distinct():
    a=card(1,fit.CUBA,1,"投手",fit.CUBA_ROUTE)
    b=card(2,fit.US,2,"投手")
    c=card(3,fit.CUBA,2,"投手",fit.CUBA_ROUTE)
    before=deepcopy([a,b,c])
    run(a,b,c)
    assert a["nationality"]==fit.US and a["foreign_route"]==fit.NORTH
    assert [b,c]==before[1:]
    assert_only_bundle(before[0],a)


def test_experienced_fielder_uses_coherent_route_and_returnee():
    a=card(1,fit.US,1,is_returnee=True)
    before=deepcopy(a);run(a)
    assert a["nationality"]==fit.CUBA and a["foreign_route"]==fit.CUBA_ROUTE
    assert a["is_returnee"] and a["npb_years"]==1
    assert_only_bundle(before,a)


def test_preserve_rare_newcomer_and_untargeted_routes():
    a=card(1,fit.CUBA,1,route=fit.CUBA_ROUTE)
    b=card(2,fit.CUBA,1,route="latin_development")
    c=card(3,fit.CUBA,1,route=fit.CUBA_ROUTE,age=22,player_class="育成素材型")
    d=card(4,fit.CUBA,1,route=fit.CUBA_ROUTE,roster_origin="domestic")
    before=deepcopy([a,b,c,d]);run(a,b,c,d,random=.99)
    assert [a,b,c,d]==before
    run(b,c,d)
    assert [b,c,d]==before[1:]


def test_failed_or_partial_identity_never_changes_route():
    a=card(1,fit.CUBA,1,route=fit.CUBA_ROUTE)
    b=card(2,"ドミニカ共和国",2)
    before=deepcopy([a,b])
    run(a,b,draw=lambda *args:{"name":"Name 2","nationality":fit.US})
    assert [a,b]==before
    run(a,b,draw=lambda *args:None)
    assert [a,b]==before
    def collision(rng,seed,origin,names):
        return fake_identity(rng,seed,origin,names)|{"name":"Name 2"}
    run(a,b,draw=collision)
    assert [a,b]==before


def test_fallback_identity_has_consistent_name_and_origin(monkeypatch):
    monkeypatch.setattr(app,"generate_foreign_profile",lambda *args,**kw:None)
    master=app.load_master_data()
    a=card(101,fit.CUBA,1,route=fit.CUBA_ROUTE)
    run(a,draw=lambda _r,seed,origin,names:app.draw_team_foreign_origin_identity(
        app.make_sub_rng(seed,"origin_test"),seed,origin,names,master))
    assert a["nationality"]==fit.US
    assert app.classify_name_type(a["name"],master,fit.US)==fit.US
    assert app.classify_birthplace_type(a["birthplace"],master)==fit.US


def test_true_team_entrypoint_scope(monkeypatch):
    master=app.load_master_data()
    # Use fixed team seeds with foreign slots; at least one target must change.
    changed=0
    for seed in (1,2,3,4,5):
        candidate=app.generate_team(seed,master=master)["players"]
        with monkeypatch.context() as patch:
            patch.setattr(fit,"adjust",lambda *args,**kw:None)
            baseline=app.generate_team(seed,master=master)["players"]
        assert len(candidate)==len(baseline)
        assert len({p["name"] for p in candidate})==len(candidate)
        for a,b in zip(baseline,candidate,strict=True):
            if a!=b:
                assert a["roster_origin"]=="foreign_import"
                assert_only_bundle(a,b);changed+=1
    assert changed>0


def test_mexico_same_role_swap_preserves_counts():
    a=card(1,fit.MEXICO,1,"投手")
    b=card(2,fit.US,3,"投手")
    before=deepcopy([a,b])
    run(a,b,include_additions=True)
    assert (a["nationality"],b["nationality"])==(fit.US,fit.MEXICO)
    assert a["foreign_route"]==b["foreign_route"]==fit.NORTH
    assert_only_bundle(before[0],a);assert_only_bundle(before[1],b)


def test_newcomer_korea_identity_keeps_pro_league_route():
    a=card(1,fit.KOREA,1,"投手","korea_pro")
    b=card(2,fit.KOREA,3,"投手","korea_pro")
    c=card(3,fit.MEXICO,1,"投手","latin_development")
    before=deepcopy([a,b,c])
    run(a,b,c,include_additions=True)
    assert a["nationality"]==fit.US and a["foreign_route"]=="korea_pro"
    assert [b,c]==before[1:]
    assert_only_bundle(before[0],a)


def test_experienced_us_fielder_puerto_rico_and_colombia():
    a=card(1,fit.US,3)
    b=card(2,fit.US,4)
    run(a,random=.13,include_additions=True)
    run(b,random=.17,include_additions=True)
    assert a["nationality"]==fit.PUERTO_RICO
    assert b["nationality"]==fit.COLOMBIA
    assert a["foreign_route"]==b["foreign_route"]==fit.NORTH


def test_no_unconditional_country_elimination():
    a=card(1,fit.KOREA,1,"投手","korea_pro")
    b=card(2,fit.MEXICO,1,"投手",fit.NORTH,age=22,player_class="育成素材型")
    before=deepcopy([a,b])
    run(a,b,random=.95,include_additions=True)
    assert [a,b]==before


def test_additional_veteran_pitcher_retains_tenure():
    a=card(1,fit.US,1,"投手",is_returnee=True)
    run(a,random=.06,include_additions=True)
    assert a["nationality"]==fit.MEXICO and a["is_returnee"] and a["npb_years"]==1


def test_missing_reassignment_identity_is_atomic():
    a=card(1,fit.KOREA,1,"投手","korea_pro")
    before=deepcopy(a)
    run(a,include_additions=True,draw=lambda *args:None)
    assert a==before
