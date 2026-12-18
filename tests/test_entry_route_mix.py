"""架空球団用の入団経路：実在の役割・年齢・先発救援／ポジションの割合（年齢・年数・入団経路の偏り_2026-12-17.md の3）。"""
from collections import Counter

import app


def route_shares(role, age, group, seeds=range(6_000)):
    routes = Counter(
        app.generate_career_history(category="架空球団用", age=age, seed=seed, role=role, position_group=group)["entry_route"]
        for seed in seeds
    )
    return {route: routes[route] / len(seeds) for route in app.FICTIONAL_ENTRY_ROUTES}


def test_roles_and_groups_keep_the_same_possible_routes_per_age():
    # 年齢と矛盾しない経路の組み合わせ（球団生成の年数調整が使う）は、役割・区分で変わらない。
    for age in range(18, 46):
        combined = [route for route, weight in app.fictional_entry_route_weights_for_age(age) if weight > 0]
        for role, groups in app.FICTIONAL_ENTRY_ROUTE_GROUP_MULTIPLIERS.items():
            for group in ("", *groups):
                routes = [route for route, weight in app.fictional_entry_route_weights_for_age(age, role, group) if weight > 0]
                assert routes == combined, (age, role, group)


def test_relievers_lean_to_corporate_and_starters_to_high_school():
    starter, reliever = route_shares("投手", 28, "先発"), route_shares("投手", 28, "救援")
    assert reliever["社会人"] > starter["社会人"] + 0.08
    assert starter["高卒"] > reliever["高卒"] + 0.05


def test_infield_and_catchers_lean_to_high_school():
    third, outfield = route_shares("野手", 27, "三塁手"), route_shares("野手", 27, "外野手")
    assert third["高卒"] > outfield["高卒"] + 0.05
    fielder, pitcher = route_shares("野手", 28, ""), route_shares("投手", 28, "")
    assert fielder["高卒"] > pitcher["高卒"]


def test_other_route_is_rare():
    shares = route_shares("野手", 28, "")
    assert 0 < shares["その他"] < 0.008


def test_young_players_are_high_school_entries():
    shares = route_shares("投手", 19, "先発", range(2_000))
    assert shares["高卒"] > 0.98
