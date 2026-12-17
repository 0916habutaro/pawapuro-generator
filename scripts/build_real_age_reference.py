"""実在（パワプロ2022〜2026年版・60球団）の年齢・誕生月・入団年齢の集計を作る。

参照データ（年末満年齢・NPB在籍年数・入団経路・生年月日を照合して足した xlsx）から、
data/reference/real_age_birth_2022_2026.json を出す。xlsx はコミットしない（local_data/ に置く）。

    python scripts/build_real_age_reference.py local_data/pawapuro-reference-2022-2026-draft.xlsx

出すもの:
- team_age_bands: 球団ごとの年齢帯の人数（外国人を含む全員、年末満年齢）。球団生成の年齢帯の目標（team.py）と構成の判定に使う。
- domestic_age_per_team: 日本人の年齢ごとの1球団あたりの人数。球団生成の年齢帯の中の年齢の重みに使う。
- birth_month_share: 日本人の誕生月の割合。
- entry_age_counts: 入団経路 → 入団年齢（年末満年齢 − 在籍年数 + 1）→ 早生まれ（1〜3月生まれ）かどうかの人数。
- route_age_counts: 日本人の 役割（投手／野手）→ 年齢の区分 → 入団経路 の人数。
- route_group_counts: 日本人の 役割 → 先発・救援（投手。投手適性の先頭が「先」なら先発）／メインポジション（野手）→ 入団経路 の人数。
  入団経路の名前は生成に合わせる（独立リーグ等 → 独立・クラブ、専門学校・海外 → その他）。

外国人は、入団経路が 海外球団経由・海外・空欄で、ドラフト区分が空欄の選手。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))

from generator import team as team_lib  # noqa: E402

DEFAULT_INPUT = APP_DIR / "local_data" / "pawapuro-reference-2022-2026-draft.xlsx"
OUTPUT = APP_DIR / "data" / "reference" / "real_age_birth_2022_2026.json"
SHEET = "選手一覧"
ROUTES = ("高卒", "大卒", "社会人", "独立リーグ等")
# 入団経路の名前（参照データ → 生成）
ROUTE_NAMES = {"高卒": "高卒", "大卒": "大卒", "社会人": "社会人", "独立リーグ等": "独立・クラブ", "専門学校": "その他", "海外": "その他"}
# 入団経路を年齢で分けるときの区分（app.fictional_entry_route_weights_for_age と同じ）
ROUTE_AGE_BANDS = (("18-19", 0, 19), ("20-21", 20, 21), ("22", 22, 22), ("23", 23, 23), ("24-25", 24, 25), ("26", 26, 26),
                   ("27-30", 27, 30), ("31-34", 31, 34), ("35+", 35, 200))


def route_age_band(age: float) -> str:
    return next(label for label, low, high in ROUTE_AGE_BANDS if low <= age <= high)


def route_group(row: pd.Series) -> str:
    if row["投手／野手"] == "投手":
        return "先発" if str(row["投手適性"]).startswith("先") else "救援"
    return str(row["主守備位置"])


def nested_counts(frame: pd.DataFrame, keys: list[str]) -> dict:
    out: dict = {}
    for values, size in frame.groupby(keys, sort=True).size().items():
        bucket = out
        for value in values[:-1]:
            bucket = bucket.setdefault(str(value), {})
        bucket[str(values[-1])] = int(size)
    return out


def load(path: Path) -> pd.DataFrame:
    frame = pd.read_excel(path, sheet_name=SHEET)
    route = frame["入団経路（分類）"]
    frame["foreign"] = (route.isna() | route.isin(["海外球団経由", "海外"])) & frame["ドラフト区分"].isna()
    frame["age"] = pd.to_numeric(frame["年末満年齢"], errors="coerce")
    frame["years"] = pd.to_numeric(frame["NPB在籍年数（年目）"], errors="coerce")
    frame["month"] = pd.to_datetime(frame["生年月日（年齢算出元）"], errors="coerce").dt.month
    return frame


def build(frame: pd.DataFrame) -> dict:
    seasons = sorted(int(s) for s in frame["年版"].unique())
    teams = frame[["年版", "球団"]].drop_duplicates()
    team_count = len(teams)
    known = frame[frame["age"].notna()]

    band_rows = []
    for (season, team), group in known.groupby(["年版", "球団"], sort=True):
        row = {"season": int(season), "team": str(team), "total": int(len(frame[(frame["年版"] == season) & (frame["球団"] == team)]))}
        for band, low, high in team_lib.AGE_BANDS:
            row[band] = int(group["age"].between(low, high).sum())
        band_rows.append(row)

    domestic = known[~known["foreign"]]
    per_age = (domestic.groupby("age").size() / team_count).sort_index()
    months = domestic["month"].dropna().astype(int)
    month_share = (months.value_counts(normalize=True).sort_index()).round(4)

    entry = domestic.dropna(subset=["years", "month"]).copy()
    entry["entry_age"] = (entry["age"] - entry["years"] + 1).astype(int)
    entry["early"] = entry["month"] <= 3
    entry_counts: dict[str, dict[str, dict[str, int]]] = {}
    for route in ROUTES:
        rows = entry[entry["入団経路（分類）"] == route]
        bucket: dict[str, dict[str, int]] = {}
        for entry_age, group in rows.groupby("entry_age", sort=True):
            bucket[str(int(entry_age))] = {"early": int(group["early"].sum()), "late": int((~group["early"]).sum())}
        entry_counts[route] = bucket

    routed = domestic.copy()
    routed["route"] = routed["入団経路（分類）"].map(ROUTE_NAMES)
    routed = routed[routed["route"].notna()]
    routed["role"] = routed["投手／野手"].astype(str)
    routed["age_band"] = routed["age"].map(route_age_band)
    routed["group"] = routed.apply(route_group, axis=1)

    return {
        "source": "パワプロ2022〜2026年版の参照データ（年末満年齢・NPB在籍年数・入団経路・生年月日を照合したもの）",
        "age_basis": "各年版の12月31日時点の満年齢",
        "foreign_rule": "入団経路が 海外球団経由・海外・空欄で、ドラフト区分が空欄の選手を外国人とする",
        "seasons": seasons,
        "teams": team_count,
        "players": int(len(frame)),
        "domestic_players": int((~frame["foreign"]).sum()),
        "team_age_bands": band_rows,
        "domestic_age_per_team": {str(int(age)): round(float(value), 4) for age, value in per_age.items()},
        "birth_month_share": {str(int(month)): float(value) for month, value in month_share.items()},
        "entry_age_counts": entry_counts,
        "route_age_counts": nested_counts(routed, ["role", "age_band", "route"]),
        "route_group_counts": nested_counts(routed, ["role", "group", "route"]),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", nargs="?", default=str(DEFAULT_INPUT))
    parser.add_argument("--output", default=str(OUTPUT))
    args = parser.parse_args()
    data = build(load(Path(args.input)))
    Path(args.output).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{args.output}: {data['teams']}球団・{data['players']}件（日本人 {data['domestic_players']}件）")


if __name__ == "__main__":
    main()
