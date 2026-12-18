"""Assignment for the minimum domestic headcount at each NPB career year."""
from collections import Counter

# 12 clubs × 3 game editions (2024–26), foreign players excluded.
# No positive lower bound at any individual year from 9 onward.
TEAM_TENURE_MINIMUMS = (4, 4, 4, 3, 3, 2, 2, 1)


class TenureMinimumError(RuntimeError):
    """The sampled roster cannot be repaired without changing its age mix."""


def is_counted(player):
    return player["roster_origin"] == "domestic" and player["nationality"] == "日本"


def tenure_shortfall(players):
    counts = Counter(p["npb_years"] for p in players if is_counted(p))
    return {year: minimum - counts[year]
            for year, minimum in enumerate(TEAM_TENURE_MINIMUMS, 1)
            if counts[year] < minimum}


def minimum_assignment(costs):
    """Rectangular Hungarian algorithm: one unique player per mandatory slot.

    None denotes an impossible option. Existing players outside the assignment
    retain their careers. An impossible matching cannot yield a partial roster.
    """
    if not costs:
        return []
    n, m = len(costs), len(costs[0])
    if n > m:
        raise TenureMinimumError("年数別の最低人数を満たす国内選手が足りません。")
    u, v = [0] * (n + 1), [0] * (m + 1)
    matching, prev = [0] * (m + 1), [0] * (m + 1)
    for row in range(1, n + 1):
        matching[0], col = row, 0
        best, seen = [float("inf")] * (m + 1), [False] * (m + 1)
        while True:
            seen[col] = True
            i, delta, next_col = matching[col], float("inf"), 0
            for j in range(1, m + 1):
                if seen[j]:
                    continue
                cost = costs[i - 1][j - 1]
                if cost is not None and (reduced := cost - u[i] - v[j]) < best[j]:
                    best[j], prev[j] = reduced, col
                if best[j] < delta:
                    delta, next_col = best[j], j
            if not next_col:
                raise TenureMinimumError("現在の年齢・選手格では年数別の最低人数を満たせません。")
            for j in range(m + 1):
                if seen[j]:
                    u[matching[j]] += delta
                    v[j] -= delta
                else:
                    best[j] -= delta
            col = next_col
            if matching[col] == 0:
                break
        while col:
            matching[col] = matching[prev[col]]
            col = prev[col]
    result = [0] * n
    for col in range(1, m + 1):
        if matching[col]:
            result[matching[col] - 1] = col - 1
    return result


def plan_tenure_adjustments(players, choices_for):
    """Reserve all mandatory places jointly, including groups already at minimum.

    choices_for(player, year) returns (route, cost), or None if unsupported.
    """
    if not tenure_shortfall(players):
        return {}
    indices = [i for i, player in enumerate(players) if is_counted(player)]
    years = [year for year, minimum in enumerate(TEAM_TENURE_MINIMUMS, 1)
             for _ in range(minimum)]
    options = {
        year: [choices_for(players[i], year) for i in indices]
        for year in dict.fromkeys(years)
    }
    columns = minimum_assignment([
        [None if option is None else option[1] for option in options[year]]
        for year in years
    ])
    return {
        indices[col]: (year, options[year][col][0])
        for year, col in zip(years, columns)
        if players[indices[col]]["npb_years"] != year
    }


SECOND_YEAR_SIX_SHARE = 15 / 22  # 実在の2年目が5人の球団年は7、6人は15（2024〜26）。
SECOND_YEAR_DONOR_RESERVE = {1: 6, 3: 6}


def plan_second_year_smoothing(players, required, same_route_weight, rng):
    """Spread a repaired four-player cohort over five or six when feasible.

    Only teams originally below the mandatory second-year minimum qualify.
    Keep the mandatory assignment intact and do not borrow from older cohorts.
    """
    counts = Counter(player["npb_years"] for player in players if is_counted(player))
    minimum = TEAM_TENURE_MINIMUMS[1]
    if counts[2] >= minimum:
        return {}
    for index, (year, _route) in required.items():
        counts[players[index]["npb_years"]] -= 1
        counts[year] += 1
    if counts[2] != minimum:
        return {}
    limit = 2 if rng.random() < SECOND_YEAR_SIX_SHARE else 1
    changes = {}
    for _ in range(limit):
        options = []
        for index, p in enumerate(players):
            if index in required or index in changes or not is_counted(p):
                continue
            old_year = p["npb_years"]
            if old_year not in SECOND_YEAR_DONOR_RESERVE:
                continue
            reserve = max(SECOND_YEAR_DONOR_RESERVE[old_year], TEAM_TENURE_MINIMUMS[old_year - 1])
            surplus = counts[old_year] - reserve
            if surplus > 0 and (weight := same_route_weight(p)) > 0:
                # 実在比で人数が多い傾向の3年目を優先するが、年齢・経路も考慮する。
                options.append(((index, p), weight * surplus * (2 if old_year == 3 else 1)))
        if not options:
            break
        index, p = rng.choices([item for item, _ in options], [w for _, w in options])[0]
        changes[index] = (2, p["entry_route"])
        counts[p["npb_years"]] -= 1
    return changes


