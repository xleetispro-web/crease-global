"""Isolated synthetic transport, receipt, quota, scheduler and permission checks."""
import sqlite3,unittest,os,json,time,tempfile,threading
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
import core,efficiency53 as e,history53,transfer53 as tr,matrix53 as mx,manager35
import test_matrix53,test_release40,sync35,vault,release31 as rel

class Checks(unittest.TestCase):
    def test_seo_is_origin_bound(self):
        import guest44,viewer_edge34,portal40
        p={'primary':'test.example'}
        for host,index in [('test.example',True),('test.example',False),('other.example',True)]:
            env={'HTTP_HOST':host}
            enabled=host==p['primary'] and index
            with patch.object(guest44,'_reader'),patch.object(portal40,'get',return_value={'index':index,'canonical':'https://test.example'}):
                for path in ('/robots.txt','/sitemap.xml'):
                    self.assertTrue(viewer_edge34.allowed(dict(REQUEST_METHOD='GET',PATH_INFO=path)))
                    self.assertFalse(viewer_edge34.allowed(dict(REQUEST_METHOD='POST',PATH_INFO=path)))
                    self.assertFalse(viewer_edge34.allowed(dict(REQUEST_METHOD='GET',PATH_INFO=path+'/admin')))
                    status,body,kind=guest44.guest_index(env,lambda *args:args,p,path)
                    self.assertEqual(status,'200 OK')
                    self.assertEqual(b'https://test.example/' in body,enabled)
                    self.assertNotIn(b'/guest/',body)
                    self.assertNotIn(b'/admin',body)
    def test_history(self):
        case=test_release40.Release()
        case.setUp();self.addCleanup(case.doCleanups)
        root=case.root
        case.authorize()
        self.assertTrue(history53.capture(root))
        self.assertTrue(history53.capture(root))
        self.assertEqual(len(list(history53.read(root))),1)
        state=rel.state(root)
        self.assertRaises(ValueError,history53.record,root,dict(state,signature='00'*64))
        case.install()
        self.assertTrue(history53.capture(root))
        rows=history53.rows(root,{})
        self.assertTrue(any(v['tag']=='v20.52' and v.get('target') and not v.get('installed') for v in rows))
        self.assertTrue(any(v['status']=='Withdrawn' for v in rows))
        self.assertTrue(any(v.get('at') for v in rows))
        self.assertFalse(any('signature' in v or 'approval' in v for v in rows))

    def test_owner_guard(self):
        import gateway52
        with patch('accounts40.reauth',side_effect=ValueError) as guard,patch('transfer53.configure') as write:
            self.assertRaises(ValueError,gateway52.owner,None,{'op':'profiles53','confirm':True})
            guard.assert_called_once()
            write.assert_not_called()
    def test_quota(self):
        with closing(sqlite3.connect(':memory:')) as c:
            c.executescript("""create table major_fixtures(status,start,received);
              create table major_calls(id integer primary key,kind,resource,n,http);
              insert into major_fixtures values('Upcoming',8000,5100);""")
            run=lambda:e.empty_floor(c,5300,900,5,False)
            self.assertEqual(run(),900)
            c.executemany("insert into major_calls(kind,resource,n,http)values('sync','livescores',0,200)",[()]*3)
            self.assertEqual(run(),1800)
            self.assertEqual(e.empty_floor(c,5300,15,5,True),15)
            c.execute('update major_fixtures set start=5400')
            self.assertEqual(run(),900)
            c.execute('update major_fixtures set start=8100')
            c.execute('update major_calls set http=429 where id=3')
            self.assertEqual(run(),900)
        self.assertEqual(e.window(1200)['shortest'],56)
        self.assertEqual(e.window(1200,pages=2)['shortest'],111)
        self.assertIsNone(e.window(0)['shortest'])

    def test_process_lease(self):
        import sys,subprocess,major_schedule
        d=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',d))
        code=("import sys,pathlib;sys.path.insert(0,sys.argv[1]);import core,major_schedule;"
              "core.DATA=pathlib.Path(sys.argv[2])\nwith major_schedule.exclusive() as ok: print(int(ok))")
        def check():
            return subprocess.check_output([sys.executable,'-B','-c',code,str(core.ROOT),str(d)],timeout=12).strip()
        with major_schedule.exclusive() as acquired:
            self.assertTrue(acquired)
            self.assertEqual(check(),b'0')
        self.assertEqual(check(),b'1')

    def test_field_accounting(self):
        d=e.field_counts(dict(commentaries=True,balls=dict(data=[{'summary':'restricted'}])))
        self.assertEqual(d['commentaryYes53'],1)
        self.assertNotIn('restricted',str(d))
        self.assertEqual(d['balls53'],1)
        self.assertEqual(e.field_counts({})['commentaryMissing53'],1)
        self.assertEqual(e.field_counts(dict(commentaries=False))['commentaryNo53'],1)
    def test_restart_spread_and_no_early_poll(self):
        import test_major_schedule as fixture,major_live
        c=fixture.Scheduler()
        c.setUp();self.addCleanup(c.doCleanups)
        c.poll([])
        with core.db() as db:
            db.execute('update major_ctl set last_live=?,next_live=?',(time.time()-70,time.time()+122.8))
        self.assertTrue(major_live.tick(startup=True))
        self.assertEqual(c.fetch.call_args.args[0],'livescores')
        with core.db() as db:
            db.execute('update major_ctl set last_live=?,next_live=?',(time.time()-70,time.time()+600))
        c.fetch.reset_mock()
        major_live.tick(startup=True)
        self.assertTrue(not c.fetch.called or c.fetch.call_args.args[0]!='livescores')
    def test_private_timings_have_fixed_categories_and_count_lock_errors(self):
        import health47 as h,collections
        with patch.dict(h._spans,{'Member check':collections.deque(maxlen=2048)}):
            with h.timing('private@example.org'):pass
            with h.timing('Member check'):pass
            error=h.sqlite3.OperationalError('locked')
            error.sqlite_errorcode=h.sqlite3.SQLITE_BUSY
            with self.assertRaises(h.sqlite3.OperationalError),h.timing('Member check'):raise error
            data=h.breakdown()
            self.assertNotIn('private@example.org',str(data))
            self.assertEqual((data['Member check']['n'],data['Member check']['busy']),(2,1))
            with patch.object(h.time,'monotonic',return_value=time.monotonic()+2102):
                self.assertNotIn('Member check',h.breakdown())
    def test_dispatch_pressure_and_exception_cleanup(self):
        import health47 as h,collections,contextlib
        with patch.object(h,'_dispatch',collections.deque(maxlen=8192)),patch.object(h,'_in_use',0):
            with self.assertRaises(RuntimeError),contextlib.ExitStack() as stack:
                for _ in range(h.THREADS):
                    stack.enter_context(h.handling())
                self.assertEqual(h.dispatch()['full'],1)
                raise RuntimeError('test interruption')
            self.assertEqual(h.dispatch()['current'],0)
            self.assertEqual(h.dispatch()['peak'],h.THREADS)
            with patch.object(h.time,'monotonic',return_value=time.monotonic()+2101):
                self.assertEqual(h.dispatch()['peak'],0)
    def test_counter_retention(self):
        import health47,collections
        start=time.monotonic()
        old=(start-300,time.time()-300,0,0,0,0,None)
        with patch.object(health47,'samples',collections.deque([old],maxlen=1200)),patch.object(health47,'due',0):
            sample=health47.report()
            self.assertEqual(sample['retained'],2)
            self.assertEqual(sample['points'],1)
    def test_busy_wait(self):
        d=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',d))
        locked=threading.Event()
        def hold():
            with manager35.guard():
                locked.set();time.sleep(.45)
        t=threading.Thread(target=hold);t.start()
        try:
            self.assertTrue(locked.wait(2))
            with self.assertRaises(manager35.Busy),manager35.guard():pass
            with manager35.guard(wait_seconds=2):pass
        finally:t.join()

