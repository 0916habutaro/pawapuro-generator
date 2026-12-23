"""Draft-only allocation and residual fit against 2024–26 NPB rookie cards.

The draft pool is not the signed roster. Keep rare routes and positions possible,
and use observed distributions as soft targets rather than quotas.
"""
SOURCE_WEIGHTS = {
    "投手": [("高校生", 27), ("大学生", 44), ("社会人", 20), ("独立・クラブ", 8), ("その他", 1)],
}
STARTER_SHARE = {"高校生": .70, "大学生": .60, "社会人": .44, "独立・クラブ": .36, "その他": .49}
FIELDER_POSITIONS = {
    "高校生": [("捕手",25),("一塁手",7),("二塁手",2),("三塁手",10),("遊撃手",35),("外野手",21)],
    "大学生": [("捕手",8),("一塁手",12),("二塁手",7),("三塁手",10),("遊撃手",25),("外野手",38)],
    "社会人": [("捕手",11),("一塁手",6),("二塁手",8),("三塁手",14),("遊撃手",34),("外野手",27)],
    "独立・クラブ": [("捕手",20),("一塁手",6),("二塁手",6),("三塁手",19),("遊撃手",32),("外野手",17)],
}
SALT = "draft_rookie_fit_v1"


def aptitude_weights(patterns, source):
    target = STARTER_SHARE.get(source, .49)
    total = sum(w for _,w in patterns)
    starts = sum(w for p,w in patterns if p["starter_aptitude"]=="◎" and p["closer_aptitude"]!="◎")
    return [(p, w * (target * total / starts if p["starter_aptitude"]=="◎" and p["closer_aptitude"]!="◎"
                      else (1-target) * total / (total-starts))) for p,w in patterns]


def pitcher_values(player, speed, control, stamina, rng):
    route = player.get("entry_route")
    weak = player.get("weakness_profile")
    pos = player.get("position")
    cls = player.get("player_class")
    if cls == "育成候補":
        return speed, control, stamina
    right = str(player.get("batting_throwing","")).startswith("右投")
    if pos == "先発" and right and rng.random() < .82:
        speed = min(161, speed + rng.randint(1,2))
    elif not right and rng.random() < .70:
        speed = max(142, speed - rng.randint(1,2))
    if route == "高卒" and pos == "先発" and stamina >= 38 and rng.random() < .90:
        stamina -= rng.randint(3,5)
    if weak != "低制球" and 52 <= control <= 59 and rng.random() < (.50 if route=="高卒" else .65):
        control += rng.randint(2,4)
    if cls in ("超上位候補","上位候補") and pos == "先発" and route != "高卒" and weak != "スタミナ不足" and stamina <= 62:
        if rng.random() < .55:
            stamina = min(68, stamina + rng.randint(2,3))
    return speed, control, stamina


def fielder_values(player, abilities, ability, rng):
    route=player.get("entry_route")
    weak=player.get("weakness_profile")
    pos=player.get("position")
    cls=player.get("player_class")
    if cls=="育成候補":
        return
    def change(key, rule):
        v=abilities[key]["value"]
        abilities[key]=ability(rule(v))
    if route=="高卒":
        if weak!="低パワー" and player.get("archetype")!="長打" and rng.random()<.70:
            change("パワー",lambda v:max(15,v-rng.randint(2,4)))
        if abilities["守備力"]["value"]<26:
            # A poor fielder remains poor, but single digits are not typical of
            # a signed-roster prospect. Preserve some genuinely weak cards.
            v=abilities["守備力"]["value"]
            if rng.random()<(.68 if weak=="低守備" else .94):
                abilities["守備力"]=ability(max(v+3,rng.randint(26,30)))
        elif abilities["守備力"]["value"]>=43 and rng.random()<.72:
            change("守備力",lambda v:v-rng.randint(2,5))
    if route in ("高卒","社会人") and abilities["捕球"]["value"]>=35 and rng.random()<.85:
        change("捕球",lambda v:v-rng.randint(2,4))
    elif pos=="遊撃手" and abilities["捕球"]["value"]>=45 and rng.random()<.55:
        change("捕球",lambda v:v-rng.randint(2,3))
    if abilities["肩力"]["value"]>=88 and rng.random()<.85:
        change("肩力",lambda v:min(90,v-rng.randint(3,6)))
    if pos=="捕手" and abilities["パワー"]["value"]>=44 and weak!="低パワー" and rng.random()<.70:
        change("パワー",lambda v:v-rng.randint(2,5))


