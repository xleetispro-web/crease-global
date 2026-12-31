"""Isolated transport, expiry, identity, pattern and target regressions."""
import time,unittest
from unittest.mock import patch
import test_profiles83 as fixture
import roanuz66 as r, profiles83 as pub, learning78 as learn
import ledger80 as ledger, player84, guest44

class Contracts(unittest.TestCase):
    def test_order_only(self):
        m=dict(id='1',squad=[['a','b'],['c','d']],xi=[['a'],['c']])
        v=pub.roster(m)
        self.assertEqual(v,pub.roster(dict(m,squad=[['b','a'],['d','c']])))
        for x in (dict(squad=[['a','c'],['b','d']]),dict(xi=[['b'],['c']]),dict(venue='elsewhere'),dict(id='2')):
            self.assertNotEqual(v,pub.roster(dict(m,**x)))

    def test_reach_is_not_regulation_win(self):
        z=[dict(team='A',runs=100),dict(team='B',runs=100)]
        reach=dict(chaser='B',reach=.67)
        win=dict(team1='A',team2='B',win1=.4,win2=.5,tie=.1)
        self.assertIsNone(ledger.outcome86(win,z,'1',101))
        self.assertEqual((.67,0),ledger.outcome86(reach,z,'2',101))
        self.assertIsNone(ledger.outcome86(reach,z,'2',97))
        z[1]['runs']=105
        self.assertEqual((.5,1),ledger.outcome86(win,z,'1',101))
        self.assertEqual((.67,1),ledger.outcome86(reach,z,'2',101))
        self.assertIsNone(ledger.outcome86(win,z,'2',101))
        self.assertEqual(ledger.measure([(.5,0),(.5,1)])['ece10'],0)

    def test_early_end_and_extra(self):
        balls=[dict(runs=1,legal=0),dict(runs=4,legal=1)]
        self.assertIsNone(ledger.window(balls,0,2))
        self.assertEqual(ledger.window(balls,0,1),(5,2))

    def test_stationary_chase_no_bucket_jump(self):
        f=ledger.race86({'0':.3,'1':.4,'4':.2,'6':.1},.06)
        self.assertEqual(f(0,0,1),1.)
        self.assertEqual(f(1,7,5),0.)
        self.assertAlmostEqual(f(1,4,1),.94*.3)
        for n in range(1,15):
            for runs in range(1,24):
                self.assertLessEqual(f(n-1,runs,4),f(n,runs,4)+1e-12)
                self.assertLessEqual(f(n,runs,3),f(n,runs,4)+1e-12)

    def test_reported_score(self):
        self.assertTrue(learn.fact86('A to B: no runs.',0))
        self.assertTrue(learn.fact86('A to B: <b>FOUR</b>. 4 runs.',4))
        for words in ('A to B: 1 run.', 'A to B: Six. 4 runs.', 'Maybe: 4 runs.', 'A to B: four?'):
            self.assertFalse(learn.fact86(words,4))

    def test_observation(self):
        self.assertEqual(learn.observation83('Off cutter, good length, mistimed on a damp pitch'),
                         ('reported',['damp pitch','good length','mistimed','off cutter']))
        for word in ('No light rain','Might drizzle','Not a short ball','A yorker?','He couldn’t bowl a googly'):
            self.assertFalse(learn.observation83(word)[1])

class Delivery(unittest.TestCase):
    setUp=fixture.Refresh.setUp
    link=fixture.Refresh.link
    tick=fixture.Refresh.tick
    ready=fixture.Refresh.ready
    books=fixture.Refresh.books
    profile=fixture.Refresh.profile

    def test_withdraw_and_restore_without_ball(self):
        self.ready();self.tick();self.tick()
        self.assertTrue(self.profile())
        with self.d:r.remove(self.d,'bio82:m:'+self.who)
        with self.l:
            sent=r.get(self.l,'sent83:m');sent['received']-=310
            r.put(self.l,'sent83:m',sent,self.end)
        pub.viewed(self.m['id'],time.time())
        self.tick();self.tick()
        self.assertTrue(self.profile())
        self.assertNotEqual(r.get(self.d,'generation83:m')['id'],sent['id'])
        self.assertIsNone(r.get(self.l,'outbox83'))

    def test_past_release_not_current(self):
        import match71
        m=self.m;ts=m['start']
        with self.d:
            for i,rank in enumerate((9,None,1)):
                ranks=[dict(player=dict(key='a'),rank=rank)] if rank else []
                r.put(self.d,'rankings:'+str(i),dict(gender=m['gender'],format='t20',role='bowler',
                    release_date=ts-100+i*90,ranks=ranks),self.end)
        history={}
        self.assertEqual(match71.rankings(self.d,m,self.t,history),{})
        self.assertEqual([v['rank']for v in history['a']],[9])

    def test_profile_cache(self):
        def read(t):
            return player84.shared86(self.d,self.s,self.m['id'],self.who,t,guest44._shared)
        with patch.object(player84,'allowed',return_value=True),patch.object(player84,'report',
               return_value=dict(until82=self.t+1,person82=self.who)) as fn:
            x=read(self.t);x['changed']=True
            self.assertNotIn('changed',read(self.t+.1))
            self.assertEqual(fn.call_count,1)
            with self.d:r.put(self.d,'generation83:m',{},self.end)
            read(self.t+.2);self.assertEqual(fn.call_count,2)
            fn.return_value=None
            self.assertIsNone(read(self.t+2))
            with self.d:r.remove(self.d,'generation83:m')
            self.assertIsNone(read(self.t+2))
            self.assertIsNone(read(self.t+2))
            self.assertEqual(fn.call_count,5)

    def test_duplicate_and_future(self):
        raw=dict(key='ball1',comment='short ball')
        learn.annotate(self.l,'m',[raw,dict(raw,comment='off cutter')],'ball',self.t,self.end)
        learn.annotate(self.l,'m',[dict(raw,comment='off cutter')],'over',self.t+1,self.end)
        row=r.get(self.l,'note78:m:ball1')
        self.assertEqual(row['available'],self.t)
        self.assertEqual(row['context83'],['off cutter'])
        a=dict(tag='a',hasText=True,words='off cutter',bowler83='bb',innings83=1,available83=self.t)
        game=dict(self.m,current=1)
        x=dict(active69=dict(striker='cc',bowler='bb'),notes69=[a,a,dict(a,tag='b',available83=self.t+5)])
        pub.enrich(self.d,dict(self.s,commentary=True),game,x,self.t+1)
        self.assertEqual(x['pattern83'],dict(bowler='bb',term='off cutter',count=1,weight=0))
