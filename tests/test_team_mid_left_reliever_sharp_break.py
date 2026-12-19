from copy import deepcopy
from types import SimpleNamespace

import pytest
from generator import team_mid_left_reliever_sharp_break as sharp


def card(**kw):
    return dict(
        role="投手", category="架空球団用", nationality="日本", roster_origin="domestic",
        position="中継ぎ", npb_years=4, batting_throwing="左投右打", seed=1, starter_aptitude="◎",
        reliever_aptitude="◎", closer_aptitude="△", age=23, entry_route="高卒", player_class="一軍控え級",
        archetype="速球", name="甲野", team_seed=503, roster_index=1, roster_group="domestic",
        roster_year=2026, uniform_number="22", abilities={"コントロール":60},
        breaking_balls=[{"kind":"breaking","movement":4}], special_abilities=["緩急○","逃げ球"],
    ) | kw


def randoms(*draws):
    return lambda *_: SimpleNamespace(random=iter(draws).__next__, choices=lambda *a, **k: [0])


ROWS=[dict(name=n,kind="blue",target_role="投手",group=f"u{i}")
      for i,n in enumerate(("球持ち○","牽制○","打球反応○","キレ○","緩急○","逃げ球"))]


def sharp_adjust(p,g=0):
    sharp.adjust([p],ROWS,make_sub_rng=randoms(g),pitch_movement=lambda q:q["movement"])


@pytest.mark.parametrize("peak,roll,replaces",[(3,0,False),(4,.85,True),(4,.86,False),(5,.94,True),(5,.95,False)])
def test_sharp_replaces_only_equal_blue_and_requires_primary_strength(peak,roll,replaces):
    p=card(breaking_balls=[{"kind":"breaking","movement":peak},
                           {"kind":"breaking","is_second_pitch":True,"movement":6}])
    expected=deepcopy(p)
    if replaces:expected["special_abilities"][0]="キレ○"
    sharp_adjust(p,roll)
    assert p==expected


@pytest.mark.parametrize("extra",[
    {"position":"先発"},{"npb_years":3},{"npb_years":8},{"batting_throwing":"右投左打"},
    {"nationality":"米国"},{"category":"ドラフト候補用"},{"roster_origin":"foreign_import"},
    {"special_abilities":["緩急○","キレ×"]},{"special_abilities":["緩急○","抜け球"]},
    {"special_abilities":["緩急○","キレ○"]},{"special_abilities":["逃げ球"]},
])
def test_sharp_protects_conflicts_and_scope(extra):
    p=card(**extra);old=deepcopy(p);sharp_adjust(p);assert p==old