def high_school_position_values(player, abilities, ability, rng):
    """Refine the signed high-school fielder distributions after slot allocation.

    Recent rookie cards and the five-year sensitivity both suggest that the
    catcher/shortstop running deficit is positional, not a route-wide deficit.
    Keep the tails possible and do not overwrite a selected weakness.
    """
    if player.get("entry_route") != "高卒" or player.get("player_class") == "育成候補":
        return
    pos = player.get("position")
    weak = player.get("weakness_profile")
    def shift(key, low, high, chance, delta, floor=1, ceiling=100):
        v = abilities[key]["value"]
        if low <= v <= high and rng.random() < chance:
            abilities[key] = ability(max(floor, min(ceiling, v + rng.randint(*delta))))
    if pos == "捕手":
        if weak != "低走力":
            shift("走力", 25, 65, .90, (4, 6))
        shift("肩力", 78, 100, .72, (-4, -2))
    elif pos == "遊撃手":
        if weak != "低走力":
            shift("走力", 40, 72, .86, (3, 5))
        shift("肩力", 72, 100, .72, (-4, -2))
        # The prior model's position-specific lower tail was too narrow.
        v = abilities["守備力"]["value"]
        if v <= 43:
            shift("守備力", 38, 43, .90, (-10, -2), floor=29)
        elif v <= 50:
            shift("守備力", 44, 50, .64, (-3, 0), floor=29)
        else:
            shift("守備力", 51, 100, .80, (-4, -2), floor=29)
        shift("捕球", 39, 100, .80, (-4, -2))
    elif pos == "外野手":
        # Only trim the upper tail: the recent sample is just five cards.
        shift("守備力", 45, 100, .65, (-4, -2))


def rookie_position_batting(player, abilities, ability, rng):
    """Position-specific batting residuals, with a separate RNG stream."""
    if player.get("player_class") == "育成候補":
        return
    route, pos = player.get("entry_route"), player.get("position")
    weak, archetype = player.get("weakness_profile"), player.get("archetype")
    power = abilities["パワー"]["value"]
    if route == "高卒" and pos == "捕手":
        if weak != "低パワー" and archetype != "長打" and power >= 40 and rng.random() < .86:
            power = max(34, power - rng.randint(4, 7))
            abilities["パワー"] = ability(power)
        if weak != "低ミート" and 24 <= abilities["ミート"]["value"] <= 35 and rng.random() < .65:
            abilities["ミート"] = ability(abilities["ミート"]["value"] + rng.randint(1, 2))
        if archetype != "長打" and power < 55 and abilities["弾道"] == 4 and rng.random() < .85:
            abilities["弾道"] = 3
        if archetype != "長打" and power < 49 and abilities["弾道"] == 3 and rng.random() < .60:
            abilities["弾道"] = 2
    elif route == "大卒" and pos == "外野手":
        if weak != "低パワー" and power <= 64 and rng.random() < .90:
            power = min(70, power + rng.randint(4, 7))
            abilities["パワー"] = ability(power)
            if abilities["弾道"] == 1 and power > 29:
                abilities["弾道"] = 2
            if abilities["弾道"] == 2 and power >= 52 and rng.random() < .28:
                abilities["弾道"] = 3
        arm = abilities["肩力"]["value"]
        if weak != "送球不安" and 50 <= arm <= 75 and rng.random() < .78:
            abilities["肩力"] = ability(arm + rng.randint(2, 4))


