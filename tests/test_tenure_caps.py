"""球団生成の年数ごとの人数の上限（外国人を除く）。"""
import logging
import random
import sys
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))

import app  # noqa: E402
from generator import tenure_floor  # noqa: E402


def native(years, route="大卒", age=30, role="投手"):
    return {"roster_origin": "domestic", "nationality": "日本", "npb_years": years, "entry_route": route, "age": age, "role": role}


def test_caps_are_not_below_minimums():
    for year, minimum in enumerate(tenure_floor.TEAM_TENURE_MINIMUMS, 1):
        assert tenure_floor.tenure_cap(year) >= minimum
    assert tenure_floor.tenure_cap(16) == tenure_floor.tenure_cap(25) == tenure_floor.TEAM_TENURE_VETERAN_MAXIMUM


def test_excess_counts_veterans_together_and_ignores_foreign_players():
    players = [native(16 + i % 4) for i in range(6)] + [native(2) for _ in range(9)]
    players += [{**native(2), "roster_origin": "foreign_import", "nationality": "アメリカ"}]
    assert tenure_floor.tenure_excess(players) == {2: 1, 16: 1}


def test_move_goes_to_a_near_year_with_room_and_keeps_the_route():
    players = [native(2) for _ in range(9)] + [native(3) for _ in range(9)] + [native(1) for _ in range(5)]
    routes_for = lambda p, year: {"大卒": 1.0}  # noqa: E731
    index, year, route = tenure_floor.next_tenure_cap_move(players, routes_for, random.Random(1))
    assert players[index]["npb_years"] == 2
    assert year != 3 and abs(year - 2) <= tenure_floor.TENURE_CAP_MAX_STEP
    assert route == "大卒"


def test_no_move_without_an_allowed_destination():
    players = [native(2) for _ in range(9)]
    assert tenure_floor.next_tenure_cap_move(players, lambda p, year: {}, random.Random(1)) is None


def test_tries_the_next_exceeded_year_when_the_first_has_no_destination():
    # 1年目は上限+1だが2〜5年目が埋まっている。3年目も上限+1で、6・7年目に空きがある
    players = [native(1) for _ in range(9)] + [native(2) for _ in range(8)] + [native(3) for _ in range(10)]
    players += [native(4) for _ in range(9)] + [native(5) for _ in range(8)]
    routes_for = lambda p, year: {"大卒": 1.0}  # noqa: E731
    index, year, _route = tenure_floor.next_tenure_cap_move(players, routes_for, random.Random(1))
    assert players[index]["npb_years"] == 3
    assert year in (6, 7)


def test_makes_room_in_a_full_near_year_when_no_direct_move_exists():
    players = [native(1) for _ in range(9)] + [native(2) for _ in range(8)] + [native(3) for _ in range(9)]
    players += [native(4) for _ in range(9)] + [native(5) for _ in range(8)]
    routes_for = lambda p, year: {"大卒": 1.0}  # noqa: E731
    index, year, _route = tenure_floor.next_tenure_cap_move(players, routes_for, random.Random(1))
    assert players[index]["npb_years"] in (2, 3, 4, 5)
    assert year >= 6
    # 何度か移すと上限に収まる
    for _ in range(4):
        move = tenure_floor.next_tenure_cap_move(players, routes_for, random.Random(1))
        if move is None:
            break
        players[move[0]] = native(move[1])
    assert tenure_floor.tenure_excess(players) == {}
    for year in range(1, 6):
        assert sum(p["npb_years"] == year for p in players) >= tenure_floor.tenure_minimum(year)


def test_generated_team_with_full_near_years_keeps_caps():
    # 1〜5年目が埋まり、1年目の超過を直接移せなかった球団（validate_team_mode の seed）
    logging.disable(logging.WARNING)
    try:
        team = app.generate_team(20261338, master=app.load_master_data())
    finally:
        logging.disable(logging.NOTSET)
    assert tenure_floor.tenure_excess([p for p in team["players"] if tenure_floor.is_counted(p)]) == {}


@pytest.mark.parametrize("seed", range(1, 13))
def test_generated_teams_keep_caps_and_minimums(seed):
    logging.disable(logging.WARNING)
    try:
        team = app.generate_team(seed, master=app.load_master_data())
    finally:
        logging.disable(logging.NOTSET)
    natives = [p for p in team["players"] if tenure_floor.is_counted(p)]
    assert tenure_floor.tenure_excess(natives) == {}
    assert tenure_floor.tenure_shortfall(natives) == {}
