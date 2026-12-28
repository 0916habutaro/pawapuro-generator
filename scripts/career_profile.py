"""1年目・若手、捕手の年齢、社会人・独立の型の判定（`洗い出し結果_2026-12-27_改修指示.md` PR 5）。validate_team_mode.py から使う。

- 日本人だけを、指示書の PR 5 の表の16項目で実在と比べる。
- 合格の範囲は「改修前より実在に近い」（実在との差が、改修前の差以下）。実在側の誤差がわかる項目は「z が±3以内」も入れ、狭いほうを使う。
- 緑特は check_age_profile.py と同じ12種（実在と同じ数え方）で数える。変化球数・総変化量は第一球種だけで数える。
"""
from __future__ import annotations

from typing import Any, Callable

import numpy as np
import pandas as pd

import check_age_profile
from checklib import Checks
from generator.rating import player_rating

SECTION = "1年目・捕手の年齢・社会人と独立"
Z_LIMIT = 3.0
# 赤特は特能マスターの kind=red で数える（死球集中は青赤どちらでもない mixed なので数えない）
RED_SPECIALS = check_age_profile.NEGATIVE_SPECIALS - {"死球集中"}


def _value(p: dict[str, Any], key: str) -> float:
    item = p["abilities"].get(key)
    return float(item["value"]) if isinstance(item, dict) else np.nan


def player_row(p: dict[str, Any]) -> dict[str, Any] | None:
    """判定に使う選手だけを、必要な値だけの行にする（それ以外の選手は None）。"""
    if p.get("roster_origin") == "foreign_import" or p.get("nationality") != "日本":
        return None
    age, years, route, catcher = int(p.get("age") or 0), int(p.get("npb_years") or 0), p.get("entry_route"), p.get("position") == "捕手"
    pitcher = p.get("role") == "投手"
    if not (years == 1 or route == "独立・クラブ" or (route == "社会人" and pitcher) or (not pitcher and (catcher or age <= 19 or years <= 3))):
        return None
    row = {"pitcher": pitcher, "age": age, "years": years, "route": route, "catcher": catcher}
    names = p.get("special_abilities") or []
    if pitcher:
        primary = [b for b in p.get("breaking_balls") or [] if b.get("kind") == "breaking" and not b.get("is_second_pitch")]
        row |= {"pitches": len(primary), "movement": sum(int(b["movement"]) for b in primary),
                "green": sum(name in check_age_profile.GREEN_SPECIALS for name in names),
                "rating": player_rating(p) if route == "社会人" else np.nan}
    else:
        row |= {"catch": _value(p, "捕球"), "field": _value(p, "守備力"), "run": _value(p, "走力"),
                "red": sum(name in RED_SPECIALS for name in names)}
    return row


def _corr(frame: pd.DataFrame, key: str) -> float:
    return float(np.corrcoef(frame["age"], frame[key])[0, 1]) if len(frame) > 2 else np.nan


