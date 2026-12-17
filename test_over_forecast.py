"""Chronological, arithmetic and eligibility checks for additive rolling intervals."""
import copy
import hashlib
import json
import math
import unittest
from unittest.mock import patch

import horizons as h
import horizon_train as stack
import over_audit as audit
import over_forecast as f
import over_train as train
import oversight

BASE=dict(format="T20",gender="male",date="2026-03-01",target=None,team="A",venue="Oval",competition="Test league")
DOT=dict(runs=0,bat=0,legal=True,wicket=False,extras=0)
ONE=dict(DOT,runs=1,bat=1)
WIDE=dict(DOT,runs=1,extras=1,legal=False,wide=1)
ZERO=[0,1,0,0]


def prior(m,balls):
    p=dict(verified=True,complete=False,clock=oversight.clock(balls),expanded=h.forecast(m,balls))
    oversight.inspect(p,m,balls)
    return p


class RollingLabels(unittest.TestCase):
    def test_no_suffix_features(self):
        a=[ZERO]*14+[[1,1,0,0]]*106
        b=[ZERO]*14+[[4,1,0,0]]*106
        for i,((left,y),(right,z)) in enumerate(zip(train.examples(BASE,a),train.examples(BASE,b))):
            self.assertEqual(left.features(),right.features())
            if i==14:
                self.assertEqual(y,[12,18,30,90])
                self.assertEqual(z,[48,72,120,360])
                break

    def test_labels_checkpoint_after_illegal_and_early_stop(self):
        events=[ZERO]*11+[[2,0,0,0],[3,1,0,0],[1,0,0,0],[4,1,0,0]]
        s,labels=next(train.examples(dict(BASE,target=10),events))
        self.assertEqual(labels,[5,10,10,10,10])
        events=[ZERO]*9+[[1,0,0,0],[2,1,0,0],[4,1,0,0]]
        _,labels=next(train.examples(dict(BASE,format="Hundred"),events))
        self.assertEqual(labels,[3,7,7,7,7])
        self.assertEqual(list(train.examples(dict(BASE,target=3),events)),[])

    def test_independent_audit_counts(self):
        seq=[ONE]*6+[WIDE,ONE,DOT,WIDE]+[ONE]*20
        # From eight legal balls, two runs already scored in this over.
        self.assertEqual(audit.realized(seq,9,8,6,"current_total"),7)
        self.assertEqual(audit.realized(seq,9,8,6,"2"),13)
        self.assertEqual(audit.realized(seq,9,8,6,"5"),21)
        self.assertEqual(audit.checkpoint("same",120),audit.checkpoint("same",120))

    def test_terminal_and_guarded(self):
        with patch.object(f,"load",side_effect=AssertionError("Unexpected load")):
            for delta in (dict(date="2025-12-31"),dict(format="Test"),dict(format="T10"),
                          dict(revised=True),dict(method="DLS"),dict(super_over=True),dict(gender=None)):
                m=dict(BASE,**delta)
                self.assertEqual(f.forecast(m,[],prior(m,[]))["status"],"Unavailable")
            self.assertEqual(f.forecast(BASE,[],{"verified":False})["status"],"Unavailable")
            self.assertEqual(f.forecast(BASE,[DOT]*120,dict(verified=True))["status"],"Complete")
            self.assertEqual(f.forecast(BASE,[DOT]*121,dict(verified=True))["status"],"Unavailable")
            self.assertEqual(f.forecast(BASE,[dict(DOT,extras=1)],dict(verified=True))["status"],"Unavailable")
            self.assertEqual(f.forecast(BASE,[ONE],prior(BASE,[]))["status"],"Unavailable")


