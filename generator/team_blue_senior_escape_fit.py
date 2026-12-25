"""Move a marginal senior starter's escape-ball slot to a fitting younger starter.

The pooled 2024–25 and 2026 final references show excess among senior
starters, but the overall rate is already slightly below its old guardrail.
Do not delete slots, force senior cards to zero, or change their attributes.
"""
from collections import Counter

SALT = "team_blue_senior_escape_fit_v1"
ESCAPE = "逃げ球"
PRESENCE = {"存在感", "投手存在感", "野手存在感"}


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value,
           pitch_movement, special_count_bounds, is_countable_special,
           is_special_allowed_for_player, special_rivals, conflicts,
           aptitude_keys, diagnostics=None):
    counts = diagnostics if diagnostics is not None else Counter()
    by_name = {r["name"]: r for r in ability_rows}
    groups = {name: r.get("group") or name for name, r in by_name.items()}

    def blue(name):
        return name in PRESENCE or (
            name in by_name and by_name[name].get("kind") not in ("red", "green", "gold")
            and is_countable_special(name))

    if not blue(ESCAPE):
        return

    def profile(p):
        val = lambda k: ability_numeric_value(p["abilities"], k) or 0
        speed, ct, sta = (val(k) for k in ("球速", "コントロール", "スタミナ"))
        balls = [b for b in p.get("breaking_balls", ())
                 if b.get("kind") == "breaking" and not b.get("is_second_pitch")]
        peak = max((pitch_movement(b) for b in balls), default=0)
        total = sum(pitch_movement(b) for b in balls)
        quality = ((speed - 150.4) / 4.3 + (ct - 55.3) / 13.3
                   + (sta - 56.6) / 11 + (total - 6.5) / 1.63) / 4
        return speed, ct, sta, peak, total, quality

    donors, recipients = [], []
    high_starters = sum(p.get("position") == "先発" and
                        sum(map(blue, p["special_abilities"])) >= 5 for p in players)
    for p in players:
        years = p.get("npb_years")
        if (p.get("role") != "投手" or p.get("position") != "先発"
                or p.get("roster_origin") != "domestic" or p.get("category") != "架空球団用"
                or p.get("nationality") != "日本" or not isinstance(years, int)):
            continue
        names = p["special_abilities"]
        lo, hi = special_count_bounds(p["category"], p.get("player_class"))
        n = sum(map(blue, names))
        n_all = sum(map(is_countable_special, names))
        speed, ct, sta, peak, total, quality = profile(p)
        if years >= 11 and ESCAPE in names and n >= 3 and n_all > lo:
            # A sufficiently strong specialist may retain Escape Ball even at
            # 16+ years. The 11–15-year actual holders typically have good
            # control and a sizeable pitch mix, so retain those profiles.
            if years >= 16:
                marginal = peak <= 4 or total <= 8
                chance = .88
            else:
                marginal = ct < 61 or peak <= 3 or total < 7
                chance = .68
            if marginal and make_sub_rng(p["seed"], SALT).random() < chance:
                donors.append((p, quality, n, ct, total))
        elif (4 <= years <= 7 and 1 <= n <= 4 and ESCAPE not in names
              and n_all < hi and speed >= 143 and ct >= 48 and sta >= 48
              and peak >= 4 and total >= 6
              and p.get("weakness_profile") not in ("低制球", "球種不足", "変化量不足")
              and is_special_allowed_for_player(ESCAPE, "投手", "先発",
                    p.get("sub_positions"), {k:p.get(k) for k in aptitude_keys})
              and not special_rivals(names, ESCAPE, groups, conflicts)):
            recipients.append((p, quality, n, ct, total))

    # Older first, but never move a slot to a higher-quality player (the
    # aggregate blue/ability correlation is already above its upper guard).
    # Avoid a new 5+ starter cluster unless a donor leaves that threshold.
    for donor, dq, dn, dc, dt in sorted(donors, key=lambda x: (
            x[0]["npb_years"] < 16, x[3] >= 61, x[4], -x[2], x[0]["seed"])):
        eligible = [(p,q,n,ct,total) for p,q,n,ct,total in recipients
                    if dq - .65 <= q <= dq
                    and not (n == 4 and high_starters >= 2 and dn != 5)]
        if not eligible:
            continue
        dest, _, _, _, _ = max(eligible, key=lambda x: (
            x[1], x[4], -abs(x[3]-58), -x[0]["seed"]))
        donor["special_abilities"].remove(ESCAPE)
        dest["special_abilities"].append(ESCAPE)
        counts["moved16+" if donor["npb_years"] >= 16 else "moved11-15"] += 1
        return
