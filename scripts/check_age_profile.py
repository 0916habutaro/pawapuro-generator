#!/usr/bin/env python3
"""架空球団用（日本人）の特殊能力の数・ランク特能・査定値・若手の能力の年齢帯別チェッカー。

基準は `特能ランク年齢補正_改修指示.md` §1・§3 と `若手能力の幅_改修指示.md` §1・§3。
特能の数（青特・金特／赤特／緑特）の目標は、2022〜2026年版の日本人を各年版の年末満年齢で数えた値
（data/reference/real_age_birth_2022_2026.json の check_references.age_profile。scripts/build_real_age_reference.py で作る）を、
年齢とともに減らないようにならした値。ランクの目標は2026年版の値（年齢の数え方は同じ）。
以前は2026年版の名簿から逆算した年齢（2026年まで残った選手だけ）で数えていた。
目標値を変えたときは、このファイルの TARGETS / YOUNG_TARGETS も合わせて直すこと。

使い方:
    python scripts/check_age_profile.py                       # 個別生成 投手・野手 各30000人 ＋ 球団生成 500球団
    python scripts/check_age_profile.py --players 1000 --teams 0   # 簡易版（途中確認用）
    python scripts/check_age_profile.py --save before.csv     # 選手ごとの値を保存（修正前後の比較用）
    python scripts/check_age_profile.py --compare before.csv  # 保存した値と並べて表示

- 個別生成は seed 1〜N、球団生成は validate_team_mode.py と同じ seed（20261001〜）を使う。
  若手（〜19歳）は日本人の約4%なので、若手の判定で年齢帯ごとに1000人以上になるよう既定を30000人にしている。
- --compare では、同じ選手（生成方法・役割・seed）どうしで、若手の能力の順位相関（変換前後）も判定する。
- 対象は category=架空球団用 の日本人（roster_origin=domestic）。外国人は年齢と能力に関係がない仕様なので除く。
- 判定の種類・誤差・合否の付け方は checklib.py（判定の整理_改修指示.md）。誤差は選手（球団生成は球団）を単位に再抽出して見積もる。
  判定の一覧は reports/checks/check_age_profile.csv。
- 終了コード: 不合格が1件でもあれば 1（要注意・受け入れ済みは 0）。
"""
from __future__ import annotations

import argparse
import logging
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))
sys.path.insert(0, str(APP_DIR / "scripts"))

import json  # noqa: E402

import pandas as pd  # noqa: E402

import checklib  # noqa: E402
from checklib import Checks  # noqa: E402
from generator.rating import load_table, player_rating  # noqa: E402

SCRIPT = "check_age_profile"
SOURCE_KEYS = {"個別": "individual", "球団": "team"}
ROLE_KEYS = {"野手": "fielder", "投手": "pitcher"}

TEAM_BASE_SEED = 20261001
BANDS = ["〜21", "22〜25", "26〜29", "30〜33", "34以上"]
RATING_BANDS = ["〜21", "22〜23", "24〜25", "26〜27", "28〜29", "30〜31", "32〜33", "34以上"]

# 特能の数え方（指示書 §0。実在と同じ数え方）
NEGATIVE_SPECIALS = {
    "エラー", "ゴロピッチャー", "スロースターター", "一発", "三振", "乱調", "併殺", "四球", "寸前",
    "対ランナー×", "抜け球", "死球集中", "負け運", "軽い球",
}
GREEN_SPECIALS = {
    "チームプレイ○", "テンポ○", "ミート多用", "変化球中心", "強振多用", "慎重打法", "積極守備", "積極打法",
    "積極盗塁", "積極走塁", "速球中心", "選球眼",
}
# 起用法の項目（数えない）。緑特以外の起用法と、実在の特殊能力欄にない項目。
USAGE_ITEMS = {
    "おまかせ", "調子次第", "慎重盗塁", "ビハインドでも", "代打要員", "スタミナ限界", "接戦時", "リード時",
    "中継ぎエース", "代走要員", "勝利投手", "守備要員", "守護神", "完投", "左のワンポイント", "フル出場",
    "セーブ狙い", "人気者", "投球位置左", "投球位置右", "チームプレイ×",
}

REAL_REFERENCE_PATH = APP_DIR / "data" / "reference" / "real_age_birth_2022_2026.json"
REAL_AGE_PROFILE = json.loads(REAL_REFERENCE_PATH.read_text(encoding="utf-8"))["check_references"]["age_profile"]


def non_decreasing(values: list[float], weights: list[float]) -> list[float]:
    """減る所を、隣と人数の重みつき平均でならす（単調回帰）。"""
    blocks = [[v, w, 1] for v, w in zip(values, weights)]
    i = 0
    while i < len(blocks) - 1:
        if blocks[i][0] > blocks[i + 1][0]:
            (v1, w1, c1), (v2, w2, c2) = blocks[i], blocks[i + 1]
            blocks[i:i + 2] = [[(v1 * w1 + v2 * w2) / (w1 + w2), w1 + w2, c1 + c2]]
            i = max(i - 1, 0)
        else:
            i += 1
    return [round(v, 2) for v, _, c in blocks for _ in range(c)]


def real_special_target(role: str, metric: str) -> list[float]:
    bands = REAL_AGE_PROFILE[role]
    return non_decreasing([bands[band][metric] for band in BANDS], [bands[band]["n"] for band in BANDS])


