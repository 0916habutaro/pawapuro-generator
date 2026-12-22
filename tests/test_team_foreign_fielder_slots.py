from types import SimpleNamespace

import app
from generator import team_foreign_fielder_slots as slots


def player(seed, position="遊撃手", role="野手", origin="foreign_import", archetype="バランス"):
    return {"seed": seed, "position": position, "role": role, "roster_origin": origin, "archetype": archetype}


def draw(seed, namespace):
    assert namespace == slots.NAMESPACE
    return SimpleNamespace(random=lambda: {10: .01, 20: .50, 30: .99}[seed])


def test_fill_at_most_one_only_when_foreign_first_base_is_empty():
    c = [player(10, origin="domestic"), player(30), player(20), player(10)]
    assert slots.candidate_index(c, first_base_target=2, make_sub_rng=draw) == 3
    assert slots.candidate_index(c, first_base_target=1, make_sub_rng=draw) is None
    c.append(player(40, position="一塁手"))
    assert slots.candidate_index(c, first_base_target=2, make_sub_rng=draw) is None


def test_does_not_force_a_move_when_no_eligible_player_wins():
    c = [player(30), player(20, archetype="俊足"), player(10, role="投手")]
    assert slots.candidate_index(c, first_base_target=3, make_sub_rng=draw) is None


def test_swap_is_late_preserves_pitcher_numbers_and_total_positions(monkeypatch):
    from collections import Counter
    from copy import deepcopy
    master = app.load_master_data()
    foreign = next(p for seed in range(101, 200) if
                   (p := app.generate_player("野手", "助っ人外国人用", master, seed=seed))["position"] == "遊撃手")
    domestic = deepcopy(foreign)
    domestic.update(seed=10, position="一塁手", roster_origin="domestic",
                    batting_throwing="右投右打", name="Domestic", uniform_number="4",
                    sub_positions=[{"position":"遊撃手","aptitude":"○"}], special_abilities=[])
    domestic["abilities"].update({k:app.ability(65) for k in ("走力","肩力","守備力","捕球")})
    unrelated = {**domestic, "seed": 20, "name":"Unrelated", "uniform_number":"14", "sub_positions":[]}
    pitcher = player(22, role="投手", position="先発")
    foreign["uniform_number"] = "31"
    data = [foreign, domestic, unrelated, pitcher]
    before = deepcopy(data)
    rng = app.make_sub_rng
    def force(seed, ns):
        return SimpleNamespace(random=lambda: 0.) if ns == slots.NAMESPACE else rng(seed, ns)
    monkeypatch.setattr(app, "make_sub_rng", force)
    app.adjust_team_foreign_fielder_slots(data, master)
    assert Counter(p["position"] for p in data) == Counter(p["position"] for p in before)
    assert [p["position"] for p in data[:2]] == ["一塁手", "遊撃手"]
    assert data[2:] == before[2:]
    assert data[1]["abilities"] == before[1]["abilities"]
    for before_p, after_p in zip(before, data, strict=True):
        for k in ("seed","name","age","npb_years","foreign_route","nationality","uniform_number"):
            assert before_p.get(k) == after_p.get(k)


def test_chain_requires_two_existing_strong_aptitudes():
    def d(seed, pos, sub, aptitude="○"):
        return {**player(seed, pos, origin="domestic"), "batting_throwing":"右投右打",
                "sub_positions":[{"position":sub,"aptitude":aptitude}], "abilities":{}}
    a=[d(1,"一塁手","三塁手"), d(2,"三塁手","遊撃手")]
    assert list(slots.plans(a, lambda *args: 70)) == [[(0,"三塁手"), (1,"遊撃手")]]
    a[1]["sub_positions"][0]["aptitude"] = "△"
    assert not list(slots.plans(a, lambda *args: 70))
