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
