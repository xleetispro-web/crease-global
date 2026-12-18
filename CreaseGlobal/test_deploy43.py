"""Synthetic Windows profile only. Never opens a service, port, gateway, provider or checkout."""
import json,os,secrets,tempfile,threading,time,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
import accounts40,beta_edge,core,launch43 as release,public35,service43 as service,tls_settings as tls,vault

class Gate(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.data=self.root/'private';self.data.mkdir()
        self.enterContext(patch.object(core,'DATA',self.data))
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE='1'))
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('No external connections')))
        self.enterContext(patch.dict(release.CACHED,clear=True))
        self.enterContext(patch.dict(release.ACTIVE,clear=True))
        self.edge=dict(host='live.example.invalid',bind='192.168.19.66')
        self.gateway=tls.Gateway(dict(beta=self.edge))
        self.env=dict(HTTP_HOST=self.gateway.beta_host,REMOTE_ADDR='127.0.0.1',
            HTTP_X_CREASE_GATEWAY=self.gateway._proof,HTTP_X_CREASE_PEER='192.0.2.77')
        self.now=time.time()
        self.enterContext(patch.object(release.time,'time',lambda:self.now))
        self.report=dict(version=release.VERSION,machine=release.machine(),mode='isolated-local',verified=100,sessions=1000,
          refused=True,revocation_closed=True,drained=0,recovery_ms=51.3,
          stages=[dict(users=100,failure_rate=.004,sustained_seconds=60,verified=True,connections=100,
                       feed_calls=5,forecast_publications=5,delivered=500),
                  dict(users=500,failure_rate=.02,sustained_seconds=60,verified=False)])
        (self.data/'server35.flag').touch()
        (self.root/'FILES.sha256').write_text('fixture')
        (self.data/'load43.json').write_text(json.dumps(self.report))
        (self.data/tls.CONFIG).write_bytes(b'fixture')
        self.mail=dict(host=self.edge['host'],smtp='mail.example.invalid',sender='mail@example.invalid',
            login='isolated',password=secrets.token_urlsafe(20),seats=10000,**dict.fromkeys(public35.GATES,True))
        vault.write(self.data/'mail35.dpapi',json.dumps(self.mail))
        self.charge=dict(host=self.edge['host'],approved=True,merchant='acc_'+secrets.token_hex(6),
            key='rzp_live_'+secrets.token_hex(8),secret=secrets.token_hex(20),webhook=secrets.token_hex(20))
        vault.write(self.data/accounts40.COMMERCE,json.dumps(self.charge))
    def ticket(self,mode='beta'):
        return dict(host=self.edge['host'],bind=self.edge['bind'],mode=mode,version=release.VERSION,machine=release.machine(),
            approved=self.now-100,until=self.now+3600,contact='support@club.org',tested=100,limit=1,
            pins=release.pins(self.data,mode),reviews=dict.fromkeys(release.REQUIRED+(release.PAID if mode=='commercial'else ()),True))
    def test_target_specific_load(self):
        check=lambda r:release.load_limit(r,release.machine())
        self.assertEqual(check(self.report),100)
        for change in [dict(machine='other-host'),dict(mode='remote'),dict(version='20.22'),dict(sessions=50),dict(verified=500),
                       dict(refused=False),dict(drained=1),dict(revocation_closed=False),
                       dict(stages=[dict(self.report['stages'][0],delivered=499)]),
                       dict(stages=[dict(self.report['stages'][0],failure_rate=.01)]),
                       dict(stages=[dict(self.report['stages'][0],sustained_seconds=25)])]:
            self.assertRaises(ValueError,check,self.report|change)
    def test_activation_failclosed(self):
        g=self.gateway
        self.assertEqual(release.stream_limit(g),0)
        self.assertFalse(release.commercial(g))
        for bad in (dict(mode='commercial'),dict(reviews={}),dict(host='other.example.invalid'),dict(limit=101),
                    dict(approved=self.now+10),dict(until=self.now-1),dict(machine='other-host')):
            release.persist(self.ticket()|bad)
            self.assertFalse(release.admit(g,self.env))
        release.persist(self.ticket())
        self.assertTrue(release.admit(g,self.env))
        self.assertEqual(release.stream_limit(g),1)
        self.assertFalse(release.admit(g,self.env|dict(HTTP_X_FORWARDED_FOR='192.0.2.2')))
        self.assertFalse(release.admit(g,self.env|dict(HTTP_X_CREASE_GATEWAY='bad')))
        (self.data/'load43.json').write_text('{}')
        self.now+=3
        self.assertEqual(release.stream_limit(g),0)
        release.persist(dict(mode='paused'))
        self.assertEqual(release.stream_limit(g),0)
    def test_expiry_and_merchant(self):
        g=self.gateway
        with patch.dict(os.environ,CREASE_OFFLINE='0'):
            release.persist(self.ticket())
            self.assertIsNone(accounts40.config(g))
            self.assertTrue(bool(accounts40.config(g,notifications=True)))
            release.persist(self.ticket('commercial'))
            self.assertTrue(release.commercial(g))
            self.assertTrue(bool(accounts40.config(g)))
            self.now+=4000
            self.assertFalse(release.commercial(g))
            self.assertIsNone(accounts40.config(g))
    def test_backpressure(self):
        marker=[];entered=threading.Event();done=threading.Event()
        def start(s,h):marker.append(s[:3])
        def busy(env,callback):
            entered.set()
            self.assertTrue(done.wait(5))
            callback('200 OK',[])
            return [b'ok']
        def good(env,callback):callback('200 OK',[]);return [b'ok']
        request=lambda fn:release.run(self.gateway,dict(self.env),start,fn)
        request(good)
        self.assertEqual(marker,['503'])
        release.persist(self.ticket())
        with ThreadPoolExecutor(max_workers=1)as pool:
            self.enterContext(patch('hosting44.access',return_value=dict(capacity=1)))
            x=pool.submit(request,busy)
            self.assertTrue(entered.wait(5))
            try:request(good)
            finally:done.set()
            self.assertEqual(x.result(),[b'ok'])
        self.assertEqual(request(good),[b'ok'])
        self.assertEqual(marker,['503','503','200','200'])
        self.assertEqual(release.ACTIVE[self.gateway.beta_host],0)
    def test_dedicated_proxy(self):
        for address in ('0.0.0.0','::','127.0.0.1','224.0.0.1','host.invalid'):
            self.assertRaises(ValueError,beta_edge.address,address)
        cfg=self.edge|dict(cert='chain.pem',key='private.pem',cert_hash='stub',key_hash='stub',leaf='stub')
        with patch.object(tls,'safe_file',side_effect=Path),patch.object(tls,'sha',return_value='stub'),patch.object(tls,'memory_handshake',return_value='stub'):
            body=beta_edge.config(cfg,self.gateway._proof)
        self.assertIn('bind '+self.edge['bind'],body)
        self.assertIn('path /api/stream/*',body)
        self.assertIn('method GET',body)
        self.assertIn('flush_interval -1',body)
        self.assertEqual(body.count('header_up X-Crease-Peer {remote_host}'),2)
        self.assertEqual(body.count('header_up X-Crease-Gateway '),2)
        self.assertNotIn('/admin',body)
        self.assertNotIn('/api/desk',body)
        self.assertNotIn('0.0.0.0',body)
        with patch('socket.socket')as sock:
            sock.return_value.__enter__.return_value.bind.side_effect=OSError()
            self.assertRaises(ValueError,beta_edge.available,self.edge['bind'])
    def test_missing_preflight(self):
        denied=release.preflight(self.data,self.gateway,'commercial',host={})
        self.assertFalse(denied['technical'])
        self.assertFalse(denied['checks']['Windows LowPrivilege'])
        self.assertFalse(denied['checks']['Current remote encrypted object readback'])
        self.assertNotIn(self.mail['password'],json.dumps(denied))
        self.assertFalse((self.data/release.FILE).exists())
    def test_service_state_machine(self):
        self.assertEqual(service.status(service.START,3).checkpoint,3)
        self.assertEqual(service.status(service.RUNNING).accept,5)
        self.assertEqual(service.status(service.STOPPED,error=1).exit,1066)
        self.assertEqual(service.status(service.STOPPED).accept,0)
        import contextlib
        monitor_stop=threading.Event();stop=threading.Event();events=[]
        def status(state,count=0):
            events.append(state)
            if state==service.RUNNING:stop.set()
        monitor=SimpleNamespace(exclusive=contextlib.nullcontext,shutdown43=monitor_stop,
                                monitor=lambda mode:monitor_stop.wait(5))
        with patch.object(service,'prepare',return_value=(monitor,SimpleNamespace(ready=lambda timeout:True))):
            self.assertEqual(service.serve(status,stop),0)
        self.assertEqual(events[:2],[service.START,service.RUNNING])
        self.assertTrue(monitor_stop.is_set())
