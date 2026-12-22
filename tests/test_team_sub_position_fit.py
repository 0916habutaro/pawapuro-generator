from copy import deepcopy
import app
from generator import team_sub_position_fit as fit


def test_game_only_three_aptitudes():
    assert app.SUB_POSITION_FIELDING_RATES == {"◎":1.0,"○":.8,"△":.7}
    assert app.calculate_sub_position_fielding(60,"△") == 42


def test_normal_catcher_keeps_rank_and_traits():
    p = dict(role="野手", position="一塁手", roster_origin="domestic", seed=1,
             batting_throwing="右投右打", age=29, sub_positions=[{"position":"捕手","aptitude":"△"}],
             abilities={"守備力":app.ability(50),"ranked_specials":{"キャッチャー":"キャッチャーD"}},
             special_abilities=["ホーム死守"])
    old=deepcopy(p)
    fit.adjust([p],make_sub_rng=app.make_sub_rng,ability_numeric_value=app.ability_numeric_value,
               special_constraint_violations=app.special_constraint_violations)
    assert p==old


def test_full_team_only_sub_positions_change(monkeypatch):
    master=app.load_master_data()
    after=app.generate_team(20843101,master=master)
    monkeypatch.setattr(fit,"adjust",lambda *a,**k:None)
    before=app.generate_team(20843101,master=master)
    changes=0
    for a,b in zip(after["players"],before["players"],strict=True):
        assert {k:v for k,v in a.items() if k!="sub_positions"}=={k:v for k,v in b.items() if k!="sub_positions"}
        assert app.player_rating(a)==app.player_rating(b)
        if a!=b:
            changes+=1
            assert a["role"]=="野手"
            assert not app.special_constraint_violations(a)
        pos=[s["position"] for s in a["sub_positions"]]
        assert len(pos)==len(set(pos)) and a["position"] not in pos
        assert all(s["aptitude"] in ("◎","○","△") for s in a["sub_positions"])
        if a["batting_throwing"].startswith("左投"):
            assert set(pos)<={"一塁手","外野手"}
    assert changes


def test_foreign_shortstop_can_exceed_two_sub_positions():
    class UtilityRng:
        def random(self): return 0
        def choice(self,seq): return next(x for x in seq if len(x)==4)
    p=dict(role="野手",position="遊撃手",roster_origin="foreign_import",seed=1,
           batting_throwing="右投右打",age=29,abilities={"走力":app.ability(65),"守備力":app.ability(52)},
           sub_positions=[{"position":"二塁手","aptitude":"○"},{"position":"三塁手","aptitude":"△"}])
    fit.adjust([p],make_sub_rng=lambda *a:UtilityRng(),ability_numeric_value=app.ability_numeric_value,
               special_constraint_violations=app.special_constraint_violations)
    assert {x["position"] for x in p["sub_positions"]}=={"一塁手","二塁手","三塁手","外野手"}
    assert all(x["aptitude"] in ("◎","○","△") for x in p["sub_positions"])
