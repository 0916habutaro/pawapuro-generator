import copy
import pytest
import app
from generator import team_ability_range_fit as fit
from test_team_middle_catcher_blue_fit import card


def fielder(seed=1, **values):
    p = card(seed, c=40, pw=50, run=60, arm=65, fld=50, catch=45, traits=["エラー"])
    for key, value in values.items():
        p["abilities"][key] = app.ability(value)
    return p


def pitcher(seed=1, speed=148, stamina=60, **extra):
    p = dict(role="投手", position="先発", category="架空球団用", roster_origin="domestic", seed=seed, age=27,
             special_abilities=["四球"], uniform_number="18",
             abilities={"球速": f"{speed} km/h", "コントロール": app.ability(50), "スタミナ": app.ability(stamina),
                        # 投手の野手としての能力は対象にしない
                        "ミート": app.ability(8), "走力": app.ability(5), "守備力": app.ability(100),
                        "ranked_specials": {"ノビ": "ノビD"}})
    p.update(extra)
    return p


def apply(players, diagnostics=None):
    fit.adjust(players, make_sub_rng=app.make_sub_rng, ability_numeric_value=app.ability_numeric_value,
               ability=app.ability, set_pitcher_speed=app.set_pitcher_speed, diagnostics=diagnostics)


def value(p, key):
    return app.ability_numeric_value(p["abilities"], key)


# 折れ点・端は、指示書の表の値（端を移す先は最小・最大）
@pytest.mark.parametrize("key,before,after", [
    ("ミート", 22, 22), ("ミート", 4, 12), ("ミート", 0, 12), ("ミート", 13, 17), ("ミート", 100, 100),
    ("走力", 28, 28), ("走力", 10, 23), ("走力", 3, 23), ("走力", 94, 94), ("走力", 99, 97),
    ("肩力", 40, 40), ("肩力", 20, 36), ("肩力", 87, 87), ("肩力", 99, 95),
    ("守備力", 32, 32), ("守備力", 11, 24), ("守備力", 82, 82), ("守備力", 91, 86), ("守備力", 99, 90),
    ("捕球", 30, 30), ("捕球", 1, 17), ("捕球", 82, 82), ("捕球", 99, 91),
    ("パワー", 5, 5), ("パワー", 100, 100),
])
def test_fielder_ends(key, before, after):
    p = fielder(**{key: before})
    apply([p])
    assert p["abilities"][key] == app.ability(after)


@pytest.mark.parametrize("before,after", [(136, 136), (135, 136), (133, 135), (130, 134), (126, 133), (165, 165)])
def test_pitcher_speed(before, after):
    p = pitcher(speed=before)
    apply([p])
    assert p["abilities"]["球速"] == f"{after} km/h"


@pytest.mark.parametrize("before,after", [(20, 20), (84, 84), (92, 87), (99, 90)])
def test_pitcher_stamina(before, after):
    p = pitcher(stamina=before)
    apply([p])
    assert p["abilities"]["スタミナ"] == app.ability(after)


@pytest.mark.parametrize("role,key,low", [("野手", "走力", 95), ("野手", "肩力", 93), ("野手", "守備力", 88), ("野手", "捕球", 89), ("投手", "スタミナ", 88)])
def test_capped_values_are_spread(role, key, low):
    """100 で固まっている選手は、縮めた先でも1つの値に固まらない。"""
    make = fielder if role == "野手" else (lambda seed, **v: pitcher(seed, stamina=v["スタミナ"]))
    players = [make(seed, **{key: 100}) for seed in range(300)]
    apply(players)
    values = [value(p, key) for p in players]
    top = fit.HIGH_ENDS[role][key][2]
    assert min(values) == low and max(values) == top and len(set(values)) == top - low + 1


@pytest.mark.parametrize("role", ["野手", "投手"])
def test_order_is_kept(role):
    """100 を除き、縮めたあとも能力の大小は入れ替わらない。"""
    for key, end in [*fit.LOW_ENDS[role].items(), *fit.HIGH_ENDS[role].items()]:
        values = [fit.shrink(v, end) for v in range(101)]
        assert values == sorted(values)


def test_only_ends_change_and_deterministic():
    players = [fielder(ミート=5, 走力=100, 肩力=100, 守備力=12, 捕球=3), fielder(2), pitcher(3, speed=130, stamina=100), pitcher(4)]
    before = copy.deepcopy(players)
    again = copy.deepcopy(players)
    apply(players)
    apply(again)
    assert players == again
    assert players[1] == before[1] and players[3] == before[3]
    for p, q, keys in ((players[0], before[0], {"ミート", "走力", "肩力", "守備力", "捕球"}), (players[2], before[2], {"球速", "スタミナ"})):
        assert {k: v for k, v in p.items() if k != "abilities"} == {k: v for k, v in q.items() if k != "abilities"}
        assert {k for k in p["abilities"] if p["abilities"][k] != q["abilities"][k]} == keys


@pytest.mark.parametrize("extra", [{"roster_origin": "foreign_import"}, {"category": "ドラフト候補用"}, {"category": "助っ人外国人用"}])
def test_scope(extra):
    players = [fielder(ミート=5, 走力=100, 守備力=12), pitcher(3, speed=130, stamina=100)]
    for p in players:
        p.update(extra)
    before = copy.deepcopy(players)
    apply(players)
    assert players == before


def test_generate_team_runs_it_last(monkeypatch):
    """球団生成の最終段で、日本人の能力の値だけが動く（seed 1〜3）。"""
    master = app.load_master_data()
    adjust = fit.adjust
    for seed in range(1, 4):
        seen = {}

        def spy(players, **kwargs):
            seen["before"] = copy.deepcopy(players)
            adjust(players, **kwargs)
            seen["after"] = copy.deepcopy(players)

        monkeypatch.setattr(fit, "adjust", spy)
        result = app.generate_team(seed, master=master)
        # このあとに選手を動かす処理がない
        assert result["players"] == seen["after"]
        for p, q in zip(result["players"], seen["before"], strict=True):
            assert {k: v for k, v in p.items() if k != "abilities"} == {k: v for k, v in q.items() if k != "abilities"}
            allowed = {**fit.LOW_ENDS[p["role"]], **fit.HIGH_ENDS[p["role"]], **({"球速": 0} if p["role"] == "投手" else {})}
            changed = {k for k in p["abilities"] if p["abilities"][k] != q["abilities"][k]}
            assert changed <= set(allowed) and (not changed or p["roster_origin"] == "domestic")


def test_dev_roster_is_untouched(monkeypatch):
    called = []
    monkeypatch.setattr(fit, "adjust", lambda *a, **k: called.append(1))
    app.generate_team(1, roster_version="young_ss_v2")
    assert not called
