"""Isolated scorebook, live gate, permissions and transfer regression tests."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from contextlib import closing
import json,time,math
import quality_players as qp,roles30,core,worker,policy29
import adaptive30 as ad,archive29 as ar,study30,windows30,loop29,features29
class Scorebook(TestCase):
    def test_counts(self):
        d=study30.historical()
        self.assertNotIn('candidate',d)
        with self.assertRaisesRegex(ValueError,'Stale replay code'):study30.artifact()
        self.assertEqual(d['audit']['counts'],[10629737]*6)
        self.assertEqual(len(set(d['audit']['hashes'])),6)
        self.assertEqual(sum(v['n'] for g,v in d['proof'].items() if g in d['versions']),1006423)
        for name in features29.NAMES:
            p=d['proof']['All']['models'][name]
            self.assertEqual(p['before']['n'],993255)
            self.assertEqual(p['before']['n'],p['after']['n'])
        self.assertEqual(len([k for k in d['windows']['groups'] if k.startswith('wpl/')]),22)
    def test_customer(self):
        z=study30.customer(dict(format='T20',category='female'))
        self.assertTrue(0<z['hit']<1)
        self.assertFalse({'code','terms','candidate','versions','engines'}&set(z))
        self.assertEqual(study30.customer(dict(format='T10',category='male')), {})
    def test_median(self):
        import residual30 as rs
        m=dict(format='T20',gender='male',competition='Big Bash League',date='2026-12-17')
        b=[dict(legal=True,runs=1)]*60
        t=rs.estimate(m,b,150,'sample')
        self.assertGreaterEqual(t['n'],5)
        self.assertTrue(rs.eligible(t,150,'sample',time.time()))
        self.assertFalse(rs.eligible(t,150,'sample',t['issued']-10))
        self.assertFalse(rs.eligible(t,150,'other',time.time()))
        self.assertFalse(rs.eligible(t,151,'sample',time.time()))
        self.assertEqual(rs.estimate(dict(m,date='2026-12-16'),b,150,'s'),{})
        self.assertEqual(rs.estimate(dict(m,date='2027-01-01'),b,150,'s'),{})
        self.assertEqual(rs.estimate(dict(m,competition='Unknown'),b,150,'s'),{})
        self.assertEqual(rs.estimate(dict(m,revised=True),b,150,'s'),{})
        self.assertEqual(rs.estimate(m,b[:-1],150,'s'),{})
        self.assertEqual(rs.estimate(m,b+[dict(legal=False,runs=1)],150,'s'),{})
    def test_labels(self):
        b=lambda runs=0,legal=True:dict(runs=runs,legal=legal)
        p=[b(1)]*6+[b(2)]*5+[b(1,False)]
        a=[b(1,False),b(4),b(2,False),b(3)]+[b()]*5+[b(6)]
        r=windows30.actual(p,a,6)
        self.assertEqual([r[k] for k in ('current','current_total','next','2','innings')],[5,16,5,16,33])
        self.assertEqual(windows30.actual(p,a[:1],6)['next'],0)
    def test_five_ball_unit(self):
        p=[dict(runs=2,legal=True)]*4
        self.assertEqual(windows30.actual(p,p,5)['next'],6)
class Isolated(TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',self.root))
    def test_no_unconditional_limits(self):
        core.init()
        with core.db() as c:c.execute("update settings set value=1 where key='daily_requests'")
        host='api.open-meteo.com'
        worker.reserve(host)
        self.assertRaises(ValueError,worker.reserve,host)
        (self.root/'provider-policy29').write_bytes(policy29.POLICY)
        worker.reserve(host)
        with patch.object(policy29,'weather',side_effect=ValueError('Quota')):
            self.assertRaises(ValueError,worker.reserve,host)
        with core.db() as c:
            self.assertEqual(c.execute('select count(*) from usage').fetchone()[0],2)
            c.execute("update settings set value=0 where key='daily_requests'")
        self.assertRaises(ValueError,worker.reserve,host)
    def test_disjoint(self):
        self.assertIsNone(ad.fit([]))
        self.assertIsNone(ad.fit([('x','g',1,[.05]*6)]*1600))
    def test_daily(self):
        for k in ['library.db','provider-policy29','six29.db']:(self.root/k).touch()
        now=time.time()
        state={'six':dict(stamp=now,status='OK')}
        self.assertTrue(loop29.due(self.root,state,now))
        with patch.object(loop29,'refresh',return_value=False):loop29.run(self.root,state)
        self.assertFalse(loop29.due(self.root,state,now+60))
        self.assertTrue(loop29.due(self.root,state,now+90000))
    def test_adaptive(self):
        rows=[(f'2025-01-{1+i//3:02}',str(i),int(j==3),[.02,.04,.07,.05,.1,.08],.055,{},1,.05) for i in range(90) for j in range(20)]
        db=self.enterContext(closing(ar.connect(self.root)))
        db.execute("insert into models(cohort,version)values('T20/male','v')")
        ad.update(db,{'v':rows},2,'auth')
        row=ar.read(db,'arm30/v')
        self.assertEqual((row['trained'],row['calibration']),(1200,600))
        self.assertAlmostEqual(sum(row['weights']),1)
        db.commit()
        doc={'version':'v','probabilities':rows[0][3]}
        with patch('condition_ledger._policy',return_value={'token':'other'}):
            self.assertEqual(ad.receipt(self.root,doc,5),{})
        with patch('condition_ledger._policy',return_value={'token':'auth'}):
            item=ad.receipt(self.root,doc,5)
            self.assertEqual(item['weight'],0)
        ad.update(db,{'v':rows},7,'auth')
        self.assertEqual(ad.history(db)['groups'][0]['scored'],0)
        future=[('2025-02-01','new',0,rows[0][3],.05,item,6,.05)]
        ad.update(db,{'v':rows+future},8,'auth')
        self.assertEqual(ad.history(db)['groups'][0]['scored'],1)
        self.assertFalse(ar.read(db,'arm30/v').get('accepted'))
        ad.update(db,{'v':rows[1:]+future},9,'auth')
        self.assertTrue(ar.read(db,'arm30/v')['disabled'])
        self.assertIsNone(ar.read(db,'choice/T20/male'))
    def test_transfers(self):
        f=dict(id=12,date='2025-01-04',gender='male',team_ids=[1,2],teams=['Home','Visitors'])
        key=qp.key('male',1);sig=roles30.signed('male',1,'A One')
        h={}
        for i in range(1,4):
            d='2025-01-0'+str(i)
            h[str(i)]=dict(fixture=i,days=d,rows=[[key,'away','abcdef01',str(i),d,4]],signatures={key:[sig,9]})
        with patch.object(qp,'lineup',return_value={1:('A One',1)}):
            self.assertEqual(roles30.resolve(f,h,{}),{'1':['A One','abcdef01',1]})
            self.assertFalse(roles30.resolve(dict(f,date='2025-01-03'),h,{}))
            h['1']['signatures'][key][0]='unconfirmed'
            self.assertFalse(roles30.resolve(f,h,{}))
            h['1']['signatures'][key][0]=sig
            h['1']['rows'][0][2]='abcd0000'
            self.assertFalse(roles30.resolve(f,h,{}))
    def test_automatic_derived_ledger(self):
        g={'2':{'fixture':2}}
        (self.root/'roles30.json').write_text(json.dumps(dict(at=1,games=g,digest=qp.digest([1,g]))))
        with patch.object(roles30,'extract',return_value={'fixture':3,'rows':[]}):
            roles30.remember({}, {}, self.root)
            now=time.time()
            roles30.remember({}, {}, self.root)
        self.assertEqual(roles30.snapshot(self.root,2),(g,1))
        self.assertIn('3',roles30.snapshot(self.root,now)[0])
        with patch.object(roles30,'extract',return_value={'fixture':3,'rows':[1]}):
            roles30.remember({}, {}, self.root)
        self.assertTrue(roles30.snapshot(self.root,time.time())[0]['3']['conflict'])
    def test_seal(self):
        p=self.root/'roles30.json'
        p.write_text(json.dumps(dict(at=3,games={'a':2},digest='corrupt')))
        self.assertEqual(roles30.load(self.root,2),{})
        self.assertRaises(ValueError,roles30.load,self.root,3)