def repertoire(player, balls, rng, *, master, allowed, make_ball, movement, weighted_choice, enforce):
    """Redistribute rather than add a fourth visible pitch."""
    balls=[dict(b) for b in balls]
    route=player.get("entry_route")
    cls=player.get("player_class")
    if cls=="育成候補":
        return balls
    def first():
        return [b for b in balls if b["kind"]=="breaking" and not b["is_second_pitch"]]
    def second():
        return [b for b in balls if b["kind"]=="breaking" and b["is_second_pitch"]]
    hand=player.get("batting_throwing","")
    # A few third pitches previously received an extra second fastball.
    while len(balls)>3:
        unpaired=[b for b in first() if b["direction_code"] not in {q["direction_code"] for q in second()}]
        if unpaired:
            drop=min(unpaired,key=movement)
        elif second():
            drop=min(second(),key=movement)
        else:
            break
        balls.remove(drop)
    peak=max(map(movement,first()),default=0)
    if route=="高卒" and peak==1 and first():
        # Retain weak supporting balls; establish one usable primary.
        b=max(first(),key=lambda q:master[q["name"]]["max_movement"])
        if master[b["name"]]["max_movement"]>=2:
            b["movement"]=b["level"]=2
    # Sinking split is direction 4, SFF direction 3. A direction-4→3 move
    # must not duplicate a primary; otherwise choose another same-direction
    # pitch or leave the original. Do not destroy a paired repertoire.
    for b in list(first()):
        if b["direction_code"] in {q["direction_code"] for q in second()}:
            continue
        dest=None
        if b["name"]=="ナックルカーブ" and rng.random()<.72:
            dest="カーブ"
        elif b["name"]=="シンキングスプリット" and "3" not in {q["direction_code"] for q in first()} and rng.random()<.70:
            dest="SFF"
        if dest and dest in allowed(master[dest]["direction_code"],hand):
            balls[balls.index(b)]=make_ball(dest,movement(b),False,1)
    prob={"高卒":.035,"大卒":.28,"社会人":.28,"独立・クラブ":.18}.get(route,.16)
    if len(balls)==3 and len(first())==3 and not second() and player.get("weakness_profile")!="球種不足" and rng.random()<prob:
        # Remove the weakest unpaired pitch, then add a legal same-direction
        # secondary to one of the retained primaries. Preserve the finisher.
        f=first(); weak=min(f,key=movement); retained=[b for b in f if b is not weak]
        choices=[]
        for b in retained:
            names=sorted(allowed(b["direction_code"],hand)-{b["name"]})
            names=[n for n in names if master[n]["second_pitch_allowed"] and master[n]["min_movement"]<=movement(b)]
            for n in names:
                w=master[n]["base_weight"]*(2.0 if n=="SFF" else .4 if n in ("ナックルカーブ","シンキングスプリット") else 1.0)
                choices.append(((b,n),w))
        if choices:
            base,name=weighted_choice(rng,choices)
            balls.remove(weak)
            balls.append(make_ball(name,min(movement(base),max(1,movement(weak))),True,2))
    # A strong prospect should have more convincing movement than a lower
    # candidate at the same route. Do not make the weak profile disappear.
    if route!="高卒" and player.get("weakness_profile") not in ("球種不足","変化量不足") and first():
        f=first(); total=sum(map(movement,f)); peak=max(map(movement,f))
        if cls in ("超上位候補","上位候補") and total<=7 and rng.random()<.65:
            eligible=[b for b in f if movement(b)<master[b["name"]]["max_movement"] and movement(b)<5]
            if eligible:
                b=max(eligible,key=movement);b["movement"]=b["level"]=movement(b)+1
        elif cls=="下位候補" and total>=7 and rng.random()<.62:
            eligible=[b for b in f if movement(b)>master[b["name"]]["min_movement"] and movement(b)<peak and all(q["direction_code"]!=b["direction_code"] for q in second())]
            if eligible:
                b=max(eligible,key=movement);b["movement"]=b["level"]=movement(b)-1
    enforce(balls)
    return balls


def specials(player, abilities, selected, rng, *, countable, bounds, set_special, allowed, group_of):
    """Prefer suitable holders and credible upper/lower candidate differences."""
    role=player["role"]; cls=player["player_class"]; route=player.get("entry_route")
    if cls=="育成候補":
        return selected
    selected=list(selected)
    lo,hi=bounds
    def count():return sum(countable(n) for n in selected)
    def v(key):return abilities[key]["value"]
    def add(n,p):
        if n not in selected and count()<hi and rng.random()<p:
            set_special(selected,n,True,group_of,False,allowed)
    def remove(n,p):
        if n in selected and count()>lo and rng.random()<p:
            selected.remove(n)
    if role=="投手":
        c=v("コントロール")
        # Red trait fits weak command; command/technique skills fit a different
        # archetype. Keep rare exceptions rather than prohibit them entirely.
        if c<=49:
            add("抜け球", .35 if c<=41 else .29)
        elif c>=53:
            remove("抜け球",.75)
        for n,threshold,p in (("リリース○",52,.48),("内角攻め",54,.55)):
            if c>=threshold:
                add(n,p if c>=60 else p*.70)
            elif c<43:
                remove(n,.80)
        if 40<=c<=55:
            add("球持ち○",.15)
        if cls in ("超上位候補","上位候補") and count()<4:
            for n,p in (("リリース○",.45 if c>=48 else .05),("内角攻め",.30 if c>=52 else 0),("球持ち○",.25)):
                if count()>=4:break
                add(n,p)
        elif cls=="下位候補" and count()>=3 and rng.random()<.36:
            # Do not discard ability-linked core traits just to hit a count.
            for n in ("勝ち運","球速安定","緩急○","球持ち○","リリース○"):
                if n in selected and count()>lo:
                    selected.remove(n);break
    else:
        c=v("ミート");p=v("パワー")
        if c>=42:
            add("固め打ち",.20 if c<48 else .34)
        elif c<36:
            remove("固め打ち",.80)
        if c>=40 and p>=50:
            add("満塁男",.24)
        elif p<42 or c<32:
            remove("満塁男",.70)
        if p>=60 and c>=38 and cls in ("超上位候補","上位候補"):
            add("広角打法",.25);add("プルヒッター",.23)
        if p<60:remove("パワーヒッター",.90)
        if c<45:remove("アベレージヒッター",.90)
        if cls in ("超上位候補","上位候補") and count()<3:
            for n,rate in (("固め打ち",.35 if c>=40 else .03),("満塁男",.30 if c>=37 and p>=47 else .03),("流し打ち",.35 if c>=38 else .10),("初球○",.26)):
                if count()>=3:break
                add(n,rate)
        elif cls=="下位候補" and count()>=2 and rng.random()<.24:
            for n in ("流し打ち","初球○","サヨナラ男","固め打ち","満塁男"):
                if n in selected and count()>lo:
                    selected.remove(n);break
    return selected