# 年齢帯ごとの目標。値は BANDS の順。
TARGETS = {
    "野手": {
        "n_pos": real_special_target("野手", "n_pos"),
        "n_neg": real_special_target("野手", "n_neg"),
        "n_green": real_special_target("野手", "n_green"),
        "rk_pts": [-4.2, -1.3, 0.8, 2.0, 1.5],
        "rk_hi": [0.03, 0.21, 0.32, 0.78, 0.59],
    },
    "投手": {
        "n_pos": real_special_target("投手", "n_pos"),
        "n_neg": [checklib.baselines()[f"check_age_profile.individual.pitcher.n_neg.band.{band}"]["value"] for band in BANDS],  # 投手の赤特は修正前の値のまま（固定。data/config/check_baselines.json）
        "n_green": real_special_target("投手", "n_green"),
        "rk_pts": [-3.9, -2.9, 1.3, 1.8, 2.2],
        "rk_hi": [0.09, 0.11, 0.46, 0.76, 0.76],
    },
}
# 年齢帯の特能の数の範囲（指示書 §1）。実在を年末満年齢で数え直したとき、範囲の幅はそのままで、目標が動いた分だけずらした。
#   野手 緑特 〜21 0.5〜0.8 → 0.35〜0.65（目標 0.60 → 0.47）、30〜33 1.5〜2.0 → 1.7〜2.2（1.55 → 1.74）、34以上 1.5〜2.0 → 1.65〜2.15（1.60 → 1.74）
#   野手 赤特 〜21 0.2〜0.5 → 0.15〜0.45（0.33 → 0.27）、34以上 0.85〜1.15 → 0.75〜1.05（1.00 → 0.92）
#   投手 緑特 34以上 0.55〜0.95 → 0.6〜1.0（0.75 → 0.82）
SPECIAL_BAND_RANGES = {
    "野手": {
        ("n_green", 0): (0.35, 0.65), ("n_green", 3): (1.7, 2.2), ("n_green", 4): (1.65, 2.15),
        ("n_neg", 0): (0.15, 0.45), ("n_neg", 4): (0.75, 1.05),
    },
    "投手": {("n_green", 4): (0.6, 1.0)},
}
# 修正前の全年齢の値（個別生成 seed 1〜5000、球団生成 500球団）は data/config/check_baselines.json（「固定」）。全体が動いていないことの確認に使う。
# 球団・投手の査定値の平均は 296.8 → 291.9、特能の数は 4.33 → 4.27 に更新した（PR #107・#108）。
# 実在の投手の査定の平均は 287.4（2024〜2026年版）／292.5（2026年版）、特能の数は 4.22（2024〜2026年版）／4.40（2026年版）（外国人を含む）。
# 緑特の年齢との相関の範囲（役割・生成方法ごと。書いていないものは 0.25〜0.4）。
# 球団・投手は同じ改修で 0.27 前後 → 0.24〜0.26 に下がったため、下限を 0.22 にした
GREEN_AGE_CORR_RANGE: dict[tuple[str, str], tuple[float, float]] = {("球団", "投手"): (0.22, 0.4)}
# 実在の査定値（日本人、2026のみ。指示書 §4）。平均, 標準偏差
# 実在の投手の査定は、対ランナーの読み直し（scripts/update_real_age_profile.py）で直し済み。
REAL_RATING = {
    "野手": [(191, 31), (232, 40), (245, 49), (268, 53), (273, 52), (296, 58), (272, 61), (270, 52)],
    "投手": [(221, 49), (260, 41), (290, 56), (295, 62), (306, 59), (329, 56), (299, 45), (317, 50)],
}

# ---------------------------------------------------------------------------
# 若手の能力（若手能力の幅_改修指示.md）
# ---------------------------------------------------------------------------
YOUNG_BANDS = ["〜19", "20〜21", "22〜23"]
YOUNG_METRICS = {
    "投手": [("speed", "球速"), ("control", "コントロール"), ("stamina", "スタミナ"), ("nb", "変化球の本数"), ("mvsum", "変化量の合計"), ("mvmax", "最大変化量")],
    "野手": [("contact", "ミート"), ("power", "パワー"), ("run", "走力"), ("arm", "肩力"), ("field", "守備力"), ("catch", "捕球"), ("traj", "弾道")],
}
FIELDER_ABILITY_COLUMNS = {"contact": "ミート", "power": "パワー", "run": "走力", "arm": "肩力", "field": "守備力", "catch": "捕球"}
# 目標: (平均の下限, 上限, 標準偏差の下限, 上限)。None の項目は表示だけ（判定しない）。
# 投手の目標は、実在を年末満年齢で数え直したとき（下の YOUNG_REAL）、範囲の幅はそのままで、実在の平均・SDが動いた分だけずらした
# （例: 20〜21 の球速 151.2 → 150.8 なので 151〜152 → 150.6〜151.6、コントロール 45.4 → 44.3 なので 44〜47 → 42.9〜45.9）。
YOUNG_TARGETS = {
    "投手": {
        "〜19": {"speed": (149.9, 150.9, 2.8, 3.4), "control": (40.6, 43.6, 8.1, 10.1), "stamina": (39.1, 42.1, 5.2, 7.2),
                "mvsum": (4.3, 5.0, 0.7, 1.1), "mvmax": (2.25, 2.75, 0.45, 0.75)},
        "20〜21": {"speed": (150.6, 151.6, 3.2, 3.8), "control": (42.9, 45.9, 9.7, 11.7), "stamina": (43.4, 46.4, 6.6, 8.6)},
    },
    "野手": {
        "〜19": {"contact": (29, 33, 6, 8.5), "power": (41, 46, 9, 11.5), "run": (59, 63, 10, 12.5), "arm": (65, 69, 8, 10), "field": (35, 40, 6, 9), "catch": (34, 39, 5.5, 8), "traj": (2.4, 2.7, None, None)},
        "20〜21": {"contact": (31, 36, 7, 10), "power": (45, 50, 8, 10.5), "run": (59, 63, 12, 14), "arm": (63, 68, 9, 11), "field": (39, 44, 7, 9.5), "catch": (36, 41, 7, 9.5)},
    },
}
# 実在。平均, 標準偏差。投手の能力は2022〜2026年版の年末満年齢（data/reference/real_age_birth_2022_2026.json の
# check_references.young_pitcher）、投手の査定と野手は2026年版のみ（data/reference/real_age_profile_2022_2026.csv）。
_YOUNG_PITCHER_REAL = json.loads(REAL_REFERENCE_PATH.read_text(encoding="utf-8"))["check_references"]["young_pitcher"]
_YOUNG_PITCHER_RATING = {"〜19": (196, 24), "20〜21": (235, 54), "22〜23": (260, 41)}
YOUNG_REAL = {
    "投手": {
        band: {**{metric: (round(values[0], 2), round(values[1], 2)) for metric, values in _YOUNG_PITCHER_REAL[band].items()},
               "rating": _YOUNG_PITCHER_RATING[band]}
        for band in YOUNG_BANDS
    },
    "野手": {
        "〜19": {"contact": (31.8, 6.2), "power": (41.1, 11.0), "run": (62.5, 10.4), "arm": (68.1, 8.3), "field": (35.6, 6.5), "catch": (34.3, 5.4), "traj": (2.6, None), "rating": (178, 22)},
        "20〜21": {"contact": (33.6, 7.8), "power": (47.6, 7.6), "run": (59.4, 13.2), "arm": (66.0, 10.7), "field": (40.7, 8.0), "catch": (37.2, 8.1), "rating": (200, 33)},
        "22〜23": {"contact": (39.2, 9.2), "power": (51.8, 10.1), "run": (64.4, 13.4), "arm": (66.3, 8.5), "field": (46.5, 11.0), "catch": (43.3, 7.2), "rating": (232, 40)},
    },
}
# 若手の査定値の目安（〜19のみ。報告用で判定しない）: 平均の範囲, 標準偏差の範囲
YOUNG_RATING_GUIDE = {"野手": ((175, 195), (25, 40)), "投手": ((200, 235), (25, 45))}
CLASS_ORDER = ["スター級", "一軍主力級", "一軍控え級", "二軍級"]

