from copy import deepcopy
from types import SimpleNamespace

from generator.team_young_left_relief_concentration import adjust, role_pairs


APT = ("starter_aptitude", "reliever_aptitude", "closer_aptitude")


def pitcher(i, years, hand, pos="中継ぎ"):
    return dict(
        role="投手", nationality="日本", roster_origin="domestic", npb_years=years, age=years + 18,
        batting_throwing=hand + "投右打", position=pos, player_class="一軍控え級", entry_route="高卒",
        starter_aptitude="◎" if pos == "先発" else "△",
        reliever_aptitude="◎" if pos == "中継ぎ" else "△", closer_aptitude="×",
        name=str(i), seed=i, uniform_number=i, roster_index=i, team_seed=8, roster_year=2026,
        roster_group=1, archetype="速球型" if pos == "先発" else "本格派",
    )


def roster():
    return [pitcher(1, 2, "左"), pitcher(2, 3, "左"), *[pitcher(i, 6, "右", "先発") for i in range(3, 7)]]


def kwargs(redraw):
    return dict(make_rng=lambda *a: SimpleNamespace(random=lambda: 0, choices=lambda *a, **k: [0]),
                redraw=redraw, aptitude_keys=APT, fix_pitches=lambda *_: None, link_birthday=lambda *_: None)


def test_exact_pair_age_source_and_starting_type_are_preserved():
    cards = roster()
    before = deepcopy(cards)
    assert adjust(cards, [], None, None, 8, **kwargs(lambda spec, *a, **k: spec.copy()))
    assert cards[0]["position"] == "先発"
    assert cards[2]["position"] == "中継ぎ"
    assert cards[0]["archetype"] == before[2]["archetype"]
    assert cards[2]["archetype"] == before[0]["archetype"]
    assert cards[0]["starter_aptitude"] == before[2]["starter_aptitude"]
    for p, q in zip(before, cards, strict=True):
        assert all(p[k] == q[k] for k in ("age", "npb_years", "entry_route", "player_class", "batting_throwing", "uniform_number", "roster_index"))
    assert cards[1] == before[1] and cards[3:] == before[3:]


def test_fails_atomically_when_native_redraw_is_unavailable():
    cards = roster()
    before = deepcopy(cards)
    redraw = lambda spec, *a, **k: spec.copy() if spec["position"] == "先発" else None
    assert not adjust(cards, [], None, None, 8, **kwargs(redraw))
    assert cards == before


def test_protects_closers_third_year_players_and_staff_depth():
    cards = roster()
    assert role_pairs(cards)
    for override in ({"position": "抑え"}, {"npb_years": 3}, {"nationality": "米国"}):
        assert not role_pairs([{**cards[0], **override}, *cards[1:]])
    assert not role_pairs(cards[1:])
    assert role_pairs(cards[:-1])
    assert not role_pairs(cards[:-2])
    assert not role_pairs([*cards, *[pitcher(i, 3, "左", "先発") for i in range(20, 23)]])
    assert not role_pairs([*cards, *[pitcher(i, 6, "右") for i in range(20, 25)]])


def test_older_right_starter_only_from_nonempty_rotation_and_thin_bullpen():
    cards = roster()[:2] + [pitcher(7, 11, "右", "先発"), pitcher(8, 12, "右", "先発")]
    assert role_pairs(cards)
    assert not role_pairs(cards[:-1])
    assert not role_pairs(cards + [pitcher(9, 11, "右"), pitcher(10, 12, "右")])


def test_shape_guard_retries_yet_keeps_the_pair_atomic():
    cards = roster()
    calls = []
    def redraw(spec, *_args, **_kwargs):
        calls.append(spec["position"])
        return dict(spec, accepted=len(calls) > 1)
    args = kwargs(redraw)
    args["shape_ok"] = lambda card, _: card["accepted"]
    assert adjust(cards, [], None, None, 8, **args)
    assert calls == ["先発", "先発", "中継ぎ"]


def test_native_shape_guard_blocks_unneeded_reliever_movement_and_fast_left_starter():
    import app

    def profile(pos, speed, movement, stamina, control=58):
        return {"position": pos, "abilities": {"球速": speed, "スタミナ": stamina, "コントロール": control},
                "breaking_balls": [app.make_breaking_ball("スライダー", movement, False, 1)]}

    assert app.young_left_relief_exchange_shape(profile("先発", 149, 4, 55), profile("先発", 152, 4, 55))
    assert not app.young_left_relief_exchange_shape(profile("先発", 154, 4, 55), profile("先発", 152, 4, 55))
    assert not app.young_left_relief_exchange_shape(profile("先発", 149, 4, 55, 55), profile("先発", 152, 4, 55))
    assert not app.young_left_relief_exchange_shape(profile("先発", 149, 4, 55, 65), profile("先発", 152, 4, 55))
    assert app.young_left_relief_exchange_shape(profile("中継ぎ", 153, 4, 45), profile("中継ぎ", 153, 5, 45))
    assert not app.young_left_relief_exchange_shape(profile("中継ぎ", 153, 6, 45), profile("中継ぎ", 153, 5, 45))
