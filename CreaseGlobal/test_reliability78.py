"""Offline regression. Uses the shared real validators, no upstream network."""
import asyncio,sqlite3,time,unittest
from types import SimpleNamespace
from unittest.mock import patch
import test_hooks72,roanuz66 as r, rz_collector66 as col, rz_push72 as wh
import reliability78 as policy,learning78 as learn,rz_train66 as fit,stream43

class Changes(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:')
        self.addCleanup(self.c.close)
        r.init(self.c);self.t=time.time()
    def test_order(self):
        base=dict(gender='male',format='T20',tour='id')
        for label in ('Big Bash League 2026-27','Indian Premier League','Pakistan Super League'):
            self.assertEqual(policy.priority(dict(base,league=label)),0)
        self.assertEqual(policy.priority(dict(base,gender='female',league='Womens Big Bash League, 2026')),0)
        self.assertEqual(policy.priority(dict(base,tour='p--icc--tour-test',format='ODI')),1)
        self.assertGreater(policy.priority(dict(base,league='Premier League')),1)
    def test_weather(self):
        self.assertEqual(policy.weather_period({},True,3600,False),900)
        self.assertEqual(policy.weather_period(dict(http61=304),True,3600,False),3600)
        d=dict(history=[dict(issued=10),dict(issued=3610)])
        self.assertEqual(policy.weather_period(d,True,3600,False),3600)
        self.assertEqual(policy.weather_period(d,True,3600,True),900)
        self.assertEqual(policy.weather_period({},False,21600,False),21600)
    def test_times(self):
        x=dict(published=1,entry=2,received=3,independent=True)
        self.assertEqual(policy.timing(x),'descriptive')
        self.assertEqual(policy.timing(dict(x,occurred=2,occurrenceEvidence='official')),'timed-single')
        self.assertEqual(policy.timing(dict(x,occurred=2,occurrenceEvidence='official',independentEvidence='cross-check')),'independent')
    def test_clean_replacement_does_not_erase_audit(self):
        c=self.c
        r.put(c,'derived78:a',dict(keys=['form:x:a:b_1'],game='game:one'))
        for k in ('game:one','form:x:a:b_1','recent:a','pattern78:a','issue71:original','form:x:b:b_1'):r.put(c,k,'a')
        learn.invalidate(c,'a')
        for k in ('game:one','form:x:a:b_1','recent:a','pattern78:a'):self.assertIsNone(r.get(c,k))
        for k in ('issue71:original','form:x:b:b_1'):self.assertEqual(r.get(c,k),'a')
    def test_commentary_revision(self):
        c=self.c
        for clock in (1,1,4,2):learn.annotate(c,'m',[dict(key='e',comment='Yorker, outside edge',shot_type=str(clock))],'s',clock,self.t+200)
        self.assertFalse(learn.notes(c,'m',{},4))
        vals=learn.notes(c,'m',{'a_1':[dict(id='e')]},4)
        self.assertEqual(vals['e']['reported'],{'shot_type':'4'})
        self.assertIsNone(vals['e']['inference'])
        self.assertFalse(learn.notes(c,'m',{'a_1':[dict(id='e')]},3))
    def test_terminal_reconciliation_required(self):
        a=dict(innings='a_1',team='A',legal=120,wickets=0,runs=120,done=True)
        b=dict(innings='b_1',team='B',legal=10,wickets=10,runs=0,done=False)
        m=dict(format='T20',status='Completed',current='b_1',target=dict(runs=121,balls=120),periods=[a,b],
               overs=[20,0],reduced=False,result='A won by 120 runs')
        seq=dict(a_1=[dict(legal=True,wicket=False,runs=1)]*120,b_1=[dict(legal=True,wicket=True,runs=0)]*10)
        self.assertTrue(policy.terminal(m,seq))
        self.assertFalse(policy.terminal(dict(m,reduced=True),seq))
        seq['b_1'].pop()
        self.assertFalse(policy.terminal(m,seq))
    def test_one_group_does_not_block_another(self):
        for i in range(16):
            row=dict(day='2020-01-01',cut='2026-01-01',mid=str(i),group='T20/male' if i<8 else 'ODI/male')
            r.put(self.c,'eligible:'+str(i),row,self.t+5000)
        with patch.object(fit,'batch',side_effect=[None,'waiting']) as run:
            fit.cycle(self.c);fit.cycle(self.c)
            self.assertEqual(run.call_count,2)

class Push(unittest.TestCase):
    setUp=test_hooks72.Hooks.setUp
    sample_pull=test_hooks72.Hooks.sample_pull
    send=test_hooks72.Hooks.send
    subscribe=test_hooks72.Hooks.subscribe
    def test_full_push_eliminates_due_read(self):
        self.send();wh.apply_one(self.c,self.s,self.t+1)
        code='task:'+r.digest(['match',['abc']])
        r.enqueue(self.c,'match',['abc'],self.t+2,2,True)
        with patch.object(r,'fetch',side_effect=AssertionError) as upstream:
            col.perform(self.c,self.s,code,r.get(self.c,code),2,self.t+3)
            upstream.assert_not_called()
        self.assertGreater(r.get(self.c,code)['due'],self.t+60)
        self.assertEqual(r.status(self.c)['metrics']['coveredRefresh78'],1)

class Admission(unittest.IsolatedAsyncioTestCase):
    async def test_per_client_limit_and_cancel(self):
        g=SimpleNamespace(secure=True,beta_host='example.invalid',accepts=lambda env:True)
        hub=stream43.Hub(SimpleNamespace(gateway=g));hub.limit=500
        self.addCleanup(hub.pool.shutdown)
        hub.guest_access=lambda env:True
        env={'HTTP_ORIGIN':'https://example.invalid','HTTP_X_CREASE_PEER':'127.0.0.1'}
        class W:
            def write(self,v):pass
            async def drain(self):pass
        with patch.object(stream43,'headers',return_value=(None,env)):
            async def go():await hub.visitor(None,asyncio.StreamReader(),W())
            tasks=[asyncio.create_task(go()) for _ in range(5)]
            try:
                for i in range(100):
                    if len(hub.visitors)==5:break
                    await asyncio.sleep(.01)
                self.assertEqual(len(hub.visitors),5)
                with self.assertRaises(OverflowError):await go()
            finally:
                for x in tasks:x.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
            self.assertFalse(hub.visitor_counts78)
