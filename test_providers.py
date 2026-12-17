"""Synthetic offline vendor contract tests. No outbound calls and no vendor samples."""
from contextlib import closing
from datetime import datetime, timezone
import copy
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

import core
import feed
import providers as p


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


def sample(now):
    """Make synthetic input and two vendor-specific example payloads."""
    rights = dict(free=True, total_inr=0, overages=False, auto_renew=False, expires=iso(now+300),
                  max_calls=3, permission_ref="offline test", private_storage_display_and_model_use=True)
    sm = dict(fixture=123, league=12, venue=13, teams=[1,2], batters={"3":"Alpha"}, bowlers={"4":"Beta"},
              scores={"1":["1 Wide",0,1,1,0,False], "2":["FOUR",4,0,0,0,False], "3":["Bowled",0,0,0,0,True]})
    sr = dict(fixture="sr:match:123", league="sr:tournament:12", venue="sr:venue:13",
              teams=["sr:competitor:1","sr:competitor:2"], batters={"sr:player:3":"Alpha"},
              bowlers={"sr:player:4":"Beta"})
    g = dict(id="wire-test1", teams=["North","South"], batting=0, target=None, venue="Test Ground",
             gender="female", start=iso(now-180), competition="Example Women", format="T20",
             regular_conditions_confirmed=True, sportradar=sr,sportmonks=sm)
    cfg = dict(enabled=True, independent=True, independence_ref="fixture", interval_seconds=20,
               rights={v:dict(rights) for v in p.SOURCES}, fixtures=[g])
    sr_out = dict(
        sport_event=dict(id=sr["fixture"], tournament=dict(id=sr["league"], type="t20", gender="women"),
                         competitors=[dict(id=sr["teams"][i],qualifier=side) for i,side in enumerate(("home","away"))],
                         venue=dict(id=sr["venue"]), scheduled=g["start"]),
        sport_event_status=dict(status="live",match_status="first_innings_home_team",current_inning=1,allotted_overs=20,
                period_scores=[dict(number=1,innings_type="regular",allotted_overs=20,home_score=5,home_wickets=1)],
                display_score="5/1",display_overs=0.2),
        timeline=[dict(type="period_start")])
    sm_out = dict(data=dict(id=123, league_id=12, venue_id=13, starting_at=g["start"], localteam_id=1, visitorteam_id=2,
                     type="T20", status="1st Innings", live=True,super_over=False,localteam_dl_data={},visitorteam_dl_data={},
                     runs=[dict(fixture_id=123, team_id=1,inning=1,score=5,wickets=1,overs=0.2)], balls=[]))
    for j,(name,bat,ext,wide,nb,w) in enumerate(sm["scores"].values(),1):
        stamp=iso(now-20*(3-j)-5)
        event=dict(id=str(100+j), inning=1, time=stamp, type="wicket" if w else "ball",
                   batting_params=dict(striker=dict(id="sr:player:3"),runs_scored=bat),
                   bowling_params=dict(bowler=dict(id="sr:player:4"),extra_runs_conceded=ext))
        if w:
            event["dismissal_params"]=dict(dismissal_details=dict(type="bowled"))
        if wide:
            event["bowling_params"]["extra_runs_type"]="wide"
        sr_out["timeline"].append(event)
        sm_out["data"]["balls"].append(dict(id=100+j, fixture_id=123, team_id=1,scoreboard="S1", score_id=j,
            score=dict(id=j,name=name,is_wicket=w,noball=nb,runs=bat,bye=0,leg_bye=0),batsman_id=3,bowler_id=4,
            ball=0.1 if j<=2 else 0.2,updated_at=stamp))
    return cfg,sr_out,sm_out


class ProviderTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data=Path(tmp.name)
        context=patch.object(core,"DATA",self.data)
        context.start()
        self.addCleanup(context.stop)
        core.init()
        self.now=time.time()
        self.cfg,self.sr,self.sm=sample(self.now)
        self.game=self.cfg["fixtures"][0]
        self.calls=[]
        self.path=self.data/"providers.json"
        self.key="TestSyntheticPlaceholder"

    def setup_creds(self):
        folder=self.data/"providers"
        folder.mkdir(exist_ok=True)
        for v in p.SOURCES:
            vault_path=folder/(v+".dpapi")
            p.vault.write(vault_path, self.key)
            self.assertNotIn(self.key.encode(),vault_path.read_bytes())

    def request(self,url,headers):
        parts=urlsplit(url)
        self.calls.append(parts.hostname)
        if parts.hostname=="api.sportradar.com":
            assert parts.scheme=="https" and headers["x-api-key"]==self.key
            assert parts.path=="/cricket-t2/en/matches/sr:match:123/timeline.json"
            return json.dumps(self.sr).encode()
        assert parts.hostname=="cricket.sportmonks.com" and self.key in parts.query
        assert parts.path=="/api/v2.0/fixtures/123"
        return json.dumps(self.sm).encode()

    def run_poll(self,at=None,request=None):
        self.path.write_text(json.dumps(self.cfg))
        with patch("providers.time.time",return_value=at or self.now):
            result=p.poll(self.data,request or self.request)
        self.assertNotIn(self.key,json.dumps(result))
        return result

    def test_off_and_no_key(self):
        self.assertEqual(p.poll(self.data,self.request)["status"],"Off")
        self.assertEqual(self.run_poll()["status"],"Blocked")
        self.cfg["enabled"]=False
        self.assertEqual(self.run_poll()["status"],"Off")
        self.assertFalse(self.calls)

    def test_consent_and_price(self):
        self.setup_creds()
        for field,value in [("total_inr",1),("total_inr",-1),("free",False),("auto_renew",True),
                            ("overages",True),("permission_ref",""),("private_storage_display_and_model_use",False),
                            ("expires",iso(self.now-1)),("max_calls",0),("max_calls",1001)]:
            with self.subTest(field=field):
                with patch.dict(self.cfg["rights"]["sportmonks"],{field:value}):
                    self.assertEqual(self.run_poll()["status"],"Blocked")
        self.cfg["independent"]=False
        self.assertEqual(self.run_poll()["status"],"Blocked")
        self.assertFalse(self.calls)

    def test_agreement_budget_and_revoke(self):
        self.setup_creds()
        self.cfg["rights"]["sportradar"]["max_calls"]=1
        self.assertEqual(self.run_poll()["published"],1)
        self.assertEqual(self.calls,["api.sportradar.com","cricket.sportmonks.com"])
        stamp,data,_=feed.compare("wire-test1",self.now)
        self.assertEqual(round(stamp),round(self.now-5))
        self.assertEqual(data["team"],"North")
        self.assertFalse(data["balls"][0]["legal"])
        self.assertEqual(data["balls"][1]["bat"],4)
        self.assertTrue(data["balls"][2]["wicket"])
        self.assertEqual(feed.scan()["wire-test1"],"Live")
        self.assertEqual(self.run_poll(self.now+5)["published"],0)
        self.assertIn("quota"," ".join(self.run_poll(self.now+21)["errors"]))
        self.assertEqual(len(self.calls),2)
        with self.assertRaises(ValueError):
            feed.compare("wire-test1",self.now+21)
        feed.scan()
        with core.db() as c:
            self.assertEqual(core.current(c,"live-wire-test1")[0]["status"],"Conflict")
            self.assertEqual(core.prediction(c,"live-wire-test1"),{})

    def test_quality_window_and_redaction(self):
        import source_health as h
        self.setup_creds()
        self.assertEqual(self.run_poll()['published'],1)
        self.game['sportmonks']['batters']['5']='Gamma'
        self.game['sportradar']['batters']['sr:player:5']='Gamma'
        self.sm['data']['balls'][0]['batsman_id']=5
        self.assertEqual(self.run_poll(self.now+25)['published'],0)
        stats=h.report(self.data,self.now+40)
        self.assertEqual(len(stats),3)
        self.assertEqual(stats[-1][:4],['pair',2,1,1])
        for text in [self.key,'Gamma',self.game['id'],'https://']:self.assertNotIn(text,str(stats))
        self.assertEqual(h.report(self.data,self.now+8*86400),[])

    def test_cross_provider_conflict_and_disablement(self):
        self.setup_creds()
        self.assertEqual(self.run_poll()["published"],1)
        self.game["sportmonks"]["batters"]["5"]="Gamma"
        self.game["sportradar"]["batters"]["sr:player:5"]="Gamma"
        self.sm["data"]["balls"][0]["batsman_id"]=5
        self.assertIn("disagreement"," ".join(self.run_poll(self.now+25)["errors"]))
        with self.assertRaises(ValueError):
            feed.compare("wire-test1",self.now+25)
        self.sm["data"]["balls"][0]["batsman_id"]=3
        self.assertEqual(self.run_poll(self.now+50)["published"],1)
        self.cfg["enabled"]=False
        self.assertEqual(self.run_poll(self.now+51)["status"],"Off")
        with self.assertRaises(ValueError):
            feed.compare("wire-test1",self.now+51)

    def test_stale_and_error_redaction(self):
        self.setup_creds()
        self.assertIn("stale"," ".join(self.run_poll(self.now+100)["errors"]))
        self.assertEqual(len(self.calls),1)
        def denied(url,headers):
            raise RuntimeError(self.key+url)
        self.assertEqual(self.run_poll(self.now+121,denied)["status"],"Blocked")
        with closing(sqlite3.connect(self.data/"provider-quota.db")) as db:
            self.assertEqual(db.execute("select count(*) from attempts").fetchone()[0],2)
        self.assertFalse(list((self.data/"inbox").glob("*.json")))

    def test_bad_payload(self):
        s=self.sr["sport_event_status"]
        m=self.sm["data"]
        for obj,mod,parser,payload in [(s,{"current_inning":2},p.sportradar,self.sr),
                            (s,{"allotted_overs":12},p.sportradar,self.sr),
                            (s,{"display_score":"10/0"},p.sportradar,self.sr),
                            (s,{"status":"closed"},p.sportradar,self.sr),
                            (self.sr["timeline"][-1],{"id":"101"},p.sportradar,self.sr),
                            (m,{"status":"Finished"},p.sportmonks,self.sm),
                            (m,{"rpc_target":120},p.sportmonks,self.sm),
                            (m,{"venue_id":999},p.sportmonks,self.sm),
                            (m,{"super_over":True},p.sportmonks,self.sm),
                            (m["balls"][1],{"ball":0.3},p.sportmonks,self.sm),
                            (m["balls"][1],{"batsman_id":55},p.sportmonks,self.sm)]:
            with self.subTest(mod=mod), patch.dict(obj,mod), self.assertRaises((ValueError,KeyError)):
                parser(self.game,payload)
        with self.assertRaises(ValueError):
            p.loads(b'{"id":1,"id":2}')
        with self.assertRaises(ValueError):
            p.loads(b'{"bad":NaN}')
        with self.assertRaises(ValueError):
            p.loads(b" "*(p.MAX_BYTES+1))

    def test_chase(self):
        self.setup_creds()
        self.game.update(target=121)
        s=self.sr["sport_event_status"]
        s.update(current_inning=2,match_status="second_innings_home")
        s["period_scores"][0].update(number=2)
        s["period_scores"].insert(0,dict(number=1,allotted_overs=20,innings_type="regular",away_score=120))
        for event in self.sr["timeline"][1:]:
            event.update(inning=2)
        m=self.sm["data"]
        m.update(status="2nd Innings")
        m["runs"][0]["inning"]=2
        m["runs"].insert(0,dict(fixture_id=123,team_id=2,inning=1,score=120))
        for event in m["balls"]:
            event.update(scoreboard="S2")
        self.assertEqual(self.run_poll()["published"],1)
        self.game["target"]=120
        self.assertIn("target"," ".join(self.run_poll(self.now+20)["errors"]))

    def test_t10_score_only_with_existing_premium(self):
        self.setup_creds()
        self.game.update(format="T10")
        self.sr["sport_event"]["tournament"].update(type="t10")
        self.sr["sport_event_status"]["allotted_overs"]=10
        self.sr["sport_event_status"]["period_scores"][0].update(allotted_overs=10)
        self.sm["data"]["type"]="T10"
        for right in self.cfg["rights"].values():
            right.update(free=False,total_inr=100000,owner_approved=True,prepaid=True,
                         hourly_calls=1000,max_calls=20000,approval_ref="synthetic approval")
        def paid(url,headers):
            if "sportradar" in url:
                self.assertIn("/cricket-p2/",url)
            return self.request(url.replace("/cricket-p2/","/cricket-t2/"),headers)
        self.assertEqual(self.run_poll(request=paid)["published"],1)
        self.assertEqual(feed.scan()["wire-test1"],"Live")
        with core.db() as c:
            self.assertEqual(core.prediction(c,"live-wire-test1"),{})

    def test_disallow_revocation_during_poll(self):
        self.setup_creds()
        def revoked(url,headers):
            raw=self.request(url,headers)
            self.path.write_text('{"enabled":false}')
            return raw
        self.assertEqual(self.run_poll(request=revoked)["status"],"Blocked")
        self.assertEqual(len(self.calls),1)
        self.assertFalse(list((self.data/"inbox").glob("*.json")))
