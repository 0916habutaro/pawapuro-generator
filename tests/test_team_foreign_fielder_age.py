import app
from generator import team_foreign_fielder_age as age


def test_route_aware_age_and_tenure_weights():
    for route in ("taiwan_amateur_direct","latin_development","north_america_amateur_direct"):
        assert all(age.age_weight(route,a)==1 for a in (20,25,30,35))
        assert all(age.tenure_weight(route,32,y)==1 for y in (1,4))
    assert age.age_weight("north_america_pro",35)>age.age_weight("north_america_pro",25)


def test_context_invariants_and_non_fielder_scope():
    for seed in range(200):
        a=app.generate_foreign_context(seed,"投手")
        assert a==app.generate_foreign_context(seed,"投手",team_fielder_fit=True)
        old=app.generate_foreign_context(seed,"野手")
        b=app.generate_foreign_context(seed,"野手",team_fielder_fit=True)
        assert old["foreign_route"]==b["foreign_route"]
        assert old["nationality"]==b["nationality"]
        assert 1<=b["npb_years"]<=b["age"]-17
        assert b["npb_first_entry_year"]<=b["npb_stint_start_year"]
        if b["foreign_route"] not in age.PRO_ROUTES:assert b==old
