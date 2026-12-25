"""Reduce overfull blue-trait profiles without hard-capping veteran stars.

Use final abilities and secondary role suitability. The real 2024–26 samples
show repeated excess at seven/eight traits, but not a reason to cap every card.
"""
from collections import Counter

SALT = "team_blue_high_tail_fit_v1"
PRESENCE = {"存在感", "投手存在感", "野手存在感"}


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value,
           pitch_movement, special_count_bounds, is_countable_special, diagnostics=None):
    counts = diagnostics if diagnostics is not None else Counter()
    kinds = {r["name"]: r.get("kind") for r in ability_rows}

    def blue(name):
        return (name not in PRESENCE and name in kinds and kinds[name] not in ("red", "green", "gold")
                and is_countable_special(name))

    def blue_count(names):
        return sum(blue(t) or t in PRESENCE for t in names)

    for p in players:
        if (p.get("category") != "架空球団用" or p.get("roster_origin") != "domestic"
                or p.get("nationality") != "日本"):
            continue
        years, pos, role = p.get("npb_years"), p.get("position"), p.get("role")
        if not isinstance(years, int):
            continue
        if role == "投手" and pos == "先発" and years >= 11:
            group = "SP16+" if years >= 16 else "SP11-15"
        elif role == "野手" and pos in ("外野手", "二塁手") and 8 <= years <= 10:
            group = "OF8-10" if pos == "外野手" else "2B8-10"
        else:
            continue
        traits = p["special_abilities"]
        n = blue_count(traits)
        counts[group, "cards"] += 1
        lo, _ = special_count_bounds(p.get("category"), p.get("player_class"))
        rng = make_sub_rng(p["seed"], SALT + ":" + group)

        def val(key):
            return ability_numeric_value(p["abilities"], key) or 0

        def remove(options, chance, second=0.0, floor=5):
            for probability in (chance, second):
                if not probability or blue_count(traits) <= floor:
                    break
                if sum(map(is_countable_special, traits)) <= lo:
                    counts[group, "lower-bound"] += 1
                    break
                available = [(name, w) for name, w in options if w > 0 and name in traits and blue(name)]
                if not available:
                    counts[group, "no-marginal"] += 1
                    break
                if rng.random() >= probability:
                    counts[group, "draw"] += 1
                    break
                name = rng.choices([x[0] for x in available], weights=[x[1] for x in available])[0]
                traits.remove(name)
                counts[group, "-" + name] += 1

        if role == "投手":
            if n < 6:
                continue
            ct, speed, sta = (val(k) for k in ("コントロール", "球速", "スタミナ"))
            primaries = [b for b in p.get("breaking_balls", ())
                         if b.get("kind") == "breaking" and not b.get("is_second_pitch")]
            peak = max((pitch_movement(b) for b in primaries), default=0)
            total = sum(pitch_movement(b) for b in primaries)
            secondary = p.get("reliever_aptitude") == "◎" or p.get("closer_aptitude") == "◎"
            old = years >= 16
            quality = ((speed - 150.4) / 4.3 + (ct - 55.3) / 13.3
                       + (sta - 56.6) / 11 + (total - 6.5) / 1.63) / 4
            # Preserve rare lower-overall-skill pitchers who have a collection
            # of useful skills. The aggregate ability/count link is already strong.
            if quality < .20:
                counts[group, "protected-lower-quality"] += 1
                continue
            options = [
                ("回またぎ○", 4 if not secondary and sta < 72 else 1 if not secondary else 0),
                ("緊急登板○", 3 if not secondary else 0),
                ("球速安定", 3 if speed < 150 else 0),
                ("ナチュラルシュート", 3 if speed < 151 or total < 7 else 0),
                ("奪三振", 3 if (speed < 151 and peak <= 4) or (speed < 146 and peak <= 5) else 0),
                ("キレ○", 3 if peak < 4 or total < 7 else 0),
                ("球持ち○", 2 if ct < 62 or total < 6 else 0),
                ("リリース○", 2 if ct < 60 else 0),
                ("尻上がり", 2 if old and sta < 70 else 0),
                ("クロスファイヤー", 2 if speed < 148 and ct < 62 else 0),
                ("内角攻め", 2 if old and ct < 62 else 0),
            ]
            # 5–6 holders are not the main problem; trim only if a trait is marginal.
            remove(options, (.94 if quality >= .5 else .58) if n >= 7 else .15 if quality >= .5 else 0,
                   .86 if n >= 8 and quality >= .45 else .35 if n >= 8 else 0,
                   floor=5 if n == 6 else 6)
        else:
            c, pw, run, traj = (val(k) for k in ("ミート", "パワー", "走力", "弾道"))
            left = (p.get("batting_throwing") or "").endswith("左打")
            if group == "OF8-10" and n >= 6:
                options = [
                    ("死球集中", 3),
                    ("内野安打○", 3 if run < 75 else 0),
                    ("プルヒッター", 3 if pw < 65 or traj < 3 else 0),
                    ("ヘッドスライディング", 3 if run < 72 else 0),
                    ("流し打ち", 2 if not left and c < 55 else 0),
                    ("サヨナラ男", 2 if c < 50 and pw < 58 else 0),
                    ("マルチ弾", 2 if pw < 70 and traj < 3 else 0),
                    ("ラインドライブ", 2 if pw < 52 else 0),
                    ("代打○", 2 if p.get("player_class") in {"スター級", "一軍主力級"} else 0),
                    ("いぶし銀", 1 if p.get("age", 99) < 30 and c < 50 else 0),
                ]
                remove(options, .94 if n >= 7 else .40,
                       .82 if n >= 8 else .55 if n == 7 else 0)
            elif group == "2B8-10" and c <= 49 and n >= 4:
                options = [
                    ("固め打ち", 3 if c <= 45 else 0),
                    ("サヨナラ男", 3 if c <= 45 and pw < 56 else 0),
                    ("満塁男", 3 if c <= 47 and pw < 60 else 0),
                    ("流し打ち", 2 if not left and c < 46 else 0),
                    ("初球○", 2 if c <= 44 else 0),
                    ("内野安打○", 2 if run < 75 else 0),
                    ("かく乱", 2 if run < 70 else 0),
                    ("ホーム突入", 2 if run < 72 else 0),
                    ("対ストレート○", 2 if c <= 45 and pw < 55 else 0),
                    ("ハイボールヒッター", 2 if c <= 45 and pw < 55 else 0),
                    ("決勝打", 2 if c <= 45 and pw < 58 else 0),
                ]
                remove(options, .90 if n >= 5 else .70, .67 if n >= 6 else .30 if n >= 5 else 0, floor=3)

    # The global Escape Ball rate is already slightly below the reference.
    # A surplus among senior starters must not be solved by deleting it.
    # Transfer at most one slot within the same club, to a mid-career
    # starter with the actual qualifying pitch/control profile.
    def starter_profile(p):
        v = lambda key: ability_numeric_value(p["abilities"], key) or 0
        balls = [b for b in p.get("breaking_balls", ())
                 if b.get("kind") == "breaking" and not b.get("is_second_pitch")]
        speed, ct, sta = v("球速"), v("コントロール"), v("スタミナ")
        peak = max((pitch_movement(b) for b in balls), default=0)
        total = sum(pitch_movement(b) for b in balls)
        quality = ((speed - 150.4) / 4.3 + (ct - 55.3) / 13.3
                   + (sta - 56.6) / 11 + (total - 6.5) / 1.63) / 4
        return speed, ct, sta, peak, total, quality

    escape = "逃げ球"
    escape_group = next((r.get("group") for r in ability_rows if r["name"] == escape), None)
    if not escape_group or not blue(escape):
        return
    rivals = {r["name"] for r in ability_rows if r.get("group") == escape_group}
    donors, recipients = [], []
    for p in players:
        if (p.get("role") != "投手" or p.get("position") != "先発" or p.get("category") != "架空球団用"
                or p.get("roster_origin") != "domestic" or p.get("nationality") != "日本"):
            continue
        years = p.get("npb_years")
        if not isinstance(years, int):
            continue
        names = p["special_abilities"]
        n = blue_count(names)
        lo, hi = special_count_bounds(p.get("category"), p.get("player_class"))
        n_all = sum(map(is_countable_special, names))
        speed, ct, sta, peak, total, quality = starter_profile(p)
        if (years >= 11 and n >= 7 and escape in names and n_all > lo and quality >= .20
                and (peak <= 3 or (years >= 16 and peak <= 4 and total <= 8))):
            donors.append((p, years, quality))
        elif (4 <= years <= 7 and 1 <= n <= 4 and not rivals.intersection(names)
                and n_all < hi and speed >= 145 and ct >= 46 and sta >= 50 and peak >= 4 and total >= 6):
            recipients.append((p, quality))
    for donor, years, qd in sorted(donors, key=lambda x: (-x[1], -blue_count(x[0]["special_abilities"]), x[0]["seed"])):
        if make_sub_rng(donor["seed"], SALT + ":escape-transfer").random() >= .85:
            continue
        eligible = [(p, qr) for p, qr in recipients if qr <= qd + .05]
        if not eligible:
            continue
        dest, _ = max(eligible, key=lambda x: (x[1], -x[0]["seed"]))
        donor["special_abilities"].remove(escape)
        dest["special_abilities"].append(escape)
        counts["SP escape transfer", "moved"] += 1
        break
