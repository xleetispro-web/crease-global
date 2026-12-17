"""Use the actual schema in memory. No owner database or account is opened."""
import json
import math
import sqlite3
import unittest
from pathlib import Path
import audit
import engine_global
import integrity

DOT=dict(runs=0,bat=0,extras=0,legal=True,wicket=False)

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.addCleanup(self.c.close)
        self.c.executescript(Path(__file__).with_name("schema.sql").read_text())
        self.match("one")

    def match(self,key,mode="Replay",gender="female",competition="League",match_id="record-1"):
        meta=dict(format="T20",gender=gender,competition=competition,match_id=match_id)
        self.c.execute("insert into matches values(?,?,?,0,0,?)",(key,json.dumps(meta),"[]",mode))

    def add(self,i,key="one",mode="Replay",q=.1,ball=DOT,at=1.,when=2.,model="global",
            invalid=False,sealed=True,prediction=None,outcome_first=False):
        p={k:0. for k in audit.BINS}
        p.update({"0":.6,"1":.4,"wicket":q,"extras":.2})
        if invalid:p["2"]=.2
        forecast=prediction or dict(probs=p,origin=mode,verified=True,engines=[
            dict(name="A",wicket=.1,weight=.75),dict(name="B",wicket=.3,weight=.25)])
        self.c.execute("insert into predictions values(?,?,?,?,?)",(key,i,at,model,json.dumps(forecast)))
        if sealed and not outcome_first:integrity.append(self.c,"predictions",key,i)
        if ball is not None:
            self.c.execute("insert into outcomes values(?,?,?,?)",(key,i,when,json.dumps(ball)))
            if sealed:integrity.append(self.c,"outcomes",key,i)
        if sealed and outcome_first:integrity.append(self.c,"predictions",key,i)

    def report(self):
        changes=self.c.total_changes
        active=self.c.in_transaction
        self.c.execute("pragma query_only=on")
        try:
            result=audit.metrics(self.c)
        finally:
            self.c.execute("pragma query_only=off")
        self.assertEqual(self.c.total_changes,changes)
        self.assertEqual(self.c.in_transaction,active)
        json.dumps(result,allow_nan=False)
        return result

    def test_empty_pending_and_unpaired(self):
        result=self.report()
        self.assertEqual(result["scored"],0)
        self.assertEqual(len(result["modes"]),3)
        self.assertTrue(all(r["brier"] is None and r["delta"] is None for r in result["modes"]))
        self.add(1,ball=None)
        self.c.execute("insert into outcomes values('one',99,30,'{}')")
        self.c.execute("update matches set balls='invalid and irrelevant'")
        result=self.report()
        self.assertEqual((result["pending"],result["scored"],result["excluded"]),(1,0,0))

    def test_scores_and_engine_diagnostics(self):
        self.add(0,q=.25)
        self.add(1,q=.75,ball=dict(DOT,runs=1,bat=1,wicket=True))
        row=self.report()["segments"][0]
        self.assertEqual(row["n"],2)
        self.assertAlmostEqual(row["brier"],.25**2)
        self.assertAlmostEqual(row["logloss"],-math.log(.75))
        self.assertAlmostEqual(row["run_brier"],.4**2+.6**2)
        self.assertAlmostEqual(row["run_logloss"],-(math.log(.4)+math.log(.6))/2)
        self.assertAlmostEqual(row["extras_brier"],.2**2)
        self.assertEqual(row["observed"],.5)
        self.assertEqual([v["low"] for v in row["calibration"]],[.25,.75])
        self.assertEqual(row["drift"],"Insufficient data")
        engine=row["engines"][0]
        self.assertEqual(engine["weight"],.75)
        self.assertAlmostEqual(engine["delta"],(.1**2+.9**2)/2-.25**2)

    def test_immutable_origin_and_grouping(self):
        self.match("two",mode="Conflict",match_id="record-2")
        self.match("three",mode="Synthetic",gender=None,match_id=None)
        self.match("four",gender="male")
        self.add(1)
        self.add(2,model="new")
        self.add(0,key="two",mode="Live")
        self.add(0,key="three",mode="Synthetic")
        self.add(0,key="four")
        r=self.report()
        self.assertEqual(r["scored"],5)
        self.assertEqual(len(r["segments"]),5)
        by={x["mode"]:x for x in r["modes"]}
        self.assertEqual(by["Live"]["n"],1)
        self.assertEqual(by["Synthetic"]["n"],1)
        self.assertEqual(by["Replay"]["n"],3)
        self.assertEqual(by["Replay"]["innings"],2)
        self.assertEqual(by["Replay"]["matches"],1)

    def test_order_validation_and_seals(self):
        self.add(0,when=.5)
        self.add(1,when=1.)
        self.add(2,outcome_first=True)
        self.add(3,sealed=False)
        self.add(4,invalid=True)
        self.add(5,ball=dict(DOT,runs=2))
        self.add(6,mode="Forged")
        self.add(7,q=float("nan"))
        self.add(8,ball=dict(DOT,runs=5,bat=5,wicket=True),q=0)
        result=self.report()
        self.assertEqual(result["reasons"],{"recording_order":3,"unsealed":1,"invalid":4})
        self.assertEqual(result["scored"],1)
        self.assertAlmostEqual(result["segments"][0]["run_logloss"],-math.log(1e-15))

    def test_drift_windows(self):
        for i in range(100):self.add(i)
        for i in range(100,200):self.add(i,ball=dict(DOT,wicket=True))
        segment=self.report()["segments"][0]
        self.assertEqual(segment["drift"],"Review increase")
        self.assertAlmostEqual(segment["delta"],.8)
        for i in range(200,300):self.add(i)
        segment=self.report()["segments"][0]
        self.assertEqual(segment["drift"],"No alert")
        self.assertAlmostEqual(segment["delta"],-.8)

    def test_real_payload(self):
        forecast=engine_global.forecast([],gender="female",date="2026-01-01",trials=10)
        forecast["origin"]="Replay"
        self.add(0,prediction=forecast)
        result=self.report()
        self.assertEqual(result["scored"],1)
        self.assertEqual(len(result["segments"][0]["engines"]),5)
        self.assertAlmostEqual(result["segments"][0]["brier"],forecast["probs"]["wicket"]**2)

