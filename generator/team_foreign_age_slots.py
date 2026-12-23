"""Calibrate foreign age/role and age/position association, not age quotas.

Work on the selected roster. Prefer same-club foreign swaps with unchanged
age, nationality, career, hand, and position totals. A modest additional
first-base opportunity may use a domestic first baseman's existing ○/◎
aptitude; the club's primary position totals never change.
"""
from .team_foreign_fielder_slots import valid_secondary

SALT = "team_foreign_age_slots_v1"
INFIELD = ("二塁手", "三塁手", "遊撃手")
OTHER = ("外野手", "三塁手", "遊撃手", "二塁手")
PITCH_RATE = .90
FIELDER_RATE = .92
DOMESTIC_RATE = .62


def age_in(p,lo,hi):
    return lo <= (p.get("age") or 0) <= hi


def foreign(p,role):
    return p.get("role")==role and p.get("roster_origin")=="foreign_import"


def right(p):
    return str(p.get("batting_throwing","")).startswith("右投")


def hand(p):
    return str(p.get("batting_throwing",""))[:1]


def secondary(p,pos):
    return any(s.get("position")==pos and s.get("aptitude") in ("○","◎") for s in p.get("sub_positions",()))


def fielder_partner(p,pos):
    if pos in INFIELD and not right(p):
        return False
    if pos in ("遊撃手","二塁手"):
        return secondary(p,pos) or p.get("archetype") in ("守備","俊足","強肩","バランス")
    return True


def adjust(players,*,make_sub_rng,rebuild_pitcher,rebuild_fielder,exchange_domestic,value,
           pitch_rate=PITCH_RATE,fielder_rate=FIELDER_RATE,domestic_rate=DOMESTIC_RATE):
    """Rebuild only the changed players' role/position-dependent profiles.

    Rebuild callbacks are transactional: they return a valid replacement or
    None; leave both original cards alone if either cannot be recreated.
    """
    young=[i for i,p in enumerate(players) if foreign(p,"投手") and age_in(p,26,29) and p.get("position")=="中継ぎ"]
    old=[i for i,p in enumerate(players) if foreign(p,"投手") and age_in(p,30,33) and p.get("position")=="先発"]
    for i in young:
        a=players[i];rng=make_sub_rng(a["seed"],SALT+"_pitch")
        if rng.random()>=pitch_rate:continue
        partners=[j for j in old if hand(players[j])==hand(a)]
        # Prefer existing secondary suitability; dedicated closers never move.
        partners.sort(key=lambda j:(a.get("starter_aptitude")!="-",players[j].get("reliever_aptitude")=="-",players[j]["seed"]))
        for j in partners:
            b=players[j]
            x=rebuild_pitcher(a,b);y=rebuild_pitcher(b,a)
            if x is None or y is None:continue
            players[i],players[j]=x,y
            old.remove(j)
            break

    veteran=[i for i,p in enumerate(players) if foreign(p,"野手") and age_in(p,34,37) and p.get("position") in OTHER]
    younger=[i for i,p in enumerate(players) if foreign(p,"野手") and age_in(p,26,33) and p.get("position")=="一塁手"]
    for i in veteran:
        a=players[i]
        if a.get("position")=="一塁手":continue
        rng=make_sub_rng(a["seed"],SALT+"_fielder")
        if rng.random()>=fielder_rate:continue
        partners=[j for j in younger if fielder_partner(players[j],a["position"])]
        partners.sort(key=lambda j:(not age_in(players[j],30,33),not secondary(players[j],a["position"]),players[j]["seed"]))
        for j in partners:
            b=players[j]
            x=rebuild_fielder(a,"一塁手");y=rebuild_fielder(b,a["position"])
            if x is None or y is None:continue
            players[i],players[j]=x,y
            younger.remove(j)
            break

    # A foreign first baseman is still missing in a number of clubs. Permit
    # one veteran-only opportunity using an already suitable domestic first
    # baseman, rather than changing the club's position targets or redraws.
    if any(foreign(p,"野手") and p.get("position")=="一塁手" for p in players):return
    for i in veteran:
        a=players[i];pos=a.get("position")
        if pos not in OTHER:continue
        if make_sub_rng(a["seed"],SALT+"_domestic").random()>=domestic_rate:continue
        partners=[j for j,p in enumerate(players)
                  if p.get("role")=="野手" and p.get("roster_origin")=="domestic" and p.get("position")=="一塁手"
                  and valid_secondary(p,pos,value)]
        partners.sort(key=lambda j:players[j]["seed"])
        for j in partners:
            x=rebuild_fielder(a,"一塁手")
            y=exchange_domestic(players[j],pos)
            if x is None or y is None:continue
            players[i],players[j]=x,y
            return
