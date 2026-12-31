import copy
from collections import Counter
from generator import team_foreign_recruitment as fit

BOUNDS={"捕手":(5,9),"一塁手":(0,6),"二塁手":(1,6),"三塁手":(0,8),"遊撃手":(2,10),"外野手":(8,16),"先発":(6,20),"救援":(7,20)}
def p(seed,pos,r,foreign=False,year=1,typ="バランス",cls="主力期待級"):
    return dict(seed=seed,team_seed=1,position=pos,role="投手" if pos in ("先発","中継ぎ","抑え") else "野手",
                rating=r,roster_origin="foreign_import" if foreign else "domestic",npb_years=year,archetype=typ,player_class=cls)
class Rng:
    def choices(self,opts,weights):
        return [opts[0] if opts[0] is not None else opts[-1]]
def rebuild(old,dst,rng):
    q=copy.deepcopy(old);q["position"]="中継ぎ" if dst=="救援" else dst
    q["rating"]=old["rating"]+12
    return q
def plan(players,**kw):
    return fit.plan(players,rating=lambda x:x["rating"],bounds={**BOUNDS,"外野手":(0,0)},make_sub_rng=lambda *x:Rng(),
                    rebuild=kw.get("rebuild",rebuild))
def test_weak_1b_uses_surplus_rookie_not_domestic_or_incumbent():
    a=[p(1,"一塁手",220),p(2,"三塁手",315),p(3,"三塁手",288,True),p(4,"三塁手",270,True,2)]
    before=copy.deepcopy(a); res=plan(a)
    assert a==before and len(res)==1
    i,q=res[0];assert i==2 and q["position"]=="一塁手"
    assert q["npb_years"]==1 and q["seed"]==a[i]["seed"]
def test_protect_source_core_and_incumbent():
    a=[p(1,"一塁手",220),p(2,"三塁手",280),p(3,"三塁手",310,True)]
    assert not plan(a)
    a[1]["rating"]=350;a[2]["npb_years"]=2;assert not plan(a)
def test_existing_1b_not_forced_to_add():
    a=[p(1,"一塁手",220),p(2,"三塁手",315),p(3,"三塁手",288,True),p(4,"一塁手",210,True,2)]
    assert not plan(a)
def test_bad_candidate_or_overshoot_rejected():
    a=[p(1,"一塁手",220),p(2,"三塁手",315),p(3,"三塁手",288,True)]
    assert not plan(a,rebuild=lambda p,dst,rng:{**p,"position":dst,"rating":200})
    assert not plan(a,rebuild=lambda p,dst,rng:{**p,"position":dst,"rating":400})
def test_pitching_role_target_and_closer_guard():
    a=[p(i,"先発",330,typ="総合") for i in range(6)]
    a += [p(10+i,"中継ぎ",350,typ="総合") for i in range(7)]
    a += [p(30,"中継ぎ",325,True,typ="総合"),p(31,"抑え",324,True,typ="総合")]
    res=plan(a);assert len(res)==1 and res[0][0]==len(a)-2 and res[0][1]["position"]=="先発"
    a[-2]["npb_years"]=2;assert not plan(a)
def test_counts_limit_protects_donor():
    a=[p(1,"一塁手",220),p(2,"二塁手",340),p(3,"二塁手",288,True)]
    # At least one 2B remains, so allowed. At the floor the donor is protected.
    assert plan(a)
    a.pop(1);assert not plan(a)

def test_fielder_traits_filter_preserves_existing_tendencies():
    a={"special_abilities":["プルヒッター"]}
    assert not fit.fielder_profile_ok(a, {"special_abilities":["広角打法"]})
    assert not fit.fielder_profile_ok(a, {"special_abilities":["プルヒッター","併殺"]})
    assert not fit.fielder_profile_ok(a, {"special_abilities":[]})
    assert fit.fielder_profile_ok(a, {"special_abilities":["プルヒッター","チャンスメーカー"]})


def test_pitcher_mix_guard_does_not_move_last_starter():
    a=[p(1,"先発",350,True),p(2,"中継ぎ",330,True),p(3,"中継ぎ",325,True)]
    assert not fit.pitcher_role_allowed(a,"救援")
    assert fit.pitcher_role_allowed(a,"先発")
    a[1]["position"]="先発"
    assert not fit.pitcher_role_allowed(a,"救援")
    a[2]["position"]="先発"
    assert fit.pitcher_role_allowed(a,"救援")
    assert not fit.pitcher_role_allowed(a,"先発")


def test_separate_plans_no_cross_role_rebuild():
    a=[p(1,"一塁手",220),p(2,"三塁手",315),p(3,"三塁手",288,True)]
    kwargs=dict(rating=lambda x:x["rating"],bounds={**BOUNDS,"外野手":(0,0)},
                make_sub_rng=lambda *x:Rng(),rebuild=rebuild)
    assert len(fit.plan_fielders(a,**kwargs))==1
    assert not fit.plan_pitchers(a,**kwargs)


def test_new_straight_pitch_skill_reselects_original_if_no_valid_alternate():
    a = [p(1,"一塁手",220),p(2,"三塁手",315),p(3,"三塁手",288,True)]
    def rebuild_with_straight(old, dst, rng):
        return {**rebuild(old,dst,rng), "special_abilities":["対ストレート○"]}
    assert not plan(a, rebuild=rebuild_with_straight)


def test_rookie_of_invitation_uses_only_first_year_shortstop():
    a=[p(1,"遊撃手",290,True),p(2,"遊撃手",300,True,2),p(3,"外野手",320,True),p(4,"遊撃手",310)]
    class InvitationRng:
        def random(self): return .1
    assert fit.initial_rookie_of_proposals(a,lambda *x:InvitationRng())==(1,)


def test_rookie_of_depth_guard_preserves_shortstop_core():
    a=[p(1,"遊撃手",330),p(2,"遊撃手",305,True)]
    a += [p(10+i,"外野手",270-i) for i in range(6)]
    kw=dict(proposals=(2,),rating=lambda x:x["rating"],bounds={**BOUNDS,"遊撃手":(1,10)},make_sub_rng=lambda *x:Rng(),rebuild=rebuild)
    res=fit.plan_rookie_outfield(a,**kw)
    assert len(res)==1 and res[0][0]==1 and res[0][1]["position"]=="外野手"
    a[0]["rating"]=290
    assert not fit.plan_rookie_outfield(a,**kw)
    a[0]["rating"]=330
    a[1]["npb_years"]=2
    assert not fit.plan_rookie_outfield(a,**kw)
