"""Finalize provisional first-year import slots against selected domestic depth.

Initial import draws reserve roster/age/hand slots for legacy domestic
generation. Only final recruitment is flexible. No domestic or incumbent
cards are changed; one vacancy per role may move within real roster bounds.
"""
from collections import Counter
from math import ceil
from generator.team_foreign_role_mix import reference_rows

CORE = {"捕手":1,"一塁手":1,"二塁手":1,"三塁手":1,"遊撃手":1,"外野手":3,"先発":6,"救援":7}
# Domestic-core lower quartiles, 2024–26 reference. 1B uses a slightly wider
# invitation band because the weak-slot audit identified a shortage there.
WEAK = {"捕手":260,"一塁手":270,"二塁手":305,"三塁手":285,"遊撃手":290,
        "外野手":320,"先発":343,"救援":302}
DEST = {"野手":("一塁手","外野手"), "投手":("先発","救援")}
CLASS = ("主力期待級","レギュラー競争級")


def slot(p):
    if p.get("role") == "投手":
        return "先発" if p.get("position") == "先発" else "救援"
    return p.get("position")


def is_new(p):
    return p.get("roster_origin")=="foreign_import" and p.get("npb_years")==1


def is_domestic(p):
    return p.get("roster_origin")=="domestic"


def core_score(values,k):
    return sum(sorted(values,reverse=True)[:k])/k


def allowed(p,dst):
    if p.get("role")=="野手":
        if p.get("position")=="捕手":
            return False
        if dst=="一塁手":
            return p.get("archetype") in ("長打","バランス","巧打")
        return p.get("archetype") in ("長打","バランス","巧打","俊足","守備","強肩")
    if p.get("position")=="抑え":
        return False
    if dst=="先発":
        return p.get("archetype") in ("総合","制球","変化球","スタミナ") or p.get("starter_aptitude") in ("○","◎")
    return p.get("archetype")!="スタミナ" or p.get("reliever_aptitude") in ("○","◎")


def fielder_profile_ok(old, new):
    """Select a natural redraw, not a post-hoc skill deletion/addition.

    The preceding paired audit found excess wide-angle/double-play and
    insufficient pull hitters. Do not accept an alternate that worsens any
    of those three existing tendencies. Other traits remain natural draws.
    """
    before = set(old.get("special_abilities", ()))
    after = set(new.get("special_abilities", ()))
    return (not ({"広角打法", "併殺"} & (after - before))
            and not ("プルヒッター" in before - after))


def pitcher_role_allowed(players, destination):
    """Use the empirical role mix conditional on the team's foreign P count.

    An import can leave a starting vacancy only when the existing group has
    more starters than the upper rounded mean, and a foreign starter remains.
    Recruiting a starter is eligible when the resulting count stays inside the
    observed upper bound (or rounded mean for unobserved counts).
    This is an eligibility guard, never a forced allocation.
    """
    imports = [p for p in players if p.get("role") == "投手" and not is_domestic(p)]
    n = len(imports)
    starters = sum(slot(p) == "先発" for p in imports)
    observed = [r[4] for r in reference_rows() if r[2] == n]
    expected = sum(observed) / len(observed) if observed else n * .4733
    if destination == "救援":
        return starters >= 2 and starters > ceil(expected)
    return starters < (max(observed) if observed else ceil(expected))


# Candidate invitations are drawn during initial import-slot selection.
# The provisional SS slot still reserves the domestic generation budget;
# an invitation becomes an OF slot only after evaluating the selected roster.
ROOKIE_OF_SALT = "team_foreign_rookie_of_invitation_v1"
OF_MAIN = 320
OF_DEPTH = 303
OF_DEPTH_COUNT = 6


def initial_rookie_of_proposals(imports, make_sub_rng):
    return tuple(p["seed"] for p in imports
                 if p.get("role") == "野手" and is_new(p)
                 and not p.get("is_returnee") and slot(p) == "遊撃手"
                 and allowed(p, "外野手")
                 and make_sub_rng(p["seed"], ROOKIE_OF_SALT).random() < .90)