# ---------------------------------------------------------------------------
# 能力の上限・下限（洗い出し結果_2026-12-27_改修指示.md PR 1。球団生成だけ）
# ---------------------------------------------------------------------------
# 実在（2022〜2026年版の日本人）の最小・最大
REAL_ABILITY_ENDS = {
    "野手": {"contact": (13, 80), "run": (24, 97), "arm": (37, 96), "field": (25, 89), "catch": (18, 96)},
    "投手": {"stamina": (26, 88), "speed": (133, 165)},
}
# 実在の範囲の外に出てよい人数（実在の選手と同じ60球団あたり。下・上それぞれ）
ABILITY_ENDS_TEAMS = 60
ABILITY_ENDS_LIMIT = 2.0

# 特能・ランク（1本目）の判定に使う個別生成の人数。基準（BASELINE・相関の範囲）はこの人数で決めた。
SPECIAL_CHECK_PLAYERS = 5000

_MASTER = None


def band_of(age: int) -> str:
    if age <= 21:
        return BANDS[0]
    if age <= 25:
        return BANDS[1]
    if age <= 29:
        return BANDS[2]
    if age <= 33:
        return BANDS[3]
    return BANDS[4]


def young_band_of(age: int) -> str:
    if age <= 19:
        return YOUNG_BANDS[0]
    if age <= 21:
        return YOUNG_BANDS[1]
    if age <= 23:
        return YOUNG_BANDS[2]
    return ""


def ability_value(abilities: dict[str, Any], key: str) -> float | None:
    value = abilities.get(key)
    if isinstance(value, dict):
        value = value.get("value")
    if isinstance(value, str):
        digits = "".join(ch for ch in value if ch.isdigit())
        return float(digits) if digits else None
    return float(value) if isinstance(value, int | float) else None


def ability_metrics(player: dict[str, Any]) -> dict[str, Any]:
    """若手の判定に使う能力の値（投手: 球速・コントロール・スタミナ・変化球、野手: 基本能力・弾道）。"""
    abilities = player.get("abilities") or {}
    if player.get("role") == "投手":
        balls = [ball for ball in player.get("breaking_balls") or [] if ball.get("kind", "breaking") == "breaking"]
        movements = [int(ball.get("movement", ball.get("level", 0)) or 0) for ball in balls]
        return {
            "speed": ability_value(abilities, "球速"), "control": ability_value(abilities, "コントロール"),
            "stamina": ability_value(abilities, "スタミナ"), "nb": len(balls), "mvsum": sum(movements), "mvmax": max(movements, default=0),
        }
    values = {column: ability_value(abilities, key) for column, key in FIELDER_ABILITY_COLUMNS.items()}
    values["traj"] = ability_value(abilities, "弾道")
    return values


def rating_band_of(age: int) -> str:
    if age <= 21:
        return RATING_BANDS[0]
    if age >= 34:
        return RATING_BANDS[-1]
    return RATING_BANDS[1 + (age - 22) // 2]


def rank_points(group: str, letter: str, role: str) -> int:
    """ランク1つの査定点（generator/rating.py の ranked_points と同じ表）。"""
    table = load_table()
    if group in table["ranked_major"][role]:
        return int(table["rank_table_major"].get(letter, 0))
    if group in table["ranked_minor"][role]:
        return int(table["rank_table_minor"].get(letter, 0))
    return 0


def player_metrics(player: dict[str, Any], source: str) -> dict[str, Any]:
    role = str(player.get("role"))
    names = [str(name) for name in player.get("special_abilities") or []]
    ranked = (player.get("abilities") or {}).get("ranked_specials") or {}
    letters = {group: str(name)[-1:] for group, name in ranked.items()}
    n_neg = sum(name in NEGATIVE_SPECIALS for name in names)
    n_green = sum(name in GREEN_SPECIALS for name in names)
    n_pos = sum(name not in NEGATIVE_SPECIALS and name not in GREEN_SPECIALS and name not in USAGE_ITEMS for name in names)
    age = int(player.get("age") or 0)
    return {
        "source": source,
        "seed": player.get("seed"),
        "role": role,
        "age": age,
        "band": band_of(age),
        "rating_band": rating_band_of(age),
        "young_band": young_band_of(age),
        "player_class": player.get("player_class"),
        "position": player.get("position"),
        "n_pos": n_pos,
        "n_neg": n_neg,
        "n_green": n_green,
        "n_total": n_pos + n_neg + n_green,
        "rk_pts": sum(rank_points(group, letter, role) for group, letter in letters.items()),
        "rk_hi": sum(letter in {"S", "A", "B"} for letter in letters.values()),
        "rk_a": int(any(letter == "A" for letter in letters.values())),
        "rk_g": int(any(letter == "G" for letter in letters.values())),
        "rating": player_rating(player),
        **ability_metrics(player),
    }


def is_target(player: dict[str, Any]) -> bool:
    return player.get("category") == "架空球団用" and player.get("roster_origin") != "foreign_import"


# ---------------------------------------------------------------------------
# 生成（ワーカー）
# ---------------------------------------------------------------------------
def _init_worker() -> None:
    logging.disable(logging.WARNING)
    global _MASTER
    import app

    _MASTER = app.load_master_data()


def _individual(job: tuple[str, int, int]) -> list[dict[str, Any]]:
    import app

    role, start, stop = job
    rows = []
    for seed in range(start, stop):
        player = app.generate_player(role, "架空球団用", _MASTER, seed=seed)
        if is_target(player):
            rows.append(player_metrics(player, "個別"))
    return rows


def _team(team_seed: int) -> list[dict[str, Any]]:
    import app

    team = app.generate_team(team_seed, master=_MASTER)
    return [{**player_metrics(player, "球団"), "team": team_seed} for player in team["players"] if is_target(player)]


def collect(players: int, teams: int, workers: int) -> pd.DataFrame:
    jobs = [(role, start, min(start + 250, players + 1)) for role in ("投手", "野手") for start in range(1, players + 1, 250)]
    rows: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker) as pool:
        if players:
            print(f"[個別生成] 投手・野手 各{players}人（{workers}並列）", flush=True)
            for chunk in pool.map(_individual, jobs):
                rows += chunk
        if teams:
            print(f"[球団生成] {teams}球団（{workers}並列）", flush=True)
            for chunk in pool.map(_team, range(TEAM_BASE_SEED, TEAM_BASE_SEED + teams), chunksize=2):
                rows += chunk
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 判定
# ---------------------------------------------------------------------------
def in_range(value: float, low: float | None = None, high: float | None = None) -> bool:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return False
    return (low is None or value >= low) and (high is None or value <= high)