FIRST_YEAR_DONOR_RESERVE = {3: 6, 4: 6, 5: 5}
FIRST_YEAR_RECEIVER_CAP = {3: 7, 4: 7, 5: 6}


def plan_first_year_smoothing(players, planned, routes_for, rng):
    """Smooth the tails of year one without moving anyone into or out of year two."""
    counts = Counter(p["npb_years"] for p in players if is_counted(p))
    for i, (years, _route) in planned.items():
        counts[players[i]["npb_years"]] -= 1
        counts[years] += 1
    n = counts[1]
    minimum = TEAM_TENURE_MINIMUMS[0]
    if n == minimum:
        # 4人を一律に5人へ移さない。4・5・6人を残すソフト目標。
        draw = rng.random()
        limit = 0 if draw < 0.15 else 1 if draw < 0.45 else 2
    elif n >= 9:
        # 上側も8人に集中させない。一度に変更する人数には上限を置く。
        target = 7 if rng.random() < 0.7 else 8
        limit = min(n - target, 2)
    else:
        return {}
    changes = {}
    for _ in range(limit):
        options = []
        for i, p in enumerate(players):
            if i in planned or i in changes or not is_counted(p):
                continue
            old = p["npb_years"]
            if n == minimum:
                if old not in FIRST_YEAR_DONOR_RESERVE or counts[old] <= max(
                    FIRST_YEAR_DONOR_RESERVE[old], TEAM_TENURE_MINIMUMS[old - 1]
                ):
                    continue
                destinations = (1,)
            else:
                if old != 1:
                    continue
                destinations = tuple(y for y, cap in FIRST_YEAR_RECEIVER_CAP.items() if counts[y] < cap)
            for year in destinations:
                routes = routes_for(p, year)
                old_route = p["entry_route"]
                same = routes.get(old_route, 0) > 0
                if same:
                    route = old_route
                else:
                    # 経路を変える場合は、同じ年齢で無理のない経路に限る。
                    alternatives = {r: w for r, w in routes.items() if r != "その他" and w >= 0.25}
                    if not alternatives:
                        continue
                    route = max(alternatives, key=alternatives.__getitem__)
                other = old if year == 1 else year
                room = (counts[old] - FIRST_YEAR_DONOR_RESERVE[old] if year == 1
                        else FIRST_YEAR_RECEIVER_CAP[year] - counts[year])
                weight = routes[route] * room * (2 if other == 3 else 1)
                options.append((same, i, year, route, weight))
        if not options:
            break
        # 既存の入団経路を保てる候補を優先。1・3年目間を優先しつつ、出やすさも考慮。
        if any(option[0] for option in options):
            options = [option for option in options if option[0]]
        _, index, target, route, _ = rng.choices(options, [option[-1] for option in options])[0]
        changes[index] = (target, route)
        counts[players[index]["npb_years"]] -= 1
        counts[target] += 1
    return changes


