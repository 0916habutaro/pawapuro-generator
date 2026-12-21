from collections import Counter
from copy import deepcopy
from types import SimpleNamespace

import pytest

import app
from generator import team_foreign_origin_mix as mix

IDENTITY = {
    "name", "nationality", "actual_nationality", "nationality_code", "name_group_id",
    "name_group_name", "skin_color", "name_generation_fallback", "birthplace",
}


def row(role, origin, seed=101, route=mix.ROUTE, roster_origin="foreign_import"):
    return dict(name=f"Existing {seed}", role=role, nationality=origin, actual_nationality=origin,
                foreign_route=route, roster_origin=roster_origin, seed=seed, age=27, npb_years=4,
                uniform_number="32", abilities={"球速": 153}, special_abilities=["奪三振"])


def apply(cards, draw, make_rng=app.make_sub_rng):
    mix.adjust(cards, base_weights=app.FOREIGN_ROUTE_NATIONALITY_WEIGHTS[mix.ROUTE],
               make_sub_rng=make_rng, draw_identity=draw)


def test_positive_weights_conserve_role_mix_and_taiwan():
    base = dict(app.FOREIGN_ROUTE_NATIONALITY_WEIGHTS[mix.ROUTE])
    for weights in mix.TARGET_WEIGHTS.values():
        assert sum(weights.values()) == sum(base.values()) == 100
        assert set(base) <= weights.keys()
        assert all(v > 0 for v in weights.values())
        assert weights["台湾"] == base["台湾"]


def test_only_eligible_origin_surplus_is_touched():
    cards = [row("投手", "台湾", 1), row("投手", "キューバ", 2, "cuba_domestic"),
             row("野手", "メキシコ", 3, roster_origin="domestic"), row("投手", "ベネズエラ", 4)]
    before = deepcopy(cards)
    apply(cards, lambda *args: pytest.fail("ineligible card"), lambda *args: pytest.fail("unexpected RNG"))
    assert cards == before


@pytest.mark.parametrize(("role", "source", "destination"), [
    ("投手", "キューバ", "パナマ"), ("野手", "メキシコ", "コロンビア"),
])
def test_switch_keeps_base_card_and_has_matching_identity(monkeypatch, role, source, destination):
    monkeypatch.setattr(app, "generate_foreign_profile", lambda *a, **kw: None)
    master = app.load_master_data()
    old = row(role, source)
    cards = [deepcopy(old)]
    rng = app.make_sub_rng(17, "testing")
    apply(cards, lambda random, seed, origin, names:
          app.draw_team_foreign_origin_identity(rng, seed, origin, names, master),
          lambda *args: SimpleNamespace(random=lambda: 0, choices=lambda *_args, **_kw: [destination]))
    changed = cards[0]
    assert {k: v for k, v in changed.items() if k not in IDENTITY} == {
        k: v for k, v in old.items() if k not in IDENTITY}
    assert changed["nationality"] == changed["actual_nationality"] == changed["birthplace"] == destination
    assert changed["name"] != old["name"]
    assert changed["name_generation_fallback"]
    assert app.classify_name_type(changed["name"], master, destination) == destination
    assert app.classify_birthplace_type(changed["birthplace"], master) == destination


def test_db_profile_keeps_exact_origin_and_metadata(monkeypatch):
    p = SimpleNamespace(name="Mario Castro", nationality="パナマ", actual_nationality="Panama",
                        nationality_code="PAN", name_group_id=13, name_group_name="Latin", skin_color=3)
    monkeypatch.setattr(app, "generate_foreign_profile", lambda *a, **kw: p)
    identity = app.draw_team_foreign_origin_identity(app.make_sub_rng(2, "testing"), 2, "パナマ", set(), app.load_master_data())
    assert identity["nationality"] == identity["birthplace"] == "パナマ"
    assert identity["actual_nationality"] == "Panama"
    assert identity["nationality_code"] == "PAN" and identity["name_group_id"] == 13
    assert not identity["name_generation_fallback"]


