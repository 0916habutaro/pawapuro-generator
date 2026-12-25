from scripts.weighted_special_count import comparable_generated_counts, generated_counts, rank_counts, weighted_counts
import pytest


def test_all_ranks_and_fullwidth():
    assert rank_counts(["ノビＡ", "クイックB", "回復Ｃ", "対左打者D",
                        "対ピンチＥ", "ケガしにくさF", "打たれ強さG"]) == (2.5, 2.5)


def test_unrecorded_neutral_and_duplicate():
    assert rank_counts([]) == (0., 0.)
    assert rank_counts(["回復D", "回復Ｄ", "ノビB", "ノビＢ"]) == (1., 0.)
    with pytest.raises(ValueError):
        rank_counts(["回復C", "回復D"])


def test_generated_split_and_exclusions():
    p = {"special_abilities": ["キレ○", "四球", "速球中心", "投球位置左", "巨人キラー"],
         "abilities": {"ranked_specials": {"ノビ": "ノビC", "回復": "回復Ｅ", "対ピンチ": "対ピンチA"}}}
    assert generated_counts(p) == weighted_counts(1, 1, ["ノビC", "回復E", "対ピンチA"])
    assert generated_counts(p)["weighted_blue"] == 2.5
    assert generated_counts(p)["weighted_red"] == 1.5


def test_generated_archive_preserves_half_counts(tmp_path):
    import json
    from scripts.audit_weighted_special_count import generated
    p = {"name": "試験選手", "role": "投手", "position": "先発",
         "roster_origin": "domestic", "npb_years": 1, "age": 19,
         "special_abilities": ["四球"], "abilities": {"ranked_specials": {"ノビ": "ノビC", "回復": "回復E"}}}
    path = tmp_path / "teams.jsonl"
    path.write_text(json.dumps({"team": 1, "players": [p]}) + "\n", encoding="utf-8")
    result = generated(path)
    assert result.iloc[0]["weighted_blue"] == .5
    assert result.iloc[0]["weighted_red"] == 1.5

def test_pitcher_throwing_rank_is_counted_but_not_compared():
    p = {"role": "投手", "special_abilities": ["四球"],
         "abilities": {"ranked_specials": {"送球": "送球E", "ノビ": "ノビC"}}}
    assert generated_counts(p)["weighted_red"] == 1.5
    count = comparable_generated_counts(p)
    assert count["weighted_red"] == 1
    assert count["full_weighted_red"] == 1.5
    assert count["unobserved_red"] == .5
    p["role"] = "野手"
    assert comparable_generated_counts(p)["weighted_red"] == 1.5