class Profiles(unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        folder=root/'exchange';folder.mkdir()
        self.s=root/'server';self.l=root/'laptop'
        self.cfg=dict(role='Server',key=os.urandom(32).hex(),transfer=True,folder=str(folder))
        self.lap=dict(self.cfg,role='Laptop')
        self.now=time.time()
        self.permissions=dict(source='a'*64,permitted=True,version=mx.REV,end=self.now+3600,
                    basis='test only',licence='Cricsheet ODC-By',display=False)
        self.sm=dict(transfer=True,token='a'*64,start=self.now-60,end=self.now+4000,ids={301})
        self.enterContext(patch.object(tr.incremental31,'rights',return_value=self.sm))
        for path,cfg in [(self.s,self.cfg),(self.l,self.lap)]:
            p=path/'manager35';p.mkdir(parents=True)
            vault.write(p/'pair.dpapi',json.dumps(cfg));vault.write(p/'derived53.dpapi',json.dumps(self.permissions))
        (self.s/'server35.flag').write_text('inference-only')
        self.enterContext(patch.object(core,'DATA',self.s))
        c=test_matrix53.Tests();c.setUp()
        self.x=dict(fixture=c.f,roster=c.x,identity=c.key)
        self.v=mx.prepare(None,c.f,c.x,test_matrix53.MockBook())
    def serve(self):return tr.tick(self.cfg,time.time(),True)
    def prepare(self):
        with patch.object(core,'DATA',self.l):
            self.assertIn('Queued',tr.tick(self.lap,time.time(),True)['state'])
            g=tr.grant(self.lap,time.time());d=tr.load(g)
            d['active']={'301':self.v}
            tr.save(d)
            tr.tick(self.lap,time.time(),True)
    def test_late_issued_pair_and_revocation(self):
        state=dict(pair=[self.x['roster']['A'][0],self.x['roster']['A'][8],self.x['roster']['B'][2]],
                   team='A',opponent='B',phase='early',reference={'group':'T20/male/Domestic'})
        for path in (self.s,self.l):
            vault.write(path/'manager35'/'derived53.dpapi',json.dumps(dict(self.permissions,display=True,displayBasis='Test only')))
        self.v['display']=True
        tr.request(self.x);self.serve()
        before=tr.generation(self.now)[0]
        issued=mx.live(self.x['fixture'],state,{'matrixXi53':self.x},self.x['roster']['A'])
        seal=sync35.sha(sync35.enc(issued))
        self.assertIsNone(mx.public(issued,state))
        self.prepare();self.serve()
        self.assertNotEqual(before,tr.generation(time.time())[0])
        card=mx.public(issued,state)
        self.assertTrue(card['lateContext'])
        self.assertEqual(card['weight'],0)
        self.assertEqual(card['rivalry']['all']['games'],1)
        self.assertNotIn('awaiting',card)
        self.assertIn('career',card['strikerForm'])
        self.assertEqual(seal,sync35.sha(sync35.enc(issued)))
        for z in (state['pair'][0],state['pair'][2]):
            self.assertIsNone(mx.public(issued,dict(state,pair=[state['pair'][0],z,state['pair'][2]])))
        self.assertIsNone(mx.public(issued,dict(state,reference={'group':'T20/male/International'})))
        self.sm['transfer']=False
        self.assertEqual(tr.generation(time.time()),(None,None))
        self.assertIsNone(mx.public(issued,state))

    def test_isolate_bad_matrix_until_new_signed_response(self):
        self.sm['ids'].add(302)
        f=dict(self.x['fixture'],id=302)
        y=dict(self.x,fixture=f,identity=mx.identity(f,self.x['roster']))
        v=mx.prepare(None,f,self.x['roster'],test_matrix53.MockBook())
        tr.request(self.x);tr.request(y);self.serve()
        g=tr.grant(self.cfg,time.time())
        roster=tr.load(g)['request']
        def send(value):
            with patch.object(core,'DATA',self.l):
                sync35.release('profiles53',{'for':sync35.sha(sync35.enc(roster)),'packets':{'301':self.v,'302':value}},
                    self.lap,g['end'],g['scope'])
        send(dict(v,windowVersion='old'))
        self.assertEqual(self.serve()['held'],1)
        self.assertEqual(self.serve()['held'],1)
        self.assertEqual(tr.read_matrix(self.x['identity']),self.v)
        self.assertIsNone(tr.read_matrix(y['identity']))
        self.assertIsNone(tr.receive(self.cfg,g,'receipt53'))
        time.sleep(.015)
        send(v)
        self.assertEqual(self.serve()['profiles'],2)
        self.assertEqual(tr.read_matrix(y['identity']),v)
        self.assertTrue(tr.receive(self.cfg,g,'receipt53'))
    def test_topology_and_window(self):
        g=tr.grant(self.cfg,time.time())
        for edit in [dict(scope='International'),dict(windowVersion='obsolete')]:
            self.assertRaises(ValueError,tr.checked,dict(self.v,**edit),self.x,g)
        bad=self.v['contacts'].copy()
        bad['a0000000:a0000001']=bad.pop('a0000000:b0000001')
        self.assertRaises(ValueError,tr.checked,dict(self.v,contacts=bad),self.x,g)

    def test_ack_does_not_republish_and_same_digest_moves_watermark(self):
        tr.request(self.x);self.serve();self.prepare();self.serve()
        with patch.object(core,'DATA',self.l):
            g=tr.grant(self.lap,time.time())
            stamp=tr.load(g)['observed']+1
            with patch.object(tr,'receive',side_effect=[(stamp,{'301':self.x}),tr.receive(self.lap,g,'receipt53')]),patch.object(sync35,'release') as emit:
                self.assertEqual(tr.tick(self.lap,time.time()+700,True)['state'],'Acknowledged')
                emit.assert_not_called()
            self.assertEqual(tr.load(g)['observed'],stamp)
    def test_ungranted(self):
        self.sm['transfer']=False
        tr.request(self.x)
        self.assertFalse(tr.local().exists())
        self.assertIn('Held',self.serve()['state'])
        self.assertFalse(list(Path(self.cfg['folder']).iterdir()))
    def test_roundtrip(self):
        tr.request(self.x);self.assertEqual(self.serve()['requested'],1)
        self.assertIsNone(tr.read_matrix(self.x['identity']))
        self.prepare()
        accepted=self.serve();self.assertEqual(accepted['profiles'],1)
        self.assertEqual(self.serve()['installed'],accepted['installed'])
        with patch.object(core,'DATA',self.l):
            self.assertEqual(tr.tick(self.lap,time.time(),True)['acked'],accepted['installed'])
        f=sync35.exchange_path(self.cfg,'profiles53')
        raw=f.read_bytes();f.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        with self.assertRaises(ValueError):self.serve()
        self.assertEqual(tr.read_matrix(self.x['identity']),self.v)
        f.write_bytes(raw)
        self.assertEqual(self.serve()['installed'],accepted['installed'])
        self.assertIsNone(tr.read_matrix('a'*64))
        self.sm['end']=self.now-1
        self.assertIsNone(tr.read_matrix(self.x['identity']))
        self.assertIn('Held',self.serve()['state'])
        self.assertFalse(tr.local().exists())
    def test_scope_switch_and_public_hold(self):
        self.assertTrue(tr.options()['ready'])
        self.assertTrue(tr.configure({'enabled':True,'private':True,'basis':'Test only'}))
        self.assertFalse(tr.options()['display'])
        self.assertRaises(ValueError,tr.configure,{'enabled':True,'private':True,'display':True,'basis':'Test only'})
        tr.configure({'enabled':False})
        self.assertFalse(tr.options()['enabled'])
        self.sm['transfer']=False
        self.assertRaises(ValueError,tr.configure,{'enabled':True,'private':True,'basis':'Test only'})
    def test_scope_schema_and_clock(self):
        tr.request(self.x);self.serve()
        g=tr.grant(self.cfg,time.time())
        for v in [dict(self.v,display=True),dict(self.v,weight=.1),dict(self.v,version='new'),dict(self.v,through=self.v['cutoff'])]:
            with self.assertRaises(ValueError):tr.checked(v,self.x,g)
        sync35.release('profiles53',{},self.lap,self.now+60,'b'*64)
        with self.assertRaises(ValueError):self.serve()
        self.assertIsNone(tr.read_matrix(self.x['identity']))
        self.assertFalse(sync35.channel('../profiles53'))
