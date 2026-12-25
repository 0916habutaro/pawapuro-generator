"""Conservative domestic starter blue-trait fit for NPB years 8–10.

Use existing real player profiles from multiple versions as guideposts.
Append at most one fitting skill, or move a marginal strikeout slot from
an older starter on the same club. Never alter abilities or the roster.
"""
from collections import Counter

SALT = "team_blue_mature_starter_fit_v1"
TARGETS = {"球速安定", "キレ○", "奪三振"}
PRESENCE = {"存在感", "投手存在感", "野手存在感"}


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value, pitch_movement,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, conflicts, aptitude_keys, diagnostics=None):
    counts = diagnostics if diagnostics is not None else Counter()
    by_name = {r["name"]: r for r in ability_rows}
    groups = {n: r.get("group") or n for n, r in by_name.items()}

    def blue(name):
        return name in PRESENCE or (
            name in by_name and by_name[name].get("kind") not in ("red", "green", "gold")
            and is_countable_special(name)
        )

    for p in players:
        years = p.get("npb_years")
        if (p.get("role") != "投手" or p.get("position") != "先発"
                or p.get("category") != "架空球団用" or p.get("roster_origin") != "domestic"
                or p.get("nationality") != "日本" or not isinstance(years, int)
                or not 8 <= years <= 10):
            continue
        traits = p["special_abilities"]
        n = sum(map(blue, traits))
        counts["cards"] += 1
        _, hi = special_count_bounds(p["category"], p.get("player_class"))
        # Preserve sparse profiles without a fitting skill, and leave the 6+ tail alone.
        if n >= 6 or sum(map(is_countable_special, traits)) >= hi:
            counts["upper-bound"] += 1
            continue

        def val(key):
            return ability_numeric_value(p["abilities"], key) or 0

        speed, ct, sta = (val(k) for k in ("球速", "コントロール", "スタミナ"))
        balls = [b for b in p.get("breaking_balls", ())
                 if b.get("kind") == "breaking" and not b.get("is_second_pitch")]
        total = sum(pitch_movement(b) for b in balls)
        peak = max((pitch_movement(b) for b in balls), default=0)
        weak = p.get("weakness_profile")
        options = [
            ("球速安定", 1.4 if speed >= 148 and ct >= 52 and sta >= 50
             and weak != "球速不足" else 0),
            ("キレ○", 4.0 if speed >= 146 and peak >= 4 and total >= 6 and sta >= 55
             and weak not in ("球種不足", "変化量不足") else 0),
            ("奪三振", (3.0 if speed >= 153 and total >= 6 else
                     2.0 if speed >= 147 and total >= 8 and peak >= 4 else 0)
             if sta >= 46 and weak != "球速不足" else 0),
        ]
        available = [(name, weight) for name, weight in options
                     if weight > 0 and name not in traits and blue(name)
                     and by_name[name].get("target_role") in ("投手", "共通")
                     and is_special_allowed_for_player(name, "投手", "先発", p.get("sub_positions"),
                                                       {k: p.get(k) for k in aptitude_keys})
                     and not special_rivals(traits, name, groups, conflicts)]
        if not available:
            counts["no-eligible"] += 1
            continue
        # Do not create another high-count starter concentration on a team.
        if n == 4 and sum(q.get("position") == "先発" and
                          sum(map(blue, q["special_abilities"])) >= 5 for q in players) >= 2:
            counts["club-high-tail"] += 1
            continue
        rng = make_sub_rng(p["seed"], SALT)
        quality = ((speed - 150.4) / 4.3 + (ct - 55.3) / 13.3
                   + (sta - 56.6) / 11 + (total - 6.5) / 1.63) / 4
        # Avoid strengthening a pre-existing global ability/count correlation.
        # The modest-quality specialist is a better recipient than an
        # already dominant pitcher.
        chance = .88 if n <= 3 else .80 if n == 4 else .76
        # Allow an individual specialist even if the other abilities are modest.
        # The higher-quality, low-blue-count profile is left alone to avoid
        # amplifying the overall quality/count relationship.
        available = [(t,w) for t,w in available
                     if t == "奪三振"
                     or (t == "球速安定" and quality <= -.10 + .17 * (n - 2.4))
                     or (t == "キレ○" and quality <= .20 + .20 * (n - 3))]
        # Higher underlying ability already raises blue counts; avoid further
        # inflating the upper tail while retaining a profile-based opportunity.
        if not available:
            counts["quality"] += 1
            continue
        # 奪三振 is already slightly over the generation-wide reference. Move
        # a slot only from a same-team older starter with a marginal profile,
        # never from a pitcher whose speed or breaking pitch justifies it.
        donors = []
        for q in players:
            if (q is p or q.get("role") != "投手" or q.get("position") != "先発"
                    or q.get("category") != "架空球団用" or q.get("roster_origin") != "domestic"
                    or q.get("nationality") != "日本" or not isinstance(q.get("npb_years"), int)
                    or q["npb_years"] < 11 or "奪三振" not in q["special_abilities"]):
                continue
            lo, _ = special_count_bounds(q["category"], q.get("player_class"))
            if sum(map(is_countable_special, q["special_abilities"])) <= lo:
                continue
            qb = [b for b in q.get("breaking_balls", ())
                  if b.get("kind") == "breaking" and not b.get("is_second_pitch")]
            qs = ability_numeric_value(q["abilities"], "球速") or 0
            qt = sum(pitch_movement(b) for b in qb)
            qp = max((pitch_movement(b) for b in qb), default=0)
            if (qs < 151 and qt <= 7 and qp <= 4) or (q["npb_years"] >= 16 and qs < 152 and qt <= 8 and qp <= 4):
                qc = ability_numeric_value(q["abilities"], "コントロール") or 0
                qsta = ability_numeric_value(q["abilities"], "スタミナ") or 0
                dq = ((qs - 150.4) / 4.3 + (qc - 55.3) / 13.3
                      + (qsta - 56.6) / 11 + (qt - 6.5) / 1.63) / 4
                dn = sum(map(blue, q["special_abilities"]))
                if quality - dq <= .40 + .15 * (n - dn):
                    donors.append(q)
        if not donors:
            available = [(t, w) for t, w in available if t != "奪三振"]
        else:
            available = [(t, w * 4 if t == "奪三振" else w) for t,w in available]
        if not available:
            counts["no-transfer-donor"] += 1
            continue
        if rng.random() >= chance:
            counts["draw"] += 1
            continue
        name = rng.choices([v[0] for v in available], weights=[v[1] for v in available])[0]
        if name == "奪三振":
            donor = min(donors, key=lambda q: (ability_numeric_value(q["abilities"], "球速") or 0, q["seed"]))
            donor["special_abilities"].remove(name)
            counts["transfer"] += 1
        traits.append(name)
        counts["+" + name] += 1
