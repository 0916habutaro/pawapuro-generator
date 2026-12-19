from copy import deepcopy
from types import SimpleNamespace

import pytest
from generator import team_young_left_relief_career as career
from generator import team_mid_right_starter_slump as slump
from generator import team_veteran_right_reliever_nobi as nobi


def rng(value=0):
    return lambda *_: SimpleNamespace(random=lambda: value, choices=lambda *a, **k: [0])


def pitch(**overrides):
    return {
        "role": "投手", "category": "架空球団用", "roster_origin": "domestic", "nationality": "日本",
        "position": "中継ぎ", "batting_throwing": "左投右打", "seed": 13, "npb_years": 2, "age": 24,
        "entry_route": "大卒", "player_class": "一軍控え級", "special_abilities": [],
        "abilities": {"球速": 154, "コントロール": 49, "ranked_specials": {"ノビ": "ノビC"}},
        "breaking_balls": [{"name": "カーブ"}],
        **overrides,
    }


def group():
    return [pitch(age=26, entry_route="社会人"), pitch(seed=17, npb_years=3, position="抑え"),
            *[pitch(seed=20+i, batting_throwing="右投右打", position="先発") for i in range(4)]]


def career_adjust(p, roll=0):
    return career.adjust(p, 15, make_sub_rng=rng(roll),
                         routes_for=lambda age, y, tier: [("高卒", 1), ("大卒", 1)] if (age,y)==(26, 4) else [],
                         roster_context=lambda c: {"npb_years": c["pro_years"],
                                                   "npb_first_entry_year": 2027-c["pro_years"]},
                         link_birthday=lambda p: p.update(birth_day=22))


def test_young_relief_assigns_legal_career_without_changing_pitches_or_role():
    p = group()
    expected = deepcopy(p)
    expected[0].update(entry_route="大卒", npb_years=4, pro_years=4, pro_entry_age=23,
                       npb_first_entry_year=2023, birth_day=22)
    assert career_adjust(p)
    assert p == expected
    assert not career_adjust(p)  # the remaining left arm does not disappear


@pytest.mark.parametrize("case", ("floor", "cap", "thick_middle", "third_year", "closer", "gate"))
def test_young_relief_guards(case):
    p=group()
    x=0
    if case=="floor":p.pop()
    elif case=="cap":
        p.extend(pitch(seed=30+i,npb_years=4,position="先発") for i in range(9))
    elif case=="thick_middle":
        p.extend([pitch(seed=70,npb_years=4), pitch(seed=71,npb_years=6)])
    elif case=="third_year":p[0]["npb_years"]=3
    elif case=="closer":p[0]["position"]="抑え"
    else:x=0.88
    old=deepcopy(p)
    assert not career_adjust(p,x)
    assert p==old


ROWS=[{"name":n,"kind":"red"} for n in ("乱調","負け運","四球","スロースターター")]


def slump_adjust(p,value=0):
    slump.adjust([p],ROWS,make_sub_rng=rng(value),special_count_bounds=lambda *_:(0,4),
                 is_countable_special=lambda _:True,ability_numeric_value=lambda a,k:a.get(k))


@pytest.mark.parametrize("control,roll,add", [
    (49,.24,True),(49,.25,False),(50,.18,False),(59,.17,True),
    (60,.12,False),(69,.11,True),(70,0,False),
])
def test_slump_is_local_and_idempotent(control,roll,add):
    p=pitch(position="先発",npb_years=8,batting_throwing="右投右打",
            abilities={"コントロール":control},special_abilities=["負け運"])
    old=deepcopy(p)
    slump_adjust(p,roll)
    slump_adjust(p,roll)
    if add:old["special_abilities"].append("乱調")
    assert p==old


@pytest.mark.parametrize("names", [("投手調子安定",),("スロースターター",),("負け運","四球"),("a","b","c","d")])
def test_slump_protects_conflicts_and_caps(names):
    p=pitch(position="先発",npb_years=8,batting_throwing="右投右打",special_abilities=list(names))
    q=deepcopy(p)
    slump_adjust(p)
    assert p==q


@pytest.mark.parametrize("speed,roll,change", [(153,.34,True),(153,.35,False),(154,.54,True),(156,.55,False),(157,0,False),(None,0,False)])
def test_nobi_changes_only_c_boundary(speed,roll,change):
    p=pitch(npb_years=11,batting_throwing="右投左打")
    p["abilities"]["球速"]=speed
    q=deepcopy(p)
    if change:q["abilities"]["ranked_specials"]["ノビ"]="ノビD"
    nobi.adjust([p],make_sub_rng=rng(roll),ability_numeric_value=lambda a,k:a.get(k))
    assert p==q


@pytest.mark.parametrize("extra", [
    {"role":"野手"},{"npb_years":10},{"npb_years":16},{"position":"先発"},{"batting_throwing":"左投左打"},
    {"nationality":"米国"},{"roster_origin":"foreign_import"},{"category":"ドラフト候補用"},
    {"abilities":{"球速":154,"ranked_specials":{"ノビ":"ノビB"}}},
])
def test_nobi_does_not_touch_excluded_groups(extra):
    p=pitch(**({"npb_years":11,"batting_throwing":"右投左打"}|extra))
    q=deepcopy(p)
    nobi.adjust([p],make_sub_rng=rng(),ability_numeric_value=lambda a,k:a.get(k))
    assert p==q
