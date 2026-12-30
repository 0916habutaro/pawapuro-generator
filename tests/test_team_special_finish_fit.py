"""特能の仕上げ（洗い出し結果_2026-12-27_改修指示.md PR 7）のテスト。"""
import copy
import math
from collections import Counter

import pytest

import app
from generator import (
    team_ability_range_fit, team_entry_route_fit, team_pitcher_age_role_fit, team_special_finish_fit as fit, team_starter_rating_shape_fit,
)
from test_team_rookie_spread_fit import fielder as base_fielder, pitcher as base_pitcher

MASTER = app.load_master_data()
STAGES = (team_pitcher_age_role_fit, team_starter_rating_shape_fit, fit, team_entry_route_fit, team_ability_range_fit)
TABLE = app.load_fictional_ability_special_link()[fit.PART]
TARGETS = {role: set(names) for role, names in TABLE["特能"].items()}


def fielder(seed=1, specials=(), **extra):
    return base_fielder(seed, **{"age": 27, "npb_years": 5, "special_abilities": list(specials), **extra})


def pitcher(seed=1, specials=(), ranks=None, **extra):
    p = base_pitcher(seed, **{"age": 27, "npb_years": 5, "special_abilities": list(specials), "starter_aptitude": "◎",
                              "reliever_aptitude": "○", "closer_aptitude": "-", **extra})
    p["abilities"]["ranked_specials"] = dict(ranks or {})
    return p


def apply(players, link=app.fictional_ability_special_link, diagnostics=None):
    fit.adjust(
        players, MASTER, make_sub_rng=app.make_sub_rng, ability_special_link=link, ability_numeric_value=app.ability_numeric_value,
        special_count_bounds=app.special_count_bounds, is_countable_special=app.is_countable_special,
        is_special_allowed_for_player=app.is_special_allowed_for_player, aptitude_keys=app.PITCHER_APTITUDE_KEYS,
        special_rivals=app.fictional_special_rivals, conflicts=app.FICTIONAL_SPECIAL_CONFLICTS, diagnostics=diagnostics,
    )
    return players


def keep(_seed, _master, _player, specials, *_args, **_kwargs):
    """付け替えをしない（付け替えのほかの処理だけを見る）。"""
    return specials


def share(players, name):
    return sum(name in p["special_abilities"] for p in players) / len(players)


def test_table_matches_the_real_reference():
    base = app.load_fictional_ability_special_link()[app.FICTIONAL_ABILITY_SPECIAL_LINK_PART]
    assert TABLE["平均・SD"] == base["平均・SD"] and TABLE["除く割合"] == {"投手": 0.0, "野手": 0.0}
    assert {role: set(names) for role, names in TABLE["実在"].items()} == TARGETS
    assert sum(map(len, TARGETS.values())) == 12
    for names in TABLE["特能"].values():
        for name, entry in names.items():
            # b は重みの長さ
            assert entry["b"] == pytest.approx(math.sqrt(sum(w * w for w in entry["w"].values())), abs=0.02), name
            assert all(0 <= seg["p"] < 1 and seg["M"] > 0 and seg["rho"] == 0 for seg in entry["区分"].values())
    assert set(TABLE["特能"]["野手"]["レーザービーム"]["区分"]) == {"外野手"}


def test_specials_follow_the_abilities():
    """弾道・守備力の合う選手がインコースヒッターを持ち、合わない選手は持たなくなる。"""
    def group(trajectory, fielding, held):
        return [fielder(seed, ["インコースヒッター"] if held else [],
                        abilities={key: app.ability(50) for key in ("ミート", "パワー", "走力", "肩力", "捕球")}
                        | {"弾道": trajectory, "守備力": app.ability(fielding), "ranked_specials": {}}) for seed in range(600)]

    fit_new, unfit_new = apply(group(4, 25, False)), apply(group(1, 80, False))
    assert share(fit_new, "インコースヒッター") > 0.05 and share(unfit_new, "インコースヒッター") == 0
    fit_old, unfit_old = apply(group(4, 25, True)), apply(group(1, 80, True))
    assert share(fit_old, "インコースヒッター") == 1 and share(unfit_old, "インコースヒッター") < 0.6


