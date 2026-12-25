"""Team-only blue-trait tail calibration, without rerolling the roster.

Real counts are reference distributions, not quotas. Add a maximum of two
appropriate, non-conflicting traits to selected veteran/mid-career cards.
Protect all ranks, red/green traits, presence slots and total-special bounds.
"""
from collections import Counter

SALT = "team_blue_count_fit_v1"
MAIN = {"スター級", "一軍主力級", "ベテラン型"}
FOREIGN_MAIN = {"大物実績者", "主力期待級", "レギュラー競争級"}
PRESENCE = {"存在感", "投手存在感", "野手存在感"}


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value, pitch_movement,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, domestic_conflicts, foreign_pitcher_conflicts,
           foreign_fielder_conflicts, aptitude_keys, diagnostics=None):
    counts = diagnostics if diagnostics is not None else Counter()
    by_name = {r["name"]: r for r in ability_rows}
    groups = {n: r.get("group") or n for n, r in by_name.items()}

    def blue(name):
        return name in by_name and by_name[name].get("kind") not in ("red", "green", "gold") and is_countable_special(name)

    for p in players:
        foreign = p.get("roster_origin") == "foreign_import"
        if not foreign and (p.get("roster_origin") != "domestic" or p.get("nationality") != "日本"):
            continue
        if p.get("category") != ("助っ人外国人用" if foreign else "架空球団用"):
            continue
        role, pos = p.get("role"), p.get("position")
        years = p.get("npb_years")
        if not isinstance(years, int) or years < 1:
            continue
        first = years == 1 and not p.get("is_returnee")
        if foreign and role != "野手":
            continue
        if not foreign:
            if pos == "遊撃手" and 4 <= years <= 7:
                group = "SS4-7"
            elif pos == "外野手" and 11 <= years <= 15:
                group = "OF11-15"
            elif pos == "先発" and 8 <= years <= 10:
                group = "SP8-10"
            elif pos in ("中継ぎ", "抑え") and 11 <= years <= 15:
                group = "RP11-15"
            elif pos in ("中継ぎ", "抑え") and 4 <= years <= 7:
                group = "RP4-7"
            else:
                continue
        elif pos in ("一塁手", "外野手") and not first:
            group = "foreign-corner-later"
        elif pos == "遊撃手" or (pos == "一塁手" and first):
            group = "foreign-low"
        else:
            continue

        traits = p["special_abilities"]
        cls, weak = p.get("player_class"), p.get("weakness_profile")
        conflicts = (foreign_pitcher_conflicts if role == "投手" else foreign_fielder_conflicts) if foreign else domestic_conflicts
        lo, hi = special_count_bounds(p.get("category"), cls)
        n = sum(blue(t) for t in traits)
        counts[group, "cards"] += 1
        rng = make_sub_rng(p["seed"], SALT + ":" + group)

        def val(key):
            return ability_numeric_value(p["abilities"], key) or 0

        def eligible(options):
            out = []
            for name, weight in options:
                if weight <= 0:
                    continue
                if name in traits:
                    counts[group, "already"] += 1
                    continue
                row = by_name.get(name, {})
                if (not blue(name) or name in PRESENCE or row.get("target_role") not in (role, "共通")
                        or not is_special_allowed_for_player(name, role, pos, p.get("sub_positions"),
                                                             {k: p.get(k) for k in aptitude_keys})):
                    counts[group, "eligibility"] += 1
                    continue
                if special_rivals(traits, name, groups, conflicts):
                    counts[group, "conflict"] += 1
                    continue
                out.append((name, weight))
            return out

        def add(options, chance, maximum, second=0.0):
            # Do not compensate for a blocked add by dropping a red/green trait.
            for probability in (chance, second):
                current = sum(blue(t) for t in traits)
                if current >= maximum or not probability:
                    break
                # Do not create a new three-player high-trait SS cluster;
                # leave pre-existing clusters and all other slots untouched.
                if group == "SS4-7" and current == 4 and sum(
                    q.get("position") == pos and sum(blue(t) for t in q["special_abilities"]) >= 5
                    for q in players
                ) >= 2:
                    counts[group, "club-high-tail"] += 1
                    break
                if sum(map(is_countable_special, traits)) >= hi:
                    counts[group, "upper-bound"] += 1
                    break
                candidates = eligible(options)
                if not candidates:
                    counts[group, "no-eligible"] += 1
                    break
                if rng.random() >= probability:
                    counts[group, "draw"] += 1
                    break
                name = rng.choices([x[0] for x in candidates], weights=[x[1] for x in candidates])[0]
                traits.append(name)
                counts[group, "added"] += 1
                counts[group, "+" + name] += 1

        def remove(options, chance, minimum, second=0.0):
            for probability in (chance, second):
                if sum(blue(t) for t in traits) <= minimum or not probability:
                    break
                if sum(map(is_countable_special, traits)) <= lo:
                    counts[group, "lower-bound"] += 1
                    break
                candidates = [(name, w) for name, w in options
                              if w > 0 and name in traits and blue(name) and name not in PRESENCE]
                if not candidates:
                    counts[group, "no-removable"] += 1
                    break
                if rng.random() >= probability:
                    counts[group, "draw"] += 1
                    break
                name = rng.choices([x[0] for x in candidates], weights=[x[1] for x in candidates])[0]
                traits.remove(name)
                counts[group, "removed"] += 1
                counts[group, "-" + name] += 1

        if role == "野手":
            c, pw, run, arm, fld = (val(k) for k in ("ミート", "パワー", "走力", "肩力", "守備力"))
            left = (p.get("batting_throwing") or "").endswith("左打")
            if group == "SS4-7":
                # Speed/contact-oriented left hitters; retain low-ability cards.
                opts = [("流し打ち", 3 if left and c >= 38 else 1 if c >= 45 else 0),
                        ("ヘッドスライディング", 3 if left and run >= 65 and c >= 35 else 0),
                        ("カット打ち", 3 if left and c >= 32 and run >= 66 and make_sub_rng(p["seed"], SALT + ":cut").random() < .50 else 0),
                        ("バント○", 1.0 if run >= 65 and c >= 30 and make_sub_rng(p["seed"], SALT + ":bunt").random() < .50 else 0),
                        ("固め打ち", 2 if c >= 45 else 0),
                        ("バント職人", 1.4 if left and run >= 75 and c >= 36 else 0),
                        ("サヨナラ男", 1.5 if c >= 44 and pw >= 46 else 0),
                        ("満塁男", 2 if not left and c >= 44 and pw >= 48 else 0),
                        ("初球○", 1 if c >= 45 else 0),
                        ("決勝打", 1 if c >= 45 and pw >= 47 else 0),
                        ("守備職人", 1 if fld >= 70 else 0),
                        ("インコースヒッター", 1.5 if not left and c >= 43 and pw >= 48 else 0)]
                if n <= 4:
                    chance = (.84 if left else .61) if n >= 1 else (.34 if left else .44)
                    second = (.68 if left else .36) if n <= 3 else .36 if left else 0
                    add(opts, chance, 6 if left else 4, second)
            elif group == "OF11-15":
                # The missing tail is 5–6, not 8+. No new 7+ cards.
                opts = [("固め打ち", 3 if c >= 44 else 0),
                        ("レーザービーム", 4 if arm >= 77 else 0),
                        ("カット打ち", 3 if c >= 40 and run >= 64 and make_sub_rng(p["seed"], SALT + ":cut").random() < .50 else 0),
                        ("バント○", 1 if run >= 70 and c >= 37 else 0),
                        ("サヨナラ男", 1.5 if c >= 48 and pw >= 50 else 0),
                        ("流し打ち", 1 if c >= 45 and run >= 62 else 0),
                        ("ホーム突入", 2 if run >= 74 else 0),
                        ("ローボールヒッター", 1 if c >= 47 and pw >= 45 else 0)]
                if 2 <= n <= 5:
                    add(opts, .90 if n <= 4 else .45, 6, .68)
                elif n < 2 and cls in MAIN and (c >= 48 or run >= 77 or arm >= 80):
                    add(opts, .55, 3, .25)
            elif group == "foreign-corner-later":
                # Low-contact profiles are not promoted merely because of tenure.
                if pos == "一塁手":
                    opts = [("対ストレート○", 3 if c >= 50 and pw >= 70 else 0),
                            ("ハイボールヒッター", 2 if c >= 53 and pw >= 67 else 0),
                            ("サヨナラ男", 3 if c >= 45 and pw >= 67 else 0),
                            ("逆境○", 2 if c >= 50 and pw >= 70 else 0),
                            ("インコースヒッター", 1.5 if c >= 48 and pw >= 68 else 0)]
                else:
                    opts = [("固め打ち", 4 if c >= 49 and pw >= 65 else 0),
                            ("マルチ弾", 3 if c >= 48 and pw >= 75 and val("弾道") >= 3 else 0),
                            ("プルヒッター", 2 if c >= 46 and pw >= 72 and val("弾道") >= 2 else 0),
                            ("ラインドライブ", 2 if c >= 50 and pw >= 68 and val("弾道") >= 2 else 0)]
                if cls in FOREIGN_MAIN and weak != "低ミート" and c >= 45 and pw >= 65 and 2 <= n <= 5:
                    add(opts, .92, 6, .70)
                # Preserve a low-contact, low-trait group among first basemen.
                if pos == "一塁手" and c <= 42 and n <= 3:
                    remove([("固め打ち", 3), ("サヨナラ男", 2), ("満塁男", 2), ("決勝打", 2),
                            ("初球○", 1), ("逆境○", 1)], .60, 0, .45)
            elif group == "foreign-low":
                # The foreign SS sample is very small. Only reduce mismatched
                # batting traits on low-contact/power profiles; keep good hitters.
                if pos == "遊撃手" and c <= 47 and pw <= 66 and n > 0:
                    opts = [("固め打ち", 4 if c < 46 else 1), ("満塁男", 3), ("サヨナラ男", 3),
                            ("広角打法", 2 if pw < 64 else 0), ("プルヒッター", 2 if pw < 64 else 0),
                            ("決勝打", 2), ("マルチ弾", 2 if pw < 65 else 0)]
                    remove(opts, .78 if not first else .55, 0, .58 if not first else .35)
                elif pos == "一塁手" and c <= 42 and n <= 3:
                    remove([("固め打ち", 3), ("サヨナラ男", 2), ("満塁男", 2), ("決勝打", 2),
                            ("初球○", 1), ("逆境○", 1)], .60, 0, .45)
            continue

        ct, sta, speed = (val(k) for k in ("コントロール", "スタミナ", "球速"))
        primary = [b for b in p.get("breaking_balls", ()) if b.get("kind") == "breaking" and not b.get("is_second_pitch")]
        total = sum(pitch_movement(b) for b in primary)
        peak = max((pitch_movement(b) for b in primary), default=0)
        if group == "SP8-10":
            quality = ((speed - 150.4) / 4.3 + (ct - 55.3) / 13.3 + (sta - 56.6) / 11 + (total - 6.5) / 1.63) / 4
            opts = [("牽制○", 3 if ct >= 43 and make_sub_rng(p["seed"], SALT + ":pickoff").random() < .63 else 0),
                    ("球持ち○", 3 if ct >= 47 and total >= 5 else 0),
                    ("キレ○", 2 if peak >= 4 and total >= 7 and speed >= 146 else 0),
                    ("要所○", 2 if sta >= 72 and speed >= 150 else 0),
                    ("逃げ球", 2 if ct >= 46 and peak >= 3 and sta >= 55 else 0),
                    ("低め○", 1.4 if ct >= 70 else 0)]
            if n <= 5:
                # The 8–10-year gap is not a reason to widen the ability/count
                # correlation. Prefer lower/middle base profiles with a suitable skill.
                chance = .97 if quality <= -.20 else .83 if quality <= .10 else .52 if quality <= .35 else .18
                add(opts, chance if n <= 3 else chance * .65, 6,
                    .72 if n <= 2 and quality <= .10 else .30 if n <= 3 and quality <= .35 else 0)
        elif group == "RP4-7":
            quality = ((speed - 152.4) / 3.85 + (ct - 48.2) / 10.3 + (sta - 47) / 5.84 + (total - 6.27) / 1.49) / 4
            opts = [("球速安定", 3 if speed >= 150 and ct >= 40 else 0),
                    ("逃げ球", 2 if ct >= 46 and peak >= 4 else 0),
                    ("キレ○", 2 if peak >= 4 and total >= 7 and speed >= 147 else 0),
                    ("ナチュラルシュート", 3 if speed >= 146 and 38 <= ct <= 55 and total >= 4 else 0),
                    ("回またぎ○", 1 if sta >= 48 and ct >= 40 else 0)]
            if n <= 3:
                add(opts, .85 if quality <= -.20 else .64 if quality <= .05 else .30 if quality <= .30 else .10,
                    4, .48 if n <= 2 and quality <= -.10 else 0)
        elif group == "RP11-15" and n >= 4:
            opts = [("球持ち○", 3 if ct < 61 else 0),
                    ("回またぎ○", 4 if sta < 55 else 0),
                    ("リリース○", 3 if ct < 55 else 0),
                    ("奪三振", 3 if speed < 151 and peak < 4 else 0),
                    ("真っスラ", 1 if speed < 150 else 0)]
            quality = ((speed - 152.4) / 3.85 + (ct - 48.2) / 10.3 + (sta - 47) / 5.84 + (total - 6.27) / 1.49) / 4
            remove(opts, .85 if n >= 5 and quality >= .10 else .33 if n >= 5 or quality >= .10 else .08,
                   3, .45 if n >= 6 and quality >= .10 else 0)
