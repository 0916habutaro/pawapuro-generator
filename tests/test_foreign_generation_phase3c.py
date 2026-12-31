import hashlib
import json

import app
from generator import foreign_names
from scripts import validate_foreign_generation_phase2 as phase2


OBSERVED_COMPOSITIONS = {
    tuple(composition)
    for composition, _weight in app.FOREIGN_TEAM_IMPORT_COMPOSITION_WEIGHTS
}


def test_foreign_team_composition_is_deterministic_and_data_bounded():
    for seed in range(500):
        first = app.choose_foreign_team_composition(seed)
        second = app.choose_foreign_team_composition(seed)
        assert first == second
        assert (first["投手"], first["野手"]) in OBSERVED_COMPOSITIONS


def test_foreign_team_composition_matches_observed_count_ranges():
    for seed in range(500):
        composition = app.choose_foreign_team_composition(seed)
        total = composition["投手"] + composition["野手"]
        assert 4 <= total <= 8
        assert 2 <= composition["投手"] <= 6
        assert 1 <= composition["野手"] <= 4


def test_foreign_import_count_uses_roster_origin_not_nationality():
    players = [
        {"role": "投手", "nationality": "アメリカ", "roster_origin": "domestic"},
        {"role": "野手", "nationality": "日本", "roster_origin": "foreign_import"},
        {"role": "投手", "nationality": "ドミニカ共和国", "roster_origin": "foreign_import"},
    ]
    assert app.foreign_import_role_counts(players) == {"投手": 1, "野手": 1}


def test_generated_foreign_import_roster_follows_composition():
    seed = 202609290001
    players = app.generate_foreign_import_roster(seed, app.load_master_data())
    assert app.foreign_import_role_counts(players) == app.choose_foreign_team_composition(seed)
    assert all(player["roster_origin"] == "foreign_import" for player in players)


def test_returnee_year_invariants_and_rate_parameter():
    assert app.FOREIGN_RETURNEE_RATE == 0.035
    for role_index, role in enumerate(("投手", "野手")):
        for offset in range(1000):
            context = app.generate_foreign_context(202609290100 + role_index * 10_000_000 + offset, role)
            assert context["npb_first_entry_year"] <= context["npb_stint_start_year"]
            if context["is_returnee"]:
                assert context["npb_first_entry_year"] < context["npb_stint_start_year"]


def test_existing_foreign_import_seed_regression(monkeypatch):
    # 外国人名DBの有無で名前（と、その後の抽選）が変わるので、DBなしに固定する。値は、DBなしで #140 の時点から1コミットずつ作って、
    # 変わっていないことを確かめたもの（生成は変えていない）
    monkeypatch.setattr(foreign_names, "imported_db_ready", lambda *a, **k: False)
    expected = {
        # 外国人投手は実在準拠バランス（apply_foreign_pitcher_balance）で再調整した値。
        # 外国人の残り_改修指示.md で特能（対ランナー×など）の確率とランク特能の重みを変えたので更新した。
        # 外国人の要注意_改修指示.md でコントロールをスタミナに効かせる掛け目・先発のスタミナの散らばりを変えたので更新した
        # 能力との結びつき_外国人_改修指示.md でランク特能の重み・能力の傾き・能力による特能の付け替えを入れたので更新した（特能・ランク特能だけ変わった）
        ("投手", 2026092803): "34119285595d75213b8cc176ba8e59eaf25fcd9c2fb893201771efe73dd30ac2",
        # 外国人野手は実在準拠バランス（apply_foreign_fielder_balance）で再調整した値。
        # 外国人の残り_改修指示.md で年齢の重み・走力・打撃因子の掛け目を変えたので更新した。
        # 外国人の要注意_改修指示.md でパワーの形・守備力の掛け目・ポジション・打席・三塁手のサブポジ数を変えたので更新した
        # 能力との結びつき_外国人_改修指示.md でランク特能の重み・能力の傾き・能力による特能の付け替えを入れたので更新した（特能・ランク特能だけ変わった）
        ("野手", 2026092804): "fda2165795991a260596b3688a6c6c29ff2c52a37ce5a63e52f373fe89bfceb7",
    }
    master = app.load_master_data()
    for (role, seed), expected_hash in expected.items():
        player = app.generate_player(role, "助っ人外国人用", master, seed=seed)
        payload = json.dumps(
            {key: player.get(key) for key in phase2.REGRESSION_KEYS},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        assert hashlib.sha256(payload.encode("utf-8")).hexdigest() == expected_hash
