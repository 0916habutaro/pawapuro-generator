from copy import deepcopy

from generator.team_foreign_relief_pitch_mix import adjust


def ball(direction, level, second=False, kind="breaking"):
    return dict(name=f"{direction}-{level}", kind=kind, direction_code=direction,
                movement=level, level=level, is_second_pitch=second)


def pitcher(balls=None, **kw):
    return dict(seed=7, roster_origin="foreign_import", role="投手", position="中継ぎ",
                main_role="中継ぎ", uniform_number="44", abilities={"球速":"155 km/h"},
                special_abilities=["奪三振"],
                breaking_balls=balls if balls is not None else [ball("1",3),ball("3",5),ball("5",1)]) | kw


def run(players, roll=0):
    calls=[]
    class Rng:
        def random(self):
            return roll
        def choice(self, options):
            return options[-1]
    def rng(seed, namespace):
        calls.append((seed,namespace))
        return Rng()
    adjust(players, team_pitcher_role=lambda p:p["main_role"],
           pitch_movement=lambda b:b["movement"], make_sub_rng=rng)
    return calls


def test_only_weakest_primary_is_removed_from_foreign_relief():
    p=pitcher()
    before=deepcopy(p)
    assert run([p])==[(7,"team_foreign_relief_pitch_mix_v1")]
    assert p==before | {"breaking_balls":before["breaking_balls"][:2]}


def test_never_removes_a_primary_that_owns_a_second_pitch_or_the_peak():
    pitches=[ball("1",1),ball("3",5),ball("5",2),ball("1",1,True),ball("0",0,kind="second_fastball")]
    p=pitcher(pitches,position="抑え",main_role="抑え")
    before=deepcopy(p)
    run([p])
    assert p["breaking_balls"]==before["breaking_balls"][:2]+before["breaking_balls"][3:]
    assert p["breaking_balls"][0] is pitches[0]
    assert p["breaking_balls"][1] is pitches[1]


def test_does_not_change_two_or_more_than_three_primary_pitches_or_all_strong_pitches():
    rows = [pitcher([ball("1",2),ball("3",5)]),
            pitcher([ball("1",1),ball("2",3),ball("3",4),ball("5",5)]),
            pitcher([ball("1",3),ball("3",4),ball("5",5)]),
            pitcher([ball("1",2),ball("3",2),ball("5",2)])]
    before = deepcopy(rows)
    assert run(rows)==[]
    assert rows==before


def test_starters_domestic_fielders_and_two_way_players_are_not_eligible():
    rows = [pitcher(position="先発"),pitcher(main_role="先発"),
            pitcher(roster_origin="domestic"),pitcher(role="野手"),
            pitcher(sub_positions=[{"position":"外野手"}])]
    before=deepcopy(rows)
    assert run(rows)==[]
    assert rows==before


def test_correction_is_not_a_quota():
    p=pitcher()
    before=deepcopy(p)
    run([p],roll=.90)
    assert p==before


def test_does_not_draw_when_every_small_pitch_owns_a_second_pitch():
    p=pitcher([ball("1",1),ball("3",5),ball("5",2),ball("1",1,True),ball("5",1,True)])
    before=deepcopy(p)
    assert run([p])==[]
    assert p==before
