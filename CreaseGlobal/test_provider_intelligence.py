"""Offline role, grant and strict schedule checks. All keys and events are synthetic."""
import datetime as dt
from pathlib import Path
from tempfile import TemporaryDirectory
import json,os,sqlite3,time
from contextlib import closing
from unittest import TestCase
from unittest.mock import patch,Mock

import activation_cricket as activate
import core,discovery,feed,providers as p,worker
from test_providers import sample,iso
from test_worker03 import Reply


class ProviderRoles(TestCase):
    def setUp(self):
        self.data=Path(self.enterContext(TemporaryDirectory()))
        self.keys=self.data/"providers"
        self.keys.mkdir()
        self.enterContext(patch.object(core,"DATA",self.data))
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE="0"))
        self.enterContext(patch.dict(worker.NEXT_REQUEST,{},clear=True))
        self.enterContext(patch("socket.create_connection",side_effect=AssertionError("offline")))
        self.enterContext(patch("socket.getaddrinfo",side_effect=AssertionError("offline")))
        self.now=time.time()
        self.clock=self.enterContext(patch("time.time",return_value=self.now))
        self.cfg,self.sr,self.sm=sample(self.now)
        self.game=self.cfg["fixtures"][0]
        self.ident=self.game["id"]
        self.order=[]
        self.open_key="oc_live_fixtureOnlyExample"
        self.grant=dict(free=False,total_inr=100,prepaid=True,owner_approved=True,
                       approval_ref="fixture-cost",permission_ref="fixture-ESPN",overages=False,
                       auto_renew=False,max_calls=100,hourly_calls=10,expires=iso(self.now+86400),
                       schedule_storage_display=True)
        self.discovery=dict(enabled=True,sources=["opencricket"],days=14,interval_minutes=45,max_pages=1)
        self.oc=dict(enabled=True,rights={"opencricket":self.grant},discovery=self.discovery)
        self.begin=discovery.iso_date(self.now)
        self.end=discovery.iso_date(self.now+13*86400)
        self.event=dict(id="fixture_200",source_id="200",competition=dict(name="Fixture",espn_league_id="5544"),
                        title=None,description=None,format="T20",start=iso(self.now+5*3600),end=None,
                        venue="Oval",state="pre",status="Scheduled",summary=None,toss=None,
                        teams=[dict(name=n,abbreviation=None,espn_team_id=str(i),team_id=None,
                                    score=None,winner=False) for i,n in enumerate(("East","West"),1)])
        self.event["class"]=None
        self.meta={"from":self.begin,"to":self.end,"count":1,"plan":"developer","source":"ESPN",
                   "licence":None,"request_id":"mock-id","source_url":"https://example.invalid/",
                   "note":"synthetic","licence_url":None}
        self.result=dict(data=[self.event],meta=self.meta)
        for name in p.SOURCES:
            p.vault.write(self.keys/(name+".dpapi"),"dummy_"+name+"_local")
        self.write_open()

    def write_open(self,value=None):
        p.vault.write(self.keys/"opencricket.dpapi",value or self.open_key)

    def get(self,url,headers):
        if "opencricketapi.com" in url:
            self.order.append("opencricket")
            self.assertEqual(headers,dict(Authorization="Bearer "+self.open_key,Accept="application/json"))
            self.assertEqual(url,f"https://opencricketapi.com/v1/fixtures?from={self.begin}&to={self.end}")
            obj=self.result
        elif "sportradar.com" in url:
            self.order.append("sportradar")
            self.assertEqual(headers["x-api-key"],"dummy_sportradar_local")
            obj=self.sr
        else:
            self.order.append("sportmonks")
            self.assertIn("api_token=dummy_sportmonks_local",url)
            obj=self.sm
        return json.dumps(obj).encode()

    def test_switch_slots_keeps_identity_fresh_and_prevents_reuse(self):
        activate.save(self.data,self.cfg)
        self.assertEqual(p.poll(self.data,self.get)["published"],1)
        self.assertEqual(tuple(self.order),p.SOURCES)
        self.cfg.update(primary="sportmonks",secondary="sportradar")
        status=activate.save(self.data,self.cfg)
        self.assertEqual((status["primary"],status["secondary"]),p.SOURCES[::-1])
        # Reversal does not bypass the polling interval. During the switch old roles are suspended.
        self.assertEqual(p.poll(self.data,self.get)["published"],0)
        with self.assertRaises(ValueError):feed.compare(self.ident,self.now)
        self.clock.return_value=self.now+25
        self.assertEqual(p.poll(self.data,self.get)["published"],1)
        self.assertEqual(tuple(self.order[2:]),p.SOURCES[::-1])
        arrays={}
        stamp,game,origins=feed.compare(self.ident,self.now+25,arrays)
        self.assertEqual(origins,"primary/secondary sportmonks/sportradar")
        self.assertEqual(game["team"],"North")
        self.assertEqual(game["balls"][1]["bat"],4)
        self.assertEqual(arrays,{})
        for slot in p.SLOTS:
            entry=p.configuration(p.location(self.data/"inbox",self.ident,slot))
            self.assertEqual(entry["source"],self.cfg[slot])
            if entry['source']=='sportradar':
                # Only the timeline has a per-delivery clock. Keep its exact source times
                # under the correct role, without passing them as paired confirmation.
                self.assertEqual(entry['event_times'],[p.instant(v['time'])for v in self.sr['timeline'] if v.get('inning')==1])
            else:self.assertNotIn('event_times',entry)
        self.assertNotIn('event_times',game)
        self.assertEqual(arrays,{})
        self.sm["data"]["runs"][0]["wickets"]=0
        self.clock.return_value=self.now+48
        self.assertEqual(p.poll(self.data,self.get)["published"],0)
        self.assertEqual(len(self.order),5)
        with self.assertRaises(ValueError):feed.compare(self.ident,self.now+48)

    def test_only_distinct_mapped_live_sources(self):
        for change in [dict(primary="sportradar"),dict(secondary="sportmonks"),
                       dict(primary="sportmonks",secondary="sportmonks"),
                       dict(primary="opencricket",secondary="sportradar"),
                       dict(primary="sportmonks",secondary="unknown")]:
            cfg=dict(self.cfg,**change)
            with self.assertRaises(ValueError):activate.save(self.data,cfg)
            (self.data/"providers.json").write_text(json.dumps(cfg))
            self.assertEqual(p.poll(self.data,self.get)["status"],"Blocked")
        self.assertFalse(self.order)

    def test_order_change_does_not_reset_live_quota(self):
        self.cfg["rights"]["sportmonks"]["max_calls"]=1
        activate.save(self.data,self.cfg)
        self.assertEqual(p.poll(self.data,self.get)["published"],1)
        self.cfg.update(primary="sportmonks",secondary="sportradar")
        activate.save(self.data,self.cfg)
        self.clock.return_value=self.now+25
        self.assertEqual(p.poll(self.data,self.get)["status"],"Blocked")
        self.assertEqual(len(self.order),2)

    def test_post_match_only_coverage_cannot_become_live(self):
        event=self.sr["sport_event"]
        event["coverage"]={"type":"sport_event","sport_event_property":{"level":"post"}}
        with self.assertRaises(ValueError):p.sportradar(self.game,self.sr)
        event["coverage"]["sport_event_property"]["level"]="core"
        self.assertEqual(p.sportradar(self.game,self.sr)["source"],"sportradar")
        self.sr["timeline"][1]["display_score"]="2/0"
        with self.assertRaises(ValueError):p.sportradar(self.game,self.sr)

    def test_schedule_only_and_cache_revocation(self):
        state=activate.save(self.data,self.oc)
        self.assertNotIn(self.open_key,str(state))
        self.assertTrue(state["providers"]["opencricket"]["schedule"])
        self.assertFalse(state["providers"]["opencricket"]["live"])
        self.assertEqual(p.poll(self.data,self.get)["status"],"Off")
        self.assertEqual(discovery.poll(self.data,self.get)["scheduled"],1)
        self.assertEqual(discovery.poll(self.data,self.get)["attempted"],0)
        row=discovery.read(self.data)[0]
        self.assertEqual(row["name"],"East vs West")
        self.assertEqual(row["source"],"OpenCricket (ESPN)")
        self.assertEqual(row["gender"],"Unknown")
        self.assertFalse((self.data/"inbox").exists())
        self.assertNotIn(self.open_key,discovery.cache(self.data,"opencricket").read_text())
        self.write_open("oc_live_anotherDummyAccount")
        self.assertFalse(discovery.read(self.data))
        self.assertEqual(activate.status(self.data)["state"],"Blocked")
        self.assertEqual(self.order,["opencricket"])

    def test_live_and_schedule_have_distinct_limits_and_bindings(self):
        self.cfg["discovery"]=self.discovery
        self.cfg["rights"]["opencricket"]=dict(self.grant,max_calls=1)
        activate.save(self.data,self.cfg)
        stored=p.configuration(self.data/"providers.json")
        self.assertEqual(set(stored["_approved_keys"]),set(p.SCHEDULE_SOURCES))
        self.assertEqual(p.poll(self.data,self.get)["published"],1)
        self.assertEqual(discovery.poll(self.data,self.get)["scheduled"],1)
        self.assertEqual(self.order,["sportradar","sportmonks","opencricket"])
        self.clock.return_value=self.now+3000
        self.assertEqual(discovery.poll(self.data,self.get)["attempted"],0)
        self.assertEqual(len(self.order),3)

    def test_starter_missing_or_unapproved_grants_are_rejected(self):
        for change in (dict(free=True,total_inr=0),dict(prepaid=False),dict(auto_renew=True),
                       dict(schedule_storage_display=False),dict(private_storage_display_and_model_use=True),
                       dict(overages=True),dict(expires=iso(self.now-10))):
            with patch.dict(self.grant,change):
                with self.assertRaises(ValueError):activate.save(self.data,self.oc)
                (self.data/"providers.json").write_text(json.dumps(self.oc))
                self.assertEqual(discovery.poll(self.data,self.get)["attempted"],0)
        self.write_open("wrong_prefix")
        with self.assertRaises(ValueError):activate.save(self.data,self.oc)
        self.assertFalse(self.order)

    def test_missing_metadata_extra_rows_and_untrusted_fields(self):
        for change in (dict(source="mirror"),dict(plan="starter"),dict(count=2),dict(licence="Open"),
                       {"to":self.begin},{"from":self.end}):
            with patch.dict(self.meta,change),self.assertRaises(ValueError):
                list(discovery.pages("opencricket",self.open_key,self.oc,self.now,lambda *a:self.result))
        for change in (dict(state="in"),dict(state="post"),dict(status="Cancelled")):
            with patch.dict(self.event,change):
                self.assertIsNone(discovery.opencricket(self.event))
        for change in (dict(start="2026-12-20"),dict(id="bad?id"),dict(teams=self.event["teams"][:1])):
            with patch.dict(self.event,change),self.assertRaises(ValueError):
                discovery.opencricket(self.event)
        with patch.dict(self.event["teams"][1],espn_team_id="1"),self.assertRaises(ValueError):
            discovery.opencricket(self.event)
        self.event["venue"]=self.open_key
        activate.save(self.data,self.oc)
        result=discovery.poll(self.data,self.get)
        self.assertEqual(result["scheduled"],0)
        self.assertNotIn(self.open_key,str(result))
        self.assertFalse(discovery.read(self.data))

    def test_calendar_month_cap_survives_day_31(self):
        begin=dt.datetime(2026,1,1,tzinfo=dt.timezone.utc).timestamp()
        self.grant["max_calls"]=1
        with closing(sqlite3.connect(":memory:")) as db:
            p.prepare(db)
            db.execute("insert into scheduled values(?,?)",("opencricket",begin))
            with self.assertRaises(ValueError):p.quota(db,self.oc,"opencricket",begin+30*86400+60)

    def test_scoped_transport_has_one_host_and_one_fixed_route(self):
        core.init()
        activate.save(self.data,self.oc)
        with core.db() as c:c.execute("update settings set value=2 where key='daily_requests'")
        path=f"/v1/fixtures?from={self.begin}&to={self.end}"
        url="https://opencricketapi.com"+path
        headers={"Authorization":"Bearer "+self.open_key,"Accept":"application/json"}
        bad=[url.replace("/fixtures","/live"),url+"&page=2",url.replace("https:","http:"),
             url.replace("opencricketapi.com","example.com"),url.replace(self.end,"2099-01-01")]
        for candidate in bad:
            with self.assertRaises(ValueError):worker.provider_request(candidate,headers)
        with self.assertRaises(ValueError):worker.provider_request(url,dict(headers,Cookie="no"))
        with core.db() as c:self.assertEqual(worker.usage(c)["calls"],0)
        conn=Mock()
        conn.getresponse.return_value=Reply(json.dumps(self.result).encode())
        with patch.object(worker,"addresses",return_value=["8.8.8.8"]),patch.object(worker,"DirectTLS",return_value=conn):
            self.assertEqual(worker.upcoming()["scheduled"],1)
        conn.request.assert_called_once_with("GET",path,headers=headers)
        with core.db() as c:self.assertEqual(worker.usage(c)["calls"],1)

    def test_permission_for_one_supplier_cannot_authorize_another(self):
        activate.save(self.data,self.cfg)
        cfg=p.configuration(self.data/"providers.json")
        request=Mock(side_effect=AssertionError("wrong scope"))
        for vendor,url,headers in (
                ("sportmonks","https://opencricketapi.com/v1/fixtures",{}),
                ("sportradar","https://cricket.sportmonks.com/api/v2.0/fixtures/123",{}),
                ("sportradar","https://api.sportradar.com/cricket-t2/en/matches/sr:match:555/timeline.json",
                 {"x-api-key":"dummy_sportradar_local"}),
                ("sportmonks","https://cricket.sportmonks.com/api/v2.0/fixtures/123?include=runs&api_token=oldKeyToken",{})):
            with self.assertRaises(ValueError):
                p.authorized_get(self.data,cfg,vendor,activate.LIVE,request,url,headers)
        request.assert_not_called()

