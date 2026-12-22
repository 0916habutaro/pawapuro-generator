"""Reallocate a single speed-stability trait within an existing foreign pitcher roster."""
from .rating import special_points

TRAIT="球速安定"
PARTNERS=("牽制○","打球反応○","リリース○","逃げ球")
def adjust(players, ability_rows, *, pitcher_speed_value, ability_numeric_value, conflicts, is_special_allowed_for_player, aptitude_keys):
    traits={r["name"]:r for r in ability_rows if r.get("kind")=="blue" and r.get("target_role")=="投手"}
    conf={frozenset(pair) for pair in conflicts}
    points=special_points([TRAIT],"投手")
    partners=[n for n in PARTNERS if n in traits and special_points([n],"投手")==points]
    if TRAIT not in traits or not points:
        return
    def allowed(p,new,old):
        group=traits[new].get("group","")
        if not is_special_allowed_for_player(new,"投手",p["position"],[],{k:p.get(k,"-") for k in aptitude_keys}):
            return False
        return all(s!=new and frozenset((s,new)) not in conf and not (
            str(group).startswith("g") and traits.get(s,{}).get("group")==group
        ) for s in p["special_abilities"] if s!=old)
    eligible=[p for p in players if p.get("role")=="投手" and p.get("roster_origin")=="foreign_import" and
              pitcher_speed_value(p["abilities"]) is not None and len(p["special_abilities"])==len(set(p["special_abilities"]))]
    candidates=[]
    for p in eligible:
        if p.get("position")!="先発" or TRAIT not in p["special_abilities"]:
            continue
        a=pitcher_speed_value(p["abilities"])
        for q in eligible:
            if q.get("position") not in ("中継ぎ","抑え") or TRAIT in q["special_abilities"] or q.get("weakness_profile")=="安定性不安":
                continue
            b=pitcher_speed_value(q["abilities"])
            if b<150 or b<a-2 or abs(p["age"]-q["age"])>8:
                continue
            for i,s in enumerate(partners):
                if s not in q["special_abilities"] or not allowed(p,s,TRAIT) or not allowed(q,TRAIT,s):
                    continue
                control=ability_numeric_value(p["abilities"],"コントロール") or 0
                if s in ("リリース○","逃げ球") and control<45:
                    continue
                score=(b-a)+2*(p.get("handedness")==q.get("handedness"))-.3*abs(p["age"]-q["age"])-i*.25
                candidates.append((score,p["seed"],q["seed"],p,q,s))
    if candidates:
        _,_,_,p,q,s=max(candidates,key=lambda v:v[:3])
        p["special_abilities"]=[s if n==TRAIT else n for n in p["special_abilities"]]
        q["special_abilities"]=[TRAIT if n==s else n for n in q["special_abilities"]]
