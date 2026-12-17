import unittest,sqlite3,tempfile,time,math
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import patch
from collections import defaultdict
import core,six29 as sx,features29 as f,loop29 as lp,archive29 as ar,radar27,policy29 as pol,train29,surface29 as surf

class Trial(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)
        p=patch.object(core,'DATA',self.path);p.start();self.addCleanup(p.stop)
        self.db=ar.connect(self.path);self.addCleanup(self.db.close)
    def test_study_and_rollback(self):
        def cases(p):
            return [(i//3,i,p,.06,.07,int(j==0)) for i in range(120) for j in range(20)]
        self.assertEqual(lp.decision(cases(.05))['action'],'Promote research model')
        self.assertEqual(lp.decision(cases(.2),True)['action'],'Rollback')
        self.assertEqual(lp.decision(cases(.05)[:1200])['action'],'Holding')
    def test_future(self):
        db=self.db
        db.execute('create table surface29(cohort,feature,values29)')
        db.execute('insert into surface29 values(?,?,?)',('T20/male','x',ar.pack([['2026-01-01','a',11,5,2,5],['2026-01-02','b',22,5,1,2],['2026-01-03','c',10,10,0,0]])))
        get,recent=surf.read(db,'T20/male','2026-01-02')
        self.assertEqual(get('x'),[11,5,2,5]);self.assertEqual(recent('x',20),get('x'))
        self.assertEqual(get('missing'),[0]*4)
        self.assertIsNone(surf.profile(get,'missing','middle',1)[0])
        self.assertFalse(surf.shadow('T20/male','2025-04-26','g',None,None,.1,False,0))
    def test_condition_matching(self):
        s=f.State('T20',1)
        def get(k):return {'pool':[9000,9000,400,3300],'v/X':[1400,1800,55,330],'a/A/higher':[13,18,1,3]}.get(k,[0]*4)
        env=surf.profile(get,'X','middle',1)
        self.assertEqual(env[0],'higher')
        z,n=surf.vector(env,s,'middle','A',None,get,lambda k,n:[0]*4)
        self.assertEqual(n,[13,0,0,0,0]);self.assertEqual(len(z),37)
        self.assertAlmostEqual(surf.score([0],.1,z),.1)
    def test_clock(self):
        for stamp in ('2026-11-01T07:05','2026-03-09T06:59','2026-12-31T08:01'):
            from context19 import project_reset
            t=datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc).timestamp()
            d=pol.google_day(t)
            self.assertLessEqual(d,t);self.assertGreater(project_reset(d+1),t)
    def test_allowance(self):
        self.assertFalse(pol.active());(self.path/'provider-policy29').write_bytes(pol.POLICY)
        self.assertTrue(pol.active())
        db=self.db;db.execute('create table scheduled(source,stamp)');db.execute('create table attempts(stamp)')
        grant=dict(at=12,expiry=50000,period=30,limit=1000,remaining=992)
        db.executemany('insert into attempts values(13)',[()]*501)
        self.assertEqual(radar27.caps(db,grant,15)['available'],491)
        db.executemany('insert into attempts values(13)',[()]*491)
        self.assertEqual(radar27.caps(db,grant,15)['available'],0)
        self.assertRaises(ValueError,radar27.caps,db,grant,52000)
        self.assertFalse(pol.rpd({'project_rpd':100}))
    def test_weather_link(self):
        import condition_features as cf
        p=dict(prefix="v1",six29=dict(state="v1",scope="Prospective shadow",weight=0,trained=12,built=13,
             surface=dict(weight=0,tag="similar",prior=[1000,1300,49,300],support=[92,80])))
        self.assertEqual(cf.ground_terms(p,dict(cutoff=12)),{})
        ctx=cf.ground_terms(p,dict(cutoff=14))
        out=cf.interactions(dict(forecast_humidity=70),ctx)
        self.assertEqual(out["cross/forecast_humidity*prior_ground_runs"],91)
        self.assertNotIn('condition/humidity',out)
        p["prefix"]="v2"
        self.assertEqual(cf.ground_terms(p,dict(cutoff=14)),{})
    def test_shadow_identity_guards(self):
        import quality_players as qp,json
        raw=[{'batter_id':'abc'}]
        self.assertIs(qp.shadow_balls(raw,dict(roles={'batter_id':'def'})),raw)
        mapped=qp.shadow_balls(raw,dict(roles={'bowler_id':'ghi'}))
        self.assertEqual(mapped[-1]['bowler_id'],'ghi')
        self.assertNotIn('bowler_id',raw[-1])
        folder=self.path/'pending-BBL-29';folder.mkdir()
        lock=folder/'approval29'
        lock.write_text(json.dumps([time.time()+100,'bad']))
        self.assertEqual(qp.experimental_roles({},time.time()),{})
        lock.write_text(json.dumps([1,'untrusted']))
        self.assertEqual(qp.experimental_roles({},time.time()),{})
    def test_weights(self):
        w=train29.mixture([[0.01]*6 for i in range(6)],[.03,.02,.01,0,0,0])
        self.assertEqual(w,[1.,0.,0.,0.,0.,0.])
        self.assertEqual(sum(train29.mixture([[.1]*6 for _ in range(6)],[.2]*6,3)),1)
    def test_issued_only(self):
        d=dict(state='z',weight=0,scope='Prospective shadow',independent=False,trained=1,built=8,
               probabilities=[.09]*6,blend=.09,version='00')
        x=dict(state_id='z',execution=dict(six29=d))
        out=defaultdict(list);sx.paired(x,0,out,7);self.assertFalse(out)
        sx.paired(x,1,out,9);self.assertEqual(len(out),7)
        d['scope']='Historical replay';sx.paired(x,0,out,10)
        self.assertTrue(all(len(a)==1 for a in out.values()))
    def test_promotion_guard(self):
        self.assertIsNone(sx.current(self.path,'T20/male','2030-01-01'))
        self.assertFalse(lp.due(self.path,{},time.time()))
        self.assertEqual(sx.compact({'held':'free hit'}),{})
