"""Synthetic public contracts. No accounts, endpoints, or live responses used."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs,urlsplit
import core
import discovery as d
import operations
import providers as p
import test_providers as samples
from test_worker03 import Reply
import worker


def premium(**kwargs):
    return dict(free=False,total_inr=90000,owner_approved=True,prepaid=True,
                hourly_calls=1000,max_calls=25000,approval_ref="synthetic approval") | kwargs


class TestDiscovery(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data=Path(tmp.name)
        self.path=self.data/"providers.json"
        self.now=1800010000
        self.enterContext(patch("time.time",return_value=self.now))
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE="0"))
        self.cfg,sr,sm=samples.sample(self.now)
        self.cfg.update(fixtures=[],discovery=dict(enabled=True,sources=list(p.SOURCES),days=1,
                                                 interval_minutes=60,max_pages=3))
        self.key="testTokenDummy"
        directory=self.data/"providers"
        directory.mkdir()
        for vendor in p.SOURCES:
            self.cfg["rights"][vendor].update(schedule_storage_display=True)
            p.vault.write(directory/(vendor+".dpapi"),self.key)
        self.stamp=samples.iso(self.now+2000)
        self.sr=sr["sport_event"]
        self.sr.update(status="not_started",scheduled=self.stamp,id="sr:sport_event:123")
        self.sr["venue"].update(name="Oval")
        self.sr["tournament"].update(name="Cup")
        self.sm=sm["data"]
        self.sm.update(status="NS",starting_at=self.stamp,venue=dict(id=13,name="Oval"),
                       league=dict(id=12,name="Cup"))
        for i,slot in enumerate(("localteam","visitorteam")):
            name=("North","South")[i]
            self.sr["competitors"][i].update(name=name)
            self.sm[slot]=dict(id=i+1,name=name,women=True)
        self.pages=[dict(data=[self.sm])]
        self.urls=[]

    def fetch(self,url,headers):
        u=urlsplit(url)
        self.urls.append(url)
        if u.hostname=="api.sportradar.com":
            self.assertEqual(headers["x-api-key"],self.key)
            return json.dumps({"sport_events":[self.sr]}).encode()
        self.assertEqual(u.hostname,"cricket.sportmonks.com")
        args=parse_qs(u.query)
        self.assertEqual(args["api_token"],[self.key])
        self.assertEqual(args["filter[starts_between]"],[d.iso_date(self.now)+","+d.iso_date(self.now+d.DAY)])
        return json.dumps(self.pages[int(args["page"][0])-1]).encode()

    def poll(self,fetch=None):
        self.path.write_text(json.dumps(self.cfg))
        result=d.poll(self.data,fetch or self.fetch)
        self.assertNotIn(self.key,str(result))
        return result

    def test_starts_off_and_manual_survives(self):
        self.assertEqual(d.poll(self.data,self.fetch)["status"],"Off")
        (self.data/"fixtures.json").write_text(json.dumps([dict(start=self.now+100,name="A vs B",venue="V",competition="L")]))
        self.cfg["enabled"]=False
        self.assertEqual(self.poll()["status"],"Off")
        self.cfg["enabled"]=True
        self.cfg["discovery"]["sources"]=["untrusted"]
        self.assertEqual(self.poll()["status"],"Blocked")
        self.assertEqual(operations.fixtures(self.data)[0]["source"],"Manual")
        self.assertFalse(self.urls)

    def test_discover_revoke_and_restart(self):
        self.assertEqual(self.poll()["scheduled"],2)
        self.assertEqual(self.poll()["attempted"],0)
        self.assertEqual(len(self.urls),2)
        self.assertIn("/cricket-t2/en/schedules/",self.urls[0])
        rows=operations.fixtures(self.data)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["source"],"Sportradar + Sportmonks")
        self.assertEqual(rows[0]["gender"],"female")
        self.assertNotIn(self.key,str(rows))
        self.assertFalse((self.data/"inbox").exists())
        self.assertEqual(p.poll(self.data,self.fetch)["status"],"Off")
        self.cfg["rights"]["sportradar"]["schedule_storage_display"]=False
        self.poll()
        self.assertEqual(operations.fixtures(self.data)[0]["source"],"Sportmonks")
        with patch("time.time",return_value=self.now+301):
            self.assertEqual(operations.fixtures(self.data),[])
        self.cfg["enabled"]=False
        self.poll()
        self.assertEqual(operations.fixtures(self.data),[])

    def test_single_source_pagination_ignored_external_link(self):
        self.cfg["discovery"]["sources"]=["sportmonks"]
        del self.cfg["rights"]["sportradar"]
        (self.data/"providers"/"sportradar.dpapi").unlink()
        self.pages=[dict(data=[dict(self.sm,id=12+j,starting_at=samples.iso(self.now+j*600))],
                         meta=dict(pagination=dict(total_pages=2,current_page=j,
                                   links=dict(next="https://example.invalid/"+self.key)))) for j in [1,2]]
        self.assertEqual(self.poll()["scheduled"],2)
        self.assertEqual(len(self.urls),2)
        self.assertTrue(all(urlsplit(u).hostname=="cricket.sportmonks.com" for u in self.urls))
        self.assertEqual([r["provider_id"] for r in operations.fixtures(self.data)],["13","14"])

    def test_bad_pagination_and_unsupported_events(self):
        self.pages=[dict(data=[self.sm],meta=dict(pagination=dict(total_pages=200,current_page=1)))]
        self.sr.update(start_time_tbd=True)
        result=self.poll()
        self.assertEqual(result["status"],"Blocked")
        self.assertEqual(result["attempted"],2)
        self.assertEqual(operations.fixtures(self.data),[])

    def test_no_confused_id_or_finished_match(self):
        self.pages[0]["data"]+=[dict(self.sm,id=25,status="Finished"),dict(self.sm,id=26,venue_id=987),
                                  dict(self.sm,id=27,starting_at=self.stamp[:19])]
        self.sr["scheduled"]=samples.iso(self.now-1)
        result=self.poll()
        self.assertEqual((result["scheduled"],result["skipped"]),(1,2))
        self.assertEqual(operations.fixtures(self.data)[0]["source"],"Sportmonks")

    def test_existing_prepaid_only(self):
        self.cfg["discovery"]["sources"]=["sportradar"]
        right=self.cfg["rights"]["sportradar"]
        right.update(premium())
        for field,bad in (("approval_ref",""),("prepaid",False),("owner_approved",False),("auto_renew",True),
                          ("overages",True),("hourly_calls",0),("schedule_storage_display",False),
                          ("expires",samples.iso(self.now)),("max_calls",False)):
            with self.subTest(field=field),patch.dict(right,{field:bad}):
                self.assertEqual(self.poll()["status"],"Blocked")
        self.assertFalse(self.urls)
        self.assertEqual(self.poll()["status"],"Checked")
        self.assertIn("/cricket-p2/en/schedules/",self.urls[0])

    def test_preserve_ambiguous_fixtures(self):
        self.sm["localteam"]["women"]=self.sm["visitorteam"]["women"]=False
        self.assertEqual(self.poll()["scheduled"],2)
        self.assertEqual({item["gender"] for item in operations.fixtures(self.data)},{"male","female"})

    def test_credential_echo_denied(self):
        self.sm["league"]["name"]=self.key
        self.assertEqual(self.poll()["status"],"Partial")
        self.assertNotIn(self.key,str(operations.fixtures(self.data)))
        self.assertFalse(d.cache(self.data,"sportmonks").exists())

    def test_concurrent_quota_and_privacy(self):
        self.cfg["discovery"]["sources"]=["sportradar"]
        self.path.write_text(json.dumps(self.cfg))
        def fail(url,headers):
            self.urls.append(url)
            raise RuntimeError(self.key)
        with ThreadPoolExecutor(max_workers=4) as pool:
            results=list(pool.map(lambda _:d.poll(self.data,fail),range(6)))
        self.assertEqual(len(self.urls),1)
        self.assertNotIn(self.key,str(results))
        self.assertFalse(operations.fixtures(self.data))

    def test_live_and_discovery_share_quota(self):
        self.cfg["rights"]["sportmonks"].update(premium(hourly_calls=1))
        self.assertEqual(self.poll()["status"],"Checked")
        self.cfg["fixtures"]=samples.sample(self.now)[0]["fixtures"]
        self.path.write_text(json.dumps(self.cfg))
        self.assertIn("quota",str(p.poll(self.data,self.fetch)))
        self.assertEqual(len(self.urls),2)

    def test_worker_routes_offline_and_default_daily_quota(self):
        self.path.write_text(json.dumps(self.cfg))
        self.enterContext(patch.object(core,"DATA",self.data))
        self.enterContext(patch.dict(worker.NEXT_REQUEST,{},clear=True))
        self.enterContext(patch.object(worker,"addresses",return_value=["8.8.8.8"]))
        transport=self.enterContext(patch.object(worker,"DirectTLS"))
        client=transport.return_value
        client.getresponse.side_effect=[Reply(json.dumps(obj).encode()) for obj in
                                        ({"sport_events":[self.sr]},self.pages[0])]
        core.init()
        self.assertEqual(worker.upcoming()["status"],"Off")
        with core.db() as c:
            c.execute("update settings set value=2 where key='daily_requests'")
        with patch.dict(os.environ,CREASE_OFFLINE="1"):
            self.assertEqual(worker.upcoming()["status"],"Off")
        self.assertEqual(worker.upcoming()["scheduled"],2)
        self.assertEqual(client.request.call_count,2)
        with core.db() as c:
            self.assertEqual(worker.usage(c)["calls"],2)
        self.assertEqual(len(operations.fixtures(self.data)),1)