def plan_third_sixth_year_smoothing(players, planned, same_route_weight, rng):
    """Ease recurring tails without touching the first two years or entry routes."""
    counts = Counter(p["npb_years"] for p in players if is_counted(p))
    for index, (year, _route) in planned.items():
        counts[players[index]["npb_years"]] -= 1
        counts[year] += 1
    moves = {}

    def move(sources, destinations):
        candidates, weights = [], []
        for i, p in enumerate(players):
            if i in planned or i in moves or not is_counted(p):
                continue
            old = p["npb_years"]
            if old not in sources or counts[old] <= sources[old]:
                continue
            for target, cap in destinations.items():
                if counts[target] >= cap:
                    continue
                # 3年目をまたぐ投手は既存の若手向け回復・球種補正が切り替わる。
                if (old == 3 or target == 3) and p.get("role") == "投手":
                    continue
                if (weight := same_route_weight(p, target)) > 0:
                    candidates.append((i, old, target, p["entry_route"]))
                    weights.append(weight * (counts[old] - sources[old])
                                   * (cap - counts[target]) / abs(old - target))
        if not candidates:
            return False
        index, old, target, route = rng.choices(candidates, weights)[0]
        moves[index] = (target, route)
        counts[old] -= 1
        counts[target] += 1
        return True

    # 3年目は平均を大きく動かさず、下限への集中と実在にない上側だけを調整。
    n = counts[3]
    if n == 4:
        draw = rng.random()
        limit = 0 if draw < 0.30 else 1 if draw < 0.70 else 2
        for _ in range(limit):
            if not move({4: 6, 5: 5}, {3: 6}):
                break
    elif n >= 10 and (n >= 11 or rng.random() < 0.50):
        target = 8 if rng.random() < 0.5 else 9
        for _ in range(min(n - target, 3)):
            if not move({3: target}, {4: 6, 5: 6}):
                break

    # 6年目の過密は、少なめに出る7・8年目で吸収。下限は引き上げない。
    n = counts[6]
    if n >= 8 and (n >= 9 or rng.random() < 0.55):
        target = 6 if rng.random() < 0.45 else 7
        for _ in range(min(n - target, 3)):
            if not move({6: target}, {7: 5, 8: 5}):
                break
    elif n == 2 and rng.random() < 0.66:
        move({7: 5, 8: 5}, {6: 3})
    return moves


def plan_veteran_tenure_smoothing(players, planned, same_route_weight, rng):
    """Ease the heavy 16+ tail with legal, small career moves, never a quota."""
    counts = Counter(p["npb_years"] for p in players if is_counted(p))
    for index, (year, _route) in planned.items():
        counts[players[index]["npb_years"]] -= 1
        counts[year] += 1
    n = sum(count for year, count in counts.items() if year >= 16)
    if n < 5:
        return {}
    # 5人を禁止しない。大きな偏りほど多めに調整するが、1球団最大3人まで。
    target = 5 if rng.random() < 0.15 else 4
    # 13〜15年目の過密を新たに作らない。年数単体でも過度に集中させない。
    cap = min(6 - sum(counts[y] for y in (13, 14, 15)), 3)
    moves = {}
    for _ in range(min(n - target, cap)):
        candidates, weights = [], []
        for index, p in enumerate(players):
            if index in planned or index in moves or not is_counted(p):
                continue
            old = p["npb_years"]
            if not 16 <= old <= 18:
                continue
            for year in (15, 14, 13):
                shift = old - year
                room = {13: 4, 14: 3, 15: 2}[year] - counts[year]
                if shift > 3 or room <= 0:
                    continue
                if (weight := same_route_weight(p, year)) > 0:
                    candidates.append((index, year, p["entry_route"]))
                    weights.append(weight * room / (shift * shift))
        if not candidates:
            break
        index, year, route = rng.choices(candidates, weights)[0]
        moves[index] = (year, route)
        counts[year] += 1
    return moves


def plan_second_year_floor_spread(players, planned, same_route_weight, rng):
    """Reduce four-player pile-up after the earlier optional adjustments."""
    counts = Counter(p["npb_years"] for p in players if is_counted(p))
    for i, (year, _route) in planned.items():
        counts[players[i]["npb_years"]] -= 1
        counts[year] += 1
    if counts[2] != TEAM_TENURE_MINIMUMS[1]:
        return {}
    draw = rng.random()
    # 4人も残し、5人への一律な移動を避ける。2年目の最低人数は変えない。
    limit = 0 if draw < 0.10 else 1 if draw < 0.45 else 2
    reserves = {1: 6, 3: 6, 4: 7}
    moves = {}
    for _ in range(limit):
        options, weights = [], []
        for i, p in enumerate(players):
            if i in planned or i in moves or not is_counted(p) or p.get("role") != "野手":
                continue
            old = p["npb_years"]
            if old not in reserves or counts[old] <= reserves[old]:
                continue
            weight = same_route_weight(p)
            if weight <= 0:
                continue
            room = counts[old] - reserves[old]
            options.append((i, old, p["entry_route"]))
            weights.append(weight * room * {1: 1.0, 3: 2.0, 4: 0.6}[old])
        if not options:
            break
        # 4年目は1・3年目に適切な野手がいない場合だけ候補にする。
        if any(old != 4 for _, old, _ in options):
            selected = [(option, w) for option, w in zip(options, weights) if option[1] != 4]
            options, weights = zip(*selected)
        index, old, route = rng.choices(options, weights)[0]
        moves[index] = (2, route)
        counts[old] -= 1
    return moves


