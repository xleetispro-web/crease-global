"""Offline protocol and client policy checks. No provider requests or owner data."""
import time, unittest
from unittest.mock import patch
from types import SimpleNamespace
import test_hooks72, test_scope71, stream43, hosting44, viewer_edge34, guest44
import rz_match69 as mx, rz_live66 as live, rz_push72 as hook, rz_socket66 as socket
import roanuz66 as r, rz_collector66 as col, match71


class Delivery(unittest.TestCase):
    sample_pull=test_hooks72.Hooks.sample_pull
    send=test_hooks72.Hooks.send
    subscribe=test_hooks72.Hooks.subscribe
    setUp=test_hooks72.Hooks.setUp

    def test_ack_precedes_compute_and_silence_restores_socket(self):
        with patch.object(r,'fetch',side_effect=AssertionError('REST')):
            self.assertFalse(hook.delivering(self.c,'abc',self.t))
            self.assertEqual(self.send(),200)
            self.assertIsNone(r.get(self.c,'summary:abc'))
            self.assertTrue(hook.apply_one(self.c,self.s,self.t+1))
            self.assertTrue(hook.delivering(self.c,'abc',self.t+1))
            self.assertFalse(hook.delivering(self.c,'abc',self.t+67))
            self.assertEqual(socket.targets(self.c,self.s),set())
            h=r.status(self.c)
            self.assertEqual(h['activeHooks74'],1)
            self.assertLess(h['hookQueueMs74'],3000)
            self.assertTrue(r.get(self.c,'complete:abc'))
            self.assertFalse([v for _,v,*_ in r.listing(self.c,'task:') if v['k'] in ('balls','match') and v['due']<=self.t+1])

    def test_no_double_inference(self):
        r.put(self.c,'live:abc',dict(mid='abc'),self.t+120)
        socket.notice(self.c,self.s,{'abc'},dict(data=self.d))
        self.t=time.time()+.1
        self.assertEqual(self.send(),200)
        with patch.object(col,'accept_match',side_effect=AssertionError('duplicate')):
            hook.apply_one(self.c,self.s,self.t+1)
        h=r.status(self.c)['metrics']
        self.assertEqual((h['duplicateTransport74'],h['unique']),(1,11))

    def test_score_only_before_inference_and_old_view(self):
        self.send();hook.apply_one(self.c,self.s,self.t+1)
        k=col.ev.ident('abc')
        card=live.detail(self.c,self.s,k,self.t+1)['match']
        self.assertEqual(card['periods'][0]['runs'],11)
        self.assertIn('lane52',card)
        self.assertNotIn('forecast',card)
        r.put(self.c,'view:'+k,dict(rev=r.get(self.c,'complete:abc'),summary='invalid'))
        self.assertNotIn('forecast',live.detail(self.c,self.s,k,self.t+1)['match'])

    def test_role_badges_and_subs(self):
        d=self.d;players=d['players']
        players['A']['player']['roles']=['batsman','keeper','unrecognized']
        players['D']=dict(player=dict(key='D',name='Reserve'))
        d['squad']=dict(a=dict(player_keys=['A','B'],substitute_keys=['D'],captain='A',ruled_out_player_keys=['B']),b=dict(player_keys=['C']))
        m=col.ev.summary(d);sheet=mx.public_card(m,col.ev.support(d,m),{},self.t)
        self.assertFalse(sheet['confirmed'])
        a,b,sub,bowler=sheet['players']
        self.assertEqual(a['roles74'],['keeper','batsman'])
        self.assertTrue(a['captain'] and b['out74'] and sub['sub74'])
        self.assertFalse(bowler['out74'])
        self.assertIsNone(a['selected71'])

    def test_no_invented_bowler(self):
        self.d['play']['live']['bowler_key']=None
        self.send();hook.apply_one(self.c,self.s,self.t+1)
        card=live.detail(self.c,self.s,col.ev.ident('abc'),self.t+1)['match']
        self.assertEqual(card['currentRoles66'],dict(striker='A',non_striker='B'))
        self.assertNotIn('duel64',card)

    def test_end_to_end_roanuz_only_real_listener(self):
        import asyncio, core, test_major_schedule as replay
        scheduler=replay.Scheduler()
        scheduler.setUp()
        self.addCleanup(scheduler.doCleanups)
        (core.DATA/'server35.flag').write_bytes(b'inference-only')
        (core.DATA/hosting44.tls.CONFIG).write_bytes(b'synthetic')
        ip='9.9.9.9'
        for obj,name,arg in [(hosting44,'interfaces',[ip]),(hosting44,'dns',{ip}),(viewer_edge34,'ports',None),(hosting44,'preflight',None)]:
            self.enterContext(patch.object(obj,name,return_value=arg,side_effect=(lambda h,t:{ip} if t=='A' else set()) if name=='dns' else None))
        gateway=SimpleNamespace(secure=True,managed44=True,_profile={},beta_host=None,accepts=lambda e:True)
        q=dict(bind=ip,temporary=True,redirect=True,until=int(time.time())+1800,action='publishGuest',
               confirm=True,rights=True,reference='offline fixture only',fixtures=False,scores=False,forecasts=False)
        p=hosting44.manage(gateway,q)['policy']
        hosting44.attach(gateway,p)
        self.enterContext(patch.object(hosting44,'RUNNING',hosting44.key(p)))
        self.assertEqual(self.send(),200)
        hook.apply_one(self.c,self.s,self.t+1)
        with core.db() as db:
            r.init(db)
            for name in ('fixture:'+col.ev.ident('abc'),'summary:abc','card:abc'):
                r.put(db,name,r.get(self.c,name),self.t+400)
            r.put(db,'scope',dict(self.s,host=p['primary']))
        k=col.ev.ident('abc')
        async def run():
            hub=stream43.Hub(SimpleNamespace(gateway=gateway));hub.limit=5
            server=await asyncio.start_server(hub.accept,'127.0.0.1',0)
            reader,w=await asyncio.open_connection('127.0.0.1',server.sockets[0].getsockname()[1])
            try:
                req=(f'GET /guest/events?match={k} HTTP/1.1\r\nHost: {gateway.beta_host}\r\nOrigin: https://{gateway.beta_host}\r\nAccept: text/event-stream\r\nX-Crease-Peer: 192.0.2.55\r\n\r\n')
                w.write(req.encode())
                self.assertIn(b'200 OK',await reader.readuntil(b'\n\n'))
                await hub.pulse_guest(time.monotonic())
                snap=await reader.readuntil(b'\n\n')
                self.assertIn(b'"source66":"Roanuz"',snap)
                self.assertIn(b'"runs":11',snap)
                self.assertNotIn(b'"forecast":',snap)
                self.assertNotIn(b'offline-test',snap)
                with core.db() as db:r.put(db,'scope',dict(self.s,host=p['primary'],paused=True))
                await hub.pulse_guest(time.monotonic()+1)
                self.assertFalse(await reader.read(1))
            finally:
                w.close();server.close();await server.wait_closed()
                hub.pool.shutdown()
        asyncio.run(asyncio.wait_for(run(),7))

    def test_circuit(self):
        for gender in ['female','male']:
            self.assertEqual(match71.circuit74(dict(gender=gender,league='Super Smash 2026-27')),'Domestic')
            self.assertEqual(match71.circuit74(dict(gender=gender,league='Big Bash League 2026-2027')),'Domestic')
            self.assertEqual(match71.circuit74(dict(gender=gender,league='Other')),'')


class Public(unittest.TestCase):
    setUp=test_scope71.Projection.setUp
    def test_rz_only_stream(self):
        p=self.p
        p['stream']=True
        hub=SimpleNamespace(server=SimpleNamespace(gateway=object()))
        for obj,name,ret in [(hosting44,'read',dict(policy=p)),(hosting44,'key',hosting44.RUNNING),
                            (viewer_edge34,'ticket',True),(guest44,'permitted',True)]:
            self.enterContext(patch.object(obj,name,return_value=ret))
        self.enterContext(patch.object(stream43,'read_db',side_effect=lambda:SimpleNamespace(execute=self.c.execute,close=lambda:None)))
        k=self.card['id']
        def page(env,respond):
            card=self.card if env['PATH_INFO'].endswith(k) else dict(id='4321')
            return respond('200 OK',dict(match=card,until=self.t+7200))
        with patch.object(guest44,'page',side_effect=page):
            out=stream43.Hub.batch52(hub,[k,'4321'])
            self.assertEqual(list(out),[k])
            self.assertEqual(out[k]['until'],self.scope['end'])
            r.put(self.c,'scope',dict(self.scope,display=False))
            with self.assertRaises(ValueError):stream43.Hub.batch52(hub,[k])
