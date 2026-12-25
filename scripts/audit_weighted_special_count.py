#!/usr/bin/env python3
"""実在と生成でランクを含む青特・赤特の個数を開発用に比較する。

入力: 旧実在属性付きCSV（season/team/name/role/pos/age/years/foreign/n）、
2026年末版の検証済みCSV（同列、red/ranked/matched/two_way 追加）、
生成選手のJSONL[.gz]（1行1球団、teamとafterまたはplayers）。
旧実在のランク・赤特はリポジトリの2024・25年の原データから照合。
2026年末版の属性不明者は全体集計に残して属性別から除外。
出力はローカルCSVのみ。選手生成・旧チェックの基準は変更しない。
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
import tempfile
import unicodedata
from collections import defaultdict
from pathlib import Path

import pandas as pd

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))
sys.path.insert(0, str(APP_DIR / "scripts"))

import build_real_team_reference as ref
from generator import team_analysis as ta
from weighted_special_count import comparable_generated_counts, weighted_counts

COUNT_COLUMNS = ["normal_blue", "normal_red", "rank_blue", "rank_red",
                 "weighted_blue", "weighted_red"]


def key(season, team, name, role):
    return (int(season), str(team), "".join(unicodedata.normalize("NFKC", str(name)).split()), role)


def real_old(path):
    metadata = pd.read_csv(path)
    metadata = metadata[metadata.season.isin([2024, 2025])].copy()
    values = {}
    with tempfile.TemporaryDirectory() as temp:
        folders = ref.extract_seasons(ref.DEFAULT_ZIP, Path(temp))
        for season in (2024, 2025):
            tables, _ = ref.parse_directory(folders[season])
            events = defaultdict(list)
            for row in tables["specials"].itertuples():
                events[row.team, row.name].append((row.special, row.special_kind))
            for player in tables["players"].itertuples():
                special = events[player.team, player.name]
                normal_names = dict.fromkeys(name for name, typ in special
                    if typ not in {"rank", "usage", "green"} and not name.endswith("キラー"))
                n = ta.special_counts(normal_names)
                ranks = [name for name, typ in special if typ == "rank"]
                k = key(season, f"{season}-{player.team}", player.name, player.role)
                if k in values:
                    raise ValueError(f"実在キー重複: {k}")
                values[k] = weighted_counts(n["n_blue"], n["n_red"], ranks)
    rows = []
    for row in metadata.to_dict("records"):
        counts = values[key(row["season"], row["team"], row["name"], row["role"])]
        if counts["normal_blue"] != row["n"]:
            raise ValueError(f"旧青特数不一致: {row['team']} {row['name']} {counts['normal_blue']} != {row['n']}")
        rows.append({**row, **counts})
    return pd.DataFrame(rows)


def real_winter(path):
    frame = pd.read_csv(path)
    frame = frame[~frame.two_way].copy()
    rows = []
    for row in frame.to_dict("records"):
        ranks = str(row["ranked"]).split("、") if pd.notna(row["ranked"]) else []
        counts = weighted_counts(int(row["n"]), int(row["red"]), ranks)
        rows.append({**row, **counts})
    return pd.DataFrame(rows)


def generated(path):
    rows = []
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as source:
        for line in source:
            team = json.loads(line)
            players = team.get("after", team.get("players"))
            if not isinstance(players, list) or not players:
                raise ValueError("生成データの球団行に選手配列がありません")
            for p in players:
                role = p["role"]
                pos = ("先発" if p["position"] == "先発" else "救援") if role == "投手" else p["position"]
                rows.append(dict(team=team["team"], name=p["name"], role=role, pos=pos,
                                 foreign=p["roster_origin"] == "foreign_import",
                                 years=p.get("npb_years"), age=p.get("age"),
                                 **comparable_generated_counts(p)))
    return pd.DataFrame(rows)


def summarize(real, gen):
    records, dist = [], []
    scopes = [("全体", lambda d: pd.Series(True, index=d.index))]
    for role in ("投手", "野手"):
        scopes.append((role, lambda d, role=role: d.role.eq(role)))
        for foreign in (False, True):
            label = "外国人" if foreign else "国内"
            scopes.append((f"{label}{role}", lambda d, role=role, f=foreign: d.role.eq(role) & d.foreign.eq(f)))
    for pos in ("先発", "救援", "捕手", "一塁手", "二塁手", "三塁手", "遊撃手", "外野手"):
        scopes.append((pos, lambda d, p=pos: d.pos.eq(p)))
        for lo, hi in ((1, 1), (2, 3), (4, 7), (8, 10), (11, 15), (16, 99)):
            years_label = f"{lo}年目" if lo == hi else f"{lo}年目以降" if hi == 99 else f"{lo}–{hi}年目"
            scopes.append((f"国内{pos} {years_label}", lambda d, p=pos, l=lo, h=hi:
                           d.pos.eq(p) & d.foreign.eq(False) & d.years.between(l,h)))
        for lo, hi in ((18, 22), (23, 26), (27, 30), (31, 34), (35, 99)):
            age_label = f"{lo}歳以上" if hi == 99 else f"{lo}–{hi}歳"
            scopes.append((f"国内{pos} {age_label}", lambda d, p=pos,l=lo,h=hi:
                           d.pos.eq(p) & d.foreign.eq(False) & d.age.between(l,h)))
    for role in ("投手", "野手"):
        for lo, hi in ((1,1), (2,99)):
            years_label = f"{lo}年目" if lo == hi else f"{lo}年目以降"
            scopes.append((f"外国人{role} {years_label}", lambda d, r=role,l=lo,h=hi:
                           d.role.eq(r) & d.foreign.eq(True) & d.years.between(l,h)))
    for name, selector in scopes:
        row = {"group": name}
        for label, frame in (("real", real), ("gen", gen)):
            q = frame[selector(frame)]
            row[f"{label}_n"] = len(q)
            for col in COUNT_COLUMNS:
                row[f"{label}_{col}"] = q[col].mean()
            if label == "gen":
                for col in ("unobserved_blue", "unobserved_red", "full_weighted_blue", "full_weighted_red"):
                    row[f"{label}_{col}"] = q[col].mean()
            for color in ("blue", "red"):
                a = q[f"weighted_{color}"]
                row[f"{label}_{color}_min"] = a.min()
                row[f"{label}_{color}_max"] = a.max()
                for field, series in (("zero", a.eq(0)), ("ge5", a.ge(5)), ("ge7", a.ge(7))):
                    row[f"{label}_{color}_{field}"] = 100 * series.mean()
                for value, count in a.value_counts().sort_index().items():
                    dist.append(dict(group=name, source=label, color=color, score=value, count=count,
                                     sample=len(a), percent=100*count/len(a)))
        for col in COUNT_COLUMNS:
            row[f"gap_{col}"] = row[f"gen_{col}"] - row[f"real_{col}"]
        records.append(row)
    return pd.DataFrame(records), pd.DataFrame(dist)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old-reference", type=Path, required=True)
    parser.add_argument("--winter-reference", type=Path, required=True)
    parser.add_argument("--generated", type=Path, required=True)
    parser.add_argument("--outdir", type=Path, required=True)
    args = parser.parse_args()
    r = pd.concat([real_old(args.old_reference), real_winter(args.winter_reference)], ignore_index=True)
    g = generated(args.generated)
    print("real", len(r), "generated", len(g), "teams", g.team.nunique())
    assert len(g) and len(r)
    summary, dist = summarize(r,g)
    args.outdir.mkdir(parents=True, exist_ok=True)
    for name, table in (("summary",summary),("distribution",dist),("real",r),("generated",g)):
        table.to_csv(args.outdir / (name + ".csv"), index=False, encoding="utf-8-sig")
    cols = ["group","real_n","gen_n","real_weighted_blue","gen_weighted_blue","gap_weighted_blue",
            "real_weighted_red","gen_weighted_red","gap_weighted_red"]
    print(summary[cols].head(17).round(3).to_string(index=False))
    print("最大乖離（実在30カード以上）")
    for color in ("blue","red"):
        print(summary[summary.real_n.ge(30)].sort_values("gap_weighted_"+color,key=abs,ascending=False)[cols].head(10).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
