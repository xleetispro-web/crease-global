"""Isolated activation, incident and statistical gates."""
import unittest,tempfile,time,json,os,sqlite3,collections
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import core,archive29 as ar,memory37 as m,learn37 as learn,streams37 as sources,auto37,govern37 as gov,manager35,sync35
class Memory(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',self.root))
        self.c=self.enterContext(closing(m.open_db()))
        learn.init(self.c)
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('offline')))
    def seed(self,rev='a'):
        frames=[['Home',1,1,0,[['bat','second','arm',0,0,1,1,0,'',None,0],['bat','second','arm',1,0,0,0,0,'',None,0]]]]
        row=dict(game='50',sha=rev*64,day='2024-05-11',end='2024-05-11',cohort='T20/female',ground='ABC',competition='Trophy',attempts=2)
        with self.c:
            return m.incoming(self.c,row,ar.pack(frames),dict(bat=m.empty(),arm=m.empty()),'https://cricsheet.org/',rev)
    def test_offset(self):
        import worker,threading
        stop=threading.Event()
        waits=[]
        def wait(seconds):
            waits.append(seconds)
            if len(waits)>1:stop.set()
            return stop.is_set()
        with patch.object(stop,'wait',side_effect=wait),patch.object(worker,'offline',return_value=False),patch.object(worker,'update')as act:
            worker.periodic({},stop,180,(('a',None),),initial_delay=45)
            self.assertEqual(waits[0],45)
            self.assertAlmostEqual(waits[1],180,delta=1)
            act.assert_called_once()
            worker.periodic({},stop,180,(('a',None),),initial_delay=45)
            act.assert_called_once()
    def test_version(self):
        self.assertEqual([self.seed(),self.seed(),self.seed('b')],[2,0,2])
        self.assertEqual([v['delivery']for v in m.trace(self.c,'50')],['50/1/1','50/1/2'])
        self.assertEqual(next(m.trace(self.c,'50','a'))['version'],'a')
        self.assertEqual(next(m.trace(self.c,'50'))['version'],'b')
        self.assertFalse(m.history(self.c,'bat','2024-05-11','T20/female'))
        self.assertEqual(len(list(m.matchup(self.c,'bat','arm','T20/female','2024-05-12'))),2)
    def test_permission(self):
        self.seed()
        f=self.root/'permitted37'/'owner';f.mkdir(parents=True)
        scope=dict(origin='owner-original',source='https://example.org/report',basis='local record',rights_checked=True,
            reviewed=True,permanent_storage=True,extraction=True,training=True,backup=True,automatic=True)
        v=dict(game='50',inning=1,attempt=2,batter='bat',bowler='arm',ground=m.ground('ABC'),sha='a'*64,observed=1715428800,published=1715428810,
          reviewed=True,text='The batter missed the ball.',tags=['contact/miss'])
        (f/'report.notes').write_text(json.dumps([v]))
        for ok in [False,True]:
            (f/'scope.json').write_text(json.dumps(dict(scope,training=ok)))
            self.assertEqual(sources.notes(self.c),int(ok))
        self.assertFalse(sources.notes(self.c))
        self.assertFalse(learn.commentary(self.c,'2024-05-13'))
        self.assertEqual(learn.commentary(self.c,'2099-01-01')['bat','bat'],1)
    def test_new_info_threshold(self):
        items=[[str(i),f'2026-01-{i:02d}',f'2026-01-{i:02d}',i,str(i),460]for i in range(1,27)]
        self.assertEqual(learn.perform(self.c,'Test/male',items,'base',lambda:True),'Queued')
        self.assertEqual(learn.perform(self.c,'Test/male',items,'base',lambda:True),'Resuming features')
        self.assertEqual(self.c.execute('select count(*)from runs').fetchone()[0],1)
    def test_gate_after_rejection_and_revision(self):
        items=[[str(i),f'2026-01-{i:02d}',f'2026-01-{i:02d}',i,str(i),460]for i in range(1,27)]
        c=self.c;g='Test/male'
        self.assertEqual(learn.perform(c,g,items,'base',lambda:True),'Queued')
        job=c.execute("select id from runs").fetchone()[0]
        with c:
            c.execute("update runs set phase='complete',model=?,hash=?,decision='Reject replacement'",(b'test',ar.digest(b'test')))
            c.executemany('insert into usage37 values(?,?,?,?,?)',[(job,r[0],r[4],0,460) for r in items])
        self.assertEqual(learn.perform(c,g,items,'base',lambda:True),'Unchanged')
        entries=c.total_changes
        self.assertEqual(learn.perform(c,g,items,'base',lambda:True),'Unchanged')
        self.assertEqual(entries,c.total_changes)
        items[0][4]='changed'
        items.append(['27','2026-01-27','2026-01-27',27,'27',460])
        self.assertEqual(learn.perform(c,g,items,'base',lambda:True),'Accumulating new games')
        d=m.state(c,'threshold39/'+g)
        self.assertEqual([d[k]for k in ('newIDs','changed','found','dates','n')],[1,1,2,2,920])
        self.assertEqual(c.execute('select count(*)from runs').fetchone()[0],1)
        with c:m.store(c,'heartbeat',dict(checks={g:'Accumulating new games'}))
        self.assertEqual(auto37.report()['trigger'][g],d)
    def test_pause_server(self):
        self.assertTrue(auto37.disabled())
        manager35.main('auto',dict(value=True));self.assertFalse(auto37.disabled())
        manager35.main('pause',{});self.assertTrue(auto37.disabled())
        manager35.main('auto',dict(value=True))
        (self.root/'server35.flag').write_bytes(b'inference-only')
        self.assertTrue(auto37.disabled())
        self.assertEqual(auto37.step(),'Paused')
    def test_sporadic_not_systematic(self):
        a={('phase','early'):{i:[40,(-1)**i]for i in range(32)}}
        self.assertFalse(list(learn.target(a)))
        a[('phase','early')]={i:[40,4]for i in range(32)}
        self.assertEqual(len(list(learn.target(a))),1)
    def test_unapproved_transfer(self):
        self.assertRaises(ValueError,gov.validate,dict(schema=learn.REV,proof={'action':'Holding'}))
        self.assertIn('Unpaired',gov.exchange({},None))
        self.assertIn('No qualified',gov.exchange(dict(transfer=True,role='Laptop'),'stub'))
    def test_independent_transfer(self):
        # Test the separate authenticated channel with a deliberately small mathematical fixture.
        model=dict(group='T20/male',schema=learn.REV,cut='2026-06-01',targets=[],base='base',
         beta=[[0.]*29]*6,cal=[[0.,1.]]*6,choice=[0]*6,regimes=[],weights={'all':[1.,0.,0.,0.,0.,0.]})
        proof=dict(action='Promote research model',bias=[.001,.003],games=85,n=8000,dates=52,bands=[[-.01,-.001]]*4)
        packet=dict(model=model,group=model['group'],schema=learn.REV,proof=proof,stamp=time.time(),id='x',modelDigest=m.ident(model),through='2026-11-01',players={},grounds={})
        gov.validate(packet)
        cfg=dict(key=os.urandom(32).hex(),role='Server',folder=str(self.root),transfer=True)
        import live_validation
        now=time.time()
        def iso(t):return time.strftime('%Y-%m-%dT%H:%M:%S+00:00',time.gmtime(t))
        rights=dict(owner_approved=True,training_and_retention=True,rights_ref='isolated fixture',
                     sources={},matches=[],start=iso(now-60),expires=iso(now+600))
        (self.root/'condition-study.json').write_text(json.dumps(rights))
        scope=live_validation.journal._policy(self.root,now)['token']
        sync35.release('memory',{model['group']:packet},cfg,time.time()+90,scope)
        with patch.object(gov.sx,'cached',return_value=(dict(group=model['group']),)):
            self.assertRaises(ValueError,gov.exchange,cfg,'0'*64)
            self.assertIn('Accepted',gov.exchange(cfg,scope))
            self.assertIn('Unchanged',gov.exchange(cfg,scope))
            self.assertEqual(gov.staged(model['group'],time.time())['id'],'x')
            rights['rights_ref']='different authorization'
            (self.root/'condition-study.json').write_text(json.dumps(rights))
            self.assertIsNone(gov.staged(model['group'],time.time()))
            self.assertRaises(ValueError,gov.exchange,cfg,scope)
            path=self.root/'memory.cg35';raw=bytearray(path.read_bytes());raw[-1]^=1;path.write_bytes(raw)
            self.assertRaises(ValueError,gov.exchange,cfg,scope)
    def test_missing_and_late(self):
        self.seed()
        item=next(m.trace(self.c,'50'));self.assertIsNone(item['observed'])
        self.assertRaises(ValueError,learn.read,self.c,['missing',0,0,1,'bad',0])
        self.assertIsNone(gov.shadow('T20/male',dict(date='2026-06-01'),[],None,None,None,'x',time.time()))
