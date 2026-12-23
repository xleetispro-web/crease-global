"""Offline synthetic acceptance. No socket, provider data, production keys or live claims."""
import concurrent.futures as futures
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from contextlib import closing

import activation
import channels44 as channels
import collector34 as collector
import core
import gemini_live
import major_http as http34
import major_live
import major_schedule
import providers
import test_providers
import vault
import worker
from test_gemini_live import Response

SYNTHETIC='synthetic_only_private_fixture'
HOST='cricket.sportmonks.com'

def workload(api):
    """Run with either release's actual fetch path against the same local response."""
    key=http34.pin(core.DATA)
    packet=json.dumps(dict(data=[dict(id=i,name='League '+str(i)) for i in range(1,13)])).encode()
    n=6
    barrier=threading.Barrier(n)
    received=[]
    def fetch(i):
        barrier.wait(timeout=20)
        result=api.fetch('leagues',expected=key)[0]
        received.append(time.monotonic())
        return result
    def answer():
        # Give simultaneous callers time to reach the same request.
        time.sleep(.15)
        return Response(packet)
    worker.NEXT_REQUEST.clear()
    with patch.object(http.client.HTTPConnection,'request') as sent,\
         patch.object(http.client.HTTPConnection,'getresponse',side_effect=answer):
        with futures.ThreadPoolExecutor(n) as pool:
            cpu=time.process_time()
            start=time.monotonic()
            values=list(pool.map(fetch,range(n)))
            values.append(api.fetch('leagues',expected=key)[0])
            elapsed=time.monotonic()-start
            cpu=time.process_time()-cpu
        assert all(item==json.loads(packet)['data'] for item in values)
        return dict(consumers=len(values),requests=sent.call_count,response_body_bytes=len(packet)*sent.call_count,
                    unique_rows=len(values[0]),first_ms=round((min(received)-start)*1000),
                    total_ms=round(elapsed*1000),process_cpu_ms=round(cpu*1000))