def plan_rookie_outfield(players, *, proposals, rating, bounds, make_sub_rng, rebuild):
    """Choose an originally invited OF profile only if domestic coverage permits.

    A shallow outfield can need a fourth-to-sixth option even when the top
    three have already been filled by incumbents. Keep a safe shortstop core,
    never weaken either main core, and preserve the existing skill-rate guards.
    """
    if not proposals:
        return []
    slots = [slot(p) for p in players]
    values = [rating(p) for p in players]
    counts = Counter(slots)
    if counts["遊撃手"] <= bounds["遊撃手"][0] or counts["外野手"] >= bounds["外野手"][1]:
        return []
    native = [v for p,s,v in zip(players,slots,values) if s=="外野手" and is_domestic(p)]
    all_of = [v for s,v in zip(slots,values) if s=="外野手"]
    main_need = core_score(native,3) < OF_MAIN
    foreign_of = sum(s=="外野手" and not is_domestic(p) for p,s in zip(players,slots))
    # Clubs without an import at this position can recruit a depth option
    # even with a near-median domestic core. The upper band is the observed
    # domestic top-six 75th percentile in the matched 420-club reference.
    depth_need = core_score(native,OF_DEPTH_COUNT) < (315 if foreign_of == 0 else OF_DEPTH)
    if not (main_need or depth_need):
        return []
    # An invitation should not concentrate additional foreign outfielders.
    if foreign_of >= 2:
        return []
    current_main=core_score(all_of,3)
    current_depth=core_score(all_of,OF_DEPTH_COUNT)
    choices=[]
    for i,p in enumerate(players):
        if (p.get("seed") not in proposals or not is_new(p) or slot(p)!="遊撃手"
                or p.get("is_returnee") or not allowed(p,"外野手")):
            continue
        rest=[v for j,(s,v) in enumerate(zip(slots,values)) if s=="遊撃手" and j!=i]
        if not rest or max(rest)<WEAK["遊撃手"]-5 or max(rest)<max(v for s,v in zip(slots,values) if s=="遊撃手"):
            continue
        rng=make_sub_rng(p["seed"], ROOKIE_OF_SALT+":profile")
        for _ in range(12):
            candidate=rebuild(p,"外野手",rng)
            if candidate is None or not fielder_profile_ok(p,candidate):
                continue
            if ("対ストレート○" in candidate.get("special_abilities", ())
                    and "対ストレート○" not in p.get("special_abilities", ())):
                continue
            v=rating(candidate)
            if abs(v-values[i])>45:
                continue
            main_gain=core_score(all_of+[v],3)-current_main
            depth_gain=core_score(all_of+[v],OF_DEPTH_COUNT)-current_depth
            if not ((main_need and main_gain>=1) or (depth_need and depth_gain>=1)):
                continue
            weight=1+min(2,main_gain/8+depth_gain/5)
            choices.append((i,candidate,weight))
    if not choices:
        return []
    rng=make_sub_rng(players[0]["team_seed"],ROOKIE_OF_SALT+":select")
    chosen=rng.choices([None,*choices],weights=[2.0]+[x[2] for x in choices])[0]
    return [] if chosen is None else [(chosen[0],chosen[1])]


def plan_fielders(players, **kwargs):
    return _plan(players, role="野手", **kwargs)


def plan_pitchers(players, **kwargs):
    return _plan(players, role="投手", **kwargs)


def plan(players, **kwargs):
    """Independent decisions share only the original domestic roster."""
    return plan_fielders(players, **kwargs) + plan_pitchers(players, **kwargs)


