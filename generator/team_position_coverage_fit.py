"""Moderate excess secondary-position coverage in normal team rosters.

Reference: 2024–26 actual game cards (36 club-years), counting only positions
with numeric defense at least floor(0.7 * base fielding). Strong secondary
coverage is mostly already close. Trim surplus weak backup slots rather than
changing the primary position or the player's core fielding.
"""

B1, B2, B3, SS, OF = "一塁手", "二塁手", "三塁手", "遊撃手", "外野手"
# Domestic source -> secondary destination. Partial probabilities, not
# club quotas; preserve the option of a genuinely versatile player.
WEAK_TRIM = {
    B2: {OF: .70, SS: .65},
    B3: {OF: .48, B2: .65, SS: .65},
    SS: {OF: .55, B2: .40},
    OF: {B2: .45, SS: .55},
}
FIRST_BASE_DOWNWEIGHT = {B2: .85, B3: .85, SS: .90}


def adjust(players, *, make_sub_rng, ability_numeric_value, special_constraint_violations):
    for p in players:
        if p.get("role") != "野手" or p.get("roster_origin") != "domestic":
            continue
        main = p.get("position")
        original = p.get("sub_positions", [])
        if not original or main not in WEAK_TRIM:
            continue
        rng = make_sub_rng(p["seed"], "team_position_coverage_fit_v1")
        result = [dict(s) for s in original]
        # Remove only △, keep at least one secondary slot for players
        # already given secondary experience by the preceding correction.
        for pos, probability in WEAK_TRIM[main].items():
            if len(result) <= 1:
                break
            for s in result:
                if s["position"] == pos and s["aptitude"] == "△":
                    if rng.random() < probability:
                        result.remove(s)
                    break
        # The real first-base 60+ backup is uncommon even among highly
        # skilled middle infielders. Weaken the secondary aptitude, not
        # base fielding or the main position. Retain the position itself.
        field = ability_numeric_value(p.get("abilities", {}), "守備力") or 0
        if main in FIRST_BASE_DOWNWEIGHT:
            for s in result:
                if s["position"] != B1:
                    continue
                mark = s["aptitude"]
                if mark == "◎" and field >= 60 and rng.random() < FIRST_BASE_DOWNWEIGHT[main]:
                    s["aptitude"] = "○" if int(field * .8) < 60 else "△"
                elif mark == "○" and int(field * .8) >= 60 and int(field * .7) < 60 and rng.random() < .65:
                    s["aptitude"] = "△"
        if result != original and not special_constraint_violations(p | {"sub_positions": result}):
            p["sub_positions"] = result
