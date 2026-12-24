from copy import deepcopy

import app
from generator import team_foreign_age_tenure_fit as fit


class Always:
    def random(self):
        return 0.0
    def choice(self, seq):
        return seq[0]
    def randint(self, low, high):
        return low


KW = dict(make_sub_rng=lambda *_: Always(), ability=app.ability,
          ability_numeric_value=app.ability_numeric_value,
          pitcher_speed_value=app.pitcher_speed_value,
          set_pitcher_speed=app.set_pitcher_speed)
AGE_KW = {k: v for k, v in KW.items()
          if k not in ("pitcher_speed_value", "set_pitcher_speed")}


def fielder(age=26, years=1, **kw):
    return dict(seed=123, age=age, npb_years=years, pro_entry_age=age-years+1,
                npb_first_entry_year=2026-years+1, npb_stint_start_year=2026-years+1,
                is_returnee=False, role="野手", roster_origin="foreign_import",
                player_class="主力期待級", foreign_route="north_america_pro",
                position="外野手", uniform_number=99, archetype="バランス",
                weakness_profile="明確な弱点なし", special_abilities=["初球○"],
                abilities={k: app.ability(v) for k, v in
                           (("ミート",38),("パワー",59),("走力",64),("肩力",58),
                            ("守備力",44),("捕球",45))} | {"ranked_specials": {"走塁":"走塁D"}}) | kw


def pitcher(age=29, years=2, **kw):
    return dict(seed=456, age=age, npb_years=years, pro_entry_age=age-years+1,
                is_returnee=False, role="投手", roster_origin="foreign_import",
                position="中継ぎ", pitching_form_type="オーバースロー",
                weakness_profile="明確な弱点なし", special_abilities=["逃げ球"],
                abilities={"球速":"154 km/h","コントロール":app.ability(35),
                           "ranked_specials":{"ノビ":"ノビD"}},
                breaking_balls=[{"name":"スライダー","movement":3}]) | kw


def test_age_scope_and_consistency():
    a=fielder(24)
    b=fielder(31, 3)
    c=fielder(36, 4)
    originals=deepcopy([a,b,c])
    fit.adjust_age([a,b,c], **AGE_KW)
    assert [p["age"] for p in (a,b,c)] == [27,33,34]
    assert a["abilities"]["パワー"]["value"]==61
    assert b["abilities"]["走力"]["value"]==60
    for p,old in zip([a,b,c],originals):
        assert p["pro_entry_age"]-old["pro_entry_age"]==p["age"]-old["age"]
        assert p["npb_years"]==old["npb_years"]
        assert p["npb_first_entry_year"]==old["npb_first_entry_year"]
        assert p["uniform_number"]==old["uniform_number"]
        assert p["special_abilities"]==old["special_abilities"]


def test_prospect_amateur_domestic_and_pitchers_unchanged_by_age():
    rows=[fielder(player_class="育成素材型"),fielder(foreign_route="latin_development"),
          fielder(roster_origin="domestic"),pitcher(),fielder(acquisition_role="若手育成")]
    old=deepcopy(rows)
    fit.adjust_age(rows, **AGE_KW)
    assert rows==old


def test_ability_targets_and_weaknesses():
    a=fielder(29,2)
    b=fielder(31,3)
    c=fielder(29,2,weakness_profile="低ミート")
    d=pitcher()
    e=pitcher(32,2)
    f=pitcher(29,2,weakness_profile="球速不足")
    g=pitcher(32,2,weakness_profile="低制球")
    old=deepcopy([a,b,c,d,e,f,g])
    fit.adjust_abilities([a,b,c,d,e,f,g], **KW)
    assert a["abilities"]["ミート"]["value"]==43
    assert a["abilities"]["パワー"]["value"]==59
    assert b["abilities"]["肩力"]["value"]==62
    assert c["abilities"]["ミート"]["value"]==38
    assert d["abilities"]["球速"]=="156 km/h"
    assert e["abilities"]["コントロール"]["value"]==39
    assert f["abilities"]["球速"]=="154 km/h"
    assert g["abilities"]["コントロール"]["value"]==35
    for p,q in zip([a,b,c,d,e,f,g],old):
        assert {k:v for k,v in p.items() if k!="abilities"} == {k:v for k,v in q.items() if k!="abilities"}
        assert p["abilities"]["ranked_specials"]==q["abilities"]["ranked_specials"]


def test_returnee_is_experienced_and_preserves_entry_year():
    p=fielder(31,1,is_returnee=True,npb_first_entry_year=2021,pro_entry_age=26)
    fit.adjust([p], **KW)
    assert p["age"]==33
    assert p["npb_years"]==1 and p["npb_first_entry_year"]==2021
    assert p["pro_entry_age"]==28


def test_strong_arm_and_underhand_stay():
    p=fielder(34,3,archetype="強肩")
    q=pitcher(pitching_form_type="アンダースロー")
    old=deepcopy([p,q])
    fit.adjust_abilities([p,q], **KW)
    assert [p,q]==old

def test_power_only_near_lower_tail_keeps_low_and_high_values():
    lo, near, hi = [fielder(29, 2) for _ in range(3)]
    for p, power in zip((lo, near, hi), (50, 61, 81)):
        p["abilities"]["パワー"] = app.ability(power)
    fit.adjust_abilities([lo, near, hi], **KW)
    assert [p["abilities"]["パワー"]["value"] for p in (lo, near, hi)] == [50, 64, 81]
