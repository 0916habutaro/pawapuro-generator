import hashlib
import json
import sqlite3
from unittest.mock import patch

import app


REGRESSION_KEYS = [
    "seed", "role", "category", "name", "age", "entry_route", "pro_entry_age", "pro_years",
    "nationality", "birthplace", "position", "player_type", "player_class", "growth_type",
    "archetype", "position_style", "development_stage", "acquisition_role", "weakness_profile",
    "batting_throwing", "height", "weight", "abilities", "special_abilities", "breaking_balls",
    "sub_positions",
]
SEED_REGRESSION = {
    # 日本人の名前_改修指示.md で名前（REGRESSION_KEYS の name）だけ変わったため4件とも更新（name を除いたハッシュは改修前と一致）。
    # 架空球団用の投手は、球速の左右差・先発と救援の差の改修（投手球速左右差_改修指示.md）と、
    # 救援のコントロールの幅・左右差の改修（救援投手コントロール_改修指示.md）でコントロールが変わったため更新。
    # 先発のスタミナ・総変化量の仕上げ（投手の仕上げ_改修指示.md）でスタミナ・変化量が変わったため更新。
    # 架空球団用の野手は、打席ごとの能力（野手の打席の型_改修指示.md）で能力が変わったため更新。
    # 架空球団用の野手は、ポジション別の能力の型・弾道（野手のポジション別の型_改修指示.md、PR #115）で能力が変わったため更新。
    # 架空球団用の野手は、青特の型（青特の型_改修指示.md）で特殊能力が変わったため更新。
    # 架空球団用の野手は、走塁・盗塁・送球と走力・肩力の結びつき（野手の走力肩力ランク_改修指示.md）でランク特能が変わったため更新。
    # 架空球団用の野手は、年齢でランクを傾ける補正の β・γ（ランクの年齢の幅_改修指示.md）でランク特能（送球）だけ変わったため更新。
    # 架空球団用の投手・野手は、能力とランク特能の結びつき（能力とランク特能の結びつき_改修指示.md）でランク特能だけ変わったため更新。
    # 架空球団用の野手は、能力による特能の付け替え（能力と特能の結びつき_改修指示.md）で特殊能力だけ変わったため更新。
    # ドラフト候補用の投手・野手は、ランク特能の引き直し・能力による特能の付け替え（能力との結びつき_ドラフト_改修指示.md）で特能・ランク特能だけ変わったため更新。
    # 架空球団用の投手は、変化球の方向と球種を球速で引き直す改修（変化球の種類と球速_改修指示.md）で変化球だけ変わったため更新
    # （表を空にすると元の指紋を再現できることを確かめた）。
    # 変化球の数と変化量_改修指示.md（先発の球種の数・総変化量）で変化球だけ変わったため更新（新しい処理を止めると元の指紋に戻ることを確かめた）。
    # 年齢・年数・入団経路の偏り_2026-12-17.md（入団年齢の割合を実在に）で、架空球団用の野手は入団年齢（大卒22→23歳）・プロ年数が変わったため更新
    # （FICTIONAL_ENTRY_AGE_WEIGHTS を元に戻すと元の指紋に戻ることを確かめた）。
    # ドラフト候補の野手の能力を入団経路・ポジションに合わせる改修（PR #216）で、ドラフト候補用の野手は能力だけ変わったため更新。
    # 名を選ぶ乱数の種から、環境で末尾の1桁が変わる小数を外した（PR #269）ので、投手の2件は名前だけ変わったため更新。
    ("投手", "架空球団用", 246810): "221e21d4f71839940fc8a2503b4c08890d9475a28169d159956324ac3981d3ae",
    ("野手", "架空球団用", 246811): "68d4447cbda499a3a87a649f9c21651b56fdc5feb3e62114807f0c732171dba3",
    ("投手", "ドラフト候補用", 135790): "6a40cd0f643ae986daf2887e68c36c81eb8c65b898f5eb0307a28afe45112d7a",
    ("野手", "ドラフト候補用", 135791): "2d3f0f0af1fab74af4a1ab7356e3fe3ad73b6fbddd8d519228e553b2beb698ee",
}


