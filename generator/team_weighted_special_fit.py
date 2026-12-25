"""球団確定後に、実在との加重青赤特の残差を選手像に合わせて緩和する。

初期抽選や背番号・構成・査定を使う球団編成に波及させない。
変更は若手救援の回復/四球/抜け球、ベテラン先発のノビ/スロースターター、
若手遊撃の適性に合う通常青特に限定する。回復のみ同球団の27〜34歳救援との
相反する乖離を同時に緩和し、救援全体の赤特加重を増減させない。新たなGや全員一律の付与は行わない。
"""
from collections import Counter


def cohort(p):
    if (p.get("category") != "架空球団用" or p.get("roster_origin") != "domestic"
            or p.get("nationality") != "日本"):
        return None
    age, years = p.get("age"), p.get("npb_years")
    if not isinstance(age, int) or not isinstance(years, int):
        return None
    if p.get("role") == "投手":
        if p.get("position") in ("中継ぎ", "抑え") and 18 <= age <= 22:
            return "young_relief"
        if p.get("position") == "先発" and age >= 35:
            return "senior_starter"
    if p.get("role") == "野手" and p.get("position") == "遊撃手" and 23 <= age <= 26:
        return "young_shortstop"
    return None


def recovery_donor(p):
    return (p.get("category") == "架空球団用" and p.get("roster_origin") == "domestic"
            and p.get("nationality") == "日本" and p.get("role") == "投手"
            and p.get("position") in ("中継ぎ", "抑え")
            and isinstance(p.get("age"), int) and 27 <= p["age"] <= 34
            and isinstance(p.get("npb_years"), int) and p["npb_years"] >= 6)


