import json, unittest
from unittest.mock import patch
from pathlib import Path
from collections import Counter
import engine_global as eg
import engine_rules as er
import engine_verify as verify
from history import parse

DOT=dict(runs=0,bat=0,legal=True,wicket=False,extras=0,batter_id="a",bowler_id="z",non_striker_id="b")
SINGLE=dict(DOT,runs=1,bat=1)
WIDE=dict(DOT,runs=1,extras=1,legal=False,wide=1)
NB=dict(DOT,runs=1,extras=1,legal=False,noball=1)
ARGS=dict(gender="female",date="2025-04-01",trials=30)

class GlobalEngineTests(unittest.TestCase):
    def test_train_test_integrity(self):
        report=json.loads(Path(eg.__file__).with_name("engine_validation.json").read_text())
        self.assertEqual(len(report["partitions"]),8)
        for name,model in eg.models().items():
            partition=report["partitions"][name]
            self.assertEqual(model["weights"],partition["weights"])
            self.assertEqual(partition["train_events"],model["n"])
            self.assertAlmostEqual(sum(model["weights"]),1.)
            self.assertTrue("2023-01-01"<=model["calibration_start"]<model["available"])
            self.assertEqual(partition["test_events"],sum(r[0] for r in partition["calibration"].values()))

    def test_limited_over_contract(self):
        for fmt in ("ODI","List A","Hundred","T20"):
            for gender in ("male","female"):
                result=eg.forecast([],fmt,**dict(ARGS,gender=gender))
                self.assertTrue(result["verified"])
                self.assertEqual(len(result["engines"]),5)
                self.assertTrue(all(verify.valid(r["wicket"]) for r in result["engines"]))
                p=result["probs"]
                self.assertAlmostEqual(sum(p[k] for k in eg.RUNS),1.)
                self.assertAlmostEqual(p["wicket"],result["ensemble_wicket"])
                self.assertGreater(p["wide"],0)
                self.assertGreater(p["noball"],0)
                self.assertGreater(p["other_extras"],0)
                self.assertIsNone(result["innings"]["win"])
                self.assertEqual(result["over"]["balls_left"],er.rules(fmt)[1])
                self.assertEqual(result["over"]["mean"],result["over"]["total"]["mean"])
                self.assertEqual(result["checkpoints"]["50" if fmt in ("ODI","List A") else "20"]["mean"],result["innings"]["mean"])

    def test_interruption_and_abstention(self):
        with self.assertRaises(ValueError):eg.forecast([],"Test",**ARGS)
        with self.assertRaises(ValueError):eg.forecast([dict(WIDE,noball=1)],"ODI",**ARGS)
        self.assertTrue(eg.forecast([],"T10",**ARGS)["abstained"])
        self.assertTrue(eg.forecast([],"T20",**dict(ARGS,date="2023-12-31"))["abstained"])
        self.assertTrue(eg.forecast([],"ODI",**dict(ARGS,gender=None))["abstained"])
        self.assertEqual(er.rules("IT20"),er.rules("T20"))
        self.assertEqual(er.rules("ODM"),er.rules("List A"))

    def test_rule_aware_over(self):
        # First completed over and illegal ball at start of a new over.
        result=eg.forecast([SINGLE]*6+[WIDE],**ARGS)
        self.assertEqual(result["over"]["balls_left"],6)
        self.assertEqual(result["over"]["scored"],1)
        self.assertAlmostEqual(result["over"]["total"]["mean"],1+result["over"]["mean"])
        self.assertAlmostEqual(result["checkpoints"]["6"]["mean"],7+result["increments"]["5"]["mean"])
        self.assertNotIn("20",result["increments"])
        self.assertIsNotNone(result["next_over"])
        result=eg.forecast([DOT]*119+[NB],target=3,**ARGS)
        self.assertIsNone(result["next_over"])
        self.assertEqual(result["increments"],{})
        self.assertIn("Free hit",result["analysis"])
        self.assertEqual(result["over"]["balls_left"],1)
        self.assertAlmostEqual(sum(result["innings"][k] for k in ("win","tie","loss")),1.)
        self.assertAlmostEqual(result["over"]["mean"]+1,result["innings"]["mean"])
        self.assertEqual(result["checkpoints"]["20"]["distribution"],result["innings"]["distribution"])
        self.assertTrue(eg.forecast([DOT]*100,"Hundred",**ARGS)["complete"])
        self.assertTrue(eg.forecast([SINGLE]*37,"List A",37,**ARGS)["complete"])
        with self.assertRaises(ValueError):eg.forecast([DOT]*301,"ODI",**ARGS)

    def test_simulated_strike_and_bowling(self):
        self.assertEqual(er.next_pair(SINGLE,4,er.rules("ODI")),("b","a","z"))
        self.assertEqual(er.next_pair(SINGLE,6,er.rules("ODI")),("a","b",None))
        self.assertEqual(er.next_pair(DOT,5,er.rules("Hundred")),("a","b",None))
        self.assertEqual(er.next_pair(DOT,10,er.rules("Hundred")),("b","a",None))
        self.assertEqual(er.next_pair(NB,6,er.rules("T20")),("a","b","z"))
        for fmt,cfg in er.LIMITS.items():
            plan=eg.bowling_plan([],0,cfg)
            self.assertEqual(len(plan)*cfg[1],cfg[0])
            self.assertTrue(all(plan[i]!=plan[i-1] for i in range(1,len(plan))))
            self.assertLessEqual(max(Counter(plan.values()).values())*cfg[1],cfg[0]//5)

    def test_target_law(self):
        four=er.event_key(dict(DOT,runs=4,bat=4))
        two=er.event_key(dict(DOT,runs=2,bat=2))
        nb4=er.event_key(dict(NB,runs=5,bat=4))
        self.assertEqual(eg.chase_event(four,1)[0],4)
        self.assertEqual(eg.chase_event(two,1)[0],1)
        self.assertEqual(eg.chase_event(nb4,1)[0],1)
        self.assertEqual(eg.chase_event(nb4,2)[0],5)
        result=eg.forecast([SINGLE]*119,target=120,**ARGS)
        # A two-run no-ball award is retained in this historical competition pool.
        self.assertLessEqual(result["probs"]["2"],result["probs"]["noball"])
        self.assertEqual(result["probs"]["3"],0.)
        self.assertGreater(result["probs"]["4"],0.)

    def test_future_free_hit_never_uses_ordinary_dismissal_rate(self):
        # In a fixed-seed rollout, simulated no-balls create future free hits.
        # Their tables must not restore the ordinary wicket mass after filtering.
        with patch.object(eg,"adjust",wraps=eg.adjust) as calls:
            result=eg.forecast([],**ARGS)
        self.assertTrue(result["verified"])
        free_calls=[c for c in calls.call_args_list if c.args[1]]
        self.assertTrue(free_calls)
        self.assertTrue(all(len(c.args)==2 or c.args[2] is None for c in free_calls))
        caught=er.event_key(dict(DOT,wicket=True,dismissal="caught"))
        runout=er.event_key(dict(DOT,wicket=True,dismissal="run out"))
        distribution=eg.adjust({er.event_key(DOT):90,caught:9,runout:1},True)
        self.assertNotIn(caught,distribution)
        self.assertAlmostEqual(distribution[runout],1/91)

    def test_interval_cutoff(self):
        sample={"low":128,"high":163}
        self.assertIsNone(eg.conformal("T20/male","2024-12-31",sample,88,60))
        corrected=eg.conformal("T20/male","2025-01-01",sample,88,60)
        self.assertTrue(88<=corrected["low"]<=128)
        self.assertGreaterEqual(corrected["high"],163)
        self.assertGreaterEqual(corrected["calibration"],30)

    def test_independent_review(self):
        result=eg.forecast([DOT]*111,target=6,**ARGS)
        self.assertTrue(verify.verify(result,0,0,6))
        result["innings"]["tie"]=1.
        self.assertFalse(verify.verify(result,0,0,6))
        result=eg.forecast([DOT]*80,**ARGS)
        result["increments"]["3"]["mean"]+=1
        self.assertFalse(verify.verify(result,0,0,None))

    def test_parser(self):
        for fmt,n,k,normalized in (("T20",20,5,"Hundred"),("T10",10,6,"T10"),("ODI",50,6,"ODI"),("ODM",50,6,"List A")):
            info=dict(match_type=fmt,overs=n,balls_per_over=k,dates=["2025-04-15"],gender="female",registry={"people":{"x":"a"}})
            d=dict(batter="x",bowler="y",non_striker="z",extras=dict(wides=1),
                   runs=dict(total=1,extras=1,batter=0))
            game=dict(info=info,innings=[dict(team="Team",overs=[dict(over=0,deliveries=[d])])])
            row=parse(game,"123")[0]
            self.assertEqual(row["format"],normalized)
            self.assertEqual(row["balls"][0]["batter_id"],"a")
            self.assertEqual(row["balls"][0]["wide"],1)
            info["overs"]-=1
            with self.assertRaises(ValueError):parse(game,"123")

