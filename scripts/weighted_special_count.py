#!/usr/bin/env python3
"""開発時の青特・赤特の加重個数。旧来の通常特能個数とは別の指標。

A/B は青1、Cは青0.5、Dは0、Eは赤0.5、F/Gは赤1。
既存の通常特能数・査定・生成ロジックは変更しない。
"""
from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Mapping

from generator import team_analysis as ta

RANK_WEIGHTS = {
    "A": (1., 0.), "B": (1., 0.), "C": (.5, 0.), "D": (0., 0.),
    "E": (0., .5), "F": (0., 1.), "G": (0., 1.),
}


def rank_counts(ranks: Iterable[str] | Mapping[str, str]) -> tuple[float, float]:
    """ランク表記の末尾から加重。未記録は加点せず、一系統は一度だけ。"""
    values = ranks.values() if isinstance(ranks, Mapping) else ranks
    families: dict[str, str] = {}
    for value in values:
        name = unicodedata.normalize("NFKC", str(value)).strip()
        if not name:
            continue
        if len(name) < 2 or name[-1] not in RANK_WEIGHTS:
            raise ValueError(f"無効なランク系特能: {value!r}")
        family, rank = name[:-1], name[-1]
        if family in families and families[family] != rank:
            raise ValueError(f"同じ系統の異なるランク: {family}")
        families[family] = rank
    blue = sum(RANK_WEIGHTS[rank][0] for rank in families.values())
    red = sum(RANK_WEIGHTS[rank][1] for rank in families.values())
    return float(blue), float(red)


def weighted_counts(normal_blue: int, normal_red: int,
                    ranks: Iterable[str] | Mapping[str, str]) -> dict[str, float]:
    """通常特能とランク加重を別々に保持し、合計も返す。"""
    blue, red = rank_counts(ranks)
    return {
        "normal_blue": normal_blue, "normal_red": normal_red,
        "rank_blue": blue, "rank_red": red,
        "weighted_blue": normal_blue + blue, "weighted_red": normal_red + red,
    }


def generated_counts(player: Mapping) -> dict[str, float]:
    """生成選手の通常・ランク系は別フィールドから取得して二重計上しない。"""
    traits = dict.fromkeys(player.get("special_abilities") or [])
    normal = ta.special_counts(n for n in traits if not n.endswith("キラー"))
    ranks = (player.get("abilities") or {}).get("ranked_specials") or {}
    return weighted_counts(normal["n_blue"], normal["n_red"], ranks)

def comparable_generated_counts(player: Mapping) -> dict[str, float]:
    """投手の送球は実在カードで未観測。全ランク集計と比較可能分を併記。"""
    full = generated_counts(player)
    ranks = (player.get("abilities") or {}).get("ranked_specials") or {}
    comparable_ranks = (
        {family: rank for family, rank in ranks.items() if family != "送球"}
        if player.get("role") == "投手" else ranks
    )
    comparable = weighted_counts(full["normal_blue"], full["normal_red"], comparable_ranks)
    return {
        **comparable,
        "unobserved_blue": full["rank_blue"] - comparable["rank_blue"],
        "unobserved_red": full["rank_red"] - comparable["rank_red"],
        "full_weighted_blue": full["weighted_blue"],
        "full_weighted_red": full["weighted_red"],
    }