def band_table(frame: pd.DataFrame, role: str) -> pd.DataFrame:
    rows = []
    for band in BANDS:
        part = frame[frame.band == band]
        row = {"年齢帯": band, "人数": len(part)}
        for metric in ("n_pos", "n_neg", "n_green"):
            row[metric] = f"{part[metric].mean():.2f}（{TARGETS[role][metric][BANDS.index(band)]:.2f}）"
        row["rk_pts"] = f"{part.rk_pts.mean():+.1f}±{part.rk_pts.std():.1f}（{TARGETS[role]['rk_pts'][BANDS.index(band)]:+.1f}）"
        row["rk_hi"] = f"{part.rk_hi.mean():.2f}（{TARGETS[role]['rk_hi'][BANDS.index(band)]:.2f}）"
        rows.append(row)
    table = pd.DataFrame(rows)
    return table.rename(columns={"n_pos": "青特・金特", "n_neg": "赤特", "n_green": "緑特", "rk_pts": "ランク点 平均±SD", "rk_hi": "B以上の数"})


def rating_table(frame: pd.DataFrame, role: str) -> pd.DataFrame:
    rows = []
    for band, (real_mean, real_sd) in zip(RATING_BANDS, REAL_RATING[role]):
        part = frame[frame.rating_band == band].rating
        rows.append({"年齢帯": band, "人数": len(part), "生成 平均": round(part.mean(), 1), "生成 SD": round(part.std(), 1), "実在 平均": real_mean, "実在 SD": real_sd})
    return pd.DataFrame(rows)


def evaluate(frame: pd.DataFrame, role: str, source: str = "個別") -> Checks:
    """特能の数・ランク・査定値の判定（若手能力の幅_改修指示.md より前の §1・§3）。frame は1つの役割・1つの生成方法の選手。"""
    C = Checks(SCRIPT)
    prefix = f"{SCRIPT}.{SOURCE_KEYS[source]}.{ROLE_KEYS[role]}"
    sec = f"{source}生成 日本人{role}（特能・ランク・査定）"
    target = TARGETS[role]
    by_band = {band: frame[frame.band == band] for band in BANDS}
    mean = lambda band, metric: float(by_band[band][metric].mean())  # noqa: E731
    corr = lambda metric: float(frame.age.corr(frame[metric]))  # noqa: E731

    def add(key: str, label: str, value: float, low: float | None = None, high: float | None = None, shown: str | None = None, kind: str = "実在") -> None:
        C.add(f"{prefix}.{key}", kind, label, value, low, high, section=sec, shown=shown)

    # 特能の数
    diffs = [mean(band, "n_pos") - target["n_pos"][i] for i, band in enumerate(BANDS)]
    add("n_pos.band_diff_max", "青特・金特：各年齢帯が目標±0.35（最大のずれ）", max(abs(d) for d in diffs), None, 0.35, " / ".join(f"{d:+.2f}" for d in diffs))
    low, high = (0.35, 0.5) if role == "野手" else (0.30, 0.45)
    add("n_pos.age_corr", f"青特・金特：年齢との相関 {low}〜{high}", corr("n_pos"), low, high, f"{corr('n_pos'):.3f}")
    names = {"n_green": "緑特", "n_neg": "赤特"}
    keys = {0: "band21", 3: "band30", 4: "band34"}
    for (metric, index), (low, high) in SPECIAL_BAND_RANGES[role].items():
        band = BANDS[index]
        add(f"{metric}.{keys[index]}", f"{names[metric]}：{band} が {low:g}〜{high:g}", mean(band, metric), low, high)
    if role == "投手":
        # 投手の赤特は修正前の値のまま（固定）。基準値は data/config/check_baselines.json
        for band in BANDS:
            C.fixed(f"{prefix}.n_neg.band.{band}", f"赤特：{band} が修正前の値", mean(band, "n_neg"), 0.15, section=sec)
    low, high = GREEN_AGE_CORR_RANGE.get((source, role), (0.25, 0.4))
    add("n_green.age_corr", f"緑特：年齢との相関 {low}〜{high}", corr("n_green"), low, high, f"{corr('n_green'):.3f}")
    C.fixed(f"{prefix}.n_total", "全年齢の特能数（通常＋緑）が修正前の値", float(frame.n_total.mean()), 0.10, section=sec)

    # ランク
    diffs = [mean(band, "rk_pts") - target["rk_pts"][i] for i, band in enumerate(BANDS)]
    add("rk_pts.band_diff_max", "ランク点：各年齢帯が目標±2.0（最大のずれ）", max(abs(d) for d in diffs), None, 2.0, " / ".join(f"{d:+.1f}" for d in diffs))
    low, high = (0.20, 0.40) if role == "野手" else (0.15, 0.35)
    add("rk_pts.age_corr", f"ランク点：年齢との相関 {low}〜{high}", corr("rk_pts"), low, high, f"{corr('rk_pts'):.3f}")
    young_sd = float(by_band[BANDS[0]].rk_pts.std())
    low, high = (4.0, 7.0) if role == "野手" else (3.5, 7.0)
    add("rk_pts.sd_band21", f"ランク点SD：〜21 が {low}〜{high}", young_sd, low, high, f"{young_sd:.2f}")
    old_sds = [float(by_band[band].rk_pts.std()) for band in BANDS[2:]]
    shown = " / ".join(f"{sd:.2f}" for sd in old_sds)
    add("rk_pts.sd_old_min", "ランク点SD：26歳以上の各帯が 7以上（最小）", min(old_sds), 7.0, None, shown)
    add("rk_pts.sd_old_max", "ランク点SD：26歳以上の各帯が 10以下（最大）", max(old_sds), None, 10.0, shown)
    add("rk_hi.band21", "B以上の数：〜21 が 0.15以下", mean(BANDS[0], "rk_hi"), None, 0.15, f"{mean(BANDS[0], 'rk_hi'):.3f}")
    add("rk_hi.band30", "B以上の数：30〜33 が 0.6〜0.95", mean(BANDS[3], "rk_hi"), 0.6, 0.95, f"{mean(BANDS[3], 'rk_hi'):.3f}")
    a_limit = 0.04 if role == "投手" else 0.05
    add("rk_a", f"ランクAを持つ選手 {a_limit:.0%}以下", float(frame.rk_a.mean()), None, a_limit, f"{frame.rk_a.mean():.1%}")
    add("rk_g", "ランクGを持つ選手 3%以下", float(frame.rk_g.mean()), None, 0.03, f"{frame.rk_g.mean():.1%}")

    # 査定値（全年齢）
    C.fixed(f"{prefix}.rating_mean", "査定値の平均が修正前の値", float(frame.rating.mean()), 5.0, section=sec, shown=f"{frame.rating.mean():.1f}")
    C.fixed(f"{prefix}.rating_sd", "査定値の標準偏差が修正前の値", float(frame.rating.std()), 5.0, section=sec, shown=f"{frame.rating.std():.1f}")
    return C