# 年数ごとの人数の上限（外国人を除く1球団）。2022〜2026年版60チームの、1〜8年目と16年目以上は
# 95%点、9〜15年目は最大（95%点では14・15年目が2人になり狭すぎるため）。
TEAM_TENURE_MAXIMUMS = (8, 8, 9, 9, 8, 8, 7, 6, 9, 7, 6, 5, 4, 4, 3)
TEAM_TENURE_VETERAN_YEAR = len(TEAM_TENURE_MAXIMUMS) + 1
TEAM_TENURE_VETERAN_MAXIMUM = 5
TENURE_CAP_MAX_STEP = 4


def tenure_bucket(year):
    return min(int(year), TEAM_TENURE_VETERAN_YEAR)


def tenure_cap(bucket):
    return TEAM_TENURE_VETERAN_MAXIMUM if bucket >= TEAM_TENURE_VETERAN_YEAR else TEAM_TENURE_MAXIMUMS[bucket - 1]


def tenure_excess(players):
    """上限を超えた年数（16年目以上はまとめて16）と、超えた人数。"""
    counts = Counter(tenure_bucket(p["npb_years"]) for p in players if is_counted(p))
    return {bucket: count - tenure_cap(bucket) for bucket, count in sorted(counts.items()) if count > tenure_cap(bucket)}


def tenure_minimum(bucket):
    return TEAM_TENURE_MINIMUMS[bucket - 1] if bucket <= len(TEAM_TENURE_MINIMUMS) else 0


def _cap_move_options(players, counts, source, routes_for, excluded, skip):
    """source の年数の選手を、空きのある近い年数（skip を除く）へ移す案と重み。"""
    options = []
    for index, player in enumerate(players):
        if index in excluded or not is_counted(player) or tenure_bucket(player["npb_years"]) != source:
            continue
        old_year, old_route = int(player["npb_years"]), player["entry_route"]
        for year in range(max(1, old_year - TENURE_CAP_MAX_STEP), old_year + TENURE_CAP_MAX_STEP + 1):
            bucket = tenure_bucket(year)
            room = tenure_cap(bucket) - counts[bucket]
            if bucket == source or bucket in skip or room <= 0:
                continue
            routes = routes_for(player, year)
            if routes.get(old_route, 0) > 0:
                route, weight = old_route, routes[old_route]
            else:
                alternatives = {r: w for r, w in routes.items() if r != "その他" and w >= 0.25}
                if not alternatives:
                    continue
                route = max(alternatives, key=alternatives.__getitem__)
                weight = alternatives[route] * 0.3
            options.append(((index, year, route), weight * room / abs(year - old_year) ** 2))
    return options


def next_tenure_cap_move(players, routes_for, rng, excluded=()):
    """上限を超えた年数の選手を1人、空きのある近い年数へ移す案（index, year, route）。

    routes_for(player, year) はその年齢・選手格で取りうる経路と重み。移す先は上限まで、
    移す元は上限を超えているので最低人数を割らない。同じ経路を保てる移し先と、近い年数を優先する。
    超えた人数の多い年数から順に移し先を探し、どれも近い年数が埋まっているときは、
    近くの埋まった年数の選手を先に空きのある年数へ移して場所を空ける（最低人数は割らない）。
    """
    excess = tenure_excess(players)
    if not excess:
        return None
    counts = Counter(tenure_bucket(p["npb_years"]) for p in players if is_counted(p))
    sources = sorted(excess, key=lambda bucket: (-excess[bucket], bucket))
    options = []
    for source in sources:
        options = _cap_move_options(players, counts, source, routes_for, excluded, ())
        if options:
            break
    else:
        for source in sources:
            near = [bucket for bucket in range(max(1, source - TENURE_CAP_MAX_STEP), source + TENURE_CAP_MAX_STEP + 1)
                    if bucket != source and bucket not in excess and counts[bucket] >= tenure_cap(bucket)
                    and counts[bucket] - 1 >= tenure_minimum(bucket)]
            for bucket in near:
                options += _cap_move_options(players, counts, bucket, routes_for, excluded, (*excess, *near))
            if options:
                break
    if not options:
        return None
    return rng.choices([option for option, _ in options], [weight for _, weight in options])[0]