def test_first_year_players_only_lose_specials():
    names = ["積極打法", *sorted(TARGETS["野手"] - {"粘り打ち", "アウトコースヒッター"})]
    empty, full = ([fielder(seed, specials, npb_years=1) for seed in range(300)] for specials in ([], names))
    assert all(p["special_abilities"] == [] for p in apply(empty))
    assert all(set(p["special_abilities"]) < set(names) or p["special_abilities"] == names for p in apply(full))
    assert share(full, "マルチ弾") < 0.9 and share(full, "積極打法") == 1
    assert any(p["special_abilities"] for p in apply([fielder(seed) for seed in range(300)]))


def test_pitcher_ranks_are_softened():
    players = [pitcher(seed, ranks={"ケガしにくさ": "ケガしにくさC", "クイック": "クイックF", "ノビ": "ノビC"}) for seed in range(2000)]
    apply(players, keep)
    ranks = [p["abilities"]["ranked_specials"] for p in players]
    injury, quick = (Counter(rank[group] for rank in ranks) for group in ("ケガしにくさ", "クイック"))
    assert set(injury) == {"ケガしにくさC", "ケガしにくさD"} and injury["ケガしにくさD"] / 2000 == pytest.approx(0.35, abs=0.04)
    assert set(quick) == {"クイックF", "クイックE"} and quick["クイックE"] / 2000 == pytest.approx(0.45, abs=0.04)
    assert {rank["ノビ"] for rank in ranks} == {"ノビC"}
    # ほかのランクと、野手・ランクのない投手は変えない
    others = [pitcher(seed, ranks={"ケガしにくさ": f"ケガしにくさ{a}", "クイック": f"クイック{b}"}) for seed in range(100) for a, b in ("BE", "DG", "AD")]
    others += [pitcher(seed) for seed in range(50)] + [fielder(seed, abilities={**fielder()["abilities"], "ranked_specials": {"ケガしにくさ": "ケガしにくさC"}}) for seed in range(50)]
    before = copy.deepcopy(others)
    assert apply(others, keep) == before


@pytest.mark.parametrize("pair", fit.NEVER_TOGETHER)
def test_pairs_that_never_coexist_are_separated(pair):
    players = [fielder(seed, ["積極打法", *pair]) for seed in range(1000)]
    apply(players, keep)
    assert all(len(p["special_abilities"]) == 2 and "積極打法" in p["special_abilities"] for p in players)
    assert share(players, pair[0]) == pytest.approx(0.5, abs=0.05)
    # 特能数の下限ちょうどなら外さない
    star = [fielder(1, ["積極打法", "慎重打法", *pair], player_class="スター級")]
    assert app.special_count_bounds("架空球団用", "スター級")[0] == 4
    assert len(apply(star, keep)[0]["special_abilities"]) == 4


def test_strikeouts_are_added_for_the_middle_years():
    def rate(**extra):
        contact = extra.pop("contact", 35)
        abilities = {**fielder()["abilities"], "ミート": app.ability(contact)}
        return share(apply([fielder(seed, extra.get("special_abilities", []), **{**extra, "abilities": abilities}) for seed in range(1500)], keep), "三振")

    assert rate(npb_years=7) == pytest.approx(0.25, abs=0.04) and rate(npb_years=12, contact=40) == pytest.approx(0.25, abs=0.04)
    assert rate(npb_years=6) == rate(npb_years=13) == rate(npb_years=9, contact=41) == 0
    # 同じグループの粘り打ちを持つ選手と、特能数の上限の選手には足さない
    assert rate(npb_years=9, special_abilities=["粘り打ち"]) == 0
    high = app.special_count_bounds("架空球団用", "一軍控え級")[1]
    assert rate(npb_years=9, special_abilities=[f"特能{i}" for i in range(high)]) == 0
    assert share(apply([pitcher(seed, npb_years=9) for seed in range(200)], keep), "三振") == 0


