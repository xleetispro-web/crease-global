"""Failure, idempotency, evidence and forecast cutoff tests. No external network."""
import datetime as dt,time,unittest,tempfile,sqlite3,json
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
import core,network39 as net,news39,lab39,prior39 as pr,memory37 as m,archive29 as ar,control39,weather36
class Network(unittest.TestCase):
    def setUp(self):
        d=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(core,'DATA',Path(d)))
        self.c=c=self.enterContext(closing(m.open_db()))
        net.setup(c);lab39.init(c)
        self.now=time.time()
    def test_registry(self):
        import intelligence
        workers=control39.report()['workers']
        self.assertEqual(len(workers),18)
        self.assertEqual(set(range(1,19)),{k for v in net.LANES.values()for k in v})
        for label,_ in intelligence.MODULES:self.assertTrue(any(label in s['modules']for s in workers),label)
    def test_one_bad_record_and_duplicate(self):
        c=self.c
        with c:
            self.assertEqual(net.add(c,'facts',7),1)
            self.assertEqual(net.add(c,'facts',7),0)
            net.add(c,'facts',8)
        def fake(c,lane,k,stop):
            m.store(c,str(k),k)
            if k==7:raise ValueError()
            return {15:1}
        with patch.object(net,'handle',fake):
            self.assertEqual(net.batch(c,'facts',lambda:False),(1,1))
            self.assertEqual(net.batch(c,'facts',lambda:False),(0,0))
            self.assertEqual(m.state(c,'8'),8)
            self.assertIsNone(m.state(c,'7'))
            for i in range(3):
                self.assertGreaterEqual(c.execute("select next from queue39 where k=7").fetchone()[0],self.now+180*2**i)
                with c:c.execute('update queue39 set next=0 where k=7')
                self.assertEqual(net.batch(c,'facts',lambda:False),(0,1))
            self.assertEqual(c.execute('select tries from dead39').fetchone()[0],4)
            self.assertEqual(net.batch(c,'facts',lambda:False),(0,0))
    def test_interrupt(self):
        c=self.c
        with c:
            net.add(c,'research','a')
            c.execute("update queue39 set state='Running',started=1")
        with closing(m.open_db())as d,d:
            net.recover(d);net.recover(d)
            self.assertEqual(tuple(d.execute('select state,tries,error from queue39').fetchone()),('Retry',1,'Interrupted lease'))
    def test_stale(self):
        with self.c:m.store(self.c,'master39',{'at':1})
        self.assertTrue(control39.report()['master']['stale'])
    def test_server_gate(self):
        (core.DATA/'server35.flag').touch()
        with patch.object(net,'setup',side_effect=AssertionError()):net.tick(self.c)
    def test_prefix(self):
        q=[.04]*6;x=[0.]*29;v=[0.]*35
        a=pr.Prefix();levels=[0.]*16
        def predict():return a.vector(levels,'a','b',x,q,v,0)
        start=predict();self.assertEqual(len(start),len(pr.LABELS))
        a.add('a','b',4,4,False,True)
        self.assertNotEqual(predict(),start)
        a.add('a','b',1,0,False,False)
        self.assertEqual(a.n,1)
        a.add('a','b',0,0,'caught',True)
        self.assertEqual(a.n,0)
    def test_parent_fallback(self):
        sums={};pr.update(sums,[1,'X','stadium','S1',10,30,1,3,5])
        pr.update(sums,[1,'Y','stadium','S2',10,6,2,0,8])
        r=pr.prior(sums,1,'X','elsewhere','S3')
        self.assertTrue(any(r[2:6]));self.assertFalse(any(r[6:]))
        self.assertFalse(any(pr.prior(sums,2,'X','stadium','S1')[2:]))
    def test_no_future_joins(self):
        rows=[dict(id=1,day='2024-05-01',g='T20/male',site='v',comp='X')]
        events=[['2024-05-01',1,'X','v','2024',5,20,0,3,1]]
        with patch.object(pr,'history',return_value=iter(events)),patch.object(pr,'meta',side_effect=lambda c,r,s:dict(s)):
            self.assertEqual(list(pr.snapshots(None,rows))[0][1],{})
    def test_input_bounds(self):
        for q in ({'op':'control39','where':'query'},{'pid':True},{'league':'x'*201},{'pid':'../private','day':'2026-01-01','format':'T20/male'}):
            with self.assertRaises(ValueError):control39.lookup(q)
    def test_editorial(self):
        c=self.c;day='2024-06-01';site=m.ground('X')
        with c:
            permit=m.grant(c,'owner-original','test',dict(train=True,retain=True))
            row=dict(game='12',sha='abc',ground='X',day=day,end=day,cohort='T20/male',competition='ABC',attempts=1)
            m.incoming(c,row,ar.pack([]),{'aa123456':m.empty()},'owner','v')
            x=dict(game='12',sha='abc',site=site,topic='expert',player='aa123456',observed=1,published=2,reviewed=True,status='opinion',confidence=.8)
            def ingest(**args):return news39.import_items(c,[dict(x,**args)],permit,'https://example.org')
            self.assertEqual(ingest(),1);self.assertEqual(ingest(),0)
            self.assertEqual(net.evidence(c,1),{15:1})
            for fields in (dict(topic='unknown'),dict(status='confirmed'),dict(published=self.now+5000),dict(site='bad'),dict(player='00000000')):
                with self.assertRaises(ValueError):ingest(**fields)
            self.assertEqual(ingest(status='withdrawn'),1)
            self.assertEqual(net.evidence(c,2),{15:0})
    def test_cloud_cover(self):
        day='2026-01-01';obj=dict(latitude=0,longitude=0,utc_offset_seconds=0)
        obj['hourly']={k:[1]*24 for k in weather36.FIELDS}
        obj['hourly'].update(time=[day+f'T{i:02d}:00'for i in range(24)],cloud_cover=[81]*24,shortwave_radiation=[200]*24)
        obj['hourly_units']={k:v[0]for k,v in weather36.FIELDS.items()}
        obj['hourly_units'].update(cloud_cover='%',shortwave_radiation='W/m²')
        z=weather36.parse(obj,dict(lat=0,lon=0,venue='field'),day,1)
        self.assertEqual(z['sky'],dict(cloud_cover=81,shortwave_radiation=200))
        self.assertEqual(len(z['x']),7)

    def test_reserve_after_pacing(self):
        import radar27
        # Legacy budget is paced per day. Protect 100 of 1,000 against the whole period.
        cfg=dict(pin='test',limit=1000)
        with patch('trial31.expire'),patch.object(radar27,'path',return_value=core.DATA),patch.object(radar27.r.worker,'offline',return_value=False),patch.object(radar27,'authority',return_value=cfg),patch.object(radar27.r,'_pilot_check'),patch.object(radar27.r,'_path',return_value=':memory:'),patch.object(radar27,'caps',return_value=dict(available=10,reserve=50,remaining_after_reserve=51)),patch.object(radar27.r,'_evaluate') as call:
            self.assertIsNone(radar27.tick())
            call.assert_not_called()

