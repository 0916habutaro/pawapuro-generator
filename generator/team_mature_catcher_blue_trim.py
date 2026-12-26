"""国内31〜34歳捕手の高保有層で、選手像との整合性が薄い青特を限定整理する。"""
from collections import Counter
from generator.team_middle_catcher_blue_fit import eligible

TARGETS = ("プルヒッター", "マルチ弾", "内野安打○", "決勝打", "サヨナラ男")


def adjust(players, ability_rows, *, make_sub_rng, ability_numeric_value,
           special_count_bounds, is_countable_special, is_special_allowed_for_player,
           special_rivals, conflicts, aptitude_keys, diagnostics=None):
    counters = diagnostics if diagnostics is not None else Counter()
    blues = {r["name"] for r in ability_rows if r.get("kind") == "blue"
             and is_countable_special(r["name"])}
    blues.update(("存在感", "野手存在感"))
    for p in players:
        if not eligible(p) or not 31 <= p["age"] <= 34 or (p.get("npb_years") or 0) < 7:
            continue
        traits = p["special_abilities"]
        sp = set(traits)
        n = len(blues & sp)
        if n < 4 or p.get("player_class") == "スター級" or {"存在感", "野手存在感"} & sp:
            continue
        c, pw, run = (ability_numeric_value(p["abilities"], k) for k in ("ミート", "パワー", "走力"))
        if None in (c, pw, run) or c >= 60 or pw >= 70:
            continue
        low, _ = special_count_bounds(p["category"], p.get("player_class"))
        if sum(map(is_countable_special, traits)) <= low:
            continue
        # Preserve coherent hitting/foot-speed/clutch archetypes.
        slugger = bool({"パワーヒッター", "広角打法", "ラインドライブ"} & sp) or p.get("archetype") == "長打"
        quick = p.get("archetype") == "俊足" or bool({"かく乱", "高速ベースラン"} & sp)
        chance = p["abilities"].get("ranked_specials", {}).get("チャンス", "D")[-1:]
        clutch = chance in ("A", "B", "C") or len({"満塁男", "逆境○", "サヨナラ男", "決勝打"} & sp) >= 3
        # Cutoffs are a soft selection guide, informed by all domestic real
        # catchers, rather than absolute requirements on special abilities.
        marginal = {
            "プルヒッター": pw <= 59 and c <= 47 and not slugger,
            "マルチ弾": pw <= 57 and not slugger,
            "内野安打○": run <= 54 and not quick,
            "決勝打": c <= 45 and pw <= 58 and not clutch,
            "サヨナラ男": c <= 40 and pw <= 49 and not clutch,
        }
        for name in TARGETS:
            if name not in sp or name not in blues or not marginal[name]:
                continue
            if make_sub_rng(p["seed"], "team_mature_catcher_blue_trim_v1:" + name).random() >= (.93 if n >= 5 else .78):
                continue
            traits.remove(name)
            counters["trim", name] += 1
            break
