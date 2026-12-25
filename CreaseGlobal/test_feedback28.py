import unittest,sqlite3,time,tempfile,hashlib,json,math
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from collections import defaultdict
import test_activation as auth,radar27,radar19,core,feedback28 as f,ledger28 as l,selection28 as s,form28,watch28
class Route(unittest.TestCase):
    setUp=auth.OwnerSetup.setUp
    send=auth.OwnerSetup.send
    setup_request=auth.OwnerSetup.setup_request
    sign=auth.OwnerSetup.sign
    def test_owner(self):
        path='/api/beta';q=dict(op='training')
        self.send(q,403,path=path)
        tok=self.setup_request(dict(op='add',name='ResearchViewer'),path='/api')['token']
        self.send(q,403,self.sign(tok),path=path)
        self.setup_request(q,403,path=path,HTTP_ORIGIN='https://example.org')
        self.setup_request(q|dict(train=True),400,path=path)
        self.assertIsNone(self.setup_request(q,path=path)['cycle'])
        self.assertFalse(l.path(core.DATA).exists())
class Offline(unittest.TestCase):
    def setUp(self):
        self.data=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',self.data))
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('No internet')))
        self.db=self.enterContext(closing(l.connect(self.data)))
    def test_rollover(self):
        t=1777777777
        self.assertFalse(f.due(self.data,{},t))
        (self.data/'library.db').touch()
        self.assertTrue(f.due(self.data,{},t))
        d={'feedback':dict(stamp=t,status='OK')}
        self.assertFalse(f.due(self.data,d,t+300))
        self.assertTrue(f.due(self.data,d,t+86400))
        self.assertTrue(f.due(self.data,d|{'archive':dict(stamp=t+10)},t+100))
        self.assertFalse(f.due(self.data,{'feedback':dict(stamp=t,status='retry')},t+3599))
    def test_free_extras_and_chase(self):
        def ball(r,n=1):return dict(runs=r,legal=n,wicket=0)
        class S:n=5;score=6;unit=6;lost=1;limit=120;target=18
        y=l.settle([ball(1,0),ball(1),ball(4),ball(6)],S,6)
        self.assertEqual((y['current'],y['current_total'],y['next'],y['5'],y['chase'],y['innings']),(2,8,10,12,1,18))
        self.assertNotIn('next',l.settle([ball(1,0),ball(1)],S,6))
    def test_pacing_and_priority(self):
        e=lambda k,status,level:dict(id=k,status=status,coverage=dict(sport_event_property=dict(level=level)))
        a=e('sr:match:1','live','core');z=e('sr:match:2','closed','advanced')
        packet=dict(sport_events=[a,z]);t=time.time()
        self.assertEqual(radar19._schedule(packet,t)[1],a['id'])
        self.assertEqual(radar19._schedule(packet,t,{hashlib.sha256(a['id'].encode()).hexdigest()})[1],z['id'])
        z['status']='live'
        self.assertEqual(radar19._schedule(packet,t)[1],z['id'])
        radar19._tables(self.db);q=dict(available=29,day=2)
        base=radar27.pause(self.db,q)
        self.db.execute("insert into radar_receipt24 values(1,'x','{}')")
        self.assertGreater(radar27.pause(self.db,q),base)
    def test_strict_time_form(self):
        with l.world.database() as src:
            db=sqlite3.connect(':memory:');self.addCleanup(db.close)
            db.executescript("""create table games(id text,end text,format text,gender text);
            create table revisions(id text);create table stats(id text,pid text,r int,wkts int);
            insert into games values ('a','2026-11-21','ODI','male'),('b','2026-11-22','ODI','male'),('c','2026-10-01','Test','male'),('d','2026-10-01','ODI','male');
            insert into stats values ('a','A',10,1),('b','A',200,4),('c','A',150,1),('d','A',900,7);
            insert into revisions values ('d');""")
            self.assertEqual(form28.rank_for(db,'2026-11-22','male','ODI'),[('A',10,1,1,1)])
    def test_drifts(self):
        rows=[dict(game=str(i),base=.25,prior=.1,y=0) for i in range(31)]
        self.assertTrue(s.drift(rows)['alarm'])
        self.assertFalse(s.drift(rows[:29])['alarm'])
        self.assertFalse(s.drift([dict(x,base=.05) for x in rows])['alarm'])
    def test_tune_zero(self):
        self.assertEqual(s.tune([(.8,{'base':.1,'y':0})]),0.)
        self.assertEqual(s.tune([(.6,{'base':.1,'y':1})]),1.)
        self.assertRaises(ValueError,s.metrics,[(1.01,0)])
    def test_no_trial_to_training(self):
        self.assertRaises(ValueError,l.ingest,self.db,dict(feed='Sportradar trial',id='abc'),0,'v')
        self.assertRaises(ValueError,l.ingest,self.db,dict(feed='Cricsheet update',id='abc',reason='Target revised'),0,'v')
        self.assertEqual(self.db.execute('select count(*) from scores').fetchone()[0],0)
    def test_shadow_guard(self):
        vote=dict(weight=0,version='abc',state='s',reference=.1,asof=5,votes={'Local ranks':dict(value=.09)})
        labels=defaultdict(list);v=dict(state_id='s',execution={'learning28':vote})
        watch28.evaluate(v,dict(wicket=.1),1,labels,4)
        watch28.evaluate(v,dict(wicket=.11),1,labels,6)
        watch28.evaluate(v|dict(state_id='changed'),dict(wicket=.1),1,labels,6)
        self.assertFalse(labels)
        watch28.evaluate(v,dict(wicket=.1),1,labels,6)
        self.assertEqual(labels['Shadow Local ranks abc'],[(.09,1)])
        self.assertEqual(labels['Reference Local ranks abc'],[(.1,1)])
    def test_no_rank_vote_after_dismissal(self):
        game=dict(format='T20',category='male',score=8,legal=6,wickets=1,target=None,date='2026-12-16',venue='Ground',id='a')
        doc=dict(state=game,review_status='WARNING',proof=dict(selected=dict(verified=True,wicket=.04)))
        self.db.execute("insert into fits values('v',1,'','')")
        form28.init(self.db)
        self.db.executemany("insert into ranks28 values('2026-12-16','male','T20',?,10,1,5,2)",[('a',),('b',)])
        self.db.commit()
        model=dict(cutoff='2026-12-10',eligible=[],form_screen=['Local ranks'],form={'Local ranks':dict(means=[0]*11,sd=[1]*11,coeff=[.1]*11,mix=.5)})
        with patch.object(watch28,'fetch',return_value=model),patch.object(l.er,'next_pair',return_value=('a','c','b')):
            state=[8,6,1,0,0,False,'RW']
            self.assertFalse(watch28.shadow(doc,state,[dict(wicket=True)]))
            yes=watch28.shadow(doc,state,[dict(wicket=False)])
            self.assertIn('Local ranks',yes['votes'])
            self.assertEqual(yes['weight'],0)
    def test_rights(self):
        self.assertEqual(self.db.execute("select training from rights where source='Sportradar trial'").fetchone()[0],'Blocked')
        self.assertRaises(ValueError,f.people,self.db,"' or 1=1")
        self.assertEqual(f.memory()==None,False) if __import__('os').name=='nt' else None
