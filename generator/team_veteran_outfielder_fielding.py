"""A bounded late fielding adjustment for established domestic outfielders."""
from .tenure_floor import is_counted

NAMESPACE = "team_veteran_outfielder_fielding_v1"
PROBABILITY = 0.70
PROTECTED_WEAKNESSES = {"低守備", "低捕球", "送球不安"}


def year_end_age(player):
    """Use the generator's April 1 age and final birthday as in the audit."""
    age, month, day = (player.get(k) for k in ("age", "birth_month", "birth_day"))
    if not (isinstance(age, int) and 18 <= age <= 50
            and isinstance(month, int) and 1 <= month <= 12
            and isinstance(day, int) and 1 <= day <= 31):
        return None
    return age + ((month, day) > (4, 1))


def adjust(players, *, make_sub_rng, ability_numeric_value, ability, probability=PROBABILITY):
    for p in players:
        if (p.get("role") != "野手" or p.get("position") != "外野手"
                or p.get("category") != "架空球団用" or not is_counted(p)
                or not 11 <= (p.get("npb_years") or 0) <= 15
                or p.get("weakness_profile") in PROTECTED_WEAKNESSES
                or "エラー" in (p.get("special_abilities") or ())):
            continue
        age = year_end_age(p)
        if age is None or age > 32:
            continue
        ab = p.get("abilities") or {}
        fielding = ability_numeric_value(ab, "守備力")
        if fielding is None or not 56 <= fielding <= 59:
            continue
        rng = make_sub_rng(p["seed"], NAMESPACE)
        if rng.random() < probability:
            # Spread converted cards over 60–65, rather than setting a floor of 60.
            p["abilities"] = {**ab, "守備力": ability(fielding + rng.randint(4, 6))}
