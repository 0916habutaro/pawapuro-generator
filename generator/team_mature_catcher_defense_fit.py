"""31〜34歳・13年目以上の国内高卒捕手の守備力を限定補正する。"""
from collections import Counter
from generator.team_middle_catcher_blue_fit import eligible as domestic_catcher


def adjust(players, *, make_sub_rng, ability_numeric_value, ability, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    pool = [p for p in players if domestic_catcher(p)]

    def values(p):
        return tuple(ability_numeric_value(p["abilities"], k) for k in
                     ("ミート", "パワー", "肩力", "守備力", "捕球"))

    # Rank on non-fielding abilities so the weakness under investigation
    # cannot itself decide which card qualifies as a core catcher.
    pool = [p for p in pool if None not in values(p)]
    def score(p):
        c, pw, arm, _, catch = values(p)
        return c + pw + arm + catch
    scores = [score(p) for p in pool]
    for p in pool:
        if not (31 <= p["age"] <= 34 and (p.get("npb_years") or 0) >= 13
                and p.get("entry_route") == "高卒" and p.get("player_class") != "二軍級"):
            continue
        c, pw, arm, field, catch = values(p)
        if not (50 <= field <= 59 and catch >= 50 and (arm >= 60 or catch >= 58)):
            continue
        rank = 1 + sum(s > score(p) for s in scores)
        top2 = rank <= 2
        style = p.get("position_style")
        traits = set(p.get("special_abilities") or [])
        defensive = ((style == "守備型捕手" and catch >= 52 and arm >= 63)
                     or ("ホーム死守" in traits and catch >= 55 and arm >= 65))
        if not (top2 or defensive):
            continue
        if style == "打撃型捕手" and not (catch >= 55 and arm >= 65):
            continue
        if p.get("player_class") == "一軍控え級" and not (defensive or (top2 and catch >= 55)):
            continue
        rng = make_sub_rng(p["seed"], "team_mature_catcher_defense_v1")
        if rng.random() >= (.90 if top2 else .72):
            continue
        # Preserve the lower tail, high defensive specialists, and spread.
        # This is not a new universal D/C threshold or a role reassignment.
        increase = rng.randint(4, 6) if field >= 55 else rng.randint(3, 5)
        new = min(64, field + increase)
        p["abilities"]["守備力"] = ability(new)
        counters["fielding", new - field] += 1