def pair_recovery(players, by_name, *, make_sub_rng, ability_numeric_value, counters):
    """同じ球団の救援内で、1人ずつ逆向きに0.5点だけ移す。

    若手は回復E/F不足、成熟救援は逆にE/F過多。両者の能力上の適性を守り、
    若手だけの一律引き下げで救援全体の回復ランクを悪化させない。
    """
    def rank(p):
        return p.get("abilities", {}).get("ranked_specials", {}).get("回復")

    def val(p, k):
        return ability_numeric_value(p.get("abilities", {}), k)

    def eligible_values(p):
        return val(p, "コントロール") is not None and val(p, "スタミナ") is not None

    if not all(name in by_name and by_name[name].get("target_role") in ("投手", "共通")
               for name in ("回復D", "回復E", "回復F")):
        return
    donors = [p for p in players if recovery_donor(p) and rank(p) in ("回復E", "回復F")
              and eligible_values(p) and val(p, "コントロール") >= 45 and val(p, "スタミナ") >= 40]
    young = [p for p in players if cohort(p) == "young_relief" and p["npb_years"] <= 4
             and eligible_values(p) and val(p, "コントロール") < 55 and val(p, "スタミナ") < 56
             and rank(p) in ("回復D", "回復E")]
    young.sort(key=lambda p: (rank(p) != "回復E", p["npb_years"] > 3, p["age"],
                              val(p, "コントロール") + val(p, "スタミナ"), p["seed"]))
    used = set()
    for q in young:
        rate = .85 if q["npb_years"] <= 3 else .50
        if make_sub_rng(q["seed"], "weighted_special_recovery_pair_gate_v1").random() >= rate:
            continue
        # 同一ランク交換を優先してD/E/Fの総数も極力保存する。
        # Fの供給が足りない場合のみ、E/EからF/Dへの移動を限定的に許す。
        valid = [p for p in donors if p["seed"] not in used
                 and ((rank(q) == "回復E" and rank(p) == "回復F")
                      or (rank(q) == "回復D" and rank(p) == "回復E"))]
        if (not valid and rank(q) == "回復E"
                and make_sub_rng(q["seed"], "weighted_special_recovery_pair_shape_v1").random() < .24):
            valid = [p for p in donors if p["seed"] not in used and rank(p) == "回復E"]
        if not valid:
            continue
        p = max(valid, key=lambda p: (p["age"] >= 31, val(p, "コントロール") + val(p, "スタミナ"),
                                      p["age"], -p["seed"]))
        young_old, adult_old = rank(q), rank(p)
        young_new = "回復F" if young_old == "回復E" else "回復E"
        adult_new = "回復E" if adult_old == "回復F" else "回復D"
        q["abilities"]["ranked_specials"]["回復"] = young_new
        p["abilities"]["ranked_specials"]["回復"] = adult_new
        used.add(p["seed"])
        counters["young_relief", f"{young_old}→{young_new}"] += 1
        counters["adult_relief_offset", f"{adult_old}→{adult_new}"] += 1


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, conflicts, aptitude_keys, stages=None, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    if stages is None:
        stages = ("young_relief", "senior_starter", "young_shortstop")
    by_name = {r["name"]: r for r in ability_rows}
    groups = {n: r.get("group") or n for n, r in by_name.items()}
    reds = {n for n, r in by_name.items() if r.get("kind") == "red"}
    presence = {"存在感", "投手存在感", "野手存在感"}

    def blue(n):
        return n in presence or (n in by_name and by_name[n].get("kind") not in
                                 ("red", "green", "gold") and is_countable_special(n))

    def n_blue(p):
        return sum(map(blue, p["special_abilities"]))

    for stage in stages:
        if stage == "young_relief":
            pair_recovery(players, by_name, make_sub_rng=make_sub_rng,
                          ability_numeric_value=ability_numeric_value, counters=counters)
        for p in players:
            if cohort(p) != stage:
                continue
            counters[stage, "対象"] += 1
            abilities, traits = p["abilities"], p["special_abilities"]
            ranks = abilities.get("ranked_specials", {})
            role, pos = p["role"], p["position"]
            age, years = p["age"], p["npb_years"]
            _, high = special_count_bounds(p["category"], p.get("player_class"))

            def val(k):
                return ability_numeric_value(abilities, k)

            def draw(name):
                return make_sub_rng(p["seed"], "team_weighted_special_v1:" + stage + ":" + name)

            def rank_to(family, letter):
                old = ranks.get(family)
                target = family + letter
                if old != target and target in by_name and by_name[target].get("target_role") in (role, "共通"):
                    ranks[family] = target
                    counters[stage, f"{old}→{target}"] += 1

            def can_add(name, kind):
                return (name not in traits and name in by_name
                        and by_name[name].get("kind") == kind
                        and by_name[name].get("target_role") in (role, "共通")
                        and sum(map(is_countable_special, traits)) < high
                        and is_special_allowed_for_player(name, role, pos, p.get("sub_positions"),
                                                          {k: p.get(k) for k in aptitude_keys})
                        and not special_rivals(traits, name, groups, conflicts))

            def add(name, kind, rate):
                if rate > 0 and can_add(name, kind) and draw(name).random() < rate:
                    traits.append(name)
                    counters[stage, "+" + name] += 1

            if stage == "young_relief":
                ct, sta = val("コントロール"), val("スタミナ")
                if ct is None or sta is None:
                    continue
                # 低制球のみ対象。正反対の青特を消さず、上限も超えない。
                speed = val("球速")
                # 低制球でも球速・スタミナを備えるタイプを優先し、
                # 能力全体が低い選手に赤特を集中させない。
                if ct <= 39 and speed is not None and speed >= 152 and sta >= 39 and len(reds.intersection(traits)) < 3:
                    add("四球", "red", .31 if ct <= 34 else .25)
                    if len(reds.intersection(traits)) < 3:
                        add("抜け球", "red", .18 if ct <= 34 else .14)

            elif stage == "senior_starter":
                speed, ct = val("球速"), val("コントロール")
                if speed is None or ct is None:
                    continue
                # ベテランの速球型・既存の高ランクは守る。D/Eの一段変化だけ。
                if speed <= 149:
                    n = ranks.get("ノビ")
                    u = draw("ノビ").random()
                    if n == "ノビD" and u < (.56 if speed <= 144 else .38):
                        rank_to("ノビ", "E")
                    elif n == "ノビE" and u < (.42 if speed <= 144 else .28):
                        rank_to("ノビ", "F")
                if ct >= 60 and len(reds.intersection(traits)) < 3:
                    add("スロースターター", "red", .40 if age >= 38 else .25)

            else:
                ct, run = val("ミート"), val("走力")
                if ct is None or run is None:
                    continue
                n = n_blue(p)
                if n >= 5:
                    continue
                if n == 4 and sum(q.get("position") == "遊撃手" and n_blue(q) >= 5 for q in players) >= 2:
                    continue
                # 高ミート型・俊足型に限定。既存右打ち81以上の連動率を悪化させない。
                left = (p.get("batting_throwing") or "").endswith("左打")
                options = [
                    ("粘り打ち", 3 if ct >= 50 else 1 if ct >= 46 else 0),
                    ("流し打ち", 3 if ct >= 50 else 1 if ct >= 44 and left else 0),
                    ("内野安打○", 2 if run >= 75 and (left or run <= 80) else 0),
                ]
                candidates = [(name, w) for name, w in options if w and can_add(name, "blue")]
                if candidates:
                    rng = draw("青特")
                    chance = .68 if ct >= 50 else .47 if run >= 75 else .32
                    if rng.random() < chance:
                        name = rng.choices([x[0] for x in candidates], weights=[x[1] for x in candidates])[0]
                        traits.append(name)
                        counters[stage, "+" + name] += 1