class Collector(unittest.TestCase):
    def setUp(self):
        folder=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',folder))
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('No network')))
        self.enterContext(patch('socket.create_connection',side_effect=AssertionError('No connection')))
        self.enterContext(patch.object(worker,'addresses',return_value=['192.0.2.1']))
        self.enterContext(patch.object(worker,'offline',return_value=False))
        self.enterContext(patch.object(http34,'STOP',time.time()+86400))
        self.enterContext(patch.dict(worker.NEXT_REQUEST,{},clear=True))
        core.init()

    def test_automatic_and_shared(self):
        collector.save('sportmonks',SYNTHETIC,40,'major')
        pin=http34.pin(core.DATA)
        collector.save('sportmonks','',10)
        self.assertEqual(http34.pin(core.DATA),pin)
        self.assertTrue(collector.summary('sportmonks')['detail']['active'])
        result=workload(http34)
        self.assertEqual((result['requests'],result['unique_rows']),(1,12))
        self.assertEqual(collector.summary('sportmonks')['used'],1)
        print('Synthetic catalog',json.dumps(result))
        collector.action('sportmonks','pause')
        with self.assertRaises(ValueError):http34.fetch('leagues',expected=pin)
        collector.action('sportmonks','resume')
        self.assertFalse(collector.summary('sportmonks')['paused'])
        with self.assertRaises(activation.Problem):collector.save('sportmonks',SYNTHETIC+'different',2)
        self.assertEqual(http34.pin(core.DATA),pin)
        collector.remove('sportmonks')
        with self.assertRaises(ValueError):http34.fetch('leagues',expected=pin)
        with self.assertRaises(activation.Problem):collector.save('sportmonks',SYNTHETIC+'different',2)
        collector.save('sportmonks',SYNTHETIC,10)
        self.assertTrue(collector.summary('sportmonks')['detail']['active'])
        with core.db() as c:self.assertEqual(c.execute('select count(*) from major_calls').fetchone()[0],1)

    def test_atomic_reservation_retry_restart_reset(self):
        collector.set_daily('sportradar',3)
        name='api_sportradar'
        def attempt(i):
            try:worker.DirectTLS('api.sportradar.com','192.0.2.1').request('GET','/')
            except ValueError:return 0
            return 1
        with patch.object(http.client.HTTPConnection,'request') as send:
            with futures.ThreadPoolExecutor(10) as pool:self.assertEqual(sum(pool.map(attempt,range(20))),3)
            self.assertEqual(send.call_count,3)
        self.assertFalse(channels.due(name))
        subprocess.run([sys.executable,'-B','-c',
            "import sys,core,channels44 as ch;from pathlib import Path;core.DATA=Path(sys.argv[1]);"
            "assert not ch.due('api_sportradar');assert ch.settings()['allowances']['api_sportradar']['day']==3",
            str(core.DATA)],check=True,timeout=40)
        with closing(channels.ledger()) as db:
            self.assertEqual(db.execute('select runs from meter where name=?',(name,)).fetchone()[0],3)
        state=collector.summary('sportradar')
        self.assertEqual((state['used'],state['remaining']),(3,0))
        with patch('time.time',return_value=state['reset']+1):
            self.assertTrue(channels.due(name))
            self.assertEqual(collector.summary('sportradar')['remaining'],2)
            collector.transport(name,429,'120')
            self.assertFalse(channels.due(name))
        with patch('time.time',return_value=state['reset']+122):
            self.assertTrue(channels.due(name))
            collector.transport(name,401)
            self.assertFalse(channels.due(name))

    def test_paired_laptop_and_pacing(self):
        import sync35
        collector.set_daily('sportmonks',1000)
        now=int(time.time()/86400)*86400
        state=collector.snapshot('sportmonks',now)
        self.assertGreater(collector.pace(state,now)[0],90)
        self.assertGreater(collector.pace(state,now,2)[0],collector.pace(state,now)[0])
        (sync35.local()/'pair.dpapi').touch()
        with patch.object(sync35,'config',return_value=dict(role='Laptop')):
            self.assertFalse(channels.due('api_sportmonks'))
            (core.DATA/'server35.flag').write_bytes(b'inference-only')
            self.assertTrue(channels.due('api_sportmonks'))

    def test_gemini_consent_key_and_meter(self):
        import news_weather as nw
        key='AQ.'+'synthetic_'*5
        collector.save('gemini',key,900,'free')
        collector.save('gemini','',700)
        self.assertEqual(nw._config()['limit'],700)
        self.assertNotIn(key,json.dumps(collector.summary('gemini')))
        with patch('time.time',return_value=time.time()+60*86400):
            self.assertTrue(nw._config()['enabled'])
        gemini_live._read(Response(json.dumps(dict(usageMetadata=dict(promptTokenCount=90,
            candidatesTokenCount=13,thoughtsTokenCount=2,cachedContentTokenCount=52))).encode()))
        tokens=collector.summary('gemini')['detail']['tokens']
        self.assertEqual((tokens['input'],tokens['output'],tokens['cached']),(90,15,52))
        collector.remove('gemini')
        self.assertFalse(nw._config())

    def test_long_right_does_not_imply_other_rights(self):
        cfg,_,_=test_providers.sample(time.time())
        purpose='private_storage_display_and_model_use'
        right=cfg['rights']['sportmonks']
        right['expires']=test_providers.iso(time.time()+100*86400)
        providers.entitlement(right,time.time(),purpose)
        with self.assertRaises(ValueError):providers.schedule_entitlement(cfg,'sportmonks',time.time())
        with self.assertRaises(ValueError):providers.entitlement(right,time.time()+101*86400,purpose)
        right['expires']=None
        with self.assertRaises(ValueError):providers.entitlement(right,time.time(),purpose)
        right['no_expiry']=True
        providers.entitlement(right,time.time(),purpose)
        right['expires']=test_providers.iso(time.time()-1)
        with self.assertRaises(ValueError):providers.entitlement(right,time.time(),purpose)

    def test_live_sweep_with_separate_unavailable_pair(self):
        collector.save('sportmonks',SYNTHETIC,40,'major')
        (core.DATA/'providers.json').write_text(json.dumps(dict(enabled=True,
              rights=dict(sportmonks={'free':True},sportradar={'free':True}))))
        with patch.object(http.client.HTTPConnection,'request') as sent,\
             patch.object(http.client.HTTPConnection,'getresponse',return_value=Response(b'{"data":[]}')):
            self.assertTrue(major_live.tick())
            for i in range(15):
                with core.db() as c:major_live.status(c)
            self.assertEqual(sent.call_count,1)
            self.assertEqual(collector.summary('sportmonks')['used'],1)


    def test_failure_not_cached_and_clients_isolated(self):
        collector.save('sportmonks',SYNTHETIC,20,'major')
        pin=http34.pin(core.DATA)
        with patch.object(http.client.HTTPConnection,'request') as sent,\
             patch.object(http.client.HTTPConnection,'getresponse',
                       side_effect=[Response(b'{}',404),Response(b'{"data":[{"id":1}]}')]):
            self.assertIsNone(http34.fetch('leagues',expected=pin)[0])
            worker.NEXT_REQUEST.clear()
            data=http34.fetch('leagues',expected=pin)[0]
            data[0]['id']=99
            self.assertEqual(http34.fetch('leagues',expected=pin)[0],[dict(id=1)])
            with self.assertRaises(ValueError):http34.fetch('leagues',expected='different')
            self.assertEqual(sent.call_count,2)

    def test_existing_dated_consent_and_offline_first_save(self):
        import news_weather as nw
        now=time.time()
        self.assertFalse(nw.current_consent(dict(since=now-10,until=now-1),now))
        self.assertFalse(nw.current_consent(dict(since=now-10,until=None),now))
        with patch.object(worker,'offline',return_value=True):
            with self.assertRaises(activation.Problem):collector.save('sportmonks',SYNTHETIC,12,'major')
        self.assertEqual(activation.key_state(core.DATA,'sportmonks'),'Missing')
        self.assertIsNone(collector.summary('sportmonks')['limit'])
