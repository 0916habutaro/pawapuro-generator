from copy import deepcopy
import app
from generator import team_presence_fit as fit
from generator import team_pitcher_age_role_fit, team_special_finish_fit, team_starter_rating_shape_fit

class Rng:
    def random(self): return 0.0
    def choices(self, values, weights, k): return [values[0]]

def adjust(players, rng=lambda *a:Rng()):
    fit.adjust(players, make_sub_rng=rng, ability_numeric_value=app.ability_numeric_value,
        special_count_bounds=app.special_count_bounds,is_countable_special=app.is_countable_special,
        special_constraint_violations=app.special_constraint_violations,
        team_pitcher_role=app.team_pitcher_role,allowed_by_role={r:[s] for r,s in fit.NAMES.items()})

def player(seed, age, years, grade, role="投手", specials=(), foreign=False, **extra):
    a={"球速":155,"コントロール":app.ability(66),"スタミナ":app.ability(65)} if role=="投手" else {
        "弾道":3,"ミート":app.ability(63),"パワー":app.ability(77),"守備力":app.ability(47),
        "走力":app.ability(50),"肩力":app.ability(65),"捕球":app.ability(50)}
    return dict(seed=seed,age=age,npb_years=years,role=role,player_class=grade,
                roster_origin="foreign_import" if foreign else "domestic",
                category="助っ人外国人用" if foreign else "架空球団用",position="先発" if role=="投手" else "外野手",
                starter_aptitude="◎",reliever_aptitude="-",closer_aptitude="-",abilities=a,
                special_abilities=list(specials),**extra)

def test_transfer_to_pure_starter_without_changing_other_fields():
    x=player(1,22,1,"一軍控え級",specials=("投手存在感","牽制○"))
    x["reliever_aptitude"]="◎"
    y=player(2,37,16,"ベテラン型",specials=("キレ○","低め○"))
    old=deepcopy([x,y])
    adjust([x,y])
    assert x["special_abilities"]==["牽制○"] and y["special_abilities"]==["キレ○","低め○","投手存在感"]
    assert not app.special_constraint_violations(y)
    for a,b in zip(old,[x,y]):
        assert {k:v for k,v in a.items() if k!="special_abilities"}=={k:v for k,v in b.items() if k!="special_abilities"}

def test_foreign_recipient_and_no_new_slots():
    x=player(1,20,2,"一軍控え級",role="野手",specials=("野手存在感",))
    y=player(2,32,4,"主力期待級",role="野手",foreign=True,specials=("広角打法","三振"))
    adjust([x,y])
    assert "野手存在感" not in x["special_abilities"] and "野手存在感" in y["special_abilities"]
    before=deepcopy([x,y])
    for p in [x,y]:p["special_abilities"]=[s for s in p["special_abilities"] if s!="野手存在感"]
    without=deepcopy([x,y])
    adjust([x,y])
    assert [x,y]==without

def test_count_floor_and_cap():
    x=player(1,24,3,"一軍主力級",specials=("投手存在感","牽制○"))
    y=player(2,35,14,"ベテラン型",specials=("低め○","キレ○"))
    old=deepcopy([x,y]);adjust([x,y]);assert [x,y]==old
    x=player(1,22,2,"一軍控え級",specials=("投手存在感",))
    y=player(2,35,14,"ベテラン型",specials=tuple("特能"+str(i) for i in range(10)))
    old=deepcopy([x,y]);adjust([x,y]);assert [x,y]==old

def test_team_mode_only_presence_changes(monkeypatch):
    master=app.load_master_data()
    # 最終段の投手と特能の仕上げは能力・変化量・特能を見て動くので、比べるときは前後とも止める
    for stage in (team_pitcher_age_role_fit, team_starter_rating_shape_fit, team_special_finish_fit):
        monkeypatch.setattr(stage, "adjust", lambda *a, **k: None)
    seed=21100101
    # Search a short fixed block for a real amended team.
    for seed in range(seed,seed+5):
        after=app.generate_team(seed,master=master)
        with monkeypatch.context() as m:
            m.setattr(fit,"adjust",lambda *a,**k:None)
            before=app.generate_team(seed,master=master)
        for a,b in zip(after["players"],before["players"],strict=True):
            assert {k:v for k,v in a.items() if k!="special_abilities"}=={k:v for k,v in b.items() if k!="special_abilities"}
            name=fit.NAMES[a["role"]]
            assert [s for s in a["special_abilities"] if s!=name]==[s for s in b["special_abilities"] if s!=name]
            if a!=b: assert not app.special_constraint_violations(a)
        for role,name in fit.NAMES.items():
            assert sum(name in a["special_abilities"] for a in after["players"] if a["role"]==role)==sum(name in b["special_abilities"] for b in before["players"] if b["role"]==role)
        if after["players"]!=before["players"]: break
    else: raise AssertionError("no amended team in fixed block")

def test_reference_limits_are_prioritized_even_when_first_pass_does_not_move():
    class KeepFirst(Rng):
        def random(self): return 1.0
    for role in ("投手", "野手"):
        name=fit.NAMES[role]
        x=player(1,26,5,"一軍控え級",role=role,specials=(name,))
        y=player(2,33,12,"ベテラン型",role=role,specials=())
        adjust([x,y],rng=lambda *a:KeepFirst())
        assert name not in x["special_abilities"] and name in y["special_abilities"]

def test_reference_limits_keep_slot_if_no_candidate():
    class KeepFirst(Rng):
        def random(self): return 1.0
    x=player(1,26,5,"一軍控え級",role="野手",specials=("野手存在感",))
    y=player(2,25,6,"一軍主力級",role="野手",specials=())
    before=deepcopy([x,y])
    adjust([x,y],rng=lambda *a:KeepFirst())
    assert [x,y]==before

def test_power60_required_when_alternative_exists():
    class KeepFirst(Rng):
        def random(self): return 1.0
    x=player(1,36,16,"ベテラン型",role="野手",specials=("野手存在感","三振","固め打ち"))
    x["abilities"]["パワー"]=app.ability(59)
    y=player(2,31,10,"一軍主力級",role="野手",specials=("広角打法","初球○"))
    adjust([x,y],rng=lambda *a:KeepFirst())
    assert "野手存在感" not in x["special_abilities"] and "野手存在感" in y["special_abilities"]

def test_two_pass_return_preserves_original_trait_order():
    x=player(1,31,10,"ベテラン型",specials=("牽制○","投手存在感","低め○"))
    x["abilities"]["コントロール"]=app.ability(48)
    x["abilities"]["球速"]=145
    x["breaking_balls"]=[{"kind":"breaking","movement":4},{"kind":"breaking","movement":4},{"kind":"breaking","movement":3}]
    y=player(2,29,11,"一軍主力級",specials=("キレ○","闘志"))
    y["abilities"]["コントロール"]=app.ability(95)
    y["abilities"]["球速"]=163
    before=deepcopy([x,y])
    adjust([x,y])
    assert [x,y]==before
