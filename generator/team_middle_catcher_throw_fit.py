"""27〜30歳の国内捕手の送球ランクを守備適性に応じて1段階補正。"""
from collections import Counter


def eligible(p):
    return (p.get("role") == "野手" and p.get("position") == "捕手"
            and p.get("category") == "架空球団用" and p.get("roster_origin") == "domestic"
            and p.get("nationality") == "日本" and isinstance(p.get("age"), int)
            and 27 <= p["age"] <= 30
            and p.get("weakness_profile") != "送球不安")


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value, diagnostics=None):
    counts = diagnostics if diagnostics is not None else Counter()
    allowed = {row["name"] for row in ability_rows
               if row.get("target_role") in ("野手", "共通")}
    for p in players:
        if not eligible(p):
            continue
        abilities = p.get("abilities") or {}
        ranks = abilities.get("ranked_specials") or {}
        old = ranks.get("送球")
        arm, field, catch = (ability_numeric_value(abilities, k) for k in ("肩力","守備力","捕球"))
        if None in (arm, field, catch):
            continue
        # Throwing is technique, not simply arm strength. Keep the low-
        # defense tail and the explicitly drawn throwing weakness intact.
        if old == "送球E":
            if not (arm >= 65 and field >= 47 and catch >= 43):
                continue
            new, rate = "送球D", .40 if field >= 50 and catch >= 45 else .67
        elif old == "送球D":
            if not ((70 <= arm and field >= 49 and catch >= 46)
                    or (65 <= arm < 70 and field >= 55 and catch >= 50)
                    or (arm >= 75 and field >= 47 and catch >= 41)):
                continue
            new, rate = "送球C", .85 if field >= 54 and catch >= 50 else .60 if field >= 49 and catch >= 46 else .40
        elif old == "送球C":
            if not (arm >= 71 and field >= 52 and catch >= 46):
                continue
            new, rate = "送球B", .68 if 55 <= field <= 65 and 46 <= catch <= 57 else .35
        else:
            continue
        if new not in allowed or make_sub_rng(p["seed"], "team_middle_catcher_throw_v1").random() >= rate:
            continue
        # Never change more than one adjacent grade or other player fields.
        ranks["送球"] = new
        counts[old + "→" + new] += 1