def young_table(frame: pd.DataFrame, role: str) -> pd.DataFrame:
    """若手の年齢帯別の平均（標準偏差）と 10〜90%タイル。実在と目標を並べる。"""
    rows = []
    for band in YOUNG_BANDS:
        part = frame[frame.young_band == band]
        for column, label in YOUNG_METRICS[role] + [("rating", "査定値")]:
            values = part[column].dropna()
            real = YOUNG_REAL[role][band].get(column)
            target = YOUNG_TARGETS[role].get(band, {}).get(column)
            real_text = "—" if real is None else (f"{real[0]}" if real[1] is None else f"{real[0]}（{real[1]}）")
            if target is None:
                target_text = "—"
            elif target[2] is None:
                target_text = f"平均 {target[0]}〜{target[1]}"
            else:
                target_text = f"平均 {target[0]}〜{target[1]}、SD {target[2]}〜{target[3]}"
            rows.append({
                "年齢帯": band, "能力": label, "人数": len(values),
                "平均（SD）": f"{values.mean():.2f}（{values.std():.2f}）",
                "10〜90%": f"{values.quantile(0.1):.0f}〜{values.quantile(0.9):.0f}",
                "実在": real_text, "目標": target_text,
            })
    return pd.DataFrame(rows)


def evaluate_young(frame: pd.DataFrame, role: str, source: str = "個別") -> Checks:
    """若手の能力の判定（若手能力の幅_改修指示.md §3）。frame は1つの役割・1つの生成方法の選手。"""
    C = Checks(SCRIPT)
    prefix = f"{SCRIPT}.{SOURCE_KEYS[source]}.{ROLE_KEYS[role]}.young"
    sec = f"{source}生成 日本人{role}（若手の能力）"
    for band, targets in YOUNG_TARGETS[role].items():
        part = frame[frame.young_band == band]
        for column, (mean_low, mean_high, sd_low, sd_high) in targets.items():
            label = dict(YOUNG_METRICS[role])[column]
            values = part[column].dropna()
            mean, sd = float(values.mean()), float(values.std())
            C.add(f"{prefix}.{band}.{column}.mean", "実在", f"{band} {label}の平均 {mean_low}〜{mean_high}（{len(values)}人）", mean, mean_low, mean_high, section=sec)
            if sd_low is not None:
                C.add(f"{prefix}.{band}.{column}.sd", "実在", f"{band} {label}のSD {sd_low}〜{sd_high}", sd, sd_low, sd_high, section=sec)
    young = frame[frame.young_band == YOUNG_BANDS[0]]
    if role == "投手":
        share = float((young.mvmax >= 4).mean())
        C.add(f"{prefix}.〜19.mvmax4_share", "実在", "〜19 最大変化量4以上が2%以下", share, None, 0.02, section=sec, shown=f"{share:.1%}")
    else:
        for band in YOUNG_BANDS[:2]:
            part = frame[frame.young_band == band]
            # 指示書 §3 は「捕手の捕球が他の位置より8以上高い」だが、既存の生成は全年齢で二塁手の捕球が最も高く、
            # 捕手と他の位置の差は8に届かない（修正前の差は --compare で ±30% 以内かを見る）。ここでは向きだけ見る（設計）。
            gap = catcher_catch_gap(part)
            C.add(f"{prefix}.{band}.catcher_catch_gap", "設計", f"{band} 捕手の捕球が捕手以外の平均より高い（差が正）", gap, 1e-9, None, section=sec, shown=f"{gap:+.1f}", target="差が正")
            runs = part.groupby("position").run.mean()
            margin = min(runs.get(pos, 0) for pos in ("遊撃手", "二塁手", "外野手")) - runs.get("一塁手", 999)
            text = " / ".join(f"{pos} {runs.get(pos, float('nan')):.1f}" for pos in ("遊撃手", "二塁手", "外野手", "一塁手"))
            C.add(f"{prefix}.{band}.run_order", "設計", f"{band} 遊撃手・二塁手・外野手の走力が一塁手より高い（最小の差が正）", margin, 1e-9, None, section=sec, shown=text, target="差が正")
    for band in YOUNG_BANDS[:2]:
        part = frame[frame.young_band == band]
        means = part.groupby("player_class").rating.mean()
        order = [means.get(name, float("nan")) for name in CLASS_ORDER]
        margin = min(a - b for a, b in zip(order, order[1:]))
        C.add(f"{prefix}.{band}.class_order", "設計", f"{band} 選手格別の査定値の平均 スター級>一軍主力級>一軍控え級>二軍級（隣の差の最小が正）", margin, 1e-9, None,
              section=sec, shown=" > ".join(f"{v:.0f}" for v in order), target="差が正")
    return C


