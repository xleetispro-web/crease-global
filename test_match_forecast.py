"""Deployment and rolling-history invariants on actual fitted artifacts."""
import copy
from datetime import date
import json
import math
from pathlib import Path
import unittest
from unittest.mock import patch

import match_forecast as mf
from match_train import History,choose,digest_obj

BASE=dict(teams=["India","Australia"],format="T20",gender="male",date="2026-08-01",
          venue="Melbourne Cricket Ground",target=None,scope="International")
ONE=dict(runs=1,bat=1,legal=True,wicket=False,extras=0)

class MatchTests(unittest.TestCase):
    def test_order_invariance(self):
        for extra,balls in (({},[]),(dict(team="India"),[ONE]*58)):
            a=mf.forecast(dict(BASE,**extra),balls)
            b=mf.forecast(dict(BASE,teams=BASE["teams"][::-1],**extra),balls)
            self.assertEqual(a["status"],"Enabled")
            self.assertAlmostEqual(a["win1"],b["win2"])
            self.assertAlmostEqual(a["win2"],b["win1"])
            self.assertAlmostEqual(a["tie"]+a["win1"]+a["win2"],1.)
            self.assertGreater(a["tie"],0.)
            self.assertEqual(a["score_interval"],b["score_interval"])

    def test_ignores_future_metadata(self):
        a=dict(BASE,team="India")
        b=dict(a,result="Australia",winner="Australia",toss={"winner":"India"},innings=[315,312],
               lineups={"Australia":["New player"]},final=123,balls=[dict(ONE,wicket=True)]*20)
        self.assertEqual(mf.forecast(a,[ONE]*50),mf.forecast(b,[ONE]*50))

    def test_abstentions(self):
        for update in (dict(target=56),dict(date="2025-12-31"),dict(reason="Revised target"),
                       dict(team="Other"),dict(number=2),dict(teams=["A","A"]),
                       dict(format="Test"),dict(format="T10"),dict(gender=None),
                       dict(origin="Live"),dict(date=None),dict(super_over=True)):
            a=mf.forecast(dict(BASE,**update),[])
            self.assertIsNone(a["win1"])
            self.assertNotEqual(a["status"],"Enabled")
        for balls in ([ONE]*120,[dict(ONE,wicket=True)]*10,[dict(ONE,runs=3)]):
            self.assertIsNone(mf.forecast(dict(BASE,team="India"),balls)["win1"])
        self.assertEqual(mf.forecast(dict(BASE,teams=["X","Y"]),[])["status"],"Withheld")

    def test_live_no_dated_future_access(self):
        with patch.object(mf,"review",side_effect=FileNotFoundError):
            self.assertEqual(mf.forecast(BASE,[])["status"],"Enabled")
            self.assertEqual(mf.forecast(dict(BASE,date="2026-12-15",origin="Live"),[])["status"],"Unavailable")
        live=dict(BASE,date="2026-12-15",origin="Live",team="India")
        live.pop("teams")
        live["name"]="India vs Australia"
        a=mf.forecast(live,[ONE]*68)
        self.assertEqual(a["scope"],"Post-test research")
        self.assertEqual(a["status"],"Enabled")

    def test_rating_publication_delay(self):
        d=date.fromisoformat(BASE["date"]).toordinal()
        state=History()
        for score in (120,140):
            state.settle(d,"T20","A","B","Ground","Domestic",score,1.)
        self.assertEqual(mf.team(state.timeline,"A",d)[-1],0)
        self.assertEqual(mf.team(state.timeline,"A",d+1)[-1],0)
        self.assertEqual(mf.team(state.timeline,"A",d+2)[-1],2)
        before=mf.team(state.timeline,"A",d+2)
        state.settle(d+2,"T20","A","B","Ground","Domestic",70,0.)
        self.assertEqual(before,mf.team(state.timeline,"A",d+2))

    def test_injected_future_cannot_change_earlier_state(self):
        day=date.fromisoformat(BASE["date"]).toordinal()
        args=("T20",day,"India","Australia",BASE["venue"],"International")
        db=mf.models()["T20/male"]["timeline"]
        original=mf.context(db,*args)
        altered=copy.deepcopy(db)
        for snapshots in altered.values():
            for row in snapshots:
                if row[0]>day:row[1:]=[0.]*(len(row)-1)
        self.assertEqual(original,mf.context(altered,*args))

    def test_independent_interval_screen(self):
        m=dict(BASE,team="India",format="ODI",date="2026-12-15")
        item=mf.forecast(m,[ONE]*100)
        self.assertIsNone(item["win1"])
        interval=item["score_interval"]
        self.assertTrue(100<=interval["low"]<=interval["mean"]<=interval["high"])
        self.assertGreater(interval["n"],0)

    def test_all_cutoffs_and_locks(self):
        report=json.loads((Path(__file__).with_name("match_report.json")).read_bytes())
        self.assertEqual(len(report["groups"]),8)
        for name,table in report["groups"].items():
            model=mf.models()[name]
            self.assertEqual(digest_obj({k:v for k,v in model.items() if k!="timeline"}),table["lock_sha256"])
            self.assertEqual(mf.review(name),table["future"])
            self.assertEqual(model["gates"],table["gates"])
            for key,v in table["gates"].items():
                self.assertEqual(v,choose(key,table["selection"][key]))
                self.assertEqual(table["future"][key],choose(key,table["test"][key],v))
                if table["future"][key]["passed"]:self.assertTrue(v["passed"])
            self.assertTrue(all(all(a[0]<=b[0] for a,b in zip(snapshots,snapshots[1:]))
                                for snapshots in model["timeline"].values()))

