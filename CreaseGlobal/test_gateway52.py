"""Isolated historical feed. Grants, timestamps and HTTP packets here are fixtures only."""
import time,threading,concurrent.futures,unittest,os,json
from unittest.mock import patch
import guest44,major_research,core,test_major_schedule as replay,stream43,gateway52 as g

class Flow(unittest.TestCase):
    def setUp(self):
        self.r=replay.Scheduler()
        self.r.setUp()
        self.addCleanup(self.r.doCleanups)
        self.p=dict(online=True,maintenance=False,guests=True,fixtures=True,scores=True,forecasts=True,
                    history=False,sources34=['sportmonks'],until=time.time()+600,stream=True)
    def get(self,k,**rights):
        env={'crease.site':self.p|rights,'PATH_INFO':'/guest/feed/'+str(k)}
        return guest44.page(env,lambda *x:x)
    def test_before_inference(self):
        entered=threading.Event()
        gate=threading.Event()
        original=major_research._predict
        keys=replay.GAMES[:2]
        data=[replay.recorded(k,n,self.r.start) for k,n in zip(keys,replay.WICKETS)]
        def block(*a,**kw):
            entered.set()
            if not gate.wait(12):raise AssertionError()
            return original(*a,**kw)
        with patch.object(major_research,'_predict',side_effect=block) as model,concurrent.futures.ThreadPoolExecutor(1) as e:
            start=time.perf_counter()
            f=e.submit(self.r.poll,data)
            try:
                self.assertTrue(entered.wait(6))
                first=[self.get(k)[1] for k in keys]
                print('Two scores visible before inference completed · ms',round(1000*(time.perf_counter()-start),1))
                for body in first:
                    self.assertEqual(body['match']['lane52'],'Score received')
                    self.assertIn('last52',body['match'])
                    self.assertNotIn('forecast',body['match'])
                self.assertNotIn('last52',json.dumps(self.get(keys[0],scores=False)))
                self.assertNotIn('last52',json.dumps(self.get(keys[0],sources34=[])))
                self.assertEqual(self.get(keys[0],until=time.time()-10)[0],'503 Service Unavailable')
                import public20
                v=public20.beta(dict(action='matchCentre',fixture=keys[0],filter='Live',page=1),live=True)
                self.assertNotIn('review',v['major']['detail'])
                self.assertTrue(v['major']['detail']['periods'])
                self.assertFalse(f.done())
            finally:gate.set()
            f.result()
            for key,old in zip(keys,first):
                final=self.get(key)[1]
                card=final['match']
                self.assertEqual(card['forecast']['reference52'],old['match']['revision52'])
                self.assertNotIn('forecast',self.get(key,forecasts=False)[1]['match'])
                state,_,_=g.frames(old)
                current,full,delta=g.frames(final,state)
                self.assertGreater(current[0],state[0])
                self.assertIsNone(g.frames(final,current)[2])
                self.assertIn(b'event: match52',full)
                self.assertTrue(delta)
                for _ in range(50):self.assertEqual(self.get(key)[1]['match']['forecast']['id'],card['forecast']['id'])
            self.assertEqual(self.r.fetch.call_count,1)
            self.r.poll(data)
            self.assertEqual(model.call_count,2)
            with core.db() as c:
                self.assertEqual(c.execute('select count(*) from sm_publication').fetchone()[0],2)
                self.assertEqual(c.execute("select count(*) from cg_ext_style50 where id like 'fast52:%'").fetchone()[0],0)
                self.assertGreater(g.style50.get(c,'counts52')['repeat'],0)
                self.assertTrue(all(len(json.loads(b)['cache52'])==64 for b, in c.execute('select body from sm_shadow')))
            print('100 additional reads, 2 matches, 1 initial bulk request and 1 repeat, 2 prediction runs. No independent settlement.')
    def test_owner(self):
        with core.db() as c:
            a=g.owner(c,dict(op='efficiency52'))
            self.assertNotIn('offline-test',json.dumps(a))
            q=dict(op='set52',current='',confirm=True,stamp=a['stamp'],settings=dict(a['settings'],floor=5))
            with patch('accounts40.reauth',side_effect=ValueError):
                self.assertRaises(ValueError,g.owner,c,q)
            with patch('accounts40.reauth'):
                self.assertRaises(ValueError,g.owner,c,q)
                c.rollback()
                q['settings'].update(floor=20,fast=False)
                self.assertTrue(g.owner(c,q)['saved'])
        with core.db() as c,patch('accounts40.reauth'):
            self.assertFalse(g.policy(c)['fast'])
            g.owner(c,dict(q,op='undo52',stamp=g.digest(g.policy(c))))
            self.assertEqual(g.policy(c),a['settings'])
            self.assertEqual(c.execute("select count(*) from audit where action='Feed efficiency'").fetchone()[0],2)
    def test_public_socket_and_revocation(self):
        from types import SimpleNamespace
        import asyncio,hosting44 as host,viewer_edge34 as edge
        (core.DATA/'server35.flag').write_bytes(b'inference-only')
        (core.DATA/host.tls.CONFIG).write_bytes(b'synthetic')
        ip='9.9.9.9'
        q=dict(bind=ip,temporary=True,redirect=True,until=int(time.time())+1800,action='publishGuest',
               confirm=True,rights=True,reference='offline fixture only',fixtures=True,scores=True,forecasts=True)
        for obj,name,arg in [(host,'interfaces',[ip]),(host,'dns',{ip}),(edge,'ports',None),(host,'preflight',None)]:
            self.enterContext(patch.object(obj,name,return_value=arg,side_effect=(lambda h,t:{ip} if t=='A' else set()) if name=='dns' else None))
        gateway=SimpleNamespace(secure=True,managed44=True,_profile={},beta_host=None,accepts=lambda e:True)
        p=host.manage(gateway,q)['policy']
        host.attach(gateway,p)
        self.enterContext(patch.object(host,'RUNNING',host.key(p)))
        k=replay.GAMES[0]
        self.r.poll([replay.recorded(k,replay.WICKETS[0],self.r.start)])
        async def check():
            hub=stream43.Hub(SimpleNamespace(gateway=gateway))
            hub.limit=5
            server=await asyncio.start_server(hub.accept,'127.0.0.1',0)
            try:
                r,w=await asyncio.open_connection('127.0.0.1',server.sockets[0].getsockname()[1])
                req=(f'GET /guest/events?match={k} HTTP/1.1\r\nHost: {gateway.beta_host}\r\nOrigin: https://{gateway.beta_host}\r\nAccept: text/event-stream\r\nX-Crease-Peer: 192.0.2.55\r\nLast-Event-ID: 8\r\n\r\n')
                w.write(req.encode())
                self.assertIn(b'200 OK',await r.readuntil(b'\n\n'))
                await hub.pulse_guest(time.monotonic())
                snap=await r.readuntil(b'\n\n')
                self.assertIn(b'"snapshot":',snap)
                self.assertIn(b'"forecast":',snap)
                self.assertNotIn(b'proof',snap)
                self.assertNotIn(b'offline-test',snap)
                host.manage(gateway,dict(action='close',confirm=True))
                await hub.pulse_guest(time.monotonic()+1)
                self.assertFalse(await r.read(1))
                w.close()
            finally:
                server.close();await server.wait_closed()
                hub.pool.shutdown()
        asyncio.run(asyncio.wait_for(check(),10))
        self.assertEqual(self.r.fetch.call_count,1)

    def test_wire(self):
        def parse(q):
            return stream43.headers(('GET /guest/events'+q+' HTTP/1.1\r\nHost: example.org\r\nAccept: text/event-stream\r\n\r\n').encode(),'example.org')
        self.assertEqual(parse('?match=123')[1]['crease.match52'],'123')
        for s in ('?match=-1','?match=123&tenant=1','?match=123?match=234','?match=000'):self.assertRaises(ValueError,parse,s)
        packet=dict(match=dict(id='123',summary='a'*1500,received=10,forecast={'id':1}),until=100,now=12)
        state,_,_=g.frames(packet)
        packet['match']=dict(packet['match'],received=11)
        del packet['match']['forecast']
        change,full,diff=g.frames(packet,state)
        self.assertIn(b'"drop":["forecast"]',diff)
        self.assertNotIn(b'forecast',full)
        self.assertIn(b'snapshot',g.frames(packet)[1])
        self.assertEqual(change[0],11_000_000)
    def test_schedule(self):
        now=1798156800
        src={str(i):dict(id=str(i),status='Upcoming',start=now+i*86400) for i in range(32)}
        for d in (1,7,30):
            r=guest44._select(src,'days='+('today' if d==1 else str(d))+'&zone='+str(now)+':'+str(now+d*86400),True,now)
            self.assertEqual(r['sections']['Upcoming']['count'],d)