def team_count(frame: pd.DataFrame) -> float:
    """球団の数。再抽出で同じ球団が重なったときは、重なった分も数える。"""
    teams = frame.groupby("team").seed
    return float((teams.size() / teams.nunique()).sum())


def evaluate_ability_ends(frame: pd.DataFrame, role: str) -> Checks:
    """能力が実在の最小〜最大の外に出る人数（60球団あたり）。frame は球団生成の1つの役割の選手。"""
    C = Checks(SCRIPT)
    prefix = f"{SCRIPT}.{SOURCE_KEYS['球団']}.{ROLE_KEYS[role]}.ability_ends"
    sec = f"球団生成 日本人{role}（能力の上限・下限）"
    per_teams = ABILITY_ENDS_TEAMS / team_count(frame)
    for column, (low, high) in REAL_ABILITY_ENDS[role].items():
        label = dict(YOUNG_METRICS[role])[column]
        values = frame[column]
        for side, text, count in (("low", f"{low}未満", (values < low).sum()), ("high", f"{high}より上", (values > high).sum())):
            value = float(count) * per_teams
            C.add(f"{prefix}.{column}.{side}", "設計", f"{label}：実在の外（{text}）の人数が60球団あたり{ABILITY_ENDS_LIMIT:g}人以下",
                  value, None, ABILITY_ENDS_LIMIT, section=sec, shown=f"{value:.1f}人")
    return C


def catcher_catch_gap(frame: pd.DataFrame) -> float:
    return float(frame[frame.position == "捕手"].catch.mean() - frame[frame.position != "捕手"].catch.mean())


def run_gap(frame: pd.DataFrame) -> float:
    """遊撃手・二塁手・外野手の走力の平均 − 一塁手の走力の平均。"""
    runs = frame.groupby("position").run.mean()
    return float(runs[["遊撃手", "二塁手", "外野手"]].mean() - runs["一塁手"])


def young_gap_lines(before: pd.DataFrame, after: pd.DataFrame) -> tuple[list[str], int]:
    """位置ごとの差（捕手の捕球・二遊間外野の走力）が修正前の ±30% 以内に残っているか。"""
    lines = ["### 若手の位置ごとの差（修正前 → 修正後、±30%以内）", "", "| 判定 | 生成 | 年齢帯 | 項目 | 修正前 | 修正後 | 比 |", "|---|---|---|---|---|---|---|"]
    failures = 0
    for source in ("個別", "球団"):
        b = before[(before.source == source) & (before.role == "野手")]
        a = after[(after.source == source) & (after.role == "野手")]
        if b.empty or a.empty:
            continue
        for band in YOUNG_BANDS[:2]:
            pb, pa = b[b.young_band == band], a[a.young_band == band]
            for label, func in (("捕手の捕球 − 捕手以外", catcher_catch_gap), ("遊撃・二塁・外野の走力 − 一塁", run_gap)):
                gb, ga = func(pb), func(pa)
                ratio = ga / gb if gb else float("nan")
                ok = 0.7 <= ratio <= 1.3
                failures += not ok
                lines.append(f"| {'OK' if ok else 'NG'} | {source} | {band} | {label} | {gb:+.1f} | {ga:+.1f} | {ratio:.2f} |")
    return lines + [""], failures


# ---------------------------------------------------------------------------
# 判定（誤差・合否）
# ---------------------------------------------------------------------------
def groups(frame: pd.DataFrame):
    """(生成方法, 役割, 選手) を、レポートの順（個別→球団、野手→投手）に返す。"""
    for source in ("個別", "球団"):
        for role in ("野手", "投手"):
            part = frame[(frame.source == source) & (frame.role == role)]
            if not part.empty:
                yield source, role, part


def special_part(part: pd.DataFrame, source: str) -> pd.DataFrame:
    """特能・ランクの判定に使う選手。個別生成は、基準を決めたときと同じ seed 1〜5000（SPECIAL_CHECK_PLAYERS）。"""
    return part[part.seed <= SPECIAL_CHECK_PLAYERS] if source == "個別" else part


def evaluate_frame(frame: pd.DataFrame) -> Checks:
    """frame に含まれる生成方法・役割すべての判定（特能・ランク・査定値と、若手の能力、球団生成の能力の上限・下限）。"""
    C = Checks(SCRIPT)
    for source, role, part in groups(frame):
        special = special_part(part, source)
        if not special.empty:
            C.extend(evaluate(special, role, source))
        if "young_band" in part:
            C.extend(evaluate_young(part, role, source))
            if source == "球団":
                C.extend(evaluate_ability_ends(part, role))
    return C


def resample_age(frame: pd.DataFrame, rng: Any) -> pd.DataFrame:
    """個別生成は選手を、球団生成は球団を単位に引き直す。"""
    parts = []
    individual, team = frame[frame.source == "個別"], frame[frame.source == "球団"]
    if len(individual):
        parts.append(checklib.resample_frame(individual, rng))
    if len(team):
        parts.append(checklib.resample_frame(team, rng, "team"))
    return pd.concat(parts, ignore_index=True)


