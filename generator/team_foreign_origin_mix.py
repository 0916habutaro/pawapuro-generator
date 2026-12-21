"""Calibrate team-mode foreign origin labels within the North American pro route."""

NAMESPACE = "team_foreign_origin_mix_v1"
ROUTE = "north_america_pro"

# 2024–26年版の外国人215カードを参照。経路確認済みの2024–25年版の
# 北米プロ組（投手71・野手47）を中心にし、3年分の投手・野手別集計を確認。
# 配分は目安であり、少数の国・地域や未観測の国を一律に除外しない。
TARGET_WEIGHTS = {
    "投手": {
        "アメリカ": 46, "ドミニカ共和国": 23, "ベネズエラ": 15,
        "キューバ": 1, "メキシコ": 3, "韓国": 1, "台湾": 4, "パナマ": 7,
    },
    "野手": {
        "アメリカ": 35, "ドミニカ共和国": 39, "ベネズエラ": 11,
        "キューバ": 4, "メキシコ": 2, "韓国": 1, "台湾": 4, "コロンビア": 4,
    },
}


def adjust(players, *, base_weights, make_sub_rng, draw_identity):
    """Move only excess origin mass; update the entire identity or leave it intact."""
    base = dict(base_weights)
    changes = {}
    for role, weights in TARGET_WEIGHTS.items():
        receivers = [(nation, weight - base.get(nation, 0)) for nation, weight in weights.items()
                     if weight > base.get(nation, 0)]
        for nation, weight in base.items():
            excess = weight - weights.get(nation, 0)
            if excess > 0:
                changes[role, nation] = (excess / weight, receivers)
    # Keep both original and newly reserved names unavailable to avoid duplicates.
    names = {p["name"] for p in players}
    for player in players:
        if player.get("roster_origin") != "foreign_import" or player.get("foreign_route") != ROUTE:
            continue
        change = changes.get((player.get("role"), player.get("nationality")))
        if change is None:
            continue
        rate, receivers = change
        rng = make_sub_rng(player["seed"], NAMESPACE)
        if rng.random() >= rate:
            continue
        nations, weights = zip(*receivers, strict=True)
        origin = rng.choices(nations, weights=weights, k=1)[0]
        identity = draw_identity(rng, player["seed"], origin, names)
        if identity is not None and identity["name"] not in names:
            player.update(identity)
            names.add(identity["name"])
    adjust_role_origin(players, make_sub_rng=make_sub_rng, draw_identity=draw_identity)


# Long-run NPB appearances are a guardrail, not a quota. Only adjust the
# North American pro group; keep country-specific leagues and amateur routes.
SECONDARY_NAMESPACE = "team_foreign_origin_mix_role_fit_v1"
ROLE_ORIGIN_ADJUSTMENTS = {
    ("投手", "韓国"): (0.80, (("アメリカ", 1),)),
    ("野手", "台湾"): (0.80, (("アメリカ", 1), ("プエルトリコ", 1))),
}


def adjust_role_origin(players, *, make_sub_rng, draw_identity):
    names = {p["name"] for p in players}
    for player in players:
        if player.get("roster_origin") != "foreign_import" or player.get("foreign_route") != ROUTE:
            continue
        change = ROLE_ORIGIN_ADJUSTMENTS.get((player.get("role"), player.get("nationality")))
        if change is None:
            continue
        chance, destinations = change
        rng = make_sub_rng(player["seed"], SECONDARY_NAMESPACE)
        if rng.random() >= chance:
            continue
        origins, weights = zip(*destinations, strict=True)
        origin = rng.choices(origins, weights=weights, k=1)[0]
        identity = draw_identity(rng, player["seed"], origin, names)
        if identity is not None and identity["name"] not in names:
            player.update(identity)
            names.add(identity["name"])
