"""Fit the batting profile of domestic outfielders in NPB years 16+.

The 23 reference cards contain repeated players and mostly left-handed
batters. Treat them as evidence for particular styles, not quotas.
"""
from generator.team_analysis import special_color

SALT = "team_blue_senior_outfield_fit_v1"
TARGETS = {"プルヒッター", "カット打ち", "粘り打ち", "内野安打○"}
PRESENCE = {"存在感", "投手存在感", "野手存在感"}


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value,
           special_count_bounds, is_countable_special,
           is_special_allowed_for_player, special_rivals, conflicts, diagnostics=None):
    by_name = {r["name"]: r for r in ability_rows}
    groups = {n: r.get("group") or n for n, r in by_name.items()}

    def blue(n):
        return n in PRESENCE or (n in by_name and by_name[n].get("kind") == "blue"
                                  and is_countable_special(n))

    def count(p):
        return sum(special_color(n) == "n_blue" for n in p["special_abilities"])

    high = sum(p.get("position") == "外野手" and count(p) >= 5 for p in players)
    for p in players:
        years = p.get("npb_years")
        if (p.get("role") != "野手" or p.get("position") != "外野手"
                or p.get("roster_origin") != "domestic" or p.get("nationality") != "日本"
                or p.get("category") != "架空球団用" or not isinstance(years, int)
                or years < 16):
            continue
        traits = p["special_abilities"]
        n = count(p)
        if not 2 <= n <= 6:
            continue
        _, hi = special_count_bounds(p["category"], p.get("player_class"))
        val = lambda k: ability_numeric_value(p["abilities"], k) or 0
        c, pw, run, traj = (val(k) for k in ("ミート", "パワー", "走力", "弾道"))
        hand = (p.get("batting_throwing") or "").partition("投")[2]
        left = hand == "左打"
        right = hand == "右打"
        weak = p.get("weakness_profile")
        if not (left or right):
            continue
        # The older, slow contact/bench hitter is a distinct profile and
        # need not have a high current contact score. Retain 三振 conflicts.
        skilled = any(x in traits for x in ("カット打ち","流し打ち","いぶし銀","代打○","バント○","固め打ち"))
        options = [
            ("粘り打ち", .65 if p.get("age",0) >= 37 and 30 <= c <= 50
             and 40 <= pw <= 62 and run <= 66 and skilled and weak != "低ミート" else 0),
            ("カット打ち", (.78 if run <= 66 else .42) if left and 36 <= c <= 63
             and 40 <= pw <= 62 and run <= 73 and (p.get("age",0) >= 36 or skilled)
             and weak != "低ミート" else 0),
            ("プルヒッター", (.72 if run <= 65 else .48) if left and 38 <= c <= 65
             and 50 <= pw <= 72 and traj >= 2 and run <= 76 else 0),
            ("内野安打○", .44 if c >= 40 and pw <= 65 and traj <= 3
             and weak != "低走力" and ((left and 65 <= run <= 80) or (right and 73 <= run <= 80)) else 0),
        ]
        # Prefer a single new slot for middle-count cards; do not increase
        # the same-club concentration of 5+ players. Marginal traits can be
        # exchanged in richer cards without changing the slot count.
        add = n <= 3 or (n == 4 and high == 0)
        add = add and sum(map(is_countable_special, traits)) < hi
        donors = [x for x, ok in (
            ("初球○", c < 46 and pw < 63),
            ("対変化球○", c < 48),
            ("チャンスメーカー", c < 46 or run < 65),
            ("マルチ弾", pw < 62),
            ("ヘッドスライディング", run < 64),
        ) if ok and x in traits and blue(x)]
        if not add and not donors:
            continue
        for dest, chance in options:
            if not chance or dest in traits or not blue(dest):
                continue
            if not is_special_allowed_for_player(dest,"野手","外野手",p.get("sub_positions"),None):
                continue
            if make_sub_rng(p["seed"],SALT+":"+dest).random() >= chance:
                continue
            donor = donors[0] if not add or (donors and n >= 4) else None
            rest = [x for x in traits if x != donor] if donor else traits
            if special_rivals(rest,dest,groups,conflicts):
                continue
            if donor:
                traits[traits.index(donor)] = dest
            else:
                traits.append(dest)
                if n == 4:
                    high += 1
            if diagnostics is not None:
                diagnostics[(donor or "+",dest)] += 1
            break