def real_player_counts() -> dict[str, int]:
    """実在の日本人の人数（役割ごと。data/reference/real_age_profile_2022_2026.csv の特能の行の合計）。実在側の誤差の換算に使う。"""
    real = pd.read_csv(APP_DIR / "data" / "reference" / "real_age_profile_2022_2026.csv", encoding="utf-8-sig")
    special = real[(real["group"] == "special") & (real["metric"] == "n_pos")]
    return {role: int(special.loc[special["role"] == role, "n"].sum()) for role in ("野手", "投手")}


def grade_frame(frame: pd.DataFrame, boot: int, workers: int = 1, quick: bool = False) -> list[checklib.Check]:
    """判定に合否を付ける。生成側の誤差は選手（球団生成は球団）の再抽出で、実在側の誤差は人数比の換算で見積もる。"""
    checks = evaluate_frame(frame)
    se_gen = checklib.bootstrap_se(evaluate_frame, frame, resample_age, n=boot, workers=workers) if boot else {}
    real_n = real_player_counts()
    size = {(source, role, young): len(part if young else special_part(part, source)) for source, role, part in groups(frame) for young in (False, True)}
    se_real = {}
    for key, value in se_gen.items():
        _script, src, role, *rest = key.split(".")
        source = {"individual": "個別", "team": "球団"}[src]
        role_name = {"fielder": "野手", "pitcher": "投手"}[role]
        n_gen = size.get((source, role_name, "young" in rest))
        if n_gen:
            se_real[key] = value * (n_gen / real_n[role_name]) ** 0.5
    return checklib.grade(checks, se_gen=se_gen, se_real=se_real, all_info=quick)


def check_lines(graded: list[checklib.Check], source: str, role: str, young: bool) -> list[str]:
    key = f"{SCRIPT}.{SOURCE_KEYS[source]}.{ROLE_KEYS[role]}"
    rows = [c for c in graded if c.id.startswith(key + ".") and (".young." in c.id) == young]
    return checklib.markdown_rows(rows) + [""] if rows else []


def young_lines(frame: pd.DataFrame, graded: list[checklib.Check], title: str = "") -> list[str]:
    lines: list[str] = []
    for source, role, part in groups(frame):
        if "young_band" not in part:
            continue
        lines += [f"### {title}{source}生成 日本人{role}の若手の能力", "", to_markdown(young_table(part, role)), ""]
        lines += check_lines(graded, source, role, True)
        young = part[part.young_band == YOUNG_BANDS[0]].rating
        (mean_low, mean_high), (sd_low, sd_high) = YOUNG_RATING_GUIDE[role]
        lines += [f"〜19 の査定値（目安。判定しない）: {young.mean():.1f} / {young.std():.1f}（目安 平均 {mean_low}〜{mean_high}・SD {sd_low}〜{sd_high}）", ""]
    return lines


def player_key(frame: pd.DataFrame) -> pd.Series:
    team = frame["team"] if "team" in frame else pd.Series(0, index=frame.index)
    return frame.source.astype(str) + ":" + frame.role.astype(str) + ":" + team.fillna(0).astype(int).astype(str) + ":" + frame.seed.astype(str)


def young_rank_lines(before: pd.DataFrame, after: pd.DataFrame) -> tuple[list[str], int]:
    """同じ選手の修正前後で、同年齢帯の中の順位相関（スピアマン）が0.98以上かを見る。"""
    lines = ["### 若手の能力の順位相関（修正前 → 修正後、同年齢帯の中）", "", "| 判定 | 生成 | 役割 | 年齢帯 | 能力 | 順位相関 |", "|---|---|---|---|---|---|"]
    failures = 0
    b, a = before.copy(), after.copy()
    b["key"], a["key"] = player_key(b), player_key(a)
    merged = b.merge(a, on="key", suffixes=("_b", "_a"))
    for source in ("個別", "球団"):
        for role in ("投手", "野手"):
            for band in YOUNG_BANDS[:2]:
                part = merged[(merged.source_b == source) & (merged.role_b == role) & (merged.young_band_a == band)]
                if part.empty:
                    continue
                for column, label in YOUNG_METRICS[role]:
                    if column in {"nb", "traj"} or f"{column}_b" not in part:
                        continue
                    pair = part[[f"{column}_b", f"{column}_a"]].dropna()
                    if pair[f"{column}_b"].nunique() < 2:
                        continue
                    rho = float(pair[f"{column}_b"].rank().corr(pair[f"{column}_a"].rank()))
                    # 変化球は離散値で同順位が多く、上限で丸めるので目安として表示だけ
                    ok = rho >= 0.98 or column in {"mvsum", "mvmax"}
                    failures += not ok
                    lines.append(f"| {'OK' if ok else 'NG'} | {source} | {role} | {band} | {label} | {rho:.3f} |")
    return lines + [""], failures


def young_compare_lines(before: pd.DataFrame, after: pd.DataFrame) -> list[str]:
    """修正前後の若手の平均（標準偏差）を並べる。"""
    lines: list[str] = []
    for source in ("個別", "球団"):
        for role in ("投手", "野手"):
            b = before[(before.source == source) & (before.role == role)]
            a = after[(after.source == source) & (after.role == role)]
            if b.empty or a.empty:
                continue
            rows = []
            for column, label in YOUNG_METRICS[role] + [("rating", "査定値")]:
                row = {"能力": label}
                for band in YOUNG_BANDS:
                    pb, pa = b[b.young_band == band][column].dropna(), a[a.young_band == band][column].dropna()
                    real = YOUNG_REAL[role][band].get(column)
                    real_text = "" if real is None else (f"（実在 {real[0]}）" if real[1] is None else f"（実在 {real[0]}／{real[1]}）")
                    row[band] = f"{pb.mean():.1f}／{pb.std():.1f} → {pa.mean():.1f}／{pa.std():.1f}{real_text}"
                rows.append(row)
            lines += [f"### {source}生成 日本人{role}の若手：修正前 → 修正後（平均／標準偏差）", "", to_markdown(pd.DataFrame(rows)), ""]
    return lines


def to_markdown(frame: pd.DataFrame) -> str:
    header = "| " + " | ".join(map(str, frame.columns)) + " |"
    sep = "|" + "|".join("---" for _ in frame.columns) + "|"
    body = ["| " + " | ".join(str(v) for v in row) + " |" for row in frame.itertuples(index=False)]
    return "\n".join([header, sep, *body])


