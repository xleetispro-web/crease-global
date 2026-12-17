"""Isolated synthetic mechanics tests. No weather observations or accuracy claims."""
from copy import deepcopy
from datetime import datetime,timedelta,timezone
import json,math,sqlite3,time
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import condition_engine as ce
import condition_features as columns
import condition_paths as paths
import condition_training as fit
import condition_eval
import engine_global as engine
import engine_verify,horizons,oversight,world

def delivery(i,runs=None):
    r=(0,2,1,1,0,4)[i%6] if runs is None else runs
    return dict(runs=r,bat=r,extras=0,legal=True,wicket=False,batter="Synthetic Bat A",
                non_striker="Synthetic Bat B",bowler="Synthetic Bowl "+str(i//6%3),
                batter_id="000000a1",non_striker_id="000000a2",bowler_id="000000b1")

def fixture(fmt="T20",gender="male",target=None,count=14,trials=80,balls=None):
    m=dict(format=fmt,gender=gender,venue="Synthetic closed ground",team="Synthetic Team A",
           competition="Synthetic example",date="2026-07-01",target=target)
    if balls is None:balls=[delivery(i) for i in range(count)]
    p=engine.forecast(balls,fmt,target,gender=gender,date=m["date"],venue=m["venue"],
                      competition=m["competition"],team=m["team"],trials=trials)
    if not p.get("verified"):raise AssertionError("Unusable synthetic input")
    p["expanded"]=horizons.forecast(m,balls)
    p["clock"]=oversight.clock(balls)
    if not target:
        p["match"]=dict(team1="Synthetic Team A",team2="Synthetic Team B",status="Enabled",
                         win1=.49,win2=.49,tie=.02,brier=.41,baseline_brier=.44)
    p["review"]=oversight.inspect(p,m,balls)
    return m,balls,p

def snapshot(**x):
    return dict(values=x,records=[],forecast={},sources={},news=[],conflicts=[],cutoff=1000)

def artifact(vectors,fmt="T20",gender="male",terms=None,targets=None,persistence=None):
    """Deliberate nonzero test weights. This object is never installed in a user profile."""
    if terms is None:terms={"condition/wet_ball":[.5,.5,.08]}
    if targets is None:targets=(*ce.DELIVERY,*ce.HORIZON,"match")
    values={k:[row[k] for row in vectors if k in row] for f in vectors for k in f if k.startswith("condition/")}
    ranges={k:[min(v),max(v)] for k,v in values.items()}
    arm={"ranges":ranges,"support":{fit.signature(f):8 for f in vectors},
         "offset":0.,"terms":terms,"games":32,"rows":700}
    return dict(version="synthetic-only",operational=False,groups={fmt+"/"+gender:dict(
        targets={k:deepcopy(arm) for k in targets},persistence=persistence or {})})

class ConditionMechanics(TestCase):
    def setUp(self):
        self.folder=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(world,"library",return_value=self.folder/"empty.db"))

    def test_dry_damp_wet_and_unknown_on_identical_prefix(self):
        m,b,p=fixture()
        original=deepcopy(p)
        xyz=[snapshot(wet_ball=False,pitch="dry"),snapshot(wet_ball=False,pitch="damp"),
             snapshot(wet_ball=True,pitch="damp"),snapshot()]
        xs=[ce.features(m,b,p,s) for s in xyz]
        self.assertIn("condition/pitch/dry",xs[0])
        self.assertIn("condition/pitch/damp",xs[1])
        self.assertEqual(xs[0]["condition/wet_ball"],0)
        self.assertEqual(xs[2]["condition/wet_ball"],1)
        self.assertNotIn("condition/wet_ball",xs[3])
        self.assertIn("missing/wet_ball",xs[3])
        model=artifact(xs[:3],terms={"condition/wet_ball":[.5,.5,.06],"condition/pitch/damp":[0.,1.,.01]})
        dry,damp,wet,unknown=[ce.predict(m,b,p,s,f,model) for s,f in zip(xyz,xs)]
        for row in (dry,damp,wet):
            self.assertEqual(row["status"],"Shadow")
            self.assertTrue(engine_verify.verify(row,p["clock"]["score"],0,None))
            self.assertEqual(row["targets"],ce.targets(row))
            self.assertEqual(row["persistence"]["mode"],"Duration sensitivity only")
            self.assertGreater(row["persistence"]["retained_attempts"],row["trials"])
            self.assertGreater(row["persistence"]["unknown_attempts"],0)
            json.dumps(row,allow_nan=False)
        self.assertNotEqual(wet["probs"],dry["probs"])
        self.assertEqual(unknown["status"],"Unavailable")
        self.assertFalse(unknown["used"] or unknown["targets"])
        self.assertEqual(p,original)

    def test_joint_signals_correct_targets_and_label_forecasts(self):
        m,b,p=fixture()
        snap=snapshot(wet_ball=True,pitch="damp",style="spin",ball_age=14,bowler=b[-1]["bowler"],
                      humidity=87.2,dew_risk="high",wind_kmh=14,ground_dew=True)
        snap.update(news=["Injury|batting|out","Injury|batting|out","Expert|ground|batting"],
                    forecast={"dew_risk":"high","air_c":22.9})
        f=ce.features(m,b,p,snap)
        self.assertTrue(condition_eval.feature_map(f))
        self.assertNotIn("condition/air_c",f)
        self.assertEqual(f["condition/forecast_air_c"],22.9)
        self.assertNotIn("condition/forecast_dew_risk/high",f)
        self.assertNotIn("condition/dew_probability",f)
        self.assertNotIn("condition/news/Expert|ground|batting",f)
        self.assertIn("cross/wet_ball*spell",f)
        self.assertIn("joint/style/spin*wet_ball",f)
        self.assertIn("joint/ball_age*style/spin",f)
        terms={"joint/pitch/damp*wet_ball":[0,1,.03],"cross/wind_kmh*progress":[0,5,.02],
               "condition/forecast_air_c":[20,4,.01],"joint/news/Injury|batting|out*wet_ball":[0,1,.01]}
        self.assertTrue(set(terms)<=set(f))
        model=artifact([f],terms=terms)
        result=ce.predict(m,b,p,snap,f,model)
        self.assertEqual(result["status"],"Shadow")
        self.assertEqual(set(result["used"]),{"pitch","wet_ball","wind_kmh","forecast_air_c","news"})
        base=ce.targets(p,m,b)
        self.assertIn("runs",base)
        for key in ("runs","wicket","extras","boundary","current","next","6","10","12","innings","match"):
            expected=fit.estimate(model,"T20","male",f,key,base[key])
            self.assertAlmostEqual(result["targets"][key],expected,places=5)
        for key in ("current","next","6","10","12","innings"):
            self.assertIn(key,result["expanded"]["horizons"])
        match=result["match"]
        self.assertAlmostEqual(match["win1"]+match["win2"]+match["tie"],1.)
        self.assertEqual(match["tie"],p["match"]["tie"])
        self.assertNotIn("conformal",result["innings"])
        # A mismatch with a known bowler suppresses an otherwise valid delivery-specific style.
        snap["values"]["bowler"]="Some other bowler"
        self.assertNotIn("condition/style/spin",ce.features(m,b,p,snap))

    def test_empirical_transition_paths_and_horizons(self):
        m,b,p=fixture(trials=140)
        s=snapshot(wet_ball=True)
        s.update(sources=dict(wet_ball="fixture-only"),records=[
            dict(proof="fixture-only",kind="observed",valid=997,observed=997,received=998,expires=1050)])
        x=ce.features(m,b,p,s)
        y=ce.features(m,b,p,snapshot(wet_ball=False))
        def simulate(wet_rate):
            rates=dict(wet_ball=dict(wet=wet_rate,dry=.9999999,survival=.8,n=85))
            model=artifact([x,y],targets=["runs"],terms={"condition/wet_ball":[.5,.5,.4]},persistence=rates)
            return ce.predict(m,b,p,s,x,model)
        long=simulate(.9999999)
        short=simulate(.000001)
        self.assertEqual(long["probs"],short["probs"])
        self.assertEqual(long["persistence"]["mode"],"Estimated transitions")
        self.assertGreater(short["persistence"]["changed_attempts"],0)
        self.assertGreater(long["persistence"]["retained_attempts"],p["trials"]*12)
        self.assertGreater(long["persistence"]["adjusted_tables"],0)
        for key in ("current","next","6","10","12","innings"):
            self.assertGreater(long["targets"][key],short["targets"][key],key)
        self.assertEqual(long,simulate(.9999999))

    def test_chase_completion_illegal_balls_and_free_hit_support(self):
        balls=[delivery(i) for i in range(15)]
        balls.append(dict(delivery(16,0),runs=1,extras=1,legal=False,noball=1))
        balls.append(dict(delivery(17,0),runs=1,extras=1,legal=False,wide=1))
        m,b,p=fixture(target=110,balls=balls)
        s=snapshot(wet_ball=True)
        f=ce.features(m,b,p,s)
        self.assertEqual((f["context/free"],f["context/legal"]),(1,15))
        result=ce.predict(m,b,p,s,f,artifact([f]))
        self.assertTrue(engine_verify.verify(result,p["clock"]["score"],0,110))
        self.assertEqual(result["over"]["balls_left"],3)
        self.assertIsNone(result["match"])
        self.assertIn("chase",result["expanded"]["horizons"])
        table=ce._prepared(p,m,b)[5]
        new=paths.joint(table,{"runs":1.3})
        self.assertTrue(new)
        self.assertTrue(set(new)<=set(table))
        self.assertFalse(any(k[3] and not k[8] for k in new))
        self.assertIsNone(paths.joint(table,{"runs":100}))
        late=[delivery(i,0) for i in range(119)]
        m,b,p=fixture(target=1,balls=late)
        f=ce.features(m,b,p,s)
        result=ce.predict(m,b,p,s,f,artifact([f],targets=["extras"]))
        self.assertIsNone(result["next_over"])
        self.assertEqual(result["increments"],{})
        self.assertTrue(engine_verify.verify(result,0,0,1))

    def test_all_format_and_gender_partitions(self):
        for fmt in ("T20","Hundred","List A","ODI"):
            for gender in ("male","female"):
                with self.subTest(fmt=fmt,gender=gender):
                    m,b,p=fixture(fmt,gender,trials=12)
                    s=snapshot(wet_ball=True)
                    f=ce.features(m,b,p,s)
                    outcome=ce.predict(m,b,p,s,f,artifact([f],fmt,gender,targets=["wicket","extras"]))
                    self.assertEqual(outcome["status"],"Shadow")
                    self.assertTrue(engine_verify.verify(outcome,p["clock"]["score"],0,None))
                    self.assertEqual(outcome["over"]["balls_left"],1 if fmt=="Hundred" else 4)

    def test_unsupported_combinations_stale_input_and_model_absence(self):
        m,b,p=fixture()
        original=deepcopy(p)
        s=snapshot(wet_ball=True,humidity=81)
        f=ce.features(m,b,p,s)
        model=artifact([f])
        for t in (snapshot(wet_ball=False,humidity=81),snapshot(wet_ball=True,humidity=82),
                  snapshot(wet_ball=True,humidity=81,pitch="dry"),dict(s,conflicts=["wet_ball"])):
            row=ce.predict(m,b,p,t,ce.features(m,b,p,t),model)
            self.assertEqual(row["status"],"Unavailable")
        for match,mdl in ((m,None),(dict(m,gender="female"),model),(dict(m,format="T10"),model),
                          (dict(m,format="Test"),model),(dict(m,method="DLS"),model)):
            self.assertFalse(ce.predict(match,b,p,s,f,mdl)["targets"])
        self.assertEqual(ce.features(m,b[:-1],p,s),{})
        model["groups"]["T20/male"]["targets"]["runs"]["support"].clear()
        self.assertFalse(fit.supported(model,"T20","male",f,"runs"))
        self.assertEqual(p,original)

    def test_numeric_snapshot_to_shadow_with_real_aggregator(self):
        import core,conditions
        m,b,p=fixture()
        m["name"]="Synthetic Team A vs Synthetic Team B"
        stamp=datetime(2026,7,1,17,tzinfo=timezone.utc).timestamp()
        key="live-example"
        with closing(sqlite3.connect(":memory:")) as db:
            db.row_factory=sqlite3.Row
            db.executescript((Path(__file__).with_name("schema.sql")).read_text())
            conditions.init(db)
            core.register(db,key,dict(m,balls=b),"Live",len(b))
            db.execute("update matches set stamp=?",(stamp,))
            blocks=[dict(kind="estimate",valid=stamp-2,values=dict(air_c=26.4,humidity=82,dew_c=22)),
                    dict(kind="forecast",valid=stamp+3600,values=dict(air_c=25,humidity=84))]
            conditions.weather(db,key,m,blocks,stamp,20,75)
            snap=conditions.snapshot(db,key,m,stamp)
            features=ce.features(m,b,p,snap)
            self.assertEqual(features["condition/humidity"],82.)
            self.assertEqual(features["condition/forecast_humidity"],84.)
            self.assertAlmostEqual(features["condition/spread_c"],4.4)
            arm=artifact([features],terms={"condition/spread_c":[4.,2.,.1]},targets=["runs"])
            result=ce.predict(m,b,p,snap,features,arm)
            self.assertEqual(result["used"],["spread_c"])
            self.assertNotEqual(ce.targets(p,m,b)["runs"],result["targets"]["runs"])
            self.assertEqual(ce.features(dict(m,venue="Other ground"),b,p,snap),{})
            expired=conditions.snapshot(db,key,m,stamp+3700)
            empty=ce.features(m,b,p,expired)
            self.assertFalse(any(k.startswith("condition/") for k in empty))
            self.assertFalse(ce.predict(m,b,p,expired,empty,arm)["targets"])

    def test_historical_matchup_and_form_exclude_same_day_and_future(self):
        # Tiny local archive analogue with a prior game, one on the cutoff day and a future game.
        m,b,p=fixture()
        b[-1]=delivery(14,0)
        p["clock"]=oversight.clock(b)
        s=snapshot(wet_ball=True)
        db=self.folder/"empty.db"
        with closing(sqlite3.connect(db)) as c:
            c.executescript("""create table games(id,date,end,format,gender,reason,venue,vid,innings);
                create table stats(id,pid,r,b,conceded,legal,attempts);""")
            for i,day in enumerate(["2026-06-29",m["date"],"2026-07-02"]):
                runs=20 if i==0 else 1000
                c.execute("insert into games values(?,?,?,?,?,?,?,?,?)",
                    (str(i),day,day,"T20","male","",m["venue"],"ground",json.dumps([["A",runs]])))
                c.execute("insert into stats values(?,?,?,?,?,?,?)",(str(i),"000000a1",runs,10,0,0,0))
                c.execute("insert into stats values(?,?,?,?,?,?,?)",(str(i),"000000b1",0,0,runs,10,10))
            c.commit()
        raw={"info":{"registry":{"people":{"A":"000000a1","B":"000000b1"}}},
             "innings":[{"overs":[{"deliveries":[dict(batter="A",bowler="B",runs={"batter":4})]}]}]}
        with patch.object(world,"raw",return_value=raw) as data:
            x=ce.features(m,b,p,s)
            data.assert_called_once_with("0")
        self.assertEqual(x["context/bat_form"],2)
        self.assertEqual(x["context/bowl_form"],2)
        self.assertEqual(x["context/pair_rate"],4)
        self.assertEqual(x["cross/wet_ball*pair_rate"],4)
        self.assertAlmostEqual(x["context/venue_rate"],20/120)

    def test_real_fitter_to_engine_on_synthetic_outcomes(self):
        m,b,p=fixture()
        signals=[snapshot(wet_ball=False),snapshot(wet_ball=True)]
        vectors=[ce.features(m,b,p,x) for x in signals]
        rows=[]
        first=datetime(2026,1,1,tzinfo=timezone.utc)
        for day in range(60):
            stamp=first+timedelta(days=day)
            for pos in range(24):
                wet=(pos//3+day)%2
                t=stamp.timestamp()+pos*30
                rows.append(dict(authorized=True,authorization="a"*64,game="synthetic"+str(day),
                    format="T20",gender="male",day=stamp.date().isoformat(),innings=1,pos=pos,
                    cutoff=t,event=t+1,settled_at=t+2,features=vectors[wet],
                    base={"current":4.},actual={"current":1+6*wet}))
        now=(first+timedelta(days=65)).timestamp()
        self.assertTrue(fit.refresh(self.folder,rows,now)["active"])
        model=fit.load(self.folder,now)
        self.assertEqual(ce.predict(m,b,p,signals[0],vectors[0],model)["status"],"Unavailable")
        for s in signals:s["cutoff"]=now+1
        outputs=[ce.predict(m,b,p,s,f,model) for s,f in zip(signals,vectors)]
        self.assertTrue(all(r["status"]=="Shadow" for r in outputs))
        self.assertGreater(outputs[1]["targets"]["current"],outputs[0]["targets"]["current"])
        self.assertTrue(all("wicket" not in r["targets"] for r in outputs))

