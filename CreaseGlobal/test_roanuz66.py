"""Isolated Windows fixtures. No upstream requests or trial credentials."""
import json,sqlite3,time,unittest,os
from unittest.mock import patch
import roanuz66 as r,rz_collector66 as collector,rz_events66 as events,rz_socket66 as push
class Transport(unittest.TestCase):
    def test_https_dispatch(self):
        from unittest.mock import MagicMock
        import http.client
        link=MagicMock()
        reply=link.getresponse.return_value
        reply.status=200
        reply.read.return_value=b'{}'
        with patch.object(http.client,'HTTPSConnection',return_value=link) as connect:
            result=r.http(r.BASE,'/offline/',b'{}',{})
            self.assertEqual(result,(200,{},b'{}',2))
            self.assertEqual(connect.call_args.args,(r.BASE,))
            self.assertTrue(connect.call_args.kwargs['context'].check_hostname)
            link.request.assert_called_once_with('POST','/offline/',b'{}',{})
            link.close.assert_called_once()
            with self.assertRaises(ValueError):r.http('untrusted.invalid','/offline/')
            self.assertEqual(connect.call_count,1)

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
    def test_activation67(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import rz_archive66 as archive
        c=self.c
        c.execute("delete from cg_ext_roanuz66")
        q={k:v for k,v in self.q.items() if k!='settings'}
        q.update(action='connect67',until='',retain='',confirmedUses=False)
        s=r.connect67(c,q,'example.invalid',self.t)
        self.assertFalse(any(s[k] for k in r.FLAGS))
        self.assertEqual(archive.trial_signal(c,self.t),0)
        with self.assertRaises(ValueError):
            r.connect67(c,dict(q,confirmedUses=True),'example.invalid',self.t)
        code='task:'+r.digest(['fixtures',[]])
        with patch.object(r,'fetch',return_value=({'data':{}},{})),patch.object(events,'calendar',return_value=[{}]):
            collector.perform(c,s,code,r.get(c,code),1,time.time())
        self.assertEqual(r.status(c)['state'],'Connection checked')
        self.assertFalse(list(r.listing(c,'fixture:')))
        r.connect67(c,q,'example.invalid',self.t)
        self.assertEqual(r.status(c)['state'],'Connection checked')
        end=int(self.t+7200)
        q.update(until=str(end),confirmedUses=True,secret='',project='')
        s=r.connect67(c,q,'example.invalid',self.t)
        self.assertTrue(all(s[k] for k in r.FLAGS))
        self.assertEqual(archive.trial_signal(c,self.t),end)
        self.assertEqual(archive.trial_signal(c,end+1),0)
        self.assertGreater(s['since'],0)
        self.assertIn('history',[r.get(c,row[0])['k'] for row in c.execute("select id from cg_ext_roanuz66 where id glob 'task:*'")])
        with TemporaryDirectory() as folder,patch.object(r.core,'DATA',Path(folder)):
            root=Path(folder)/'Exchange'
            (root/'.stfolder').mkdir(parents=True)
            cfg=dict(folder=str(root),transfer=True)
            rules=root/'.stignore'
            rules.write_bytes(b'!custom\n*\n')
            self.assertFalse(archive.enable_trial_channels(cfg,end))
            self.assertEqual(rules.read_bytes(),b'!custom\n*\n')
            original=b'!/disk38-Server.cg35\n!/disk38-Laptop.cg35\n*\n'
            rules.write_bytes(original)
            self.assertFalse(archive.enable_trial_channels(cfg,0))
            self.assertTrue(archive.enable_trial_channels(cfg,end))
            self.assertTrue(archive.enable_trial_channels(cfg,end))
            self.assertTrue(archive.route(cfg))
            self.assertEqual(rules.read_text().splitlines()[2:],['!/roan66.cg35','!/receipt66.cg35','*'])
            self.assertEqual((archive.wire.local()/'direct-before-roanuz67.txt').read_bytes(),original)

    def automatic68(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        directory=self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(r.core,'DATA',Path(directory)))
        with self.c:self.c.execute('delete from cg_ext_roanuz66')
        q={k:v for k,v in self.q.items() if k!='settings'}
        q['action']='connect68'
        return q
    def test_rolling_feed(self):
        import rz_archive66 as archive,rz_live66
        c,t=self.c,self.t
        q=self.automatic68()
        with patch('accounts40.reauth',side_effect=ValueError()):
            with self.assertRaises(ValueError):r.owner(c,q)
        self.assertFalse(r.scope(c))
        with patch('accounts40.reauth'),patch('hosting44.read',return_value=dict(policy=dict(online=True,primary='site.invalid'))):
            with self.assertRaises(ValueError):r.owner(c,dict(q,until=''))
            with self.assertRaises(ValueError):r.owner(c,dict(q,confirm=False))
            reply=r.owner(c,q)
        s=r.scope(c)
        self.assertEqual((s['end'],s['keep']),(0,0))
        self.assertTrue(all(s[k] for k in r.FLAGS))
        self.assertNotIn(q['secret'].encode(),r.enc(reply))
        self.assertEqual(reply['state'],'Connecting')
        self.assertIsNone(reply['cap'])
        self.assertTrue(collector.permitted(s,'history',t+10*86400))
        self.assertTrue(collector.permitted(s,'balls',t+10*86400))
        self.assertEqual(archive.trial_signal(c,t),int(t+259200))
        policy=dict(guests=True,online=True,maintenance=False,primary='site.invalid',until=t+86400)
        self.assertTrue(rz_live66.grant(c,policy,t))
        self.assertFalse(rz_live66.grant(c,dict(policy,primary='wrong.invalid'),t))
        with c:
            collector.bundle(c,s,'commentary',[{'id':'one'}],t)
            collector.bundle(c,s,'commentary',[{'id':'one'}],t+300)
            collector.bundle(c,s,'commentary',[{'id':'two'}],t+3600)
            self.assertEqual(sorted(e for k,v,b,e,n in r.listing(c,'batch:')),[t+259200,t+262800])
            collector.purge(c,t+259199)
            self.assertEqual(r.status(c)['pending'],2)
            collector.purge(c,t+259200)
            self.assertEqual(r.status(c)['pending'],1)
            self.assertEqual(r.status(c)['metrics']['expiredUnacknowledged'],1)
            collector.purge(c,t+262800)
            self.assertEqual(r.status(c)['pending'],0)
            collector.bundle(c,s,'commentary',[{'id':'new'}],t+345600)
            self.assertEqual(r.status(c)['pending'],1)
    def test_rolling_provider_bounds(self):
        c,t=self.c,self.t
        q=dict(self.q,action='connect68')
        del q['settings']
        r.put(c,'account',dict(left=0,reset=t+3600))
        s=r.connect68(c,q,'site.invalid',t)
        self.assertEqual(r.retention(s,t),self.s['end'])
        self.assertFalse(collector.permitted(s,'match',self.s['end']))
        self.assertEqual(collector.step(c),30)
        self.assertEqual(r.get(c,'account')['left'],0)
        with self.assertRaises(ValueError):r.connect68(c,q,'site.invalid',self.s['end']+1)
    def test_project_inactive(self):
        c,t=self.c,self.t
        q=self.automatic68()
        with c:s=r.connect68(c,q,'site.invalid',t)
        with patch.object(r,'http',return_value=(402,{},b'',0)) as probe:
            collector.step(c)
            self.assertTrue(r.scope(c)['blocked'])
            self.assertEqual(collector.step(c),30)
            self.assertEqual(probe.call_count,1)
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