def test_missing_or_duplicate_identity_does_not_partially_update():
    cards = [row("投手", "キューバ", 1), row("野手", "メキシコ", 2)]
    before = deepcopy(cards)
    rng = SimpleNamespace(random=lambda: 0, choices=lambda options, **kw: [options[-1]])
    apply(cards, lambda rng, seed, country, names: {"name": "Existing 2"} if seed == 1 else None, lambda *args: rng)
    assert cards == before


def test_empirical_draw_is_nonquota_and_stays_close_to_target():
    base = app.FOREIGN_ROUTE_NATIONALITY_WEIGHTS[mix.ROUTE]
    for role in mix.TARGET_WEIGHTS:
        cards = []
        for i in range(15000):
            origin = app.weighted_choice(app.make_sub_rng(i, "test_baseline"), base)
            cards.append(row(role, origin, i))
        apply(cards, lambda rng, seed, country, names: {"name": f"New {seed}", "nationality": country})
        counts = Counter(p["nationality"] for p in cards)
        effective = dict(mix.TARGET_WEIGHTS[role])
        for (target_role, nation), (chance, destinations) in mix.ROLE_ORIGIN_ADJUSTMENTS.items():
            if target_role == role:
                shifted = effective[nation] * chance
                effective[nation] -= shifted
                for dest, weight in destinations:
                    effective[dest] = effective.get(dest, 0) + shifted * weight / sum(w for _, w in destinations)
        assert all(abs(counts[nation] * 100 / len(cards) - effective[nation]) < 1.6
                   for nation, weight in mix.TARGET_WEIGHTS[role].items())

@pytest.mark.parametrize("role,nation", [("投手", "韓国"), ("野手", "台湾")])
def test_followup_keeps_country_specific_routes_and_other_roles(role, nation):
    other_role = "野手" if role == "投手" else "投手"
    cards = [row(role, nation, 1), row(other_role, nation, 2),
             row(role, nation, 3, "korea_pro" if role == "投手" else "taiwan_pro"),
             row(role, nation, 4, roster_origin="domestic")]
    before = deepcopy(cards)
    rng = SimpleNamespace(random=lambda: 0, choices=lambda *_a, **_kw: ["アメリカ"])
    requests = []
    def draw(_rng, seed, country, _names):
        requests.append((seed, country))
        return {"name": "New name", "nationality": country, "actual_nationality": country}
    mix.adjust_role_origin(cards, make_sub_rng=lambda *args: rng, draw_identity=draw)
    assert requests == [(1, "アメリカ")]
    assert cards[1:] == before[1:]
    assert {k for k in cards[0] if cards[0][k] != before[0][k]} <= IDENTITY


def test_followup_probability_and_duplicate_guard():
    cards = [row("投手", "韓国", 1), row("野手", "台湾", 2)]
    before = deepcopy(cards)
    mix.adjust_role_origin(cards,
        make_sub_rng=lambda seed, namespace: SimpleNamespace(
            random=lambda: 0.90 if seed == 1 else 0, choices=lambda *_a, **_kw: ["アメリカ"]),
        draw_identity=lambda _rng, seed, *_args: {"name": "Existing 1", "nationality": "アメリカ"})
    assert cards == before


def test_puerto_rico_trial_produces_consistent_fallback_identity(monkeypatch):
    monkeypatch.setattr(app, "generate_foreign_profile", lambda *a, **kw: None)
    master = app.load_master_data()
    data = [row("野手", "台湾"), row("投手", "台湾", 102)]
    untouched = deepcopy(data[1])
    forced_rng = app.make_sub_rng(517, "puerto_rico_fallback")
    rng = SimpleNamespace(random=lambda: 0, choices=lambda origins, **kwargs: [origins[-1]])
    mix.adjust_role_origin(data, make_sub_rng=lambda *a: rng,
        draw_identity=lambda _rng, seed, country, names:
            app.draw_team_foreign_origin_identity(forced_rng, seed, country, names, master))
    fielder = data[0]
    assert fielder["name_generation_fallback"]
    assert fielder["nationality"] == fielder["actual_nationality"] == fielder["birthplace"] == "プエルトリコ"
    assert app.classify_name_type(fielder["name"], master, fielder["nationality"]) == "プエルトリコ"
    assert app.classify_birthplace_type(fielder["birthplace"], master) == "プエルトリコ"
    assert data[1] == untouched
