"""投手の年齢×役割・先発の上位の判定（`洗い出し結果_2026-12-27_改修指示.md` PR 6）。validate_team_mode.py から使う。

- 番手・査定425以上・コントロール80以上は、外国人を含む球団の全投手で数える（指示書の表と同じ数え方）。年齢の項目は日本人だけ。
- 合格の範囲は「改修前より実在に近い」（実在との差が、改修前の差以下）。査定425以上の人数だけは指示書の 0.6〜1.3人。
- 5・10番手は改修前からほぼ合っていて、差が誤差と同じくらいなので「参考」にする。
"""
from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

from checklib import Checks
from generator.rating import player_rating

SECTION = "投手の年齢×役割・先発の上位"
ORDERS = (1, 2, 3, 5, 10)
ACE_RATING, SHARP_CONTROL = 425, 80
ACE_RANGE = (0.6, 1.3)
# ノビのランク点（Dが0、1段1点）
NOBI_POINTS = {letter: 3 - i for i, letter in enumerate("ABCDEFG")}


def _value(p: dict[str, Any], key: str) -> float:
    item = p["abilities"].get(key)
    return float(item["value"]) if isinstance(item, dict) else np.nan


def _speed(p: dict[str, Any]) -> float:
    match = re.search(r"\d+", str(p["abilities"].get("球速") or ""))
    return float(match.group()) if match else np.nan


def _nobi(p: dict[str, Any]) -> int:
    return NOBI_POINTS[str((p["abilities"].get("ranked_specials") or {}).get("ノビ") or "ノビD")[-1]]


def team_row(players: list[dict[str, Any]]) -> dict[str, Any]:
    """1球団分の値。年齢の項目は、選手ごとの値のリストにする（人数で重みを付けるため）。"""
    pitchers = [p for p in players if p.get("role") == "投手"]
    ratings = sorted(map(player_rating, pitchers), reverse=True)
    japanese = [p for p in pitchers if p.get("roster_origin") != "foreign_import" and p.get("nationality") == "日本"]
    veterans = [p for p in japanese if p.get("position") == "先発" and 30 <= int(p.get("age") or 0) <= 33]
    old_relief = [p for p in japanese if p.get("position") != "先発" and int(p.get("age") or 0) >= 34]
    return {
        **{f"order{n}": ratings[n - 1] if len(ratings) >= n else np.nan for n in ORDERS},
        "ace": sum(r >= ACE_RATING for r in ratings), "sharp": sum(_value(p, "コントロール") >= SHARP_CONTROL for p in pitchers),
        "speed": [_speed(p) for p in veterans], "control": [_value(p, "コントロール") for p in veterans],
        "starter_nobi": [_nobi(p) for p in veterans],
        "relief_nobi": [_nobi(p) for p in old_relief],
    }


# id, 列, 表示名, 実在, 改修前, 小数の桁
ITEMS: tuple[tuple[str, str, str, float, float, int], ...] = (
    *((f"rating.order{n}", f"order{n}", f"投手の査定 {n}番手", real, before, 1) for n, real, before in zip(ORDERS, (437, 402, 380, 354, 315), (411, 384, 370, 351, 321))),
    ("rating.ace", "ace", "査定425以上の投手（1球団）", 1.0, 0.34, 2),
    ("control.sharp", "sharp", "コントロール80以上の投手（1球団）", 0.64, 0.38, 2),
    ("starter.age30_33.speed", "speed", "先発30〜33歳の球速", 148.6, 150.2, 1),
    ("starter.age30_33.control", "control", "先発30〜33歳のコントロール", 64.1, 58.9, 1),
    ("starter.age30_33.nobi", "starter_nobi", "先発30〜33歳のノビのランク点", -0.46, 0.06, 2),
    ("relief.age34.nobi", "relief_nobi", "救援34歳以上のノビのランク点", -0.15, 0.48, 2),
)
INFO_ORDERS = {"order5", "order10"}


def measure(rows: list[dict[str, Any]], column: str) -> float:
    values = [v for row in rows for v in (row[column] if isinstance(row[column], list) else [row[column]])]
    return float(np.nanmean(values)) if values else np.nan


def evaluate(rows: list[dict[str, Any]], prefix: str) -> tuple[pd.DataFrame, Checks]:
    checks, table = Checks(prefix), []
    if not rows:
        return pd.DataFrame(), checks
    for key, column, label, real, before, digits in ITEMS:
        value, width = measure(rows, column), abs(before - real)
        text, reference = f"{value:.{digits}f}", f"実在 {real}（改修前 {before}）"
        if column in INFO_ORDERS:
            span = "—"
            checks.info(f"{prefix}.{key}", label, value, section=SECTION, shown=text, real=reference)
        else:
            low, high = ACE_RANGE if column == "ace" else (round(real - width, 3), round(real + width, 3))
            span = f"{low:.{digits}f}〜{high:.{digits}f}"
            checks.add(f"{prefix}.{key}", "実在", f"{label} {span}", value, low, high, section=SECTION, shown=text, real=reference)
        table.append({"項目": label, "生成": round(value, digits), "実在": real, "改修前": before, "範囲": span})
    return pd.DataFrame(table), checks