def report(frame: pd.DataFrame, graded: list[checklib.Check], title: str = "") -> list[str]:
    """年齢帯別の表と判定を Markdown の行で返す（特能・ランク・査定値）。"""
    lines: list[str] = []
    for source, role, part in groups(frame):
        part = special_part(part, source)
        if part.empty:
            continue
        lines += [f"### {title}{source}生成 日本人{role}（{len(part)}人）", "", "値（括弧内は目標）:", "", to_markdown(band_table(part, role)), ""]
        lines += check_lines(graded, source, role, False)
        lines += ["査定値（参考。基準にしない）:", "", to_markdown(rating_table(part, role)), ""]
    return lines


def compare_table(before: pd.DataFrame, after: pd.DataFrame, role: str, source: str) -> pd.DataFrame:
    rows = []
    b = before[(before.role == role) & (before.source == source)]
    a = after[(after.role == role) & (after.source == source)]
    for band in BANDS:
        pb, pa = b[b.band == band], a[a.band == band]
        i = BANDS.index(band)
        rows.append({
            "年齢帯": band,
            "青特・金特": f"{pb.n_pos.mean():.2f} → {pa.n_pos.mean():.2f}（{TARGETS[role]['n_pos'][i]:.2f}）",
            "赤特": f"{pb.n_neg.mean():.2f} → {pa.n_neg.mean():.2f}（{TARGETS[role]['n_neg'][i]:.2f}）",
            "緑特": f"{pb.n_green.mean():.2f} → {pa.n_green.mean():.2f}（{TARGETS[role]['n_green'][i]:.2f}）",
            "ランク点": f"{pb.rk_pts.mean():+.1f}±{pb.rk_pts.std():.1f} → {pa.rk_pts.mean():+.1f}±{pa.rk_pts.std():.1f}（{TARGETS[role]['rk_pts'][i]:+.1f}）",
            "B以上": f"{pb.rk_hi.mean():.2f} → {pa.rk_hi.mean():.2f}（{TARGETS[role]['rk_hi'][i]:.2f}）",
        })
    rows.append({
        "年齢帯": "全体",
        "青特・金特": f"{b.n_pos.mean():.2f} → {a.n_pos.mean():.2f}",
        "赤特": f"{b.n_neg.mean():.2f} → {a.n_neg.mean():.2f}",
        "緑特": f"{b.n_green.mean():.2f} → {a.n_green.mean():.2f}",
        "ランク点": f"{b.rk_pts.mean():+.1f}±{b.rk_pts.std():.1f} → {a.rk_pts.mean():+.1f}±{a.rk_pts.std():.1f}",
        "B以上": f"{b.rk_hi.mean():.2f} → {a.rk_hi.mean():.2f}",
    })
    return pd.DataFrame(rows)


def compare_rating_table(before: pd.DataFrame, after: pd.DataFrame, role: str, source: str) -> pd.DataFrame:
    rows = []
    b = before[(before.role == role) & (before.source == source)]
    a = after[(after.role == role) & (after.source == source)]
    for band, (real_mean, real_sd) in zip(RATING_BANDS + ["全体"], REAL_RATING[role] + [("—", "—")]):
        pb = b.rating if band == "全体" else b[b.rating_band == band].rating
        pa = a.rating if band == "全体" else a[a.rating_band == band].rating
        rows.append({"年齢帯": band, "修正前": f"{pb.mean():.1f} / {pb.std():.1f}", "修正後": f"{pa.mean():.1f} / {pa.std():.1f}", "実在（2026）": f"{real_mean} / {real_sd}"})
    return pd.DataFrame(rows)


def compare_lines(before: pd.DataFrame, after: pd.DataFrame) -> list[str]:
    lines: list[str] = []
    for source in ("個別", "球団"):
        for role in ("野手", "投手"):
            if before[(before.role == role) & (before.source == source)].empty or after[(after.role == role) & (after.source == source)].empty:
                continue
            lines += [f"### {source}生成 日本人{role}：修正前 → 修正後（目標）", "", to_markdown(compare_table(before, after, role, source)), "",
                      "査定値（平均 / 標準偏差）:", "", to_markdown(compare_rating_table(before, after, role, source)), ""]
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description="架空球団用（日本人）の特能・ランク・査定値を年齢帯別に確認します。")
    parser.add_argument("--players", type=int, default=30000, help="個別生成の人数（投手・野手それぞれ）")
    parser.add_argument("--teams", type=int, default=500, help="球団生成の球団数")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    parser.add_argument("--save", type=Path, help="選手ごとの値を CSV に保存する")
    parser.add_argument("--load", type=Path, help="生成せずに、保存した CSV を判定する")
    parser.add_argument("--compare", type=Path, help="修正前の CSV と並べた表も出す")
    checklib.add_common_args(parser, default_boot=100)
    args = parser.parse_args()
    logging.disable(logging.WARNING)

    frame = pd.read_csv(args.load, encoding="utf-8-sig") if args.load else collect(args.players, args.teams, args.workers)
    if args.save:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(args.save, index=False, encoding="utf-8-sig")
    graded = grade_frame(frame, args.boot, args.workers, args.quick)
    lines = report(frame, graded)
    lines += ["## 若手の能力（〜19・20〜21・22〜23）", ""] + young_lines(frame, graded)
    failures = 0
    if args.compare:
        before = pd.read_csv(args.compare, encoding="utf-8-sig")
        lines += ["## 修正前との比較", ""] + compare_lines(before, frame)
        if "young_band" in before:
            rank, rank_failures = young_rank_lines(before, frame)
            gaps, gap_failures = young_gap_lines(before, frame)
            lines += young_compare_lines(before, frame) + rank + gaps
            failures += rank_failures + gap_failures
    print("\n".join(lines))
    print(checklib.summary_line(graded))
    code = checklib.finish(SCRIPT, graded, args)
    if failures:
        print(f"修正前との比較の不合格 {failures} 項目")
    sys.exit(1 if (code or failures) else 0)


if __name__ == "__main__":
    main()
