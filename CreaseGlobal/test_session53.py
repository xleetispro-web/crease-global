"""Offline regression checks for exact and shadow cumulative endpoints."""
from pathlib import Path
from tempfile import TemporaryDirectory
import math
import unittest

import horizons as h
import oversight
import session53 as cp
import session53_fit as fit
import session53_compare as audit


def dots(n):
    return [dict(runs=1,bat=1,legal=True,wicket=False,extras=0,batter_id="p1",bowler_id="p2",
                 non_striker_id="p3",batter="A",bowler="B",non_striker="C") for _ in range(n)]


def match(**kwargs):
    return dict(format="T20",team="Club",target=None,date="2026-06-01",venue="Stadium",
                competition="Cup",gender="male",scope="Domestic",match_id="game")|kwargs


def packet(balls):
    return dict(clock=oversight.clock(balls),verified=True)


def source(v=6):
    return dict(value=v,low=v-2,high=v+3,unit="runs")


class Session(unittest.TestCase):
    def test_wide_and_noball_do_not_move_endpoint(self):
        b=dots(35)
        b+= [dict(b[-1],runs=2,bat=0,legal=False,extras=2,wide=2)]
        self.assertEqual(cp.observed(match(),b),{})
        b+= [dict(b[-1],runs=1,extras=1,noball=1,wide=0),*dots(1)]
        b+= [dict(b[-1],runs=2,bat=0,legal=False,extras=2,wide=2)]
        self.assertEqual(cp.observed(match(),b),{"6":dict(kind="actual",value=39)})
        b[-1]["seq"]=1000
        self.assertFalse(cp.observed(match(),b))

    def test_quota_format_and_clock_guards(self):
        b=dots(6)
        for key in cp.FLAGS:
            self.assertFalse(cp.review(match(**{key:True}),b,packet(b),{})["rows"])
        self.assertFalse(cp.review(match(),b,packet(b[:-1]),{})["rows"])
        self.assertFalse(cp.review(match(),b,dict(packet(b),verified=False),{})["rows"])
        self.assertFalse(cp.review(match(format="Test"),b,packet(b),{})["rows"])
        self.assertFalse(cp.review(match(status="Live"),b,packet(b),{})["rows"])
        self.assertEqual(set(cp.review(match(format="T10"),b,packet(b),{})["rows"]),{"6","10"})
        self.assertEqual(cp.review(match(format="Hundred"),dots(30),packet(dots(30)),{})["rows"]["6"]["value"],30)

    def test_exact_approved_translations_and_nonreplacement(self):
        b=dots(35)
        rows={"current":source(2),"innings":source(125),"checkpoint_20":source(120)}
        info=cp.review(match(),b,packet(b),rows)
        info["shadow"]={"6":dict(value=300)}
        cp.attach(rows,info)
        self.assertEqual(rows["checkpoint_6"]["value"],37)
        self.assertEqual(rows["checkpoint_20"]["value"],120)
        self.assertEqual(info["rows"]["6"]["kind"],"reviewed")
        self.assertEqual(info["rows"]["10"]["kind"],"held")
        self.assertNotIn("checkpoint_10",rows)
        self.assertEqual(info["rows"]["20"]["value"],125)
        self.assertEqual(cp.review(match(),dots(6),packet(dots(6)),{"5":source(38)})["rows"]["6"]["value"],44)

    def test_rejected_rows_chase_and_terminal(self):
        b=dots(35)
        for bad in (source(6)|dict(status="Withheld"), source(float("inf")),source(4)|dict(low=7)):
            info=cp.review(match(),b,packet(b),{"current":bad})
            self.assertEqual(info["rows"]["6"]["kind"],"held")
        info=cp.review(match(target=37),b,packet(b),{"current":source(4)})
        self.assertEqual(info["rows"]["6"]["kind"],"held")
        self.assertFalse(cp.review(match(target=35),b,packet(b),{})["rows"])
        self.assertFalse(cp.observed(match(target=32),b))

    def test_early_finish_never_becomes_observed_checkpoint(self):
        b=dots(40)
        m=match(target=40)
        self.assertEqual(set(cp.observed(m,b)),{"6"})
        s,prefix,labels,marks=next(fit.origins(m,b))
        self.assertEqual((s.n,labels[6],labels[10]),(6,36,40))
        self.assertNotIn(10,marks)
        self.assertEqual(audit.realized(s,b,prefix)["innings"],40)
        self.assertEqual(audit.realized(s,b,prefix)["10"],34)

    def test_chronology_and_no_same_day_lookup(self):
        t=fit.History()
        t.queue_game(match(date="2024-01-02"),dots(6),tuple(range(11)),"2024-01-06")
        t.before("2024-01-06")
        self.assertFalse(t.profile or t.xi)
        t.before("2024-01-07")
        self.assertEqual(t.profile["all",""],[6,6])
        t.queue_game(match(date="2026-01-02"),dots(6),(),"2026-01-05")
        t.before("2026-05-01")
        self.assertEqual(t.profile["all",""],[6,6])

    def test_shadow_only_and_schema_dates(self):
        b=dots(6)
        m=match()
        art=dict(version=cp.VERSION,through="2025-12-31",role="shadow",group=cp.group(m),
                 rows={"6":dict(q=1.,train=100,games=30,calibration=30,coefficients=[1]+[0]*(fit.N-1))})
        def call(**kwargs):
            return cp.review(m,b,packet(b),{},artifact=art|kwargs,profiles={("all",""):(10,10)})
        r=call()
        self.assertEqual((r["shadow"]["6"]["value"],r["weight"]),(36,0))
        self.assertEqual(r["rows"]["6"]["kind"],"held")
        self.assertFalse(call(through=m["date"])["shadow"])
        self.assertFalse(call(group=cp.group(match(scope="International")))["shadow"])
        self.assertFalse(call(role="production")["shadow"])
        self.assertFalse(call(version="older")["shadow"])
        self.assertFalse(call(rows={"6":art["rows"]["6"]|dict(calibration=1)})["shadow"])

    def test_heldout_has_no_effect_on_inputs(self):
        a=dots(120)
        b=dots(120)
        b[9].update(runs=6,bat=6)
        def sample(events):
            m=match()
            s,prefix,y,_=next(fit.origins(m,events))
            return cp.vector(m,prefix,s,{}),y
        x1,y1=sample(a)
        x2,y2=sample(b)
        self.assertEqual(x1,x2)
        self.assertNotEqual(y1,y2)

    def test_invalid_artifact_digest(self):
        with TemporaryDirectory() as td:
            f=Path(td)/"fake"
            f.write_bytes(b"{}")
            with self.assertRaises(ValueError):audit.snapshot(f,"bad")

    def test_rolling_twenty_is_not_cumulative(self):
        import forecast34, major_research, public20
        s=dict(format="ODI",score=52,legal=60,remaining=240,unit=6,current=0,innings=1,
               teams=("A","B"),batting="A")
        d=dict(state=s,rows={"20":dict(source(121),status="Enabled")},generated_at=1,published=2,
               expires=3,joint={},checkpoints={"20":dict(kind="reviewed",value=113)})
        v=forecast34.targets(d,61)
        self.assertEqual((v["windows"]["20"]["runs"],v["windows"]["20"]["score"]),(121,173))
        self.assertEqual(v["marks"]["20"]["value"],113)
        for key in ("ODI","T20"):
            s.update(format=key,remaining=119)
            self.assertNotIn("20",forecast34.targets(d,62)["windows"])
        self.assertIn("20",major_research.WINDOWS)
        self.assertIn("20",public20.WINDOWS)

    def test_cannot_install_unapproved_checkpoint_or_tamper(self):
        b=dots(34)
        p=packet(b)
        rows={"current":source(4)}
        report=cp.review(match(),b,p,rows)
        report["rows"]["6"]["value"]+=1
        cp.attach(rows,report)
        self.assertNotIn("checkpoint_6",rows)
        expected=cp.review(match(),b,p,rows)
        expected["rows"]["10"]=expected["rows"].pop("6")
        cp.attach(rows,expected)
        self.assertNotIn("checkpoint_10",rows)

    def test_target_overshoot_and_illegal_finish(self):
        b=dots(36)
        b+=[dict(b[0],legal=False,extras=1,bat=0,wide=1)]
        m=match(target=37)
        s,prefix,labels,marks=next(fit.origins(m,b))
        self.assertEqual(labels[6],36)
        self.assertEqual(labels[10],37)
        self.assertNotIn(10,marks)
        self.assertEqual(audit.realized(s,b,prefix)["innings"],37)
        self.assertIsNone(cp.predict(s,6,[3],dict(coefficients=[1],q=.5)))

    def test_confidence_uses_matches_not_balls(self):
        v=fit.Score()
        for _ in range(100):
            v.add("one_game",11,8,5,14,10)
        self.assertNotIn("cluster95",v.summary(True))
        for k in range(29):
            v.add(k,11,8,5,14,10)
        self.assertEqual(v.summary(True)["cluster95"],[-2.,-2.])
        self.assertIsNone(fit.radius([1.]*29))


if __name__=="__main__":
    unittest.main()
