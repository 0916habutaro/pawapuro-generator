"""Trade an overrepresented blue trait for キレ○ in a narrow relief cohort."""
from .tenure_floor import is_counted

NAME = "キレ○"
DONOR = "緩急○"
CONFLICTS = frozenset({NAME, "キレ×", "抜け球"})
NAMESPACE = "team_mid_left_reliever_sharp_break_v1"


def adjust(players, ability_rows, *, make_sub_rng, pitch_movement):
    blue = {row["name"] for row in ability_rows if row.get("kind") == "blue"}
    if not {NAME, DONOR} <= blue:
        return
    for p in players:
        if (p.get("role") != "投手" or p.get("position") not in {"中継ぎ", "抑え"}
                or p.get("category") != "架空球団用" or not is_counted(p)
                or not (p.get("batting_throwing") or "").startswith("左投")
                or not 4 <= (p.get("npb_years") or 0) <= 7):
            continue
        specials = p.get("special_abilities", ())
        if DONOR not in specials or CONFLICTS.intersection(specials):
            continue
        peak = max((pitch_movement(q) for q in p.get("breaking_balls", ())
                    if q.get("kind") == "breaking" and not q.get("is_second_pitch")), default=0)
        if peak < 4:
            continue
        # ピークの高い投手を優先。同格の青特だけを置換し、青特数・投手評価を維持する。
        chance = 0.95 if peak >= 5 else 0.86
        if make_sub_rng(p["seed"], NAMESPACE).random() < chance:
            index = specials.index(DONOR)
            p["special_abilities"] = [*specials[:index], NAME, *specials[index + 1:]]