def regression_hash(player: dict) -> str:
    payload = json.dumps(
        {key: player.get(key) for key in REGRESSION_KEYS},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def test_foreign_context_is_deterministic_and_valid():
    for role in ("投手", "野手"):
        first = app.generate_foreign_context(20260928, role)
        second = app.generate_foreign_context(20260928, role)
        assert first == second
        assert first["roster_origin"] == "foreign_import"
        assert first["foreign_route"] in app.FOREIGN_ROUTES
        assert first["nationality"] != "日本"
        assert first["npb_years"] >= 1


def test_foreign_category_always_uses_common_import_context():
    master = app.load_master_data()
    foreign_classes = {label for label, _ in app.PLAYER_CLASS_WEIGHTS["助っ人外国人用"]}
    for role in ("投手", "野手"):
        for seed in range(8):
            player = app.generate_player(role, "助っ人外国人用", master, seed=seed)
            assert player["roster_origin"] == "foreign_import"
            assert player["foreign_route"] in app.FOREIGN_ROUTES
            assert player["player_class"] in foreign_classes


def test_fictional_japanese_players_are_domestic_and_seed_regression_is_unchanged():
    master = app.load_master_data()
    for (role, category, seed), expected_hash in SEED_REGRESSION.items():
        player = app.generate_player(role, category, master, seed=seed)
        assert player["roster_origin"] == "domestic"
        assert player["foreign_route"] == ""
        assert regression_hash(player) == expected_hash


def test_fictional_foreign_national_can_use_domestic_route():
    master = app.load_master_data()
    assert app.determine_roster_origin("架空球団用", "台湾", 1) == "domestic"
    with patch.object(app, "choose_nationality", return_value="台湾"), patch.object(app, "generate_foreign_profile", return_value=None):
        player = app.generate_player("野手", "架空球団用", master, seed=1)
    assert player["nationality"] == "台湾"
    assert player["roster_origin"] == "domestic"
    assert player["foreign_route"] == ""


def test_fictional_import_keeps_display_category_and_uses_foreign_class():
    master = app.load_master_data()
    foreign_classes = {label for label, _ in app.PLAYER_CLASS_WEIGHTS["助っ人外国人用"]}
    with patch.object(app, "choose_nationality", return_value="アメリカ"), patch.object(app, "determine_roster_origin", return_value="foreign_import"):
        player = app.generate_player("投手", "架空球団用", master, seed=99)
    assert player["category"] == "架空球団用"
    assert player["roster_origin"] == "foreign_import"
    assert player["foreign_route"] in app.FOREIGN_ROUTES
    assert player["player_class"] in foreign_classes


def test_old_database_migrates_and_history_exposes_foreign_context(tmp_path, monkeypatch):
    db = tmp_path / "legacy.sqlite3"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE players (id INTEGER PRIMARY KEY, name TEXT NOT NULL DEFAULT '')")
        conn.execute("INSERT INTO players (id, name) VALUES (7, '旧選手')")
    monkeypatch.setattr(app, "DB_PATH", db)

    history = app.load_history()

    for column in ("roster_origin", "foreign_route", "npb_years", "npb_first_entry_year", "npb_stint_start_year", "is_returnee"):
        assert column in history.columns
    row = history.iloc[0]
    assert row["name"] == "旧選手"
    assert row["roster_origin"] == ""
    assert row["foreign_route"] == ""
    assert row["npb_years"] == 0


def test_foreign_context_sqlite_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "DB_PATH", tmp_path / "players.sqlite3")
    player = app.generate_player("野手", "助っ人外国人用", app.load_master_data(), seed=8080)

    app.save_players([player])
    restored = app.load_history().iloc[0]

    for key in ("roster_origin", "foreign_route", "npb_years", "npb_first_entry_year", "npb_stint_start_year"):
        assert restored[key] == player[key]
    assert bool(restored["is_returnee"]) == player["is_returnee"]


def test_generation_info_displays_foreign_route_and_tenure():
    # 加入区分・経由・NPB在籍はプロフィールから生成情報へ移した（C-2）
    html = app.render_generation_info_html({
        "name": "TEST PLAYER",
        "age": 30,
        "roster_origin": "foreign_import",
        "foreign_route": "north_america_pro",
        "npb_years": 2,
        "entry_route": "海外プロ経由",
        "pro_years": 2,
    })
    assert "加入区分" in html and "外国人補強" in html
    assert "経由" in html and "北米プロ" in html
    assert "NPB在籍" in html and "2年目" in html
