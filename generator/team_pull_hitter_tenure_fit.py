"""Move at most one Pull Hitter to a comparable veteran in a finalized roster."""
from .tenure_floor import is_counted

NAME = "プルヒッター"
RNG_NAMESPACE = "team_pull_hitter_tenure_fit_v1"


def adjust(players, ability_rows, *, team_seed, make_sub_rng, ability_numeric_value,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, conflicts):
    """Preserve each team's total and avoid altering the role or ability of either card."""
    if make_sub_rng(team_seed, RNG_NAMESPACE).random() >= 0.5:
        return
    group_of = {row["name"]: row.get("group", "") for row in ability_rows}
    if NAME not in group_of:
        return
    donors = []
    recipients = []
    for p in players:
        if p.get("role") != "野手" or p.get("category") != "架空球団用" or not is_counted(p):
            continue
        years = p.get("npb_years")
        if not years or 8 <= years <= 10:
            continue
        a = p["abilities"]
        power = ability_numeric_value(a, "パワー")
        trajectory = ability_numeric_value(a, "弾道")
        hand = (p.get("batting_throwing") or "").partition("投")[2]
        if power is None or trajectory is None or hand not in {"右打", "左打", "両打"}:
            continue
        specials = p["special_abilities"]
        lo, hi = special_count_bounds("架空球団用", p.get("player_class"))
        count = sum(is_countable_special(n) for n in specials)
        if NAME in specials:
            if years <= 7 and count > lo:
                donors.append((p, power, trajectory, hand))
        elif (years >= 11 and trajectory >= 2 and count < hi
                and not special_rivals(specials, NAME, group_of, conflicts)
                and is_special_allowed_for_player(NAME, "野手", p["position"], p.get("sub_positions", []), None)):
            recipients.append((p, power, trajectory, hand))

    best = None
    for src, sp, st, sh in donors:
        for dest, dp, dt, dh in recipients:
            if src["position"] != dest["position"] or sh != dh or abs(sp - dp) > 8 or abs(st - dt) > 1:
                continue
            score = (abs(sp - dp), abs(st - dt), src["seed"], dest["seed"])
            if best is None or score < best[0]:
                best = (score, src, dest)
    if best is not None:
        _, src, dest = best
        src["special_abilities"] = [n for n in src["special_abilities"] if n != NAME]
        dest["special_abilities"] = [*dest["special_abilities"], NAME]
