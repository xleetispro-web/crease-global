"""Isolated Windows fixtures. No upstream requests or trial credentials."""
import json,sqlite3,time,unittest,os
from unittest.mock import patch
import roanuz66 as r,rz_collector66 as collector,rz_events66 as events,rz_socket66 as push
class Trial(unittest.TestCase):
    def setUp(self):
        self.c=c=sqlite3.connect(':memory:')
        self.addCleanup(c.close)
        self.enterContext(patch.object(r,'http',side_effect=AssertionError('offline')))
        r.init(c);self.t=t=time.time()
        self.assertEqual(r.status(c)['state'],'Waiting for credentials')
        self.q=dict(op='provider34',action='save',provider='roanuz',current='',confirm=True,project='offline-test',
            secret=os.urandom(24).hex(),settings=dict.fromkeys(r.FLAGS,False))
        self.q['settings'].update(end=t+7200,since='',keep='',reset='',allowance=None,included=True)
        with c:self.s=r.assign(c,self.q,'example.invalid',t)
    def test_private(self):
        self.assertNotIn(self.s['api'].encode(),self.c.execute("select v_body from cg_ext_roanuz66 where id='scope'").fetchone()[0])
        self.assertNotIn(self.s['project'].encode(),r.enc(r.status(self.c)))
        self.assertIsNone(r.status(self.c)['cap'])
        self.assertFalse(r.allowed(self.s,self.t+7300))
        self.q['settings'].update(forecast=True)
        with self.assertRaises(ValueError):r.assign(self.c,self.q,'example.invalid',self.t)
    def test_scope(self):
        import rz_live66
        policy=dict(primary='example.invalid',guests=True,online=True,maintenance=False,until=self.t+60)
        self.assertFalse(rz_live66.grant(self.c,policy,self.t))
        self.q['settings'].update(display=True)
        r.assign(self.c,self.q,'example.invalid',self.t)
        self.assertFalse(rz_live66.grant(self.c,dict(policy,primary='other.invalid'),self.t))
        self.assertTrue(rz_live66.grant(self.c,policy,self.t))
    def test_overs(self):
        b=dict(key='b1',innings='b_1',batting_team='b',entry_time=1000,ball_type='wide',
               batsman=dict(player_key='a',runs=0),non_striker_key='b',bowler=dict(player_key='c'),
               team_score=dict(ball_count=0,runs=1,extras=1,is_wicket=False),ball_play_status='played')
        z=dict(b,key='b2',entry_time=1001,ball_type='normal',team_score=dict(ball_count=1,runs=0,extras=0,is_wicket=False))
        p=events.page(dict(over=dict(index=dict(innings='b_1',over_number=1),balls=[z,b,b])))
        self.assertEqual([x['id'] for x in p['balls']],['b1','b2'])
        m=dict(periods=[dict(innings='b_1',legal=1,runs=1,wickets=0)])
        self.assertEqual(len(events.reconcile(m,[p])['b_1']),2)
        with self.assertRaises(ValueError):events.reconcile(m,[dict(p,over=2)])
        with self.assertRaises(ValueError):events.reconcile(m,[])
        with self.assertRaises(ValueError):events.event(dict(b,ball_play_status='decision_pending'),'b_1')
    def test_push(self):
        import gzip
        value=dict(match_key='offline')
        self.assertEqual(push.decode(gzip.compress(r.enc(value))),value)
        with self.assertRaises(ValueError):push.decode(b'[]')
        with self.assertRaises(ValueError):push.notice(self.c,self.s,set(),value)
    def test_countdown(self):
        c=self.c
        self.q['settings']['end']=''
        with c:s=r.assign(c,self.q,None,self.t+600)
        self.assertEqual(s['end'],self.s['end'])
        with c:r.put(c,'account',dict(left=0))
        self.assertEqual(collector.step(c),30)
        self.assertEqual(r.get(c,'health')['reason'],'Allowance exhausted')
    def test_paths(self):
        with self.assertRaises(ValueError):r.endpoint('proj','match',['..'])
        self.assertTrue(r.endpoint('proj','balls',['match','FIRST-OVER']).endswith('/ball-by-ball/FIRST-OVER/'))
        self.assertEqual(r.retry('120',self.t),self.t+120)
if __name__=='__main__':unittest.main()