def test_link_gets_the_finish_part_and_position_rules():
    seen = []

    def link(seed, master, player, specials, allowed, abilities, *, part, namespace):
        seen.append((seed, part, namespace, allowed("レーザービーム"), allowed("緊急登板○")))
        assert abilities is player["abilities"] and master is MASTER
        return specials

    apply([fielder(3), fielder(4, position="一塁手"), pitcher(5), pitcher(6, reliever_aptitude="-")], link)
    assert [row[:3] for row in seen] == [(seed, fit.PART, fit.NAMESPACE) for seed in (3, 4, 5, 6)]
    assert fit.NAMESPACE != app.FICTIONAL_ABILITY_SPECIAL_LINK_NAMESPACE
    for (*_, laser, emergency), p in zip(seen, (("野手", "外野手", None), ("野手", "一塁手", None), ("投手", "先発", "○"), ("投手", "先発", "-"))):
        aptitudes = {"starter_aptitude": "◎", "reliever_aptitude": p[2], "closer_aptitude": "-"} if p[2] else None
        assert (laser, emergency) == tuple(app.is_special_allowed_for_player(name, p[0], p[1], None, aptitudes) for name in ("レーザービーム", "緊急登板○"))


@pytest.mark.parametrize("extra", [{"roster_origin": "foreign_import"}, {"nationality": "米国"}, {"category": "ドラフト候補用"}])
def test_scope(extra):
    players = [fielder(seed, ["プルヒッター", "流し打ち"], **extra) for seed in range(100)]
    players += [pitcher(seed, ["球持ち○"], {"クイック": "クイックF"}, **extra) for seed in range(100)]
    before = copy.deepcopy(players)
    assert apply(players) == before


def test_result_depends_only_on_the_player_seed():
    players = [make(seed, specials) for seed in range(60) for make, specials in ((fielder, ["マルチ弾", "エラー"]), (pitcher, ["球持ち○", "尻上がり"]))]
    alone = [apply([copy.deepcopy(p)])[0] for p in players]
    assert apply(copy.deepcopy(players)[::-1])[::-1] == alone


def test_generate_team_changes_only_the_target_specials(monkeypatch):
    """球団生成では、先発の上位のあと・社会人と独立の前に動き、日本人の対象の特能だけが変わる。"""
    called = []
    originals = {module: module.adjust for module in STAGES}

    def spy(module, run):
        def adjust(*args, **kwargs):
            called.append(module)
            if run:
                originals[module](*args, **kwargs)
        return adjust

    changed = 0
    for seed in range(1, 4):
        teams = {}
        for run in (True, False):
            called.clear()
            for module in STAGES:
                # 社会人・独立の処理は特能を見て動くので、前後とも止める
                monkeypatch.setattr(module, "adjust", spy(module, run if module is fit else module is not team_entry_route_fit))
            teams[run] = app.generate_team(seed, master=MASTER)
            assert tuple(called[-len(STAGES):]) == STAGES
        after, before = teams[True], teams[False]
        assert {k: v for k, v in after.items() if k not in ("players", "elapsed_seconds")} == {k: v for k, v in before.items() if k not in ("players", "elapsed_seconds")}
        for p, q in zip(after["players"], before["players"], strict=True):
            changed += p != q
            if not fit.eligible(q):
                assert p == q
                continue
            assert {k: v for k, v in p.items() if k not in ("special_abilities", "abilities")} == {k: v for k, v in q.items() if k not in ("special_abilities", "abilities")}
            assert {k: v for k, v in p["abilities"].items() if k != "ranked_specials"} == {k: v for k, v in q["abilities"].items() if k != "ranked_specials"}
            ranks, old = p["abilities"]["ranked_specials"], q["abilities"]["ranked_specials"]
            assert {k for k in ranks if ranks[k] != old.get(k)} <= ({group for group, *_ in fit.RANK_SOFTENS} if q["role"] == "投手" else set())
            movable = TARGETS[q["role"]] | ({"三振", *(name for pair in fit.NEVER_TOGETHER for name in pair)} if q["role"] == "野手" else set())
            assert set(p["special_abilities"]) ^ set(q["special_abilities"]) <= movable
            assert len(p["special_abilities"]) == len(set(p["special_abilities"])) and not app.special_constraint_violations(p)
            if q["npb_years"] == 1:
                assert set(p["special_abilities"]) <= set(q["special_abilities"])
    assert changed >= 15
