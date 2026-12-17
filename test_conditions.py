"""Synthetic live fixtures and provider responses. Never call a real service or the owner's DB."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
import json
import os
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch
import conditions as g
import core
import evidence
import sports_news
import worker


def iso(stamp):
    return datetime.fromtimestamp(stamp,timezone.utc).isoformat()


class GroundInputTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data=Path(tmp.name)
        self.enterContext(patch.object(core,"DATA",self.data))
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE="0"))
        self.enterContext(patch.object(worker.socket,"getaddrinfo",side_effect=AssertionError("No DNS")))
        self.enterContext(patch.object(worker.socket,"create_connection",side_effect=AssertionError("No network")))
        core.init()
        # Keep expiry checks reproducible even if run just before the next UTC forecast hour.
        self.at=int(time.time()//3600)*3600+900
        self.enterContext(patch("time.time",return_value=self.at))
        self.enterContext(patch.object(evidence,"now",return_value=datetime.fromtimestamp(self.at,timezone.utc)))
        self.key="live-test"
        self.meta=dict(name="A vs B",venue="Oval North",date=iso(self.at)[:10],format="T20",team="A",
                       gender="female",competition="Practice",target=None)
        with core.db() as c:
            core.register(c,self.key,dict(self.meta,balls=[]),"Live",0)
        self.policy=dict(enabled=True,licensed=True,free=True,model_use=True,cost_usd_micros=0,
                         rights_ref="offline example",expires=iso(self.at+3600),host="example.org",
                         matches=[self.key],source="commentary",family="Wire A",poll_seconds=15)

    def entry(self,**extra):
        return dict(op="condition",panel="Conditions",id=self.key,fixture=self.meta["name"],date=self.meta["date"],
                    venue=self.meta["venue"],innings="1",observed=iso(self.at-5),kind="observed",pos=0,
                    uncertainty="medium",summary="Inspection at the boundary",rights="yes")|extra

    def add(self,offset=0,**extra):
        with core.db() as c:
            return g.submit(c,self.key,self.meta,self.entry(**extra),self.at+offset)

    def view(self,offset=0):
        with core.db() as c:
            return g.snapshot(c,self.key,self.meta,self.at+offset)

    def bulletin(self,*items):
        (self.data/"condition_sources.json").write_text(json.dumps({"ground":self.policy}),encoding="utf8")
        folder=self.data/"conditions-inbox"
        folder.mkdir(exist_ok=True)
        (folder/"ground.json").write_text(json.dumps(items),encoding="utf8")

    def item(self,**fields):
        return self.entry(kind="reported",event_id="report-1",link="https://example.org/match",
                          speaker="Reporter")|fields

    def test_unknown_dry_damp_wet(self):
        snap=self.view()
        self.assertTrue(all(v is None for v in snap["values"].values()))
        self.assertTrue(all(v is None for v in snap["forecast"].values()))
        versions={snap["version"]}
        for i,level in enumerate((None,"light","heavy")):
            proof=self.add(i,observed=iso(self.at-4+i),ground_dew="yes" if i else "no",severity=level or "",
                           wet_ball="yes" if i==2 else "no",wet_surface="yes" if i else "no",
                           pitch="damp" if i else "dry",grip="yes" if i==2 else "no")
            result=self.view(i)
            self.assertEqual(result["values"]["ground_dew"],bool(i))
            self.assertEqual(result["values"]["wet_ball"],i==2)
            self.assertEqual(result["values"]["severity"],level)
            self.assertEqual(result["sources"]["pitch"],proof)
            self.assertIsNone(result["dew_probability"])
            versions.add(result["version"])
        self.assertEqual(len(versions),4)
        self.assertFalse(self.view()["values"]["ground_dew"])
        self.assertEqual(self.view(2)["version"],self.view(3)["version"])

    def test_multi_signal_units_and_precision(self):
        self.add(air_c="26.267",dew_c="25.016",humidity="97.011",cloud_pct="85",wind_kmh="4.5",
                 gust_kmh="9",daylight="no",rain_mm="0",pitch="spin",ball_age="0",style="off_spin",
                 bowler="Example bowler",ground_dew="yes",wet_ball="yes",severity="moderate")
        result=self.view()
        v=result["values"]
        self.assertEqual((v["spread_c"],v["humidity"],v["rain_mm"],v["ball_age"]),(1.251,97.011,0,0))
        self.assertFalse(v["daylight"])
        self.assertEqual(v["style"],"off_spin")
        self.assertEqual(v["bowler"],"Example bowler")
        self.assertEqual(result["units"]["humidity"],"%")
        self.assertIsNone(v["dew_risk"])
        self.assertIsNone(result["dew_probability"])
        self.assertIsNone(v["wet_surface"])
        self.assertEqual(result["records"][0]["mode"],"manual")

    def test_reject_spoofing_and_bad_data(self):
        for field,value in (("fixture","B vs A"),("venue","Oval South"),("date","1990-01-01"),
                    ("innings","2"),("id","live-different"),("pos",1),("rights","no"),
                    ("source","venue"),("family","Other"),("received",iso(self.at-600)),("mode","automatic"),
                    ("issued",iso(self.at-10)),("dew_probability","90"),("spread_c","1.5"),
                    ("observed",iso(self.at+30)),("observed","2020-01-01T00:00"),("observed",iso(self.at-1500)),
                    ("humidity","101"),("air_c","NaN"),("wet_ball","unknown"),("pitch","fast"),
                    ("uncertainty","20%"),("ball_age","1.2"),("style","pace"),
                    ("link","http://example.org/test"),("link","https://127.0.0.1/x"),("link","https://example.org/feed?token=abc")):
            with self.subTest(field=field,value=value),self.assertRaises(ValueError):
                self.add(**({"humidity":"70"}|{field:value}))
        self.assertFalse(self.view()["records"])

    def test_negation_and_speculation(self):
        with self.assertRaises(ValueError):
            self.add(summary="No dew on the ground",ground_dew="yes")
        with self.assertRaises(ValueError):
            self.add(summary="Dew may arrive later",wet_ball="yes")
        with self.assertRaises(ValueError):
            self.add(summary="The ball is not wet",wet_ball="yes")
        self.add(summary="No dew",ground_dew="no")
        self.assertTrue(self.view()["records"][0]["negated"])
        self.assertFalse(self.view()["values"]["ground_dew"])
        self.add(1,kind="opinion",summary="The ball could get wet",speaker="Retired player",wet_ball="yes")
        self.assertIsNone(self.view(1)["values"]["wet_ball"])
        self.assertEqual(self.view(1)["records"][0]["status"],"opinion")
        self.add(2,summary="Ball seen by the rope",uncertainty="high",wet_ball="yes")
        self.assertIsNone(self.view(2)["values"]["wet_ball"])

    def test_forecast_is_never_current(self):
        self.add(kind="forecast",valid=iso(self.at+900),dew_risk="high",humidity="95",air_c="24",
                 dew_c="21.9",rain_probability_pct="70",summary="Dew may arrive later")
        result=self.view()
        self.assertEqual(result["forecast"]["humidity"],95)
        self.assertEqual(result["forecast"]["spread_c"],2.1)
        self.assertEqual(result["values"]["dew_risk"],"high")
        self.assertTrue(all(result["values"][name] is None for name in ("ground_dew","wet_ball","humidity","dew_c")))
        self.assertIsNone(result["dew_probability"])
        self.assertGreater(result["records"][0]["valid"],result["cutoff"])
        self.assertIsNone(result["records"][0]["observed"])
        self.assertFalse(self.view(-1)["records"])
        self.assertIsNone(self.view(901)["values"]["dew_risk"])
        self.assertEqual(len(self.view(901)["stale"]),1)
        with self.assertRaises(ValueError):
            self.add(kind="forecast",valid=iso(self.at+900),ground_dew="yes")

    def test_independent_conflict_and_direct_priority(self):
        self.add(kind="reported",summary="Boundary crew saw dew",ground_dew="yes",severity="heavy",
                 link="https://a.example.org/source")
        self.add(kind="reported",summary="No dew",ground_dew="no",link="https://b.example.org/source")
        result=self.view()
        self.assertIn("ground_dew",result["conflicts"])
        self.assertIsNone(result["values"]["ground_dew"])
        self.assertIsNone(result["values"]["severity"])
        self.add(1,observed=iso(self.at),ground_dew="no",summary="Ground dew absent")
        result=self.view(1)
        self.assertFalse(result["values"]["ground_dew"])
        self.assertIn("ground_dew",result["disputed"])

    def test_same_family_updates_and_append_only(self):
        proof=self.add(ground_dew="yes")
        with self.assertRaises(ValueError):
            self.add(1,ground_dew="yes")
        self.add(2,observed=iso(self.at+1),ground_dew="no")
        self.assertEqual(self.view()["sources"]["ground_dew"],proof)
        self.assertFalse(self.view(2)["values"]["ground_dew"])
        for sql in ("delete from ground_observations","update ground_observations set received=0"):
            with self.assertRaises(sqlite3.IntegrityError),core.db() as c:
                c.execute(sql)

    def test_issuer_not_receipt_and_no_mixed_spread(self):
        self.add(air_c="23.7")
        self.add(1,dew_c="21.5",observed=iso(self.at))
        self.assertIsNone(self.view(1)["values"]["spread_c"])
        self.add(2,air_c="30",observed=iso(self.at-40))
        self.assertEqual(self.view(2)["values"]["air_c"],23.7)
        self.assertIsNone(self.view(1400)["values"]["air_c"])

    def test_position_fields_stop_after_outcome(self):
        self.add(ball_age="40",style="pace",bowler="Current bowler",wind_kmh="11")
        with core.db() as c:
            c.execute("insert into outcomes values(?,?,?,?)",(self.key,0,self.at+4,"{}"))
            c.execute("update matches set pos=1 where id=?",(self.key,))
        self.assertEqual(self.view(3)["values"]["ball_age"],40)
        self.assertIsNone(self.view(4)["values"]["ball_age"])
        self.assertIsNone(self.view(4)["values"]["style"])
        self.assertEqual(self.view(4)["values"]["wind_kmh"],11)

    def test_local_adapter_and_unchanged_repoll(self):
        self.bulletin(self.item(summary="Heavy dew on the outfield"))
        self.assertEqual(worker.condition_bulletins()["saved"],1)
        previous=self.view(1)
        self.assertEqual(previous["values"]["severity"],"heavy")
        self.assertEqual(previous["records"][0]["family"],"wire a")
        self.assertEqual(previous["records"][0]["mode"],"automatic")
        self.assertEqual(worker.condition_bulletins()["duplicates"],0)
        with patch("time.time",return_value=self.at+20):
            self.assertEqual(worker.condition_bulletins()["duplicates"],1)
        self.assertEqual(previous["version"],self.view(25)["version"])
        self.assertEqual(previous["last_received"],self.view(25)["last_received"])

    def test_bulletin_access_and_exact_mapping(self):
        self.bulletin(self.item(summary="No dew",venue="Oval"),
                      self.item(summary="Dew may arrive later",event_id="report-2"),
                      self.item(summary="The ball is wet",event_id="report-3",link="https://elsewhere.org/report"))
        self.assertEqual(worker.condition_bulletins()["blocked"],3)
        self.policy.update(model_use=False)
        self.bulletin(self.item(summary="The ball is wet"))
        self.assertEqual(worker.condition_bulletins()["blocked"],1)
        self.assertFalse(self.view(30)["records"])

    def test_typed_bulletin_issued_at_and_syndication(self):
        first=self.item(summary="Dew on the ground",issued=iso(self.at-3),ground_dew=True,humidity=83.9,innings=1)
        self.bulletin(first)
        self.assertEqual(worker.condition_bulletins()["saved"],1)
        self.assertAlmostEqual(self.view(1)["records"][0]["issued"],self.at-3,places=5)
        self.add(1,kind="reported",summary=first["summary"],ground_dew="yes",humidity="83.9",
                 link="https://syndication.example.org/story",observed=iso(self.at))
        result=self.view(2)
        self.assertEqual(result["records"][0]["status"],"syndicated")
        self.assertEqual(result["sources"]["ground_dew"],result["records"][1]["proof"])

    def test_stale_fixture_or_closed_position(self):
        with core.db() as c:
            c.execute("insert into outcomes values(?,?,?,?)",(self.key,0,self.at,"{}"))
        with self.assertRaises(ValueError):
            self.add(1,wet_ball="yes")
        with self.assertRaises(ValueError):
            self.add(91,wet_ball="yes")

    def test_legacy_ground_specific_only(self):
        with core.db() as c:
            for n,(subject,summary) in enumerate((("Oval","Dew is visible"),("Oval North","Dew may arrive later"),
                                                 ("Oval North","Dew is visible on the ground"))):
                q=dict(category="Weather",side="ground",claim="dew",subject=subject,
                       link=f"https://example.org/post{n}",publisher="Family",summary=summary,
                       published=iso(self.at-1),rights="yes")
                sports_news.submit(c,self.key,q,self.at)
        result=self.view()
        self.assertEqual(len(result["records"]),1)
        self.assertTrue(result["values"]["ground_dew"])
        self.assertIsNone(result["values"]["wet_ball"])

    def weather_data(self):
        at=datetime.fromtimestamp(self.at,timezone.utc).replace(second=0,microsecond=0)
        target=at.replace(minute=0)+timedelta(hours=1)
        return dict(current=dict(time=at.strftime("%Y-%m-%dT%H:%M"),interval=900,temperature_2m=27.32,
                    relative_humidity_2m=88,dew_point_2m=24.01,cloud_cover=38,wind_gusts_10m=22,
                    wind_speed_10m=14.31,precipitation=.4,is_day=0),
                    hourly=dict(time=[target.strftime("%Y-%m-%dT%H:%M")],temperature_2m=[25.8],
                                relative_humidity_2m=[95],dew_point_2m=[25.1],precipitation_probability=[40]))

    def test_weather_end_to_end_and_cache(self):
        cfg=dict(enabled=True,free=True,noncommercial=True,cost_usd_micros=0,rights_ref="authorized test",
                 expires=iso(self.at+7200),interval_minutes=15,fixtures={self.key:dict(verified=True,
                 fixture="A vs B",venue="Oval North",date=self.meta["date"],innings=1,lat=13.1,lon=78.2)})
        with core.db() as c:
            c.execute("update settings set value=3 where key='daily_requests'")
        path=self.data/"weather.json"
        path.write_text(json.dumps(cfg))
        with patch.object(evidence,"fetch",return_value=json.dumps(self.weather_data())) as get:
            self.assertEqual(worker.live_weather()["structured"],2)
            self.assertEqual(worker.live_weather()["structured"],0)
            get.assert_called_once()
            cfg["fixtures"][self.key]["innings"]=2
            path.write_text(json.dumps(cfg))
            self.assertEqual(worker.live_weather()["status"],"Blocked")
        snap=self.view(3)
        self.assertEqual(snap["values"]["spread_c"],3.31)
        self.assertEqual(snap["values"]["humidity"],88)
        self.assertEqual(snap["values"]["rain_interval_min"],15)
        self.assertFalse(snap["values"]["daylight"])
        self.assertIsNone(snap["values"]["ground_dew"])
        self.assertEqual(snap["forecast"]["humidity"],95)
        self.assertIsNone(snap["forecast"]["wind_kmh"])
        self.assertIsNone(snap["dew_probability"])
        self.assertTrue(all(r["issued"] is None and r["observed"] is None for r in snap["records"]))

    def test_no_receipt_replay_of_same_model_product(self):
        blocks=evidence.weather_blocks(self.weather_data(),datetime.fromtimestamp(self.at,timezone.utc))
        with core.db() as c:
            self.assertEqual(g.weather(c,self.key,self.meta,blocks,self.at,13.1,78.2),2)
            self.assertEqual(g.weather(c,self.key,self.meta,blocks,self.at+0.01,13.1,78.2),0)
        self.assertEqual(self.view(1)["last_received"],self.at)
