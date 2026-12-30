#!/usr/bin/env python3
"""特能の仕上げ（generator/team_special_finish_fit.py）の表の p・M を、球団生成で測り直す
（`洗い出し結果_2026-12-27_改修指示.md` PR 7）。

使い方:
    python scripts/build_special_finish_table.py               # 正式: 球団生成300球団（seed 1〜300）で測って表に書く
    python scripts/build_special_finish_table.py --teams 60    # 途中確認用（書き込まない。--write を付ければ書く）

書く場所: data/config/fictional_ability_special_link.json の区分「架空球団用_日本人_仕上げ」。
- p は、特能の仕上げの直前の、区分（投手は先発・救援、野手はメインのポジション）ごとの保有率。
- M は、区分ごとの exp(b × z) の平均 × 直前の保有率 ÷ 目標の保有率（保有率は役割全体。レーザービームは外野手だけ）。
  目標の保有率は、同じ区分の「実在」にある。重み w・b と、目標の保有率は変えない。
- 測るときは、仕上げの直前の選手を写し取る（仕上げは何もしない）。前の処理は変わらない。
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import os
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))
sys.path.insert(0, str(APP_DIR / "scripts"))

import checklib  # noqa: E402,F401  Windows でも表示の文字を出せるようにする
from generator.team_special_finish_fit import PART, eligible  # noqa: E402

TABLE_PATH = APP_DIR / "data" / "config" / "fictional_ability_special_link.json"
OFFICIAL_TEAMS = 300
_state: dict[str, Any] = {}


def _init_worker() -> None:
    logging.disable(logging.WARNING)
    import app

    _state.update(app=app, master=app.load_master_data(), table=json.loads(TABLE_PATH.read_text(encoding="utf-8"))["区分"][PART], rows=[])
    app.team_special_finish_fit.adjust = _record


def _record(players: list[dict[str, Any]], *_args: Any, **_kwargs: Any) -> None:
    """仕上げの代わりに、直前の選手の (役割, 区分, 能力, 持っている対象の特能) を写し取る。"""
    app, table = _state["app"], _state["table"]
    # 作り直しがあれば、最後の1回だけを残す
    _state["rows"] = [
        (role, segment, app.fictional_ability_link_values(role, p["abilities"], p.get("breaking_balls") or []),
         [name for name in p["special_abilities"] if name in table["特能"][role]])
        for p in players if eligible(p)
        for role in [p["role"]] for segment in [("先発" if p["position"] == "先発" else "救援") if role == "投手" else p["position"]]
    ]


def _team(seed: int) -> list[tuple[str, str, dict[str, float], list[str]]]:
    _state["app"].generate_team(seed, master=_state["master"])
    return _state["rows"]


def collect(teams: int, start: int, workers: int) -> list[tuple[str, str, dict[str, float], list[str]]]:
    with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker) as pool:
        return [row for rows in pool.map(_team, range(start, start + teams), chunksize=4) for row in rows]


def measure(rows: list[tuple[str, str, dict[str, float], list[str]]], table: dict[str, Any]) -> dict[tuple[str, str, str], tuple[float, float]]:
    """{(役割, 特能, 区分): (p, M)}。"""
    counts: Counter = Counter((role, segment) for role, segment, *_ in rows)
    held: Counter = Counter((role, name, segment) for role, segment, _values, names in rows for name in names)
    powers: dict[tuple[str, str, str], float] = defaultdict(float)
    for role, segment, values, _names in rows:
        stats = table["平均・SD"][role].get(segment, {})
        for name, entry in table["特能"][role].items():
            if segment in entry["区分"]:
                weights = entry["w"]
                z = sum(w * (values[key] - stats[key][0]) / stats[key][1] for key, w in weights.items())
                powers[role, name, segment] += math.exp(entry["b"] * z / math.sqrt(sum(w * w for w in weights.values())))
    out = {}
    for role, names in table["特能"].items():
        for name, entry in names.items():
            segments = list(entry["区分"])
            rate = sum(held[role, name, s] for s in segments) / sum(counts[role, s] for s in segments) * 100
            ratio = rate / table["実在"][role][name]["目標の保有率"]
            for s in segments:
                n = counts[role, s]
                out[role, name, s] = (round(held[role, name, s] / n, 4), round(powers[role, name, s] / n * ratio, 4))
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="特能の仕上げの表の p・M を測り直します。")
    parser.add_argument("--teams", type=int, default=OFFICIAL_TEAMS, help=f"球団数（正式は{OFFICIAL_TEAMS}）")
    parser.add_argument("--start", type=int, default=1, help="最初の球団seed")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    parser.add_argument("--write", action="store_true", help="正式の規模でなくても表に書く")
    args = parser.parse_args()
    data = json.loads(TABLE_PATH.read_text(encoding="utf-8"))
    table = data["区分"][PART]
    measured = measure(collect(args.teams, args.start, args.workers), table)
    print(f"球団生成 {args.teams}球団（seed {args.start}〜{args.start + args.teams - 1}）")
    print("特能 区分: p 前→今回、M 前→今回")
    for (role, name, segment), (p, m) in measured.items():
        entry = table["特能"][role][name]["区分"][segment]
        print(f"  {name} {segment}: {entry['p']}→{p}、{entry['M']}→{m}")
        entry.update(p=p, M=m)
    if args.teams == OFFICIAL_TEAMS or args.write:
        TABLE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"書き出しました: {TABLE_PATH}")
    else:
        print("途中確認用なので書き込んでいません（--write で書く）")


if __name__ == "__main__":
    main()
