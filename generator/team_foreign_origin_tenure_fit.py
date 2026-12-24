"""Calibrate the relation between NPB arrival tenure and foreign origin.

The recent sample has disproportionately many US newcomers and established
Cuban fielders. Keep the earlier overall origin fit, all player abilities and
roster slots. Exchange complete identity/route bundles where possible, then
make modest isolated corrections; do not impose a nationality quota.
"""

SALT = "team_foreign_origin_tenure_fit_v1"
US, CUBA, PANAMA = "アメリカ", "キューバ", "パナマ"
MEXICO, KOREA, PUERTO_RICO, COLOMBIA = "メキシコ", "韓国", "プエルトリコ", "コロンビア"
NORTH, CUBA_ROUTE = "north_america_pro", "cuba_domestic"
IDENTITY = ("name", "nationality", "actual_nationality", "nationality_code",
            "name_group_id", "name_group_name", "skin_color",
            "name_generation_fallback", "birthplace")
BUNDLE = (*IDENTITY, "foreign_route")


def first_year(p):
    return p.get("npb_years") == 1 and not p.get("is_returnee")


def adjust(players, *, make_sub_rng, draw_identity, include_additions=True):
    names = {p["name"] for p in players}
    eligible = [p for p in players if p.get("roster_origin") == "foreign_import"
                and isinstance(p.get("npb_years"), int) and p["npb_years"] >= 1
                and all(k in p for k in BUNDLE)]
    used = set()

    def rng(p, key):
        return make_sub_rng(p["seed"], SALT + ":" + key)

    def switch(p, origin, route, key, chance):
        if rng(p, key).random() >= chance:
            return False
        identity = draw_identity(rng(p, key + ":identity"), p["seed"], origin, names)
        # Commit atomically only when the whole new identity is valid.
        if (not identity or not all(k in identity for k in IDENTITY)
                or identity["nationality"] != origin or identity["name"] in names
                or not identity["actual_nationality"] or not identity["birthplace"]):
            return False
        p.update({k: identity[k] for k in IDENTITY}, foreign_route=route)
        names.add(identity["name"])
        used.add(p["seed"])
        return True

    def pair(role, newcomer_origin, routes, experienced_origin, experienced_route, key):
        newcomers = [p for p in eligible if p["role"] == role and first_year(p)
                     and p["nationality"] == newcomer_origin and p["foreign_route"] in routes
                     and p["seed"] not in used]
        veterans = [p for p in eligible if p["role"] == role and not first_year(p)
                    and p["nationality"] == experienced_origin
                    and p["foreign_route"] == experienced_route and p["seed"] not in used]
        # Never use the shared generator RNG or reorder the actual roster.
        for p in newcomers:
            possible = [q for q in veterans if q["seed"] not in used and abs(p["age"] - q["age"]) <= 8]
            if not possible:
                continue
            q = min(possible, key=lambda q: (abs(p["age"] - q["age"]), q["seed"]))
            if rng(p, key).random() >= .85:
                continue
            left, right = ({k: row[k] for k in BUNDLE} for row in (p, q))
            p.update(right)
            q.update(left)
            used.update((p["seed"], q["seed"]))

    # Same-role, same-team exchange first: nationality and route counts remain
    # exactly unchanged. Cuban pitcher veterans already match the reference,
    # so do not increase them through such a swap.
    pair("野手", CUBA, (CUBA_ROUTE, NORTH), US, NORTH, "fielder_pair")
    # Panama is slightly overrepresented among newcomers and underrepresented
    # among experienced pitchers. This swap stays within the same pro route.
    pair("投手", PANAMA, (NORTH,), US, NORTH, "panama_pair")

    for p in eligible:
        if p["seed"] in used:
            continue
        nation, route, role = p["nationality"], p["foreign_route"], p["role"]
        if first_year(p):
            if nation == CUBA and route in (CUBA_ROUTE, NORTH):
                # Preserve a non-zero Cuban newcomer probability and exclude
                # very young/in-development cases from an overseas-pro transfer.
                if p["age"] >= 24 and p.get("player_class") != "育成素材型":
                    switch(p, US, NORTH, "cuba_newcomer", .68 if role == "投手" else .65)
        elif role == "野手" and nation == US and route == NORTH and p["age"] >= 27:
            # Established Cuban hitters are underrepresented. Use a limited,
            # coherent Cuban-domestic route identity rather than changing years.
            if p.get("player_class") in ("大物実績者", "主力期待級", "レギュラー競争級"):
                switch(p, CUBA, CUBA_ROUTE, "cuba_experienced", .12)

    if not include_additions:
        return

    # Second, reduce overrepresented newcomer origins without adding to the
    # already excessive experienced US share. Keep the initial pro-league
    # route when changing the country of players who played there.
    pair("投手", MEXICO, (NORTH,), US, NORTH, "mexico_pair")
    for p in eligible:
        if p["seed"] in used or p["age"] < 24 or p.get("player_class") == "育成素材型":
            continue
        nation, route, role = p["nationality"], p["foreign_route"], p["role"]
        if first_year(p):
            if nation == MEXICO and route in (NORTH, "other_foreign_pro"):
                switch(p, US, route, "mexico_newcomer", .74)
            elif nation == KOREA and route in (NORTH, "korea_pro", "other_foreign_pro"):
                # Korea's professional league also employs US players. A
                # US-born player can arrive from KBO; nationality != route.
                switch(p, US, route, "korea_newcomer", .70)
        elif nation == US and route == NORTH and p["age"] >= 26:
            draw = rng(p, "experienced_origin").random()
            if role == "投手":
                if draw < .045:
                    switch(p, PANAMA, NORTH, "panama_experienced", 1.0)
                elif draw < .070:
                    switch(p, MEXICO, NORTH, "mexico_experienced", 1.0)
            elif role == "野手":
                # Experienced Puerto Rican/Colombian fielders are deficient.
                # Prioritize the former without expanding either to a quota.
                if draw < .14:
                    switch(p, PUERTO_RICO, NORTH, "puerto_rico_experienced", 1.0)
                elif draw < .20:
                    switch(p, COLOMBIA, NORTH, "colombia_experienced", 1.0)
