"""実在（パワプロ2022〜2026年版・60球団）の年齢・誕生月・入団年齢の集計を作る。

参照データ（年末満年齢・NPB在籍年数・入団経路・生年月日を照合して足した xlsx）から、
data/reference/real_age_birth_2022_2026.json を出す。xlsx はコミットしない（local_data/ に置く）。

    python scripts/build_real_age_reference.py local_data/pawapuro-reference-2022-2026-draft.xlsx

出すもの:
- team_age_bands: 球団ごとの年齢帯の人数（外国人を含む全員、年末満年齢）。球団生成の年齢帯の目標（team.py）と構成の判定に使う。
- domestic_age_per_team: 日本人の年齢ごとの1球団あたりの人数。球団生成の年齢帯の中の年齢の重みに使う。
- domestic_role_band_share: 日本人の 全体・投手・野手 → 年齢帯（team.AGE_BANDS）の割合。球団生成で、役割ごとの年齢の重みに掛ける倍率（役割の割合 ÷ 全体の割合）に使う。
- birth_month_share: 日本人の誕生月の割合。
- entry_age_counts: 入団経路 → 入団年齢（年末満年齢 − 在籍年数 + 1）→ 早生まれ（1〜3月生まれ）かどうかの人数。
- route_age_counts: 日本人の 役割（投手／野手）→ 年齢の区分 → 入団経路 の人数。
- route_group_counts: 日本人の 役割 → 先発・救援（投手。投手適性の先頭が「先」なら先発）／メインポジション（野手）→ 入団経路 の人数。
  入団経路の名前は生成に合わせる（独立リーグ等 → 独立・クラブ、専門学校・海外 → その他）。
- check_references: 検証スクリプトの実在の基準（年末満年齢で数え直したもの）。
  - age_profile: 日本人の 役割 → check_age_profile の年齢帯 → 特能の数（青特・金特／赤特／緑特）の平均と人数。
    特能の数え方は check_age_profile.player_metrics と同じ（ランク特能は両役割のランクの名前で見分ける。野手の「回復」もランク）。
  - young_pitcher: 日本人投手の若手の年齢帯 → 球速・コントロール・スタミナ・変化球の本数・変化量の合計・最大変化量の平均と標準偏差。
  - fielder_speed_age: 日本人野手の年齢帯 → 「走力 − 同じポジションの平均」の平均・標準誤差・人数（check_fielder_speed）。
  - uniform_age: 日本人の 役割 → 背番号の範囲 → 年齢の平均・標準偏差・人数・23歳以下と31歳以上の割合（validate_team_mode）。
  - foreign_fielder_age: 外国人野手の年齢の平均・標準偏差・人数（2024〜2026年版・2026年版。check_foreign_balance）。
  - entry: 日本人の入団経路「その他」の割合と、年齢 − 在籍年数が25以上の割合（check_fictional_balance）。
  - tenure: 日本人の在籍年数の区分（1・2・3・4-5・6-8・9-11・12-15・16+年目）ごとの、球団ごとの割合と人数の平均・標準偏差と、
    役割ごとの12年目以上の割合（validate_team_mode。年数が空欄の選手は除く）。
- data/reference/real_age_profile_2022_2026.csv の特能の行（両役割）と投手の能力の行も、同じ数え方で書き直す
  （査定の行と野手の能力の行は2026年版だけの値で、年齢の数え方も同じなので元のまま）。

外国人は、入団経路が 海外球団経由・海外・空欄で、ドラフト区分が空欄の選手。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))
sys.path.insert(0, str(APP_DIR / "scripts"))

from generator import team as team_lib  # noqa: E402

DEFAULT_INPUT = APP_DIR / "local_data" / "pawapuro-reference-2022-2026-draft.xlsx"
OUTPUT = APP_DIR / "data" / "reference" / "real_age_birth_2022_2026.json"
SHEET = "選手一覧"
ROUTES = ("高卒", "大卒", "社会人", "独立リーグ等")
# 入団経路の名前（参照データ → 生成）
ROUTE_NAMES = {"高卒": "高卒", "大卒": "大卒", "社会人": "社会人", "独立リーグ等": "独立・クラブ", "専門学校": "その他", "海外": "その他"}
# 入団経路を年齢で分けるときの区分（app.fictional_entry_route_weights_for_age と同じ）
ROUTE_AGE_BANDS = (("18-19", 0, 19), ("20-21", 20, 21), ("22", 22, 22), ("23", 23, 23), ("24-25", 24, 25), ("26", 26, 26),
                   ("27-28", 27, 28), ("29-30", 29, 30), ("31-32", 31, 32), ("33-34", 33, 34), ("35+", 35, 200))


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


AGE_PROFILE_PATH = APP_DIR / "data" / "reference" / "real_age_profile_2022_2026.csv"
AGE_PROFILE_SOURCE = "2022-2026 年末満年齢（参照データ xlsx、日本人）"
# check_age_profile.py と同じ年齢帯
PROFILE_BANDS = (("〜21", 0, 21), ("22〜25", 22, 25), ("26〜29", 26, 29), ("30〜33", 30, 33), ("34以上", 34, 200))
CSV_BANDS = (("18-19", 0, 19), ("20-21", 20, 21), ("22-23", 22, 23), ("24-25", 24, 25), ("26-27", 26, 27),
             ("28-29", 28, 29), ("30-31", 30, 31), ("32-33", 32, 33), ("34-35", 34, 35), ("36+", 36, 200))
YOUNG_BANDS = (("〜19", 0, 19), ("20〜21", 20, 21), ("22〜23", 22, 23))
# check_fielder_speed.py と同じ年齢帯
SPEED_BANDS = (("〜21", 0, 21), ("22〜23", 22, 23), ("24〜25", 24, 25), ("26〜27", 26, 27), ("28〜29", 28, 29),
               ("30〜31", 30, 31), ("32〜33", 32, 33), ("34〜35", 34, 35), ("36〜", 36, 200))
# validate_team_mode.py の背番号の範囲
UNIFORM_BANDS = (("0-10", 0, 10), ("11-21", 11, 21), ("22-30", 22, 30), ("31-69", 31, 69))
PITCHER_ABILITIES = {"speed": "球速（km/h）", "control": "コントロール", "stamina": "スタミナ"}


def _number(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series.astype(str).str.extract(r"(\d+)")[0], errors="coerce")


def _band(age: float, bands: tuple) -> str | None:
    return next((label for label, low, high in bands if low <= age <= high), None)


def special_counts(frame: pd.DataFrame) -> pd.DataFrame:
    """特能の数（check_age_profile.player_metrics と同じ数え方）。特殊能力の欄は「、」区切りで、ランク特能は「回復C」の形。"""
    import check_age_profile as cap
    from generator.rating import load_table

    table = load_table()
    ranked = set().union(*(set(table["ranked_major"][r]) | set(table["ranked_minor"][r]) for r in ("投手", "野手")))
    rows = []
    for text in frame["特殊能力"].fillna("").astype(str):
        names = []
        for item in (part.strip() for part in re.split(r"[、,]", text)):
            if not item:
                continue
            match = re.fullmatch(r"(.+?)([SABCDEFG])", item)
            if match and match.group(1) in ranked:
                continue
            names.append(item)
        n_neg = sum(name in cap.NEGATIVE_SPECIALS for name in names)
        n_green = sum(name in cap.GREEN_SPECIALS for name in names)
        n_pos = sum(name not in cap.NEGATIVE_SPECIALS and name not in cap.GREEN_SPECIALS and name not in cap.USAGE_ITEMS for name in names)
        rows.append({"n_pos": n_pos, "n_neg": n_neg, "n_green": n_green})
    return pd.DataFrame(rows, index=frame.index)


def breaking_metrics(frame: pd.DataFrame) -> pd.DataFrame:
    """変化球の本数・変化量の合計・最大変化量。球種の欄は「カットボール 3、ツーシームファスト」の形で、変化量のないものは数えない。"""
    rows = []
    for text in frame["球種・変化量"].fillna("").astype(str):
        moves = [int(m) for m in re.findall(r"(\d+)\s*(?:、|,|$)", text)]
        rows.append({"nb": len(moves), "mvsum": sum(moves), "mvmax": max(moves, default=0)})
    return pd.DataFrame(rows, index=frame.index)


def _mean_sd(values: pd.Series) -> list[float]:
    values = values.dropna()
    return [round(float(values.mean()), 3), round(float(values.std()), 3), int(len(values))]


TENURE_BANDS = (("1", 1, 1), ("2", 2, 2), ("3", 3, 3), ("4-5", 4, 5), ("6-8", 6, 8), ("9-11", 9, 11), ("12-15", 12, 15), ("16+", 16, 99))
TENURE_VETERAN_YEAR = 12


def tenure_references(domestic: pd.DataFrame) -> dict:
    """日本人の在籍年数の区分ごとの、球団ごとの割合（平均・標準偏差）と人数（平均・標準偏差）。年数が空欄の選手は除く。"""
    known = domestic[domestic["years"].notna()]
    team = known["年版"].astype(str) + "|" + known["球団"].astype(str)
    totals = known.groupby(team).size()
    out: dict = {"teams": int(totals.size), "unknown_players": int(domestic["years"].isna().sum()), "bands": {}, "veteran_share": {}}
    for label, low, high in TENURE_BANDS:
        counts = known["years"].between(low, high).groupby(team).sum().reindex(totals.index, fill_value=0)
        shares = counts / totals
        out["bands"][label] = {
            "share_mean": round(float(shares.mean()), 4), "share_sd": round(float(shares.std()), 4),
            "count_mean": round(float(counts.mean()), 3), "count_sd": round(float(counts.std()), 3),
        }
    for role in ("投手", "野手"):
        part = known[known["role"] == role]
        share = float((part["years"] >= TENURE_VETERAN_YEAR).mean())
        out["veteran_share"][role] = {"share": round(share, 4), "n": int(len(part))}
    return out


def check_references(frame: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    """検証スクリプトの実在の基準と、real_age_profile の書き直す行。"""
    known = frame[frame["age"].notna()].copy()
    known["role"] = known["投手／野手"].where(known["投手／野手"] == "投手", "野手")
    domestic = known[~known["foreign"]].copy()
    domestic = pd.concat([domestic, special_counts(domestic)], axis=1)
    pitchers = domestic[domestic["role"] == "投手"].copy()
    for key, column in PITCHER_ABILITIES.items():
        pitchers[key] = _number(pitchers[column])
    pitchers = pd.concat([pitchers, breaking_metrics(pitchers)], axis=1)

    refs: dict = {"age_profile": {}, "young_pitcher": {}, "fielder_speed_age": {}, "uniform_age": {}}
    for role in ("野手", "投手"):
        part = domestic[domestic["role"] == role]
        bands = part["age"].map(lambda age: _band(age, PROFILE_BANDS))
        refs["age_profile"][role] = {
            label: {"n": int((bands == label).sum()), **{m: round(float(part.loc[bands == label, m].mean()), 3) for m in ("n_pos", "n_neg", "n_green")}}
            for label, _, _ in PROFILE_BANDS
        }
    young = pitchers["age"].map(lambda age: _band(age, YOUNG_BANDS))
    for label, _, _ in YOUNG_BANDS:
        sub = pitchers[young == label]
        refs["young_pitcher"][label] = {m: _mean_sd(sub[m]) for m in (*PITCHER_ABILITIES, "nb", "mvsum", "mvmax")}

    fielders = domestic[domestic["role"] == "野手"].copy()
    fielders["run"] = _number(fielders["走力"])
    fielders = fielders[fielders["run"].notna()]
    fielders["diff"] = fielders["run"] - fielders.groupby("主守備位置")["run"].transform("mean")
    speed_band = fielders["age"].map(lambda age: _band(age, SPEED_BANDS))
    for label, _, _ in SPEED_BANDS:
        values = fielders.loc[speed_band == label, "diff"]
        refs["fielder_speed_age"][label] = [round(float(values.mean()), 3), round(float(values.std() / len(values) ** 0.5), 3), int(len(values))]

    domestic["number"] = _number(domestic["背番号"])
    number_band = domestic["number"].map(lambda n: _band(n, UNIFORM_BANDS) if pd.notna(n) else None)
    for role in ("野手", "投手"):
        refs["uniform_age"][role] = {}
        for label, _, _ in UNIFORM_BANDS:
            ages = domestic.loc[(domestic["role"] == role) & (number_band == label), "age"]
            refs["uniform_age"][role][label] = {
                "mean": round(float(ages.mean()), 3), "sd": round(float(ages.std()), 3), "n": int(len(ages)),
                "u23": round(float((ages <= 23).mean()), 3), "o31": round(float((ages >= 31).mean()), 3),
            }

    foreign = known[known["foreign"] & (known["role"] == "野手")]
    refs["foreign_fielder_age"] = {
        "2024-2026": _mean_sd(foreign.loc[foreign["年版"] >= 2024, "age"]),
        "2026": _mean_sd(foreign.loc[foreign["年版"] == 2026, "age"]),
    }
    route = domestic["入団経路（分類）"].map(ROUTE_NAMES)
    gap = domestic["age"] - domestic["years"]
    refs["entry"] = {
        "other_share": round(float((route == "その他").sum() / route.notna().sum()), 4),
        "gap25_share": round(float((gap >= 25).sum() / gap.notna().sum()), 4),
    }
    refs["tenure"] = tenure_references(domestic)

    rows = []
    for role in ("野手", "投手"):
        part = domestic[domestic["role"] == role]
        bands = part["age"].map(lambda age: _band(age, CSV_BANDS))
        for label, _, _ in CSV_BANDS:
            sub = part[bands == label]
            for metric in ("n_pos", "n_neg", "n_green"):
                rows.append({"group": "special", "role": role, "band": label, "metric": metric, "n": len(sub),
                             "mean": round(float(sub[metric].mean()), 2), "sd": round(float(sub[metric].std()), 2), "source": AGE_PROFILE_SOURCE})
    bands = pitchers["age"].map(lambda age: _band(age, CSV_BANDS))
    for label, _, _ in CSV_BANDS:
        sub = pitchers[bands == label]
        for metric in (*PITCHER_ABILITIES, "nb", "mvsum", "mvmax"):
            values = sub[metric].dropna()
            rows.append({"group": "ability", "role": "投手", "band": label, "metric": metric, "n": len(values),
                         "mean": round(float(values.mean()), 2), "sd": round(float(values.std()), 2), "source": AGE_PROFILE_SOURCE})
    return refs, pd.DataFrame(rows)


def update_age_profile(rows: pd.DataFrame, path: Path = AGE_PROFILE_PATH) -> None:
    """real_age_profile の特能の行（両役割）と投手の能力の行を置き換える。ランクの指標（rk_*）・査定・野手の能力の行は残す。"""
    old = pd.read_csv(path, encoding="utf-8-sig")
    replaced = set(zip(rows["group"], rows["role"], rows["metric"]))
    keep = old[[(g, r, m) not in replaced for g, r, m in zip(old["group"], old["role"], old["metric"])]]
    out = pd.concat([rows, keep], ignore_index=True)
    order = {label: i for i, (label, _, _) in enumerate(CSV_BANDS)}
    out = out.assign(_g=out["group"].map({"special": 0, "ability": 1, "rating": 2}), _r=out["role"].map({"野手": 0, "投手": 1}), _b=out["band"].map(order))
    out = out.sort_values(["_g", "_r", "_b"], kind="stable").drop(columns=["_g", "_r", "_b"])
    out.to_csv(path, index=False, encoding="utf-8-sig")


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
    role = domestic["投手／野手"].where(domestic["投手／野手"] == "投手", "野手")
    role_band_share = {}
    for name, part in (("全体", domestic), ("投手", domestic[role == "投手"]), ("野手", domestic[role == "野手"])):
        role_band_share[name] = {band: round(float(part["age"].between(low, high).mean()), 4) for band, low, high in team_lib.AGE_BANDS}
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
        "domestic_role_band_share": role_band_share,
        "birth_month_share": {str(int(month)): float(value) for month, value in month_share.items()},
        "entry_age_counts": entry_counts,
        "route_age_counts": nested_counts(routed, ["role", "age_band", "route"]),
        "route_group_counts": nested_counts(routed, ["role", "group", "route"]),
        "check_references": check_references(frame)[0],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", nargs="?", default=str(DEFAULT_INPUT))
    parser.add_argument("--output", default=str(OUTPUT))
    args = parser.parse_args()
    frame = load(Path(args.input))
    data = build(frame)
    Path(args.output).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    update_age_profile(check_references(frame)[1])
    print(f"{AGE_PROFILE_PATH}: 特能の行と投手の能力の行を書き直しました")
    print(f"{args.output}: {data['teams']}球団・{data['players']}件（日本人 {data['domestic_players']}件）")


if __name__ == "__main__":
    main()