ROOKIE_P: Callable = lambda f: f[f["pitcher"] & (f["years"] == 1)]
ROOKIE_F: Callable = lambda f: f[~f["pitcher"] & (f["years"] == 1)]
CATCHER: Callable = lambda f: f[~f["pitcher"] & f["catcher"]]
CATCHER_YOUNG: Callable = lambda f: CATCHER(f)[lambda c: c["age"].between(23, 25)]
CATCHER_30S: Callable = lambda f: CATCHER(f)[lambda c: c["age"].between(30, 33)]
# id, 表示名, 実在, 改修前, 実在側の誤差（わからない項目は None）, 値の求め方
ITEMS: tuple[tuple[str, str, float, float, float | None, Callable[[pd.DataFrame], float]], ...] = (
    ("rookie_pitcher.movement.mean", "投手1年目の総変化量 平均", 5.23, 5.72, None, lambda f: ROOKIE_P(f)["movement"].mean()),
    ("rookie_pitcher.movement.sd", "投手1年目の総変化量 標準偏差", 1.18, 1.65, None, lambda f: ROOKIE_P(f)["movement"].std()),
    ("rookie_pitcher.green", "投手1年目の緑特の数", 0.11, 0.22, None, lambda f: ROOKIE_P(f)["green"].mean()),
    ("rookie_fielder.catch.mean", "野手1年目の捕球 平均", 39.4, 42.5, None, lambda f: ROOKIE_F(f)["catch"].mean()),
    ("rookie_fielder.catch.sd", "野手1年目の捕球 標準偏差", 8.2, 9.8, None, lambda f: ROOKIE_F(f)["catch"].std()),
    ("young_fielder.red.teen", "野手18〜19歳の赤特の数", 0.12, 0.38, None, lambda f: f[~f["pitcher"] & (f["age"] <= 19)]["red"].mean()),
    ("young_fielder.red.year2_3", "野手2〜3年目の赤特の数", 0.38, 0.50, None, lambda f: f[~f["pitcher"] & f["years"].isin([2, 3])]["red"].mean()),
    ("catcher.age23_25.field", "捕手23〜25歳の守備力", 43.4, 47.4, None, lambda f: CATCHER_YOUNG(f)["field"].mean()),
    ("catcher.age23_25.catch", "捕手23〜25歳の捕球", 39.9, 44.2, None, lambda f: CATCHER_YOUNG(f)["catch"].mean()),
    ("catcher.age30_33.field", "捕手30〜33歳の守備力", 55.6, 52.4, None, lambda f: CATCHER_30S(f)["field"].mean()),
    ("catcher.age30_33.catch", "捕手30〜33歳の捕球", 53.9, 49.1, None, lambda f: CATCHER_30S(f)["catch"].mean()),
    ("catcher.age_corr.field", "捕手の年齢×守備力の相関", 0.57, 0.30, None, lambda f: _corr(CATCHER(f), "field")),
    ("catcher.age_corr.catch", "捕手の年齢×捕球の相関", 0.52, 0.29, None, lambda f: _corr(CATCHER(f), "catch")),
    # 実在側の誤差は、指示書の改修前の z（社会人の投手 +2.9、独立の投手 +5.3）から逆算した
    ("route.industrial_pitcher.rating", "社会人の投手の査定", 279, 293, 14 / 2.9, lambda f: f[f["pitcher"] & (f["route"] == "社会人")]["rating"].mean()),
    ("route.independent_pitcher.pitches", "独立の投手の変化球数", 1.88, 2.49, 0.61 / 5.3, lambda f: f[f["pitcher"] & (f["route"] == "独立・クラブ")]["pitches"].mean()),
    ("route.independent_fielder.run", "独立の野手の走力", 72.7, 66.4, None, lambda f: f[~f["pitcher"] & (f["route"] == "独立・クラブ")]["run"].mean()),
)


def half_width(real: float, before: float, se: float | None) -> float:
    """実在から合格の端までの幅。"""
    width = abs(before - real)
    return width if se is None else min(width, Z_LIMIT * se)


def evaluate(rows: list[dict[str, Any]], prefix: str) -> tuple[pd.DataFrame, Checks]:
    checks, table = Checks(prefix), []
    if not rows:
        return pd.DataFrame(), checks
    frame = pd.DataFrame(rows)
    for key, label, real, before, se, measure in ITEMS:
        value, width = float(measure(frame)), half_width(real, before, se)
        digits = 1 if real > 10 else 2
        low, high = round(real - width, 3), round(real + width, 3)
        text = f"{low:.{digits}f}〜{high:.{digits}f}"
        checks.add(f"{prefix}.{key}", "実在", f"{label} {text}", value, low, high, section=SECTION, shown=f"{value:.{digits}f}", real=f"実在 {real}（改修前 {before}）")
        table.append({"項目": label, "生成": round(value, digits), "実在": real, "改修前": before, "範囲": text})
    return pd.DataFrame(table), checks
