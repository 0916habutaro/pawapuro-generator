"""Normal team-mode calibration using the defense values the game can express.

The original detail tables include positions weaker than floor(0.7*fielding).
Those are reference-only and must not be converted to playable △ positions.
Only the game's existing ◎ / ○ / △ marks are generated here.
"""
C, B1, B2, B3, SS, OF = "捕手", "一塁手", "二塁手", "三塁手", "遊撃手", "外野手"
POSITIONS = (C, B1, B2, B3, SS, OF)
STRENGTH = {"△":1, "○":2, "◎":3}
# 2024–26 detail-table combinations after excluding slots weaker than △.
# Small foreign samples are guideposts, not quotas.
FOREIGN_COMBOS = {
    SS: ((B2,), (B2,), (B2,B3), (B2,B3), (B2,B3),
         (B1,B2,B3,OF), (B1,B2,B3,OF), (B1,B2,B3,OF)),
    B1: ((), (), (), (), (), (), (B3,), (OF,), (B3,OF), (B2,B3,SS,OF)),
}
FOREIGN_GATE = {SS:.80,B1:.52}


def adjust(players, *, make_sub_rng, ability_numeric_value, special_constraint_violations):
    for p in players:
        origin = p.get("roster_origin")
        if p.get("role") != "野手" or origin not in ("domestic", "foreign_import"):
            continue
        main = p.get("position")
        if main not in POSITIONS:
            continue
        rng = make_sub_rng(p["seed"], "team_sub_position_fit_game_marks_v1")
        original = p.get("sub_positions", [])
        subs = {s["position"]:s["aptitude"] for s in original}
        left = str(p.get("batting_throwing","")).startswith("左投")
        a = p.get("abilities", {})
        speed, field = (ability_numeric_value(a,k) or 0 for k in ("走力","守備力"))
        age = p.get("age") or 0

        def add(pos, mark="△"):
            if pos != main and pos != C and pos not in subs and (not left or pos in (B1,OF)):
                subs[pos] = mark

        def remove_weakest():
            choices = [x for x in subs if x != C]
            if choices:
                # Retain established positions where possible; among equal
                # marks preserve the common corner/outfield backup roles.
                weakest = min(choices, key=lambda x:(STRENGTH[subs[x]], x in (B1,OF)))
                subs.pop(weakest)

        def apply_combo(combo):
            # Do not introduce a catcher rank or remove an existing one.
            updated = {C:subs[C]} if C in subs else {}
            for x in combo:
                if x == main or x == C or (left and x not in (B1,OF)):
                    continue
                if x in subs:
                    updated[x] = subs[x]
                elif main == SS and x in (B1,OF):
                    updated[x] = "◎" if field >= 40 and rng.random() < .5 else "○"
                else:
                    updated[x] = "○" if rng.random() < .45 else "△"
            subs.clear()
            subs.update(updated)

        if origin == "domestic":
            if main == C and len(subs) == 1:
                only, mark = next(iter(subs.items()))
                clear = {"△":.70,"○":.58,"◎":.48}[mark]
                if only in (B2,B3,SS): clear = min(.85,clear+.10)
                r = rng.random()
                if r < clear:
                    subs.clear()
                elif not left and age >= 21 and speed >= 45 and field >= 35 and r > .96:
                    for x in rng.choice(((B1,B3,OF),(B1,B2,OF))):
                        add(x)
            elif main == C and len(subs) == 2:
                r = rng.random()
                if r < .10:
                    subs.clear()
                elif r < .32:
                    remove_weakest()
                elif r > .96 and not left and age >= 22 and speed >= 48 and field >= 38:
                    add(B1 if B1 not in subs else OF if OF not in subs else B3)
            elif main == OF and len(subs) in (1,2) and C not in subs:
                r = rng.random()
                if len(subs) == 1:
                    only, mark = next(iter(subs.items()))
                    clear = {"△":.61,"○":.50,"◎":.43}[mark]
                    if only in (B2,SS): clear = min(.85,clear+.15)
                    if only == B3: clear = min(.85,clear+.05)
                    if r < clear:
                        subs.clear()
                    elif r > .90 and not left and age >= 21 and speed >= 60 and field >= 42:
                        for x in rng.choice(((B2,B3,SS),(B1,B2,B3,SS))):
                            add(x)
                elif r < .12:
                    subs.clear()
                elif r < .60:
                    remove_weakest()
                elif r > .87 and not left and age >= 21 and speed >= 60 and field >= 42:
                    for x in (B2,B3,SS):
                        add(x)
            elif main == B1 and not left and B2 not in subs and C not in subs:
                # Feasible real second-base share is 32.8%, not the raw
                # 43.3% including positions below △. A small lift only.
                if (B3 in subs or SS in subs) and speed >= 48 and field >= 35 and rng.random() < .14:
                    add(B2)
            # Do not give nominal catcher experience to third basemen: the
            # raw real catcher slots were almost all weaker than △.
        else:
            if main in FOREIGN_COMBOS and rng.random() < FOREIGN_GATE[main]:
                combo = rng.choice(FOREIGN_COMBOS[main])
                if main == B1 and SS in combo and (speed < 48 or field < 33):
                    combo = (B3,OF)
                apply_combo(combo)
            elif main == B2 and not left and len(subs) >= 2 and speed >= 50 and field >= 35 and rng.random() < .50:
                for x in (B3,SS,OF):
                    add(x)
            # No new 3+ corner/OF pattern where the real additional slots
            # were all below △. Foreign shortstop and suitable first/second
            # base utility players can now exceed the previous two-slot cap.

        result = [{"position":x,"aptitude":v} for x,v in subs.items()]
        if result != original and not special_constraint_violations(p | {"sub_positions": result}):
            p["sub_positions"] = result
