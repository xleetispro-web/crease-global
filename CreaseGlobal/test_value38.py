"""Paired offline transport checks. Fixture bodies are generated and synthetic."""
import time,datetime as dt,json,unittest,http.client
from unittest.mock import patch
import core,worker,collector34 as c,major_http as h,test_collector34 as old,test_rss_live as rss
from test_gemini_live import Response

def sweep(api):
    c.save('sportmonks',old.SYNTHETIC,100,'major')
    p=h.pin(core.DATA);out=[];seen=[]
    start=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(days=4)).date()
    days=(start.isoformat(),(start+dt.timedelta(days=2)).isoformat())
    def make():
        body=json.dumps(dict(data=[dict(id=j,status='NS',runs=[],live=False) for j in range(20)])).encode()
        seen.append(len(body));return Response(body)
    t=time.perf_counter();cpu=time.process_time()
    with patch.object(http.client.HTTPConnection,'request') as sent,patch.object(http.client.HTTPConnection,'getresponse',side_effect=make):
        for i in range(3):
            worker.NEXT_REQUEST.clear()
            out.append(api.fetch('fixtures',h.BASIC,dates=days,expected=p)[0])
        for include in ('teams,country','country,teams'):
            worker.NEXT_REQUEST.clear()
            out.append(api.fetch('leagues',include,expected=p)[0])
        for i in range(2):
            worker.NEXT_REQUEST.clear()
            out.append(api.fetch('livescores',h.FULL,expected=p)[0])
    assert len(out)==7 and all(v==out[0] for v in out) and len(out[0])==20
    return dict(requests=sent.call_count,bytes=sum(seen),consumers=len(out),rows=len(out[0]),cpuMs=round((time.process_time()-cpu)*1000,2),
        tookMs=round((time.perf_counter()-t)*1000,2))
class Sharing(unittest.TestCase):
    def test_measure(self):
        g=old.Collector();self.addCleanup(g.doCleanups);g.setUp()
        result=sweep(h)
        self.assertEqual(result['requests'],4)
        self.assertEqual(c.summary('sportmonks')['used'],4)
    def test_volatile(self):
        g=old.Collector();self.addCleanup(g.doCleanups);g.setUp()
        c.save('sportmonks',old.SYNTHETIC,100,'major')
        with patch.object(h,'_fetch',return_value=([{'id':17,'status':'Live'}],{})) as wire:
            for _ in range(2):h.fetch('fixtures',h.BASIC,dates=('2080-01-01','2080-01-03'),expected=h.pin(core.DATA))
            self.assertEqual(wire.call_count,2)
    def test_304(self):
        g=rss.Reader();self.addCleanup(g.doCleanups);g.setUp();g.policy()
        with core.db() as conn:conn.execute('update settings set value=6 where key="daily_requests"')
        r=rss.rss
        g.get.return_value=worker.FeedBody(g.raw(),Response(b'',ETag='"v1"'))
        self.assertEqual(r.run()['requests'],1)
        prior=r._read(g.data,'cricinfo')
        g.clock.return_value+=3600
        g.get.return_value=worker.FeedBody(b'',Response(b'',304))
        self.assertEqual(r.run()['requests'],1)
        self.assertEqual(g.get.call_args.args[1].get('If-None-Match'),'"v1"')
        after=r._read(g.data,'cricinfo')
        self.assertEqual(after['success'],prior['success'])
        self.assertEqual(after['items'],prior['items'])
        self.assertGreater(after['last'],prior['last'])
        self.assertFalse(worker.FeedBody(b'',Response(b'',ETag='"abc"\r\nOther: test')).validators)
    def test_read_304(self):
        g=old.Collector();self.addCleanup(g.doCleanups);g.setUp()
        u=worker.endpoint(rss.rss.SOURCES['cricinfo']['url'])
        opt={'Accept':'application/rss+xml','If-None-Match':'"v1"'}
        with patch.object(http.client.HTTPConnection,'request'),patch.object(http.client.HTTPConnection,'getresponse',return_value=Response(b'',304)):
            self.assertTrue(worker.checked_get(u,opt,65536).unchanged)
        self.assertEqual(c.snapshot('cricinfo',time.time())['used'],1)
