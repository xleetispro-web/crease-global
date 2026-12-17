import unittest
import engine

DOT = dict(runs=0, bat=0, legal=True, wicket=False, extras=0,
           batter="a", bowler="z", venue="home")
WIDE = dict(DOT, runs=1, legal=False, extras=1)


class ForecastTests(unittest.TestCase):
    def test_illegal(self):
        result = engine.forecast([DOT]*119 + [WIDE], trials=100)
        self.assertFalse(result["complete"])
        self.assertAlmostEqual(result["innings"]["mean"], result["over"]["mean"]+1)
        self.assertTrue(result["verified"])
        self.assertAlmostEqual(sum(result["over"]["distribution"].values()), 1)

    def test_terminal(self):
        for balls, fmt, target in [
            ([DOT]*100,"Hundred",None),
            ([WIDE],"T20",1),
            ([dict(DOT,wicket=True)]*10,"T20",None),
        ]:
            self.assertTrue(engine.forecast(balls,fmt,target)["complete"])
            with self.assertRaises(ValueError):
                engine.forecast(balls+[DOT],fmt,target)

    def test_validation(self):
        for bad in [dict(DOT,legal=False),dict(DOT,runs=1),dict(DOT,extras=-1,bat=1)]:
            with self.assertRaises(ValueError):
                engine.next_ball([bad])

    def test_joint(self):
        p = engine.next_ball([])
        self.assertAlmostEqual(sum(p[k] for k in engine.RUNS), 1)
        self.assertGreater(sum(p.values()), 1)
        self.assertFalse(engine.verify(dict(p,other=float("nan")),p)[0])
        self.assertFalse(engine.verify(dict(p,other=0),p)[0])

    def test_shrinkage(self):
        h = engine.History([DOT])
        p = engine.next_ball([DOT],history=h)
        self.assertLess(p["0"], .41)
        h.extend([DOT]*100)
        self.assertGreater(engine.next_ball([DOT],history=h)["0"], p["0"])
        self.assertEqual(engine.next_ball([DOT],history=h),
                         engine.forecast([DOT],history=[DOT]*101,trials=3)["probs"])

    def test_reproducible(self):
        def run():
            return engine.forecast([DOT]*95,"The Hundred",target=4,trials=100)
        self.assertEqual(run(),run())
        self.assertTrue(0 < run()["innings"]["win"] < 1)
