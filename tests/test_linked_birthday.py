"""誕生月と入団年齢（早生まれ）、球団生成の年齢の実在データ（年齢・年数・入団経路の偏り_2026-12-17.md の1・2）。"""
from collections import Counter

import app
from generator import team as team_lib


def early(month: int) -> bool:
    return month in app.EARLY_BIRTH_MONTHS


def test_young_entry_age_is_early_born():
    for route, young, usual in (("高卒", 18, 19), ("大卒", 22, 23)):
        young_months = [app.linked_birthday(seed, route, young)[0] for seed in range(2000)]
        usual_months = [app.linked_birthday(seed, route, usual)[0] for seed in range(2000)]
        # 実在は高卒18歳の99%、大卒22歳の95%が早生まれ
        assert sum(map(early, young_months)) / 2000 > 0.9
        assert sum(map(early, usual_months)) / 2000 < 0.03


def test_birthday_is_valid_and_reproducible():
    for seed in range(3000):
        month, day = app.linked_birthday(seed, "社会人", 25)
        assert 1 <= month <= 12
        assert 1 <= day <= {2: 29, 4: 30, 6: 30, 9: 30, 11: 30}.get(month, 31)
        assert (month, day) == app.linked_birthday(seed, "社会人", 25)


def test_unknown_route_uses_real_month_shares():
    months = Counter(app.linked_birthday(seed, "その他", 22)[0] for seed in range(20000))
    # 実在は4〜9月が各10%前後、2〜3月が5%前後
    assert months[6] > months[2] * 1.5


def test_fictional_player_birth_month_follows_entry_age():
    master = app.load_master_data()
    pairs = []
    for seed in range(300):
        player = app.generate_player("投手", "架空球団用", master, seed=seed)
        if player["nationality"] == "日本" and player["entry_route"] == "高卒":
            pairs.append((player["pro_entry_age"] == 18, early(player["birth_month"])))
    assert len(pairs) > 50
    # 実在は高卒の早生まれと18歳入団が99%以上一致する
    assert sum(young == born_early for young, born_early in pairs) / len(pairs) > 0.97


def test_team_age_band_reference_uses_sixty_teams():
    for band, _low, _high in team_lib.AGE_BANDS:
        assert len(team_lib.real_composition_values(band)) == 60
    weights = dict(app.TEAM_ROSTER_AGE_WEIGHTS)
    assert [age for age, _ in app.TEAM_ROSTER_AGE_WEIGHTS] == [age for age, _ in app.FICTIONAL_ROSTER_AGE_WEIGHTS]
    # 実在は29歳から30歳にかけてなだらかに減る
    assert weights[28] > weights[29] > weights[30] > weights[31]
