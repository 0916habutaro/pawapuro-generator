"""Profile-aware blue traits for domestic NPB years 4–7 relief pitchers.

Use the 2024–25 and 2026 final-version references without forcing their
possession rates. Keep individual generation and all roster fields unchanged.
"""
from collections import Counter

SALT = "team_blue_mid_relief_fit_v1"
PRESENCE = {"存在感", "投手存在感", "野手存在感"}
TARGETS = {"牽制○", "緊急登板○", "リリース○", "ゴロピッチャー"}
SINKING_NAMES = {"フォーク", "SFF", "シンカー", "Hシンカー", "スクリュー",
                 "Hシュート", "シュート", "シンキングスプリット", "シンキングツーシーム",
                 "サークルチェンジ", "チェンジアップ"}


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value, pitch_movement,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, conflicts, aptitude_keys, diagnostics=None):
    counts = diagnostics if diagnostics is not None else Counter()
    by_name = {r["name"]: r for r in ability_rows}
    groups = {n: r.get("group") or n for n, r in by_name.items()}

    def blue(name):
        return name in PRESENCE or (
            name in by_name and by_name[name].get("kind") not in ("red", "green", "gold")
            and is_countable_special(name))

    for p in players:
        years = p.get("npb_years")
        role, pos = p.get("role"), p.get("position")
        if (role != "投手" or pos not in ("中継ぎ", "抑え")
                or p.get("category") != "架空球団用" or p.get("roster_origin") != "domestic"
                or p.get("nationality") != "日本" or not isinstance(years, int)
                or not 4 <= years <= 7):
            continue
        traits = p["special_abilities"]
        n = sum(map(blue, traits))
        counts["cards"] += 1
        _, hi = special_count_bounds(p["category"], p.get("player_class"))
        if n >= 5 or sum(map(is_countable_special, traits)) >= hi:
            counts["upper-bound"] += 1
            continue
        hand = str(p.get("batting_throwing") or "")
        right = hand.startswith("右投")
        left = hand.startswith("左投")
        if not (right or left):
            continue

        def val(key):
            return ability_numeric_value(p["abilities"], key) or 0

        ct, sta, speed = (val(k) for k in ("コントロール", "スタミナ", "球速"))
        balls = [b for b in p.get("breaking_balls", ())
                 if b.get("kind") == "breaking" and not b.get("is_second_pitch")]
        total = sum(pitch_movement(b) for b in balls)
        sinking = any(b.get("name") in SINKING_NAMES and pitch_movement(b) >= 3 for b in balls)
        extra_straight = any(b.get("name") in ("ツーシームファスト", "ムービングファスト")
                             for b in p.get("breaking_balls", ()))
        weak = p.get("weakness_profile")
        aptitude = p.get("reliever_aptitude") or p["abilities"].get("reliever_aptitude")
        options = [
            ("牽制○", 3.2 if right and ct >= 45 and 43 <= sta <= 58 and total >= 5 else 0),
            ("緊急登板○", 3.4 if right and pos == "中継ぎ" and aptitude == "◎"
             and 39 <= ct <= 66 and 41 <= sta <= 55 and total >= 5 and weak != "安定性不安" else 0),
            ("リリース○", 3.2 if left and speed >= 148 and 39 <= ct <= 66 and total >= 5
             and sta >= 42 else 0),
            ("ゴロピッチャー", 2.0 if (sinking or extra_straight) and total >= 5
             and 38 <= ct <= 68 and sta >= 40 else 0),
        ]
        available = [(name, weight) for name, weight in options
                     if weight > 0 and name not in traits and blue(name)
                     and by_name[name].get("target_role") in ("投手", "共通")
                     and is_special_allowed_for_player(name, role, pos, p.get("sub_positions"),
                                                       {k: p.get(k) for k in aptitude_keys})
                     and not special_rivals(traits, name, groups, conflicts)]
        if not available:
            counts["no-eligible"] += 1
            continue
        # Keep the existing concentration of upper-tail relief pitchers.
        if n == 4 and sum(q.get("position") in ("中継ぎ", "抑え") and
                          sum(map(blue, q["special_abilities"])) >= 5 for q in players) >= 2:
            counts["club-high-tail"] += 1
            continue
        quality = ((speed - 152.4) / 3.85 + (ct - 48.2) / 10.3
                   + (sta - 47) / 5.84 + (total - 6.27) / 1.49) / 4
        if quality > .04 + .16 * (n - 2.0):
            counts["quality"] += 1
            continue
        # The aggregate emergency-appearance rate is already near the old
        # upper reference. First reuse a slot on a less suitable same-club
        # veteran starter (none held it in the pooled real 11+ sample).
        donors = []
        if any(t == "緊急登板○" for t, _ in available):
            for q in players:
                if (q is p or q.get("role") != "投手"
                        or q.get("category") != "架空球団用" or q.get("roster_origin") != "domestic"
                        or q.get("nationality") != "日本" or not isinstance(q.get("npb_years"), int)
                        or "緊急登板○" not in q["special_abilities"]):
                    continue
                qapt = q.get("reliever_aptitude") or q["abilities"].get("reliever_aptitude")
                qsta = ability_numeric_value(q["abilities"], "スタミナ") or 0
                lo, _ = special_count_bounds(q["category"], q.get("player_class"))
                qct = ability_numeric_value(q["abilities"], "コントロール") or 0
                qpos = q.get("position")
                standard_donor = qpos == "先発" and q["npb_years"] >= 11 and qapt != "◎" and qsta >= 58
                # Young relief holding this readiness skill is also excessive
                # (12.4% vs 8.2% pooled). Only move clearly weak, non-primary
                # profiles carrying multiple blue skills, not promising aces.
                weak_young = (qpos in ("中継ぎ", "抑え") and 1 <= q["npb_years"] <= 3
                              and q.get("player_class") not in ("スター級", "一軍主力級")
                              and (qct <= 38 or qsta <= 39)
                              and sum(map(blue, q["special_abilities"])) >= 3)
                if (standard_donor or weak_young) and sum(map(is_countable_special, q["special_abilities"])) > lo:
                    donors.append(q)
            if donors:
                available = [(t, w*3 if t == "緊急登板○" else w) for t,w in available]
            elif make_sub_rng(p["seed"], SALT + ":emergency-new").random() >= .14:
                available = [(t,w) for t,w in available if t != "緊急登板○"]
        if not available:
            counts["no-transfer-donor"] += 1
            continue
        chance = .42 if n <= 1 else .58 if n <= 3 else .34
        rng = make_sub_rng(p["seed"], SALT)
        if rng.random() >= chance:
            counts["draw"] += 1
            continue
        name = rng.choices([v[0] for v in available], weights=[v[1] for v in available])[0]
        if name == "緊急登板○" and donors:
            donor = min(donors, key=lambda q: (q.get("position") != "先発", -q["npb_years"], q["seed"]))
            donor["special_abilities"].remove(name)
            counts["emergency-transfer"] += 1
        traits.append(name)
        counts["+" + name] += 1
