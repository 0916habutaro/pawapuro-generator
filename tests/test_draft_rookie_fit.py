from copy import deepcopy

import app
from generator import draft_rookie_fit as fit


def test_route_weights_remain_nonzero_and_target_starters():
    for source,target in fit.STARTER_SHARE.items():
        patterns=[({"starter_aptitude":"◎","reliever_aptitude":"○","closer_aptitude":"-"},49),
                  ({"starter_aptitude":"○","reliever_aptitude":"◎","closer_aptitude":"-"},51)]
        weights=fit.aptitude_weights(patterns,source)
        assert abs(weights[0][1]/sum(w for _,w in weights)-target)<1e-9
    assert dict(fit.FIELDER_POSITIONS["高校生"])["二塁手"]>0
    assert dict(fit.FIELDER_POSITIONS["高校生"])["捕手"]>dict(app.DRAFT_FIELDER_POSITION_WEIGHTS)["捕手"]


def test_draft_repertoire_and_subposition_constraints():
    master=app.load_master_data()
    for role in ("投手","野手"):
        for seed in range(10001,10101):
            p=app.generate_player(role,"ドラフト候補用",master,seed=seed)
            assert p["pro_years"]==0
            assert not app.special_constraint_violations(p)
            if role=="投手" and p["player_class"]!="育成候補":
                balls=p["breaking_balls"]
                assert 2<=len(balls)<=3
                first=app.primary_breaking_balls(balls)
                dirs={b["direction_code"]:b for b in first}
                assert len(dirs)==len(first)
                for b in balls:
                    if b["kind"]!="breaking":
                        continue
                    spec=app.BREAKING_BY_NAME[b["name"]]
                    assert spec["min_movement"]<=b["movement"]<=spec["max_movement"]
                    assert b["movement"]==b["level"]
                    assert app.is_pitch_allowed_for_generation(b["direction_code"],b["name"],p["batting_throwing"])
                    if b["is_second_pitch"]:
                        assert b["direction_code"] in dirs
                        assert b["name"]!=dirs[b["direction_code"]]["name"]
                        assert b["movement"]<=dirs[b["direction_code"]]["movement"]
                if p["entry_route"]=="高卒":
                    assert 2<=max(b["movement"] for b in first)<=3
            if role=="野手":
                assert len(p["sub_positions"])<=2
                assert all(s["aptitude"] in ("△","○","◎") for s in p["sub_positions"])


def test_weakness_and_development_candidate_not_overwritten():
    p={"player_class":"育成候補","entry_route":"高卒","position":"先発","batting_throwing":"右投右打"}
    assert fit.pitcher_values(p,150,40,45,app.make_sub_rng(1,"test"))==(150,40,45)
    a={"パワー":app.ability(43)}
    old=deepcopy(a)
    fit.fielder_values(p,a,app.ability,app.make_sub_rng(1,"test"))
    assert a==old
