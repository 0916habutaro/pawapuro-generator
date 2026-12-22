"""Team-mode foreign allocation from the audited 2024–26 card snapshots.

Keep the old draws as a minority prior, and preserve a natural roster whenever
possible. Counts here describe game cards, not league registration limits.
"""
from collections import Counter
import csv
from functools import lru_cache
from math import comb
from pathlib import Path

REFERENCE = Path(__file__).resolve().parents[1] / "data/reference/real_foreign_roster_2024_2026.csv"
COUNT_REFERENCE_RATE = .85
ROLE_REFERENCE_RATE = .80
# The individual-mode aptitude weights have 49 starter units out of 110.
NATURAL_STARTER_RATE = 49 / 110


@lru_cache(maxsize=1)
def reference_rows():
    with REFERENCE.open(encoding="utf-8", newline="") as f:
        return tuple((int(r["year"]), r["team"], int(r["pitchers"]), int(r["fielders"]),
                      int(r["starters"]), int(r["relievers"])) for r in csv.DictReader(f))


def choose_counts(seed, template, legacy, make_sub_rng):
    rng = make_sub_rng(seed, "team_foreign_count_reference_v1")
    if rng.random() >= COUNT_REFERENCE_RATE:
        return dict(legacy)
    rows = [r for r in reference_rows() if r[1] == template["team"]]
    if not rows:
        rows = list(reference_rows())
    exact = [r for r in rows if r[0] == int(template["season"])]
    row = exact[0] if exact else rng.choice(rows)
    return {"投手": row[2], "野手": row[3]}


def role_target(seed, pitcher_count, starters, make_sub_rng):
    """Monotone quantile transfer from independent role draws to a blended
    conditional distribution. Unchanged counts are retained, no hard quotas.
    """
    if not 0 <= starters <= pitcher_count:
        raise ValueError("invalid starter count")
    observed = Counter(r[4] for r in reference_rows() if r[2] == pitcher_count)
    if not observed:
        return starters
    n = pitcher_count
    natural = [comb(n,k) * NATURAL_STARTER_RATE**k * (1-NATURAL_STARTER_RATE)**(n-k) for k in range(n+1)]
    target = [(1-ROLE_REFERENCE_RATE)*prob + ROLE_REFERENCE_RATE*observed[k]/sum(observed.values())
              for k,prob in enumerate(natural)]
    rng = make_sub_rng(seed, "team_foreign_starter_mix_v1")
    quantile = sum(natural[:starters]) + natural[starters]*rng.random()
    cumulative = 0.
    for k,prob in enumerate(target):
        cumulative += prob
        if quantile < cumulative:
            return k
    return n
