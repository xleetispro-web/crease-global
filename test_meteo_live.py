"""Synthetic Open-Meteo envelopes, clock, fixture isolation and feature wiring. No network."""
from datetime import datetime,timezone,timedelta
import json, os, unittest
from unittest.mock import patch
import core,worker,conditions,evidence,meteo_live as met,condition_features
import test_conditions,test_condition_ledger as ledger,condition_ledger,telegram_bot

def payload(at):
    now=datetime.fromtimestamp(at,timezone.utc).replace(second=0,microsecond=0)
    now=now.replace(minute=now.minute//15*15)
    stamp=lambda d:d.strftime("%Y-%m-%dT%H:%M")
    current=dict(time=stamp(now),interval=900,temperature_2m=28,relative_humidity_2m=79,
                 dew_point_2m=23,wind_speed_10m=16,cloud_cover=11,precipitation=.4,rain=.3,is_day=1)
    forecast={k:[v] for k,v in current.items() if k not in ("time","interval","is_day")}
    forecast.update(temperature_2m=[29],relative_humidity_2m=[70],precipitation_probability=[55],
                    time=[stamp(now.replace(minute=0)+timedelta(hours=1))])
    units={k:v[1] for k,v in evidence.WEATHER_FIELDS.items()}
    units.update(time="iso8601",interval="seconds",rain="mm",is_day="")
    return dict(utc_offset_seconds=0,latitude=18.94,longitude=72.82,
                current=current,current_units=units.copy(),hourly=forecast,hourly_units=units.copy())

class Station(unittest.TestCase):
    setUp=test_conditions.GroundInputTests.setUp
    view=test_conditions.GroundInputTests.view
    site="Wankhede Stadium, Mumbai"
    def enable(self,n=5):
        with core.db() as c:c.execute("update settings set value=? where key='daily_requests'",(n,))
    def seen(self):
        with core.db() as c:return worker.usage(c)["calls"]
    def configure(self,two=True):
        cfg=dict(enabled=True,free=True,noncommercial=True,cost_usd_micros=0,
            rights_ref="fixture test",expires=ledger.iso(self.at+3600),interval_minutes=15,model_use=True)
        a=dict(verified=True,venue=self.meta["venue"],lat=18.938917,lon=72.825722)
        cfg["fixtures"]={self.key:a}
        if two:
            cfg["fixtures"]["live-b"]=a
            with core.db() as c:core.register(c,"live-b",dict(self.meta,balls=[],competition="Separate"),"Live",0)
        self.save(cfg)
        return cfg
    def save(self,cfg):
        (core.DATA/"weather.json").write_text(json.dumps(cfg))
    def test_fresh_and_expired_readings(self):
        self.enable()
        with patch.object(evidence,"fetch",return_value=json.dumps(payload(self.at))) as get:
            x=met.probe(self.site,True)["test"]
            self.assertEqual(x["latest"],"Fresh")
            self.assertFalse(x["cached"])
            self.assertEqual(x["estimate"]["values"]["liquid_rain_mm"],.3)
            self.assertEqual(x["forecast"]["values"]["rain_probability_pct"],55)
            self.assertEqual(x["forecast"]["values"]["rain_interval_min"],60)
            self.assertTrue(met.probe(self.site,True)["test"]["cached"])
            self.assertEqual(get.call_count,1)
            self.assertNotIn("apikey",get.call_args.args[0])
            self.assertEqual(self.seen(),1)
            self.assertFalse(self.view()["records"])
        with patch("time.time",return_value=self.at+1800):
            x=met.status()["test"]
            self.assertIsNone(x["estimate"])
            self.assertIsNotNone(x["forecast"])
        with patch("time.time",return_value=self.at+2700):
            x=met.status()["test"]
            self.assertIsNone(x["forecast"])
            self.assertEqual(x["latest"],"Stale")
    def test_limits_consent_and_sanitization(self):
        self.enable(0)
        with patch.object(evidence,"fetch") as get:
            for venue,consent in [(self.site,False),(self.site,1),("City centre",True)]:
                with self.assertRaises(ValueError):met.probe(venue,consent)
            self.assertEqual(met.probe(self.site,True)["test"]["latest"],"Blocked")
            self.assertFalse(get.called)
        self.assertEqual(self.seen(),0)
        with patch.object(evidence,"fetch",side_effect=ValueError("key=unsafe")) as get:
            with worker.free_probe(worker.WEATHER):
                x=met.probe("Lord's",True)
            self.assertEqual(x["test"]["latest"],"Blocked")
            self.assertNotIn("unsafe",json.dumps(x))
            self.assertEqual(self.seen(),1)
            self.assertEqual(get.call_count,1)
        self.assertFalse(worker.enabled())
    def test_offline_denies_probe(self):
        with patch.dict(os.environ,CREASE_OFFLINE="1"),self.assertRaises(ValueError):
            met.probe(self.site,True)
        self.assertEqual(self.seen(),0)
    def test_missing_and_invalid_units(self):
        site=met.CATALOG[self.site]
        raw=payload(self.at)
        for k in ("rain","precipitation","relative_humidity_2m"):raw["current"][k]=None
        vals=met._parse(raw,site,evidence.now(),True)["blocks"][0]["values"]
        self.assertFalse(set(vals)&{"rain_mm","liquid_rain_mm","humidity","rain_interval_min"})
        for changes in (dict(temperature_2m="°F"),dict(rain="in"),dict(interval="minutes"),dict(wind_speed_10m=None)):
            bad=payload(self.at)
            bad["current_units"].update(changes)
            with self.assertRaises(ValueError):met._parse(bad,site,evidence.now(),True)
        for changes in (dict(latitude=-40),dict(utc_offset_seconds=3600),dict(longitude=True)):
            with self.assertRaises(ValueError):met._parse(raw|changes,site,evidence.now(),True)
        with self.assertRaises(ValueError):
            met.verified_mapping(self.key,dict(site,lat=1,verified=True))
    def test_two_mappings_one_fetch_keep_observations_distinct(self):
        self.enable()
        cfg=self.configure()
        with patch.object(evidence,"fetch",return_value=json.dumps(payload(self.at))) as get:
            a=worker.live_weather()
            self.assertEqual((a["inserted"],a["structured"]),(2,4))
            b=worker.live_weather()
            self.assertEqual((b["inserted"],b["structured"]),(0,0))
            self.assertEqual((self.seen(),get.call_count),(1,1))
            st=met.status()
            self.assertEqual((len(st["configured"]),len(st["stations"])),(2,1))
            self.assertEqual(st["stations"][0]["latest"],"Fresh")
            self.assertTrue(evidence.read(self.data,self.key))
            self.assertFalse(evidence.read(self.data,self.key,datetime.fromtimestamp(self.at+1800,timezone.utc)))
            self.assertFalse(self.view(-1)["records"])
            snap=self.view(1)
            self.assertEqual(snap["values"]["humidity"],79)
            self.assertEqual(snap["forecast"]["humidity"],70)
            self.assertEqual(snap["forecast"]["cloud_pct"],11)
            self.assertEqual(snap["forecast"]["rain_interval_min"],60)
            self.assertIsNone(snap["dew_probability"])
            self.assertIsNone(snap["values"]["wet_ball"])
            self.assertIsNone(snap["values"]["ground_dew"])
            cfg["rights_ref"]="changed"
            self.save(cfg)
            self.assertEqual(met.status()["stations"][0]["latest"],"Untested")
            self.assertEqual(worker.live_weather()["structured"],0)
            self.assertEqual(get.call_count,1)
    def test_permission_revoked_by_response_time(self):
        self.configure(False);self.enable()
        def turn_off(*args,**kwargs):
            self.save({"enabled":False})
            return json.dumps(payload(self.at))
        with patch.object(evidence,"fetch",side_effect=turn_off):
            self.assertEqual(worker.live_weather()["status"],"Blocked")
            self.assertEqual(self.seen(),1)
            self.assertFalse(self.view()["records"])
            self.assertFalse(met.status()["stations"])

class WeatherInput(unittest.TestCase):
    setUp=ledger.LiveResearch.setUp
    send=ledger.LiveResearch.send
    def test_committed_features_and_telegram(self):
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE="0"))
        self.enterContext(patch.object(worker.socket,"getaddrinfo",side_effect=AssertionError("offline only")))
        self.clock.return_value=self.t+3
        t=self.clock.return_value
        cfg=dict(free=True,noncommercial=True,enabled=True,cost_usd_micros=0,model_use=True,
                 rights_ref="test only",expires=ledger.iso(t+3600),
                 fixtures={self.key:dict(venue=self.meta["venue"],verified=True,lat=18.94,lon=72.82)})
        (core.DATA/"weather.json").write_text(json.dumps(cfg))
        with core.db() as c:
            c.execute("update settings set value=1 where key='daily_requests'")
            base=c.execute("select result from predictions where id=?",(self.key,)).fetchone()[0]
        with patch.object(evidence,"now",return_value=datetime.fromtimestamp(t,timezone.utc)),\
             patch.object(evidence,"fetch",return_value=json.dumps(payload(t))):
            self.assertEqual(worker.live_weather()["structured"],2)
        self.send(0)
        with core.db() as c:
            row=condition_ledger._last(c,self.key,0)[0]
            item=condition_ledger._read(row[4])
            self.assertEqual(item["features"]["condition/humidity"],79.)
            self.assertEqual(item["features"]["condition/forecast_humidity"],70.)
            self.assertNotIn("condition/wet_ball",item["features"])
            self.assertIn("Relative humidity · 79 %",telegram_bot.render(c,self.key,"/conditions"))
            self.assertEqual(base,c.execute("select result from predictions where id=?",(self.key,)).fetchone()[0])
            self.assertFalse(item["shadow"])
