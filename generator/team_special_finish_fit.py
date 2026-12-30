"""日本人選手の特能の保有率と、能力との結びつきを実在に近づける（洗い出し結果_2026-12-27_改修指示.md PR 7）。

球団確定後の最終段で、能力の仕上げ（1年目・捕手・投手・先発の上位）のあと、社会人・独立の処理の前に呼ぶ。
通常特能と、投手のランク特能2つ（ケガしにくさ・クイック）だけを変える。
12特能の付け替えは app.py の fictional_ability_special_link を、表の区分 PART と別の乱数で呼ぶ。
"""
from collections import Counter

# data/config/fictional_ability_special_link.json の区分。p・M は scripts/build_special_finish_table.py で測る
PART = "架空球団用_日本人_仕上げ"
NAMESPACE = "team_special_finish_v1"
# 投手のランク特能をやわらげる: (特能, 今のランク, 新しいランク, 割合)
RANK_SOFTENS = (("ケガしにくさ", "C", "D", 0.35), ("クイック", "F", "E", 0.45))
# 実在で一緒に持つ人がいない組。両方持っていたら、どちらかを外す
NEVER_TOGETHER = (("プルヒッター", "流し打ち"), ("インコースヒッター", "ミート多用"))
# 若手で減らした赤特の分を、実在で多い年代の三振で補う
STRIKEOUT, STRIKEOUT_YEARS, STRIKEOUT_MAX_CONTACT, STRIKEOUT_RATE = "三振", range(7, 13), 40, 0.25


def eligible(p):
    return p.get("category") == "架空球団用" and p.get("roster_origin") == "domestic" and p.get("nationality") == "日本"


def adjust(players, master, *, make_sub_rng, ability_special_link, ability_numeric_value, special_count_bounds,
           is_countable_special, is_special_allowed_for_player, aptitude_keys, special_rivals, conflicts, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    group_of = {str(row["name"]): str(row.get("group", "")) for row in master.abilities}
    for p in players:
        if not eligible(p):
            continue
        role = p["role"]
        aptitudes = {key: p.get(key) for key in aptitude_keys} if role == "投手" else None

        def allowed(name):
            return is_special_allowed_for_player(name, role, p["position"], p.get("sub_positions"), aptitudes)

        low, high = special_count_bounds(p["category"], p.get("player_class"))
        before = list(p["special_abilities"])
        after = ability_special_link(p["seed"], master, p, list(before), allowed, p["abilities"], part=PART, namespace=NAMESPACE)
        if p.get("npb_years") == 1:
            # 1年目には足さない（外すだけ）。実在の1年目は特能が少ないため
            after = [name for name in after if name in before]
        for name in sorted(set(after) - set(before)):
            counters["added", name] += 1
        for name in sorted(set(before) - set(after)):
            counters["removed", name] += 1

        def count():
            return sum(map(is_countable_special, after))

        rng = make_sub_rng(p["seed"], "team_special_finish_rank_v1")
        rolls = [rng.random() for _ in range(len(RANK_SOFTENS) + len(NEVER_TOGETHER) + 1)]
        if role == "投手":
            ranks = p["abilities"]["ranked_specials"]
            for roll, (group, old, new, rate) in zip(rolls, RANK_SOFTENS):
                if ranks.get(group) == group + old and roll < rate:
                    ranks[group] = group + new
                    counters["rank", group] += 1
        for roll, pair in zip(rolls[len(RANK_SOFTENS):], NEVER_TOGETHER):
            if all(name in after for name in pair) and count() > low:
                name = pair[0] if roll < 0.5 else pair[1]
                after.remove(name)
                counters["separated", name] += 1
        if (role == "野手" and (p.get("npb_years") or 0) in STRIKEOUT_YEARS and rolls[-1] < STRIKEOUT_RATE
                and ability_numeric_value(p["abilities"], "ミート") <= STRIKEOUT_MAX_CONTACT and STRIKEOUT not in after
                and count() < high and allowed(STRIKEOUT) and not special_rivals(after, STRIKEOUT, group_of, conflicts)):
            after.append(STRIKEOUT)
            counters["strikeout"] += 1
        p["special_abilities"] = after