class RollingRelease(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=json.loads((h.ROOT/"over_report.json").read_bytes())

    def test_historical_masks_and_no_leakage(self):
        with patch.object(f,"review",side_effect=AssertionError("No holdout in replay")), \
             patch.object(f,"audit",side_effect=AssertionError("No paired decisions in replay")):
            result=f.forecast(BASE,[],prior(BASE,[]))
        self.assertEqual(result["scope"],"2026 retrospective")
        with patch.object(f,"review",side_effect=OSError("Missing review")):
            for m in (dict(BASE,origin="Live"),dict(BASE,date="2026-12-15")):
                self.assertEqual(f.forecast(m,[],prior(m,[]))["status"],"Unavailable")
        m=dict(BASE,origin="Live")
        self.assertEqual(f.forecast(m,[],prior(BASE,[]))["status"],"Unavailable")

    def test_reproducible_screens_and_frozen_files(self):
        self.assertEqual(len(self.report["groups"]),8)
        self.assertEqual(self.report["source"],json.loads((h.ROOT/"horizon_report.json").read_bytes())["source"])
        for key,report in self.report["groups"].items():
            model,sha=f.load(key)
            self.assertEqual(sha,report["artifact_sha256"])
            self.assertEqual(sha,hashlib.sha256((h.ROOT/("over_"+key+".json.gz")).read_bytes()).hexdigest())
            self.assertEqual(report["future"],f.review()[key])
            self.assertEqual(report["gates"],model["gates"])
            self.assertNotIn("test",model)
            self.assertNotIn("future",model)
            for name,spec in model["blend"].items():
                self.assertAlmostEqual(sum(spec["weights"]),1.)
                self.assertGreaterEqual(min(spec["weights"]),0.)
                passes=True
                for stage in ("gates","test"):
                    row=dict(report[stage][name])
                    self.assertEqual(row["n"],sum(v["n"] for v in row["splits"].values()))
                    self.assertEqual(row["baseline_loss"],min(v["loss"] for v in row["comparisons"].values()))
                    stack.gate(row,spec)
                    passes=passes and row["passed"]
                self.assertEqual(passes,report["future"]["gates"][name]["passed"])
            for name,base in report["bands"].items():
                self.assertEqual(len(base["q"]),5)
                for item in (base,report["test_bands"][name]):
                    self.assertEqual(item["enabled"],min(item["coverage"])>=.75 and
                                     min(item["n"],base["calibration"])>=500)

    def test_current_total_no_overwrite(self):
        balls=[ONE]*6+[WIDE,ONE,WIDE,DOT]
        p=prior(BASE,balls)
        original=copy.deepcopy(p)
        old=p["expanded"]["horizons"]["current"]
        result=f.forecast(BASE,balls,p)
        total=result["horizons"]["current_total"]
        self.assertEqual(p,original)
        self.assertEqual(total["status"],"Enabled")
        self.assertEqual(total["span"],4)
        self.assertEqual(total["scored"],3)
        for field in ("value","low","high"):
            self.assertAlmostEqual(total[field],old[field]+3)
        self.assertEqual(total["candidates"],[3+x for x in old["candidates"]])
        self.assertEqual(total["candidate_intervals"],[[a+3,b+3] for a,b in result["candidate_intervals"]["current"]])
        old.update(status="Withheld",value=None,candidates=[])
        self.assertIsNone(f.forecast(BASE,balls,p)["horizons"]["current_total"]["value"])

    def test_scheduled_lengths_and_candidate_ranges(self):
        count=0
        for key in self.report["groups"]:
            fmt,gender=key.split("_")
            for target in (None,158):
                m=dict(BASE,format=fmt,gender=gender,target=target,origin="Live")
                balls=[ONE,DOT,WIDE,ONE]*8
                p=prior(m,balls)
                result=f.forecast(m,balls,p)
                self.assertEqual(result["scope"],"Post-test research")
                for name,row in result["horizons"].items():
                    self.assertTrue(oversight.check_row(name,row,p["clock"]["score"],target))
                    if row["status"]!="Enabled":
                        self.assertEqual(row["candidate_intervals"],[])
                        continue
                    count+=1
                    self.assertEqual(len(row["candidates"]),5)
                    self.assertLessEqual(row["low"],row["value"])
                    self.assertLessEqual(row["value"],row["high"])
                    if name!="current_total":
                        self.assertEqual(row["span"],int(name)*(5 if fmt=="Hundred" else 6))
                        self.assertAlmostEqual(sum(v*w for v,w in zip(row["candidates"],row["weights"])),row["value"])
                    intervals=result["candidate_intervals"][name]
                    if intervals:
                        self.assertEqual(len(intervals),5)
                        for (lo,hi),v in zip(intervals,row["candidates"]):
                            self.assertLessEqual(lo,v)
                            self.assertLessEqual(v,hi)
        self.assertGreater(count,20)

    def test_last_legal_boundaries_and_near_target(self):
        for n,expected in ((108,True),(109,False)):
            balls=[ONE]*n
            row=f.forecast(BASE,balls,prior(BASE,balls))["horizons"]["2"]
            self.assertEqual(row["status"]=="Enabled",expected)
        m=dict(BASE,target=3)
        result=f.forecast(m,[],prior(m,[]))
        self.assertEqual(result["status"],"Withheld")
        self.assertTrue(all(x["value"] is None for x in result["horizons"].values()))

    def test_caps_resist_weight_roundoff(self):
        key="ListA_male"
        m=dict(BASE,format="List A",target=231)
        s=h.State(m)
        s.score,s.n=150,149
        model,_=f.load(key)
        row=f._row(s,model,None,"20",120,[87.]*5)
        self.assertEqual(row["status"],"Enabled")
        self.assertTrue(math.isclose(row["value"],87.))
        self.assertLessEqual(row["high"],87)

    def test_paired_audit_gates_only_later_research(self):
        report=f.audit()
        summary=report["All"]
        self.assertEqual(summary["matches"],summary["verified"]+summary["unverified"]+summary["unreached"])
        keys=sorted(self.report["groups"])
        for name,pooled in summary["rows"].items():
            parts=[report[k]["rows"][name] for k in keys]
            self.assertEqual(pooled["n"],sum(p["n"] for p in parts))
            for stat in ("mae","simulation_mae","coverage","simulation_coverage"):
                self.assertAlmostEqual(pooled[stat],sum(p.get(stat,0)*p["n"] for p in parts)/pooled["n"])
        ok=dict(n=30,coverage=.75,mae=2.,simulation_mae=2.1)
        self.assertEqual(f.paired_guard(ok),"")
        for patchset in (dict(n=29),dict(coverage=.74),dict(mae=2.1)):
            self.assertTrue(f.paired_guard(ok|patchset))
        # Same state and 2025-frozen model; later policy suppresses the weaker comparison.
        m=dict(BASE,format="List A")
        self.assertEqual(f.forecast(m,[],prior(m,[]))["horizons"]["2"]["status"],"Enabled")
        m.update(origin="Live")
        row=f.forecast(m,[],prior(m,[]))["horizons"]["2"]
        self.assertEqual(row["status"],"Withheld")
        self.assertIn("Simulation",row["reason"])
