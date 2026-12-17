"""Offline scheduler/transport tests using a private DB and synthetic payloads."""
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
from email.utils import format_datetime
import io
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import core
import evidence
import feed
import test_providers
import worker as w


class Reply(io.BytesIO):
    def __init__(self, raw, status=200, headers=None):
        super().__init__(raw)
        self.status=status
        self.getheader=(headers or {}).get


class TestWorker(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data=Path(folder.name)
        self.net=[]
        self.responses=[]
        self.enterContext(patch.object(core,"DATA",self.data))
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE="0"))
        self.enterContext(patch.dict(w.NEXT_REQUEST,{},clear=True))
        self.enterContext(patch.object(w.socket,"getaddrinfo",return_value=[(0,0,0,0,("8.8.8.8",443))]))
        self.enterContext(patch.object(w.socket,"create_connection",side_effect=AssertionError("network forbidden")))
        self.enterContext(patch.object(w,"DirectTLS",return_value=self))
        self.enterContext(patch.object(evidence,"fetch",side_effect=AssertionError("external request forbidden")))
        core.init()
        self.free=dict(free=True, cost_usd_micros=0, rights_ref="offline",
                       expires=(evidence.now()+dt.timedelta(hours=1)).isoformat())
        self.key="live-example"

    def close(self):
        pass

    def request(self,method,path,headers):
        self.net.append((method,path,headers))

    def getresponse(self):
        return self.responses.pop(0)

    def limit(self,n=10):
        with core.db() as c:
            c.execute("update settings set value=? where key='daily_requests'",(n,))

    def used(self):
        with core.db() as c:
            row=w.usage(c)
            self.assertEqual(row["estimated_usd"],0)
            return row["calls"]

    def fixture(self):
        with core.db() as db:
            core.register(db,self.key,dict(core.demo("T20"),venue="Example Oval"),"Live",0)

    def weather(self):
        cfg=dict(self.free,enabled=True,noncommercial=True,fixtures={self.key:dict(
            venue="Example Oval",lat=51.4,lon=-0.1,verified=True)})
        loc=self.data/"weather.json"
        loc.write_text(json.dumps(cfg))
        return cfg,loc

    def feed_cfg(self):
        folder=self.data/"sources"
        folder.mkdir(exist_ok=True)
        row=dict(self.free,licensed=True,allowed_hosts=["example.org"],url="https://example.org/sport",
                 region="Asia",publisher="Example",assessment="Attribution",
                 fixtures={self.key:["North","South"]})
        loc=folder/"private-name.json"
        loc.write_text(json.dumps(row))
        return row,loc

    def test_no_network_before_opt_in_or_in_offline_mode(self):
        self.feed_cfg()
        self.weather()
        self.fixture()
        for mode in ("0","1"):
            with patch.dict(os.environ,CREASE_OFFLINE=mode),patch.object(w.providers,"poll") as poll:
                if mode=="1":
                    self.limit()
                    health={}
                    w.monitor(health)
                    self.assertEqual(health["providers"]["status"],"Off")
                for fn in (w.run,w.live_providers,w.live_weather):
                    self.assertEqual(fn()["status"],"Off")
                poll.assert_not_called()
        self.assertFalse(self.net)
        self.assertEqual(self.used(),0)

    def test_provider_gateway_to_db(self):
        self.limit(2)
        cfg,sr,sm=test_providers.sample(time.time())
        (self.data/"providers.json").write_text(json.dumps(cfg))
        secret="offlineDummySecret"
        self.responses=[Reply(json.dumps(obj).encode()) for obj in (sr,sm)]
        keys=dict.fromkeys(w.providers.SOURCES,secret)
        with patch.object(w.providers,"credentials",return_value=keys):
            result=w.live_providers()
        self.assertEqual(result["published"],1)
        self.assertEqual(len(self.net),2)
        self.assertEqual(self.used(),2)
        self.assertEqual(self.net[0][2]["x-api-key"],secret)
        self.assertIn("api_token="+secret,self.net[1][1])
        self.assertNotIn(secret,str(result))
        self.assertEqual(feed.scan()["wire-test1"],"Live")
        with core.db() as c:
            self.assertEqual(set(row[0] for row in c.execute("select host from usage")),
                             {"api.sportradar.com","cricket.sportmonks.com"})
            self.assertEqual(core.current(c,"live-wire-test1")[0]["pos"],3)

    def test_private_destinations_and_route_checks(self):
        self.limit()
        headers={"Accept":"application/json","x-api-key":"testToken"}
        sr="https://api.sportradar.com/cricket-t2/en/matches/sr:match:123/timeline.json"
        for bad in (sr.replace("api.sportradar.com","example.org"),sr+"?token=testToken",sr+"#abc",
                    sr.replace("https","http"),sr.replace("sr:match:123","..")):
            with self.assertRaises(ValueError):
                w.provider_request(bad,headers)
        self.assertEqual(self.used(),0)
        dns=[(0,0,0,0,(ip,443)) for ip in ("8.8.8.8","127.0.0.1")]
        with patch.object(w.socket,"getaddrinfo",return_value=dns):
            with self.assertRaises(ValueError) as error:
                w.provider_request(sr,headers)
            self.assertNotIn("testToken",str(error.exception))
        self.assertFalse(self.net)
        self.assertEqual(self.used(),1)

    def test_stop_on_redirect_oversize_and_encoding(self):
        self.limit()
        u=w.endpoint("https://example.org/rss")
        self.responses=[Reply(b"ok",302),Reply(b"oversize"),Reply(b"ok",headers={"Content-Length":"3"}),
                        Reply(b"ok",headers={"Content-Encoding":"gzip"})]
        for _ in range(4):
            with self.assertRaises(ValueError):
                w.free_get(u,{},2)
        self.assertEqual(self.used(),4)
        self.assertEqual(len(self.net),4)

    def test_transport_requires_scoped_permission_and_backs_off(self):
        self.limit(5)
        cfg,sr,sm=test_providers.sample(time.time())
        key="secretName"
        keys=dict.fromkeys(w.providers.SOURCES,key)
        (self.data/"providers.json").write_text(json.dumps(cfg))
        url,headers=w.providers.calls(cfg["fixtures"][0],keys)[0]
        with self.assertRaises(ValueError):
            w.provider_request(url,headers)
        self.assertFalse(self.net)
        self.assertEqual(self.used(),1)
        w.NEXT_REQUEST.clear()
        self.responses=[Reply(b"throttle",429,{"Retry-After":"120"})]
        for _ in range(2):
            with self.assertRaises(ValueError) as error:
                w.providers.authorized_get(self.data,cfg,"sportradar","private_storage_display_and_model_use",
                                           w.provider_request,url,headers)
            self.assertNotIn(key,str(error.exception))
        self.assertEqual(len(self.net),1)
        self.assertEqual(self.used(),2)

    def test_rebinding_ipv6_and_mixed_framing(self):
        self.limit()
        for ip in ("::ffff:8.8.8.8","64:ff9b::7f00:1","2002:7f00:0001::","fe80::1"):
            with patch.object(w.socket,"getaddrinfo",return_value=[(0,0,0,0,(ip,443))]),self.assertRaises(ValueError):
                w.addresses("example.org")
        self.responses=[Reply(b"ok",headers={"Transfer-Encoding":"chunked","Content-Length":"2"})]
        with self.assertRaises(ValueError):
            w.free_get(w.endpoint("https://example.org/rss"),{},10)

    def test_weather_eligible_and_stale(self):
        self.limit()
        self.fixture()
        self.weather()
        stamp=evidence.now()
        hourly={key:[v] for key,v in zip(evidence.FIELDS.split(","),(21,62,13,20,32))}
        hourly["time"]=[(stamp+dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:00")]
        with patch.object(evidence,"fetch",return_value=json.dumps({"hourly":hourly})) as fetch, \
                patch.object(evidence,"now",return_value=stamp):
            self.assertEqual(w.live_weather()["inserted"],1)
            self.assertTrue(fetch.call_args.args[0].startswith("https://api.open-meteo.com/v1/forecast?"))
            self.assertIn("precipitation 32%",evidence.read(self.data,self.key)[0]["title"])
            with core.db() as db:
                db.execute("update matches set stamp=0 where id=?",(self.key,))
            self.assertEqual(w.live_weather()["eligible"],0)
            fetch.assert_called_once()
        self.assertEqual(self.used(),1)

    def test_no_weather_for_ambiguous_venues_or_paid_sources(self):
        self.limit()
        self.fixture()
        cfg,path=self.weather()
        for flag in (dict(noncommercial=False),dict(free=False),dict(cost_usd_micros=1),
                     dict(rights_ref=""),dict(expires="2000-01-01T00:00:00Z")):
            path.write_text(json.dumps(dict(cfg,**flag)))
            self.assertEqual(w.live_weather()["status"],"Blocked")
        for flag in (dict(verified=False),dict(venue="Wrong ground"),dict(lat=91)):
            data=dict(cfg,fixtures={self.key:dict(cfg["fixtures"][self.key],**flag)})
            path.write_text(json.dumps(data))
            self.assertEqual(w.live_weather()["status"],"Blocked")
        self.assertEqual(self.used(),0)

    def test_news_and_cached_rights(self):
        self.limit()
        cfg,path=self.feed_cfg()
        dup=path.with_name("second.json")
        dup.write_text(json.dumps(cfg))
        xml=("<rss><channel><item><title>North v South</title><link>https://example.org/article</link>"
             f"<pubDate>{format_datetime(evidence.now())}</pubDate></item></channel></rss>")
        self.responses=[Reply(xml.encode())]
        r=w.run()
        self.assertEqual((r["inserted"],r["fetched"],r["sources"]),(1,1,2))
        for flag in (dict(cost_usd_micros=1),dict(free=False),dict(allowed_hosts=["denied.test"]),
                     dict(url="https://example.org/feed?secret=abc")):
            dup.write_text(json.dumps(dict(cfg,**flag)))
            r=w.run()
            self.assertEqual(r["status"],"Blocked")
            self.assertNotIn("abc",str(r))
        self.assertEqual(self.used(),1)

    def test_concurrent_quota(self):
        self.limit(2)
        def attempt(_):
            try:
                w.reserve("example.org")
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(attempt,range(8))),2)
        self.assertEqual(self.used(),2)

    def test_timer_and_error_privacy(self):
        stop=threading.Event()
        health={}
        observed=[]
        lock=threading.Lock()
        def check(name):
            with lock:
                observed.append(name)
                if len(observed)==3:
                    stop.set()
            raise ValueError("Secret=example")
        with patch.object(w,"live_weather",lambda:check("weather")), \
                patch.object(w,"run",lambda:check("research")), \
                patch.object(w,"live_providers",lambda:check("providers")):
            thread=threading.Thread(target=w.monitor,args=(health,stop),daemon=True)
            thread.start()
            self.assertTrue(stop.wait(2))
            thread.join(2)
        self.assertEqual(sorted(observed),["providers","research","weather"])
        self.assertNotIn("Secret",str(health))
        self.assertEqual((w.PROVIDER_INTERVAL,w.RESEARCH_INTERVAL),(15,1800))
