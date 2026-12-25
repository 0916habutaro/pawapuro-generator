"""The 4–7 year relief fit preserves cards and chooses appropriate skills."""
import copy

import pytest
import app
from generator import team_blue_mid_relief_fit as fit
from generator.team_analysis import special_color


class Draw:
    def random(self):
        return 0.0

    def choices(self, values, weights):
        return [values[max(range(len(values)), key=lambda i: weights[i])]]


@pytest.fixture(scope="module")
def master():
    return app.load_master_data()


def card(*, years=5, pos="中継ぎ", foreign=False, hand="右", names=(), speed=151, ct=46,
         sta=45, pitch_names=("スライダー","カーブ"), movement=(3,3), weak=None):
    return {
        "seed": 42, "name": "test", "role": "投手", "position": pos,
        "category": "助っ人外国人用" if foreign else "架空球団用",
        "roster_origin": "foreign_import" if foreign else "domestic",
        "nationality": "アメリカ" if foreign else "日本", "npb_years": years,
        "pro_years": years, "age": 27, "uniform_number": "18",
        "player_class": "一軍主力級", "batting_throwing": hand+"投右打",
        "sub_positions": [], "weakness_profile": weak,
        "reliever_aptitude": "◎", "starter_aptitude":"○", "closer_aptitude":"○",
        "special_abilities": list(names),
        "abilities": {"球速": speed, "コントロール": app.ability(ct),
                      "スタミナ": app.ability(sta), "ranked_specials": {"回復": "回復C"}},
        "breaking_balls": [{"name": name, "kind": "breaking", "movement": n, "is_second_pitch": False}
                           for name,n in zip(pitch_names,movement)],
    }


def apply(players, master):
    fit.adjust(players, master.abilities, make_sub_rng=lambda *_: Draw(),
               ability_numeric_value=app.ability_numeric_value, pitch_movement=app.pitch_movement,
               special_count_bounds=app.special_count_bounds, is_countable_special=app.is_countable_special,
               is_special_allowed_for_player=app.is_special_allowed_for_player,
               special_rivals=app.fictional_special_rivals, conflicts=app.FICTIONAL_SPECIAL_CONFLICTS,
               aptitude_keys=app.PITCHER_APTITUDE_KEYS)


@pytest.mark.parametrize("years", [4,5,6,7])
def test_right_relief_fitting_one_only(master, years):
    p=card(years=years,names=["球速安定","四球","速球中心"])
    b=copy.deepcopy(p)
    apply([p],master)
    assert set(p["special_abilities"])-set(b["special_abilities"]) <= {"牽制○","緊急登板○"}
    assert len(p["special_abilities"])==len(b["special_abilities"])+1
    assert p["special_abilities"][:len(b["special_abilities"])]==b["special_abilities"]
    assert {k:v for k,v in p.items() if k!="special_abilities"}=={
        k:v for k,v in b.items() if k!="special_abilities"}


def test_left_release(master):
    p=card(hand="左",names=["球速安定"])
    apply([p],master)
    assert p["special_abilities"]==["球速安定","リリース○"]


def test_ground_ball_pitch_profile(master):
    p=card(hand="左",speed=146,ct=46,sta=44,pitch_names=("フォーク","カーブ"),
           movement=(4,2),names=["球速安定"])
    apply([p],master)
    assert p["special_abilities"]==["球速安定","ゴロピッチャー"]


def test_flyball_conflict_and_non_sinker(master):
    p=card(hand="左",speed=146,ct=46,sta=44,pitch_names=("フォーク","カーブ"),
           movement=(4,2),names=["フライボールピッチャー"])
    q=card(hand="左",speed=146,ct=46,sta=44)
    b=copy.deepcopy([p,q])
    apply([p,q],master)
    assert [p,q]==b


@pytest.mark.parametrize("kwargs", [{"years":3},{"years":8},{"pos":"先発"},{"foreign":True}])
def test_outside_scope(master, kwargs):
    p=card(**kwargs)
    b=copy.deepcopy(p)
    apply([p],master)
    assert p==b


def test_high_count_untouched(master):
    p=card(names=["リリース○","牽制○","球持ち○","内角攻め","緩急○"])
    b=copy.deepcopy(p)
    apply([p],master)
    assert p==b


def test_emergency_slot_reused_from_starter(master):
    p=card(names=["球速安定","牽制○"])
    donor=card(years=15,pos="先発",sta=71,
               names=["緊急登板○","牽制○","キレ○","リリース○","逃げ球"])
    donor["reliever_aptitude"]="○"
    donor["seed"]=43
    a,b=copy.deepcopy(p),copy.deepcopy(donor)
    apply([p,donor],master)
    assert p["special_abilities"]==a["special_abilities"]+["緊急登板○"]
    assert donor["special_abilities"]==[n for n in b["special_abilities"] if n!="緊急登板○"]
    for current,old in [(p,a),(donor,b)]:
        assert {k:v for k,v in current.items() if k!="special_abilities"}=={
            k:v for k,v in old.items() if k!="special_abilities"}


def test_flexible_starter_keeps_emergency(master):
    p=card(names=["球速安定","牽制○"])
    donor=card(years=15,pos="先発",sta=71,
               names=["緊急登板○","牽制○","キレ○","リリース○","逃げ球"])
    before=copy.deepcopy(donor)
    apply([p,donor],master)
    assert donor==before


def test_relief_high_tail_concentration_guard(master):
    p=card(names=["球速安定","キレ○","球持ち○","内角攻め"])
    high=card(years=2,names=["球速安定","キレ○","球持ち○","内角攻め","逃げ球"])
    other=card(years=10,names=list(high["special_abilities"]))
    b=copy.deepcopy([p,high,other])
    apply([p,high,other],master)
    assert [p,high,other]==b


def test_weak_young_emergency_slot_reused(master):
    p=card(names=["球速安定","牽制○"])
    donor=card(years=2,ct=34,sta=45,
               names=["緊急登板○","牽制○","キレ○","リリース○","逃げ球"])
    donor["player_class"]="一軍控え級"
    donor["seed"]=43
    apply([p,donor],master)
    assert "緊急登板○" in p["special_abilities"]
    assert "緊急登板○" not in donor["special_abilities"]


def test_qualified_young_emergency_kept(master):
    p=card(names=["球速安定","牽制○"])
    donor=card(years=2,ct=53,sta=46,
               names=["緊急登板○","牽制○","キレ○","リリース○","逃げ球"])
    before=copy.deepcopy(donor)
    apply([p,donor],master)
    assert donor==before
