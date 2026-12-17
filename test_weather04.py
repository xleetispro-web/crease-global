"""Offline v0.4 weather and eligibility checks. No live publisher, fixture or key."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs,urlsplit
import core
import evidence as e
import worker as w
from test_worker03 import Reply


class WeatherTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data=Path(temp.name)
        self.enterContext(patch.object(core,"DATA",self.data))
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE="0"))
        self.enterContext(patch.object(w.socket,"create_connection",side_effect=AssertionError("No network")))
        self.at=datetime(2026,11,14,18,18,tzinfo=timezone.utc)
        self.enterContext(patch.object(e,"now",return_value=self.at))
        self.hourly={name:[val] for name,val in zip(e.FIELDS.split(","),(26,72,21.3,17,25),strict=True)}
        self.hourly["time"]=["2026-11-14T19:00"]
        self.current=dict(time="2026-11-14T18:15",cloud_cover=66,precipitation=.4,
                          interval=900,wind_gusts_10m=30,is_day=0)
        self.obj=dict(hourly=self.hourly,current=self.current,utc_offset_seconds=0)
        self.approved=dict(prepaid=True,owner_approved=True,no_overage=True,free=False,licensed=True,
              cost_usd_micros=0,rights_ref="offline test",allowed_hosts=["example.org"],
              expires=(self.at+timedelta(hours=1)).isoformat(),url="https://example.org/news")

    def report(self):
        with patch.object(e,"fetch",return_value=json.dumps(self.obj)) as fetch:
            self.assertTrue(e.weather(self.data,"live-x",1,2))
            query=parse_qs(urlsplit(fetch.call_args.args[0]).query)
            self.assertEqual(query["current"],[e.CURRENT])
            self.assertEqual(query["hourly"],[e.FIELDS])
        return e.read(self.data,"live-x")[0]

    def test_values_and_daylight(self):
        row=self.report()
        self.assertEqual(row["published"],"")
        for value in ("dew spread 4.7 °C","precipitation 25%","18:15 UTC","cloud 66%","night",
                      "precipitation 0.4 mm in 15 min","gusts 30km/h"):
            self.assertIn(value,row["title"])
        self.current.update(is_day=1,precipitation=0.0,cloud_cover=0)
        self.assertIn("daylight",self.report()["title"])

    def test_missing_stale_and_future_fields(self):
        for t in ("2026-11-14T17:30","2026-11-14T18:30"):
            self.assertEqual(e.conditions({"current":dict(self.current,time=t)},self.at),"")
        self.current.update(cloud_cover=None,interval=None,is_day=None)
        title=self.report()["title"]
        self.assertNotIn("cloud",title)
        self.assertNotIn(" mm in ",title)
        self.assertNotIn("night",title)

    def test_validate_fields_and_units(self):
        for changes in (dict(cloud_cover=True),dict(is_day=2),dict(wind_gusts_10m=-1),dict(precipitation=-5)):
            with patch.dict(self.current,changes),self.assertRaises(ValueError):
                self.report()
        for changes in (dict(utc_offset_seconds=3600),dict(hourly_units={"temperature_2m":"°F"}),
                        dict(current_units={"precipitation":"inch"})):
            with patch.dict(self.obj,changes),self.assertRaises(ValueError):
                self.report()
        self.hourly["time"]*=2
        with self.assertRaises(ValueError):
            self.report()

    def test_one_resolution_and_one_reservation(self):
        core.init()
        with core.db() as c:
            c.execute("update settings set value=1 where key='daily_requests'")
            core.register(c,"live-x",dict(core.demo("T20"),venue="Oval"),"Live",0)
        cfg=dict(self.approved,enabled=True,free=True,noncommercial=True,
                 fixtures={"live-x":dict(verified=True,venue="Oval",lat=1,lon=2)})
        (self.data/"weather.json").write_text(json.dumps(cfg))
        with patch.object(w,"addresses",return_value=["8.8.8.8"]) as dns,patch.object(w,"DirectTLS") as tls:
            tls.return_value.getresponse.return_value=Reply(json.dumps(self.obj).encode())
            self.assertEqual(w.live_weather()["inserted"],1)
            dns.assert_called_once_with(w.WEATHER)
            tls.assert_called_once_with(w.WEATHER,"8.8.8.8")
        with core.db() as c:
            self.assertEqual(w.usage(c)["calls"],1)

    def test_prepaid_eligibility_is_rss_only(self):
        url=self.approved["url"]
        self.assertEqual(w.approve_news(url,self.approved).hostname,"example.org")
        with self.assertRaises(ValueError):
            w.permission(self.approved)
        for changes in (dict(no_overage=False),dict(owner_approved=1),dict(prepaid=1),dict(cost_usd_micros=1),
                        dict(free=0),dict(licensed=False),dict(expires=self.at.isoformat()),dict(rights_ref="")):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                w.approve_news(url,self.approved|changes)

    def test_cache_never_inherits_rights(self):
        folder=self.data/"sources"
        folder.mkdir()
        cfg=self.approved|dict(region="Asia",publisher="Test",assessment="Sample",
                              fixtures={"live-x":["Red","Blue"]})
        a,b=folder/"a.json",folder/"b.json"
        for path in (a,b):
            path.write_text(json.dumps(cfg))
        def retrieve(url,policy):
            b.write_text(json.dumps(dict(cfg,owner_approved=False)))
            return "<rss><channel/></rss>"
        result=e.batch(self.data,retrieve)
        self.assertEqual((result["fetched"],len(result["errors"])),(1,1))
