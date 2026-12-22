"""Broaden foreign outfielder fielding and restrain excess baserunning C."""

def adjust_fielding(players, *, ability, ability_numeric_value, make_sub_rng):
    for p in players:
        if p.get("roster_origin") != "foreign_import" or p.get("role") != "野手" or p.get("position") != "外野手":
            continue
        a=p["abilities"]
        value=ability_numeric_value(a,"守備力")
        if value is None:
            continue
        rng=make_sub_rng(p["seed"],"team_foreign_outfield_fielding_v1")
        delta=0
        # Mean is already close. Broaden both sides, preserving the extreme tails.
        if 45<=value<=49 and p.get("weakness_profile")!="低守備" and rng.random()<0.8:
            delta=round((value-42)*.65)
        elif 35<=value<=40 and rng.random()<.65:
            delta=-min(3, value-33)
        if delta:
            p["abilities"]={**a,"守備力":ability(value+delta)}

def adjust_baserunning(players, *, ability_numeric_value, make_sub_rng):
    for p in players:
        if p.get("roster_origin")!="foreign_import" or p.get("role")!="野手" or p.get("position")!="外野手":
            continue
        a=p["abilities"]
        ranks=a.get("ranked_specials",{})
        speed=ability_numeric_value(a,"走力")
        if ranks.get("走塁")!="走塁C" or speed is None or speed>=80:
            continue
        chance=.75 if speed<75 else .35
        if make_sub_rng(p["seed"],"team_foreign_outfield_baserunning_v1").random()<chance:
            p["abilities"]={**a,"ranked_specials":{**ranks,"走塁":"走塁D"}}
