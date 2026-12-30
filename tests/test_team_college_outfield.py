import unittest

from generator.college_outfield import options


def player(year, position, route="大卒", hand="右投右打", number="51", apt=()):
    return {"role":"野手","position":position,"entry_route":route,"npb_years":year,
            "batting_throwing":hand,"uniform_number":number,"roster_origin":"domestic","nationality":"日本",
            "sub_positions":[{"position":p,"aptitude":"○"} for p in apt]}


class CollegeOutfieldAllocationTest(unittest.TestCase):
    def test_fourth_year_shortstop_and_fifth_year_third_only(self):
        short = player(4,"遊撃手")
        third = player(5,"三塁手")
        of10 = player(10,"外野手")
        of11 = player(11,"外野手")
        of12 = player(12,"外野手")
        others=[player(3,"遊撃手"),player(4,"三塁手"),player(5,"遊撃手"),player(6,"三塁手"),
                player(5,"三塁手","高卒"),player(11,"外野手",hand="左投左打"),
                player(11,"外野手",number="00"),player(13,"外野手"),player(11,"捕手"),player(11,"二塁手")]
        self.assertEqual([p for p,w in options([short,third,of10,of11,of12,*others])],
                         [(of11,short),(of12,short),(of10,third),(of11,third)])

    def test_no_quota_when_position_mix_does_not_improve(self):
        short=player(4,"遊撃手")
        old=player(11,"外野手")
        self.assertTrue(options([short,old]))
        self.assertFalse(options([short,old,player(4,"外野手")]))
        self.assertFalse(options([old,player(4,"三塁手")]))
        self.assertFalse(options([short,old,*(player(4,"捕手") for _ in range(7))]))

    def test_prefers_veteran_year_eleven_and_reciprocal_aptitude(self):
        t=player(5,"三塁手",apt=("外野手",))
        slots=[player(10,"外野手"),player(11,"外野手"),player(11,"外野手",apt=("三塁手",))]
        a,b,c=[weight for _,weight in options([t,*slots])]
        self.assertLess(a,b)
        self.assertLess(b,c)

    def test_team_generation_reallocates_only_the_pair(self):
        from collections import Counter
        from unittest.mock import patch
        import app
        from generator import foreign_names
        from generator.tenure_floor import tenure_shortfall

        # 外国人名DBの有無で球団が変わらないように、DBなしに固定する
        no_db = patch.object(foreign_names, "imported_db_ready", return_value=False)
        no_db.start()
        self.addCleanup(no_db.stop)
        m=app.load_master_data()
        # 年齢構成の改修（PR #264）などで選手が入れ替わったので、同じ動きが起きる seed を選び直した
        for seed,year,infield in ((20291008,5,"三塁手"),(20291182,4,"遊撃手")):
            a=app.generate_team(seed,master=m)["players"]
            with patch.object(app,"adjust_team_college_outfield"):
                b=app.generate_team(seed,master=m)["players"]
            changed=[(p,q) for p,q in zip(b,a,strict=True) if p!=q]
            self.assertEqual(len(changed),2)
            self.assertEqual({p["position"] for p,q in changed},{"外野手",infield})
            keys=("age","npb_years","entry_route","player_class")
            self.assertEqual(Counter(tuple(p[k] for k in keys) for p in a),
                             Counter(tuple(p[k] for k in keys) for p in b))
            for p,q in changed:
                self.assertTrue(all(p[k]==q[k] for k in ("position","uniform_number","batting_throwing","roster_index")))
            new_of=next(q for p,q in changed if q["position"]=="外野手")
            self.assertEqual((new_of["entry_route"],new_of["npb_years"]),("大卒",year))
            self.assertFalse(tenure_shortfall(a))
