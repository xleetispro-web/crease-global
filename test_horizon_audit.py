"""In-memory tests of settlement clocks, ledger ordering, provenance and coverage."""
import hashlib,json,sqlite3,time,unittest
from pathlib import Path
import horizon_audit
import integrity

DOT=dict(runs=0,bat=0,extras=0,wicket=False,legal=True)
WICKET=dict(DOT,wicket=True)
ONE=dict(DOT,runs=1,bat=1)
WIDE=dict(DOT,runs=1,extras=1,wide=1,legal=False)

class SettlementTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.addCleanup(self.c.close)
        self.c.executescript(Path(__file__).with_name("schema.sql").read_text())
        self.t=time.time()-1000
        self.pos={}
    def start(self,key="a",pos=0,fmt="T20",mode="Replay",date="2025-03-01",target=None,raw="never read this"):
        meta=dict(format=fmt,gender="female",date=date,target=target,team="B" if target else "A",
                  match_id="100",number=2 if target else 1)
        self.pos[key]=pos
        self.c.execute("insert into matches values(?,?,?,?,?,?)",(key,json.dumps(meta),raw,pos,self.t,mode))
    def predict(self,key="a",mode="Replay",at=None,**extra):
        run=dict(status="Enabled",value=1,low=0,high=2)
        dist={"0":1.,"1":0.,"2":0.,"3":0.,"4":0.,"6":0.,"other":0.}
        ext={k:run for k in ("current","next","6","10","12","innings")}
        ext["ball"]=dict(status="Enabled",value=dist)
        ext["chase"]=dict(status="Enabled",value=.25)
        p=dict(origin=mode,verified=True,probs=dict(dist,wicket=.1),expanded=dict(horizons=ext),
             innings=dict(mean=1,low=0,high=5,win=.25,tie=.5,loss=.25),
             checkpoints={"5":dict(mean=2,low=0,high=3)})
        p.update(extra)
        self.t+=1
        self.c.execute("insert into predictions values(?,?,?,?,?)",(key,self.pos[key],at or self.t,"model",json.dumps(p)))
        integrity.append(self.c,"predictions",key,self.pos[key])
    def add(self,b=DOT,key="a",seal=True):
        i=self.pos[key]
        self.t+=1
        self.c.execute("insert into outcomes values(?,?,?,?)",(key,i,self.t,json.dumps(b)))
        if seal:integrity.append(self.c,"outcomes",key,i)
        self.pos[key]=i+1
        self.c.execute("update matches set pos=? where id=?",(i+1,key))
    def metrics(self):
        changes=self.c.total_changes
        tx=self.c.in_transaction
        self.c.execute("pragma query_only=on")
        try:
            r=horizon_audit.metrics(self.c)
        finally:
            self.c.execute("pragma query_only=off")
        self.assertEqual(self.c.total_changes,changes)
        self.assertEqual(self.c.in_transaction,tx)
        json.dumps(r,allow_nan=False)
        return {x["horizon"]:x for x in r}

    def test_remainder_and_incremental(self):
        self.start()
        self.predict()
        self.assertFalse(self.metrics())
        self.add(WIDE)
        self.assertEqual(self.metrics()["ball"]["loss"],2.)
        for _ in range(5):self.add()
        self.assertNotIn("current",self.metrics())
        self.add()
        self.assertEqual(self.metrics()["current"]["loss"],0.)
        self.assertNotIn("next",self.metrics())
        for _ in range(6):self.add(ONE)
        self.assertEqual(self.metrics()["next"]["loss"],5.)
        self.assertEqual(self.metrics()["next"]["coverage"],0.)
        for _ in range(23):self.add()
        self.assertNotIn("6",self.metrics())
        self.assertEqual(self.metrics()["Checkpoint 5"]["loss"],5.)
        self.add()
        result=self.metrics()
        self.assertEqual(result["6"]["loss"],6.)
        self.assertNotIn("innings",result)
        self.assertNotIn("chase",result)

    def test_hundred_and_early_closure(self):
        self.start(fmt="Hundred")
        self.predict()
        for _ in range(5):self.add(WICKET)
        self.assertIn("current",self.metrics())
        self.assertNotIn("next",self.metrics())
        for _ in range(5):self.add(WICKET)
        r=self.metrics()
        self.assertEqual(r["innings"]["coverage"],1.)
        self.assertEqual(r["12"]["n"],1)
        self.assertEqual(r["12"]["games"],1)

    def test_live_nonzero_clock_and_tie(self):
        self.start(mode="Live",pos=119,target=11)
        self.predict(mode="Live",clock=dict(score=9,legal=119,lost=2))
        self.add(ONE)
        def auth(op,table,column,*_):
            if (op,table,column)==(sqlite3.SQLITE_READ,"matches","balls"):return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        self.c.set_authorizer(auth)
        r=self.metrics()
        self.assertNotIn("next",r)
        self.assertNotIn("6",r)
        self.assertAlmostEqual(r["chase"]["loss"],.25**2)
        self.assertAlmostEqual(r["Regulation result"]["loss"],.375)
        self.assertEqual(r["innings"]["loss"],9.)
        self.assertEqual(r["chase"]["origin"],"Live")
        self.c.execute("insert into audit values(?,?,?,?)",(self.t,"feed","suspended","a Disagreement"))
        self.assertFalse(self.metrics())

    def test_match_needs_both_regulation_innings(self):
        self.start()
        self.predict(match=dict(status="Enabled",win1=.25,win2=.25,tie=.5,team1="A",team2="B",
                                score_interval=dict(mean=1,low=0,high=2)))
        for _ in range(10):self.add(WICKET)
        self.assertIn("First innings total",self.metrics())
        self.assertNotIn("Match result",self.metrics())
        self.start(key="b",target=1)
        self.predict(key="b")
        for _ in range(9):self.add(WICKET,key="b")
        self.assertNotIn("Match result",self.metrics())
        self.add(WICKET,key="b")
        self.assertAlmostEqual(self.metrics()["Match result"]["loss"],.375)
        self.c.execute("update matches set status='Conflict' where id='b'")
        self.assertNotIn("Match result",self.metrics())

    def test_preexisting_prefix_digest(self):
        prefix=[ONE]*5
        self.start(pos=5,raw=json.dumps(prefix+[DOT]*115))
        sha=hashlib.sha256(json.dumps(prefix,sort_keys=True).encode()).hexdigest()
        self.predict(prefix=sha)
        self.add()
        self.assertEqual(self.metrics()["current"]["loss"],1.)
        self.c.execute("update matches set balls=?",(json.dumps([DOT]*120),))
        self.assertEqual(self.metrics(),{})

    def test_invalid_chain_and_time(self):
        self.start()
        self.predict(at=self.t+3)
        self.add()
        self.assertFalse(self.metrics())
        self.predict()
        self.add()
        self.assertEqual(self.metrics()["ball"]["n"],1)
        self.c.execute("update outcomes set ball='{}'")
        self.assertFalse(self.metrics())

    def test_no_unsealed_or_conflicted_records(self):
        self.start(mode="Conflict")
        self.predict()
        self.add()
        self.assertFalse(self.metrics())
        self.c.execute("update matches set status='Replay'")
        self.assertIn("ball",self.metrics())
        self.add(seal=False)
        self.assertFalse(self.metrics())

    def test_no_unsettled_future_and_no_false_status(self):
        self.start(date="2099-01-01")
        self.predict()
        self.add()
        self.assertFalse(self.metrics())
        self.start("b")
        self.predict("b",mode="Live")
        self.add(key="b")
        self.assertFalse(self.metrics())

