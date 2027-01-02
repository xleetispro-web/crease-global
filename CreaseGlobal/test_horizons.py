import hashlib
import json
import math
from pathlib import Path
import unittest
from unittest.mock import patch

import horizons as h
import horizon_fit as fit
import horizon_train as train

BASE=dict(format="T20",gender="male",date="2026-03-10",target=None,team="A",venue="B",competition="C")
ZERO=[0,1,0,0]
DOT=dict(runs=0,bat=0,legal=True,wicket=False,extras=0)
ROOT=Path(__file__).resolve().parent

class BoundaryTests(unittest.TestCase):
    def test_guard_without_opening_ledger(self):
        with patch.object(h,"load",side_effect=AssertionError("model access")):
            for patchset in (dict(date="2025-12-31"),dict(gender=None),dict(method="DLS"),dict(format="Test"),
                             dict(super_over=True),dict(target=-1),dict(date="bad")):
                self.assertEqual(h.forecast(dict(BASE,**patchset),[])["status"],"Unavailable")
            self.assertEqual(h.forecast(BASE,[DOT]*120)["status"],"Complete")
            self.assertEqual(h.forecast(BASE,[DOT]*121)["status"],"Unavailable")
            self.assertEqual(h.forecast(BASE,[dict(DOT,runs=2)])["status"],"Unavailable")

    def test_prefix_state_separation(self):
        a=[ZERO]*30+[[1,1,0,0]]*90
        b=[ZERO]*30+[[6,1,0,0]]*90
        for i,(left,right) in enumerate(zip(fit.examples(BASE,a),fit.examples(BASE,b))):
            u,span,x=left
            v,other,y=right
            self.assertEqual(u.features(),v.features())
            self.assertEqual(span,other)
            self.assertNotEqual(x[6],y[6])
            if i==30:
                self.assertNotEqual(x[0],y[0])
                break

    def test_illegal_delivery_labels(self):
        wide=[1,0,0,0]
        one=[1,1,0,0]
        four=[4,1,0,0]
        events=[ZERO]*4+[wide,one,ZERO,wide,four]+[ZERO]*113
        stream=fit.examples(BASE,events)
        for _ in range(6):state,span,y=next(stream)
        self.assertEqual((state.n,state.score),(4,1))
        self.assertEqual(span[:3],[1,2,6])
        self.assertEqual(y[:3],[1,1,5])
        self.assertEqual(y[3:7],[6,6,6,6])
        state,span,y=next(stream)
        self.assertEqual((span[1],y[1]),(1,0))
        state,span,y=next(stream)
        self.assertEqual((span[1],y[1]),(6,5))

    def test_cutoff_and_hundred(self):
        s=h.State(dict(BASE,format="Hundred"))
        for _ in range(40):s.add(ZERO)
        self.assertEqual(s.spans(),[1,5,5,30,50,60,60,0])
        s.add(ZERO)
        self.assertEqual(s.spans()[5],0)
        for _ in range(54):s.add(ZERO)
        self.assertEqual(s.spans(),[1,5,0,0,0,0,5,0])
        self.assertEqual(list(fit.examples(dict(BASE,target=3),[ZERO]*120)),[])

    def test_comparator_distinction(self):
        s=h.State(BASE)
        for _ in range(18):s.add([4,1,0,0])
        for _ in range(12):s.add(ZERO)
        prior=[1/7]*7+[1]*6+[.5]
        alternatives=h.simple(s,prior,prior)
        self.assertGreater(alternatives[2][4],alternatives[3][4])
        self.assertGreater(alternatives[2][7],alternatives[3][7])

    def test_release_criteria(self):
        spec=dict(validation=500,calibration=500)
        good=dict(matches=40,n=600,loss=5.,baseline_loss=6.,coverage=.80,comparisons={"x":dict(upper=-.5)})
        for bad in (dict(n=499),dict(matches=29),dict(coverage=.74),dict(loss=6.),
                    dict(comparisons={"x":dict(upper=-.5),"stronger":dict(upper=.01)})):
            row=dict(good,**bad)
            train.gate(row,spec)
            self.assertFalse(row["passed"])
        train.gate(good,spec)
        self.assertTrue(good["passed"])

    def test_chase_extras_and_early_stop(self):
        m=dict(BASE,target=5)
        events=[[1,1,0,0],[4,1,0,0]]
        s,span,y=next(fit.examples(m,events))
        self.assertEqual(y[1:],[5,0,5,5,5,5,1])
        self.assertEqual(span[7],1)

class ArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=json.loads((ROOT/"horizon_report.json").read_text())

    def test_frozen_artifacts(self):
        self.assertEqual(len(self.report["groups"]),8)
        for key,r in self.report["groups"].items():
            actual=hashlib.sha256((ROOT/("horizon_"+key+".json.gz")).read_bytes()).hexdigest()
            self.assertEqual(actual,r["artifact_sha256"])
            model=h.load(key)
            self.assertEqual(model["gates"],r["gates"])
            self.assertNotIn("test",model)
            self.assertNotIn("future",model)
            self.assertEqual(h.review(key),r["future"])
            for name in h.HORIZONS:
                weights=r["blend"][name]["weights"]
                self.assertEqual(len(weights),5)
                self.assertAlmostEqual(sum(weights),1.)
                self.assertGreaterEqual(min(weights),0)
                for p in ("gates","test"):
                    row=r[p][name]
                    self.assertEqual(row["baseline_loss"],min(v["loss"] for v in row["comparisons"].values()))
                    self.assertEqual(row["n"],sum(v["n"] for v in row["splits"].values()))
                post=dict(r["test"][name])
                train.gate(post,r["blend"][name])
                self.assertEqual(r["future"][name]["passed"],post["passed"] and r["gates"][name]["passed"])

    def test_pre_review_does_not_see_holdout(self):
        with patch.object(h,"review",side_effect=AssertionError("test leakage")):
            row=h.forecast(BASE,[])
        self.assertEqual(row["scope"],"2026 retrospective")
        self.assertIn("ball",row["horizons"])
        with patch.object(h,"review",side_effect=FileNotFoundError):
            for args in (dict(origin="Live"),dict(date="2026-12-15")):
                self.assertEqual(h.forecast(dict(BASE,**args),[])["status"],"Unavailable")

    def test_horizon_outputs_and_withholding(self):
        enabled=0
        for key,report in self.report["groups"].items():
            fmt,sex=key.split("_")
            for day,review in (("2026-01-01","gates"),("2026-12-15","future")):
                m=dict(BASE,format=fmt,gender=sex,date=day,target=150)
                prediction=h.forecast(m,[DOT]*5)
                self.assertEqual(set(prediction["horizons"]),set(h.HORIZONS))
                json.dumps(prediction,allow_nan=False)
                for label,stat in prediction["horizons"].items():
                    single=(sum(w>0 and stat['prior_weight']<1 for w in stat['weights'])+int(stat['prior_weight']>0)<2)
                    permitted=report[review][label]["passed"] and not (single and label!='chase')
                    self.assertEqual(stat["status"]=="Enabled",permitted)
                    if single and report[review][label]["passed"] and label!='chase':
                        self.assertEqual(stat['reason'],'Insufficient contributing estimates')
                    if stat["status"]=="Withheld":
                        self.assertIsNone(stat["value"])
                        self.assertEqual(stat["candidates"],[])
                        continue
                    enabled+=1
                    self.assertEqual(len(stat["candidates"]),5)
                    if label=="ball":
                        self.assertAlmostEqual(sum(stat["value"].values()),1.)
                        self.assertGreaterEqual(min(stat["value"].values()),0)
                    elif label=="chase":self.assertTrue(0<=stat["value"]<=1)
                    else:self.assertTrue(0<=stat["low"]<=stat["value"]<=stat["high"])
        self.assertGreater(enabled,0)

    def test_final_over(self):
        f=h.forecast(BASE,[DOT]*115)
        self.assertEqual(set(f["horizons"]),{"ball","current","innings"})
        f=h.forecast(dict(BASE,target=2),[])
        self.assertTrue(all(v["value"] is None for v in f["horizons"].values()))

