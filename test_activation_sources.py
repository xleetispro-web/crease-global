"""Owner source setup through real workers, synthetic payloads and disposable Windows credentials."""
from datetime import datetime,timedelta,timezone
from email.utils import format_datetime
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import activation_sources as setup
import conditions
import core
import evidence
from test_worker03 import Reply
import vault
import worker


class SourceSetupTests(unittest.TestCase):
    def setUp(self):
        root=tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root=Path(root.name)
        self.enterContext(patch.object(core,"DATA",self.root))
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE="0"))
        self.enterContext(patch.object(worker.socket,"getaddrinfo",side_effect=AssertionError("No DNS")))
        self.enterContext(patch.object(worker.socket,"create_connection",side_effect=AssertionError("No network")))
        self.now=datetime(2026,12,15,3,15,tzinfo=timezone.utc)
        self.enterContext(patch("time.time",return_value=self.now.timestamp()))
        self.enterContext(patch.object(evidence,"now",return_value=self.now))
        core.init()
        self.episode="live-abc1"
        self.meta=dict(name="Alpha vs Beta",venue="North Oval",date="2026-12-15",team="Alpha",
                       format="T20",target=None,competition="Local league",gender="female")
        with core.db() as c:
            core.register(c,self.episode,dict(self.meta,balls=[]),"Live",0)
        base=dict(id=self.episode,enabled=True,approved=True,plan="free",rights_ref="private-reference",
                  expires=(self.now+timedelta(hours=2)).isoformat())
        self.news=dict(base,name="north",url="https://example.org/sport.xml",terms=["Alpha","Beta"],
                       region="Europe",publisher="Synthetic press",assessment="Unconfirmed")
        self.weather=dict(base,verified=True,model_use=True,interval_minutes=15,noncommercial=True,
                          lat=12.5,lon=-20.5,venue="North Oval")
        self.commentary=dict(base,name="desk",host="example.org",family="Field desk",
                             poll_seconds=15,model_use=True)
        self.customer=dict(self.weather,plan="prepaid",no_overage=True,noncommercial=False)
        self.token="offlineDummyKey930"
        self.payload=json.dumps({"current":{"time":"2026-12-15T03:15","temperature_2m":25.7}}).encode()

    def quota(self):
        with core.db() as db:
            db.execute("update settings set value=4 where key='daily_requests'")

    def usage(self):
        with core.db() as db:
            return [r[0] for r in db.execute("select host from usage")]

    def secret(self):
        root=self.root/"providers"
        root.mkdir(exist_ok=True)
        vault.write(root/"openmeteo.dpapi",self.token)

    def save(self,kind,config):
        res=setup.save(self.root,kind,config)
        self.assertEqual(res["ok"],True)
        self.assertNotIn(self.token,str(res))
        return setup.status(self.root)[kind]

    def reject(self,kind,cfg):
        with self.assertRaises(ValueError) as exc:
            setup.save(self.root,kind,cfg)
        self.assertNotIn(self.token,str(exc.exception))

    def test_initial_and_round_trip(self):
        status=setup.status(self.root)
        self.assertEqual(set(status),{"weather","news","commentary"})
        for kind,section in status.items():
            self.assertFalse(section["enabled"])
            self.assertFalse(section["template"]["approved"])
            on=self.save(kind,getattr(self,kind))
            self.assertEqual(on["state"],"Configured")
            self.assertEqual(on["items"][0]["ids"],[self.episode])
            self.assertNotIn("private-reference",json.dumps(on))
            self.assertNotIn("example.org",json.dumps(on))
            off=self.save(kind,{"enabled":False} if kind=="weather" else
                          dict(enabled=False,name=getattr(self,kind)["name"]))
            self.assertFalse(off["enabled"])
        self.assertEqual(self.usage(),[])

    def test_permissions_and_unexpected_keys(self):
        for kind in ("news","weather","commentary"):
            cfg=getattr(self,kind)
            for changes in (dict(id="replay"),dict(id="live-../x"),dict(approved=1),dict(enabled="yes"),
                    dict(plan="prepaid"),dict(plan="free",rights_ref=""),dict(expires="2030-01-01"),
                    dict(expires=self.now.isoformat()),dict(token=self.token),dict(rights_ref="token="+self.token)):
                with self.subTest(kind=kind,fields=list(changes)):
                    self.reject(kind,cfg|changes)
        self.assertFalse((self.root/"weather.json").exists())
        self.assertFalse((self.root/"condition_sources.json").exists())
        self.assertEqual(list((self.root/"sources").iterdir()),[])

    def test_paths_urls_labels_and_terms(self):
        for slug in ("", "..", "con", "com1", "a/b", "a\\b", "b:s", "x." ,"D", "x"*37):
            for kind in ("news","commentary"):
                self.reject(kind,dict(getattr(self,kind),name=slug))
        for url in ("http://example.org/a","https://example.org:444/", "https://127.0.0.1/rss",
                    "https://localhost/rss","https://abc.internal/x","https://api.sportradar.com/",
                    "https://example.org/rss?apikey="+self.token,"https://"+self.token+"@example.org/",
                    "https://example.org/api_key/"+self.token,"https://example.org/rss#fragment"):
            self.reject("news",dict(self.news,url=url))
        for changes in (dict(terms=["Alpha","ALPHA"]),dict(terms=["A","Beta"]),dict(terms="Alpha,Beta"),
                        dict(assessment="x"*92),dict(region="<test>")):
            self.reject("news",self.news|changes)
        for changes in (dict(lat=True),dict(lon=181),dict(lat=float("nan")),dict(interval_minutes=14),
                        dict(noncommercial=False),dict(verified=1),dict(venue="")):
            self.reject("weather",self.weather|changes)
        for changes in (dict(host="127.0.0.1"),dict(family="owner"),dict(model_use=1),dict(poll_seconds=14)):
            self.reject("commentary",self.commentary|changes)

    def test_mapping_merge_and_non_revival(self):
        for kind in ("news","commentary","weather"):
            cfg=getattr(self,kind)
            self.save(kind,cfg)
            second=self.save(kind,dict(cfg,id="live-abc2"))
            self.assertEqual(second["items"][0]["ids"],["live-abc1","live-abc2"])
            self.reject(kind,dict(cfg,rights_ref="new agreement"))
            disable=dict(enabled=False)
            if kind!="weather":
                disable.update(name=cfg["name"])
            self.assertEqual(self.save(kind,disable|dict(id=self.episode))["items"][0]["ids"],["live-abc2"])
            self.save(kind,disable)
            self.assertEqual(self.save(kind,cfg)["items"][0]["ids"],[self.episode])

    def test_preserves_other_policies_and_rejects_unsafe_storage(self):
        path=self.root/"condition_sources.json"
        path.write_text(json.dumps(dict(board={"source":"board","enabled":False})))
        self.save("commentary",self.commentary)
        self.reject("commentary",dict(self.commentary,name="board"))
        self.assertEqual(json.loads(path.read_bytes())["board"],dict(source="board",enabled=False))
        f=self.root/"weather.json"
        f.write_text('{"bad":true,"bad":false}')
        self.reject("weather",self.weather)
        self.assertTrue(setup.status(self.root)["weather"]["blocked"])
        self.assertEqual(f.read_text(),'{"bad":true,"bad":false}')

    def test_paid_key_pin_no_fallback(self):
        self.reject("weather",self.customer)
        self.secret()
        self.save("weather",self.customer)
        self.quota()
        self.secret()  # a fresh DPAPI blob requires renewed approval
        self.assertTrue(setup.status(self.root)["weather"]["blocked"])
        with patch.object(evidence,"fetch") as free:
            self.assertEqual(worker.live_weather()["status"],"Blocked")
            free.assert_not_called()
        self.assertEqual(self.usage(),[])

    def test_paid_weather_real_gateway_and_redaction(self):
        self.secret()
        self.save("weather",self.customer)
        self.assertEqual(worker.live_weather()["status"],"Off")
        self.quota()
        with patch.object(worker,"addresses",return_value=["8.8.8.8"]) as dns,\
             patch.object(worker,"DirectTLS") as tls:
            tls.return_value.getresponse.return_value=Reply(self.payload)
            out=worker.live_weather()
            self.assertEqual((out["inserted"],out["structured"]),(1,1))
            dns.assert_called_once_with("customer-api.open-meteo.com")
            tls.assert_called_once_with("customer-api.open-meteo.com","8.8.8.8")
            path=tls.return_value.request.call_args.args[1]
            self.assertTrue(path.startswith("/v1/forecast?latitude=12.5&longitude=-20.5&"))
            self.assertTrue(path.endswith("&apikey="+self.token))
            self.assertNotIn(self.episode,path)
            self.assertEqual(worker.live_weather()["structured"],0)
            tls.return_value.request.assert_called_once()
        self.assertEqual(self.usage(),["customer-api.open-meteo.com"])
        self.assertEqual(evidence.read(self.root,self.episode)[0]["url"],"https://open-meteo.com/en/docs")
        self.assertNotIn(self.token,json.dumps(out)+json.dumps(setup.status(self.root)))
        for name in ("crease.db","evidence.db","weather.json"):
            self.assertNotIn(self.token.encode(),(self.root/name).read_bytes())

    def test_changed_approval_during_dns_and_no_retry(self):
        self.secret()
        self.save("weather",self.customer)
        self.quota()
        def revoke(_):
            self.save("weather",dict(enabled=False))
            return ["8.8.8.8"]
        with patch.object(worker,"addresses",side_effect=revoke),patch.object(worker,"DirectTLS") as tls:
            result=worker.live_weather()
            self.assertEqual(result["status"],"Blocked")
            tls.return_value.request.assert_not_called()
            self.assertNotIn(self.token,str(result))
        self.assertEqual(len(self.usage()),1)

    def test_free_weather_and_offline_mode(self):
        self.save("weather",dict(self.weather,model_use=False))
        self.quota()
        with patch.object(evidence,"fetch",return_value=self.payload.decode()) as get:
            with patch.dict(os.environ,CREASE_OFFLINE="1"):
                self.assertEqual(worker.live_weather()["status"],"Off")
            pending=self.root/"restore-review.pending"
            pending.touch()
            self.assertEqual(worker.live_weather()["status"],"Off")
            pending.unlink()
            get.assert_not_called()
            out=worker.live_weather()
            self.assertEqual((out["inserted"],out["structured"]),(1,0))
            self.assertTrue(get.call_args.args[0].startswith("https://api.open-meteo.com/v1/forecast?"))
            self.assertNotIn("apikey",get.call_args.args[0])

    def test_free_rss_and_weather_disabled_during_dns(self):
        self.quota()
        for kind,action in (("weather",worker.live_weather),("news",worker.run)):
            self.save(kind,getattr(self,kind))
            def revoke(_):
                disable=dict(enabled=False)
                if kind=="news":
                    disable["name"]=self.news["name"]
                self.save(kind,disable)
                return ["8.8.8.8"]
            with patch.object(worker,"addresses",side_effect=revoke),patch.object(worker,"DirectTLS") as tls:
                self.assertTrue(action()["errors"])
                tls.return_value.request.assert_not_called()
        self.assertEqual(len(self.usage()),2)

    def test_rss_paid_casefold_and_article_filter(self):
        self.save("news",dict(self.news,plan="prepaid",no_overage=True))
        self.quota()
        items="".join(f"<item><title>{title}</title><link>{link}</link>"
                      f"<pubDate>{format_datetime(self.now)}</pubDate></item>" for title,link in
                      (("ALPHA v Beta","https://example.org/report"),("Alpha v Beta","https://127.0.0.1/"),
                       ("alpha v beta","https://example.org/path?token=abc"),("Beta","https://example.org/away")))
        xml=("<rss><channel>"+items+"</channel></rss>").encode()
        with patch.object(worker,"addresses",return_value=["8.8.8.8"]),patch.object(worker,"DirectTLS") as tls:
            tls.return_value.getresponse.return_value=Reply(xml)
            self.assertEqual(worker.run()["inserted"],1)
            self.assertEqual(evidence.read(self.root,self.episode)[0]["title"],"ALPHA v Beta")
        with patch.object(evidence,"now",return_value=self.now+timedelta(hours=3)):
            self.assertEqual(worker.run()["status"],"Blocked")
            self.assertTrue(setup.status(self.root)["news"]["blocked"])
        self.assertEqual(self.usage(),["example.org"])

    def test_commentary_local_and_reserved_timeline(self):
        self.save("commentary",self.commentary)
        raw=dict(id=self.episode,event_id="one",fixture="Alpha vs Beta",venue="North Oval",date=self.meta["date"],
                 innings=1,observed=self.now.isoformat(),kind="reported",summary="No dew",
                 link="https://example.org/field",uncertainty="medium")
        box=self.root/"conditions-inbox"
        (box/"desk.json").write_text(json.dumps([raw]))
        result=worker.condition_bulletins()
        self.assertEqual(result["saved"],1)
        with core.db() as c:
            snap=conditions.snapshot(c,self.episode,self.meta,self.now.timestamp())
        self.assertIs(snap["values"]["ground_dew"],False)
        self.reject("commentary",dict(self.commentary,name="sportradar"))
        self.save("commentary",dict(self.commentary,name="sportradar",
                  host="developer.sportradar.com",family="sportradar"))
        (box/"sportradar.json").write_text(json.dumps([dict(raw,event_id="two",summary="Heavy dew",
                                    link="https://developer.sportradar.com/field")]))
        self.save("commentary",dict(enabled=False,name="desk"))
        self.assertEqual(worker.condition_bulletins()["status"],"Off")
        self.assertEqual(self.usage(),[])


if __name__=="__main__":
    unittest.main()