def _plan(players, *, role, rating, bounds, make_sub_rng, rebuild, diagnostics=None):
    """Return replacements, not mutations, with the unrecruited card as an option.

    Score each tentative vacancy with current domestic depth, then verify that a
    natural position/role draw really improves the destination core. Protect
    the source core (at most three points, never below its reference guard), existing 2+ imports, all domestic cards, and
    high/low roster count bounds. Try at most six fielder or eight pitcher alternatives.
    """
    counts=diagnostics if diagnostics is not None else Counter()
    replacements=[]
    ratings=[rating(p) for p in players]
    slots=[slot(p) for p in players]
    for dests in (DEST[role],):
        options=[]
        slot_counts=Counter(slots)
        for dst in dests:
            if role == "投手" and not pitcher_role_allowed(players, dst):
                continue
            if slot_counts[dst]>=bounds[dst][1]:
                continue
            k=CORE[dst]
            native=[r for p,s,r in zip(players,slots,ratings) if s==dst and is_domestic(p)]
            all_dst=[r for s,r in zip(slots,ratings) if s==dst]
            native_score=core_score(native,k)
            current=core_score(all_dst,k)
            # Do not simply add another 1B when a foreign 1B is already present.
            if dst=="一塁手" and any(s==dst and not is_domestic(p) for p,s in zip(players,slots)):
                continue
            if native_score>=WEAK[dst] or current>=WEAK[dst]+12:
                continue
            for i,p in enumerate(players):
                src=slots[i]
                if (p.get("role")!=role or not is_new(p) or p.get("player_class") not in CLASS
                    or src==dst or src not in CORE or not allowed(p,dst)):
                    continue
                if slot_counts[src]-1<bounds[src][0]:
                    continue
                # The departing provisional recruit must be genuinely surplus.
                src_all=[r for s,r in zip(slots,ratings) if s==src]
                src_rest=[r for j,(s,r) in enumerate(zip(slots,ratings)) if s==src and j!=i]
                if len(src_rest)<CORE[src]:
                    continue
                rest_score=core_score(src_rest,CORE[src])
                loss=core_score(src_all,CORE[src])-rest_score
                if loss>3 or rest_score<WEAK[src]-5:
                    continue
                # Favor clear domestic shortfalls and existing secondary fit.
                weight=1+min(3,(WEAK[dst]-native_score)/15)
                if dst=="一塁手":
                    weight*=1.4
                if any(x.get("position")==dst and x.get("aptitude") in ("○","◎") for x in p.get("sub_positions",())):
                    weight*=1.3
                options.append((i,dst,weight,current,loss))
        if not options:
            continue
        rng=make_sub_rng(players[0]["team_seed"],f"team_foreign_recruitment_v1:{role}")
        # Original roster is a candidate, not an exact quota. Each alternative
        # is generated once with the original recruit's age/class/archetype.
        valid=[];weights=[1.6 if role == "野手" else 1.0]
        for _ in range(6 if role == "野手" else 8):
            option=rng.choices(options,weights=[o[2] for o in options])[0]
            i,dst,weight,current,loss=option
            candidate=rebuild(players[i],dst,rng)
            if candidate is None or (role == "野手" and not fielder_profile_ok(players[i], candidate)):
                continue
            value=rating(candidate)
            if abs(value-ratings[i])>45:
                continue
            after=core_score([r for s,r in zip(slots,ratings) if s==dst]+[value],CORE[dst])
            if after-current<max(1.0,loss+1.0):
                continue
            valid.append((i,candidate,dst))
            weights.append(min(4,weight*(1+min(1,(after-current)/20))))
        selected=rng.choices([None,*valid],weights=weights)[0]
        # The first paired replay also identified a small pre-existing excess
        # of 対ストレート○. If the selected draw adds it, reselect from the
        # already validated natural alternatives or keep the original card.
        if selected is not None and role == "野手":
            def adds_straight(candidate):
                index, card, _ = candidate
                trait = "対ストレート○"
                return (trait in card.get("special_abilities", ())
                        and trait not in players[index].get("special_abilities", ()))
            if adds_straight(selected):
                remaining = [(candidate, w) for candidate, w in zip(valid, weights[1:])
                             if not adds_straight(candidate)]
                selected = rng.choices([None, *(c for c, _ in remaining)],
                                       weights=[weights[0], *(w for _, w in remaining)])[0]
        if selected is not None:
            i,p,dst=selected
            counts[(slots[i],dst)]+=1
            replacements.append((i,p))
            slots[i]=dst;ratings[i]=rating(p)
    return replacements
