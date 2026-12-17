"""Offline owner setup and paired-score regression tests on invented supplier responses."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock,patch
import json,os,sys,time

import activation_cricket as activation
import discovery
import providers as p
from test_providers import sample,iso


class CricketActivation(TestCase):
    def setUp(self):
        self.home=Path(self.enterContext(TemporaryDirectory()))
        self.now=time.time()
        self.enterContext(patch("time.time",return_value=self.now))
        self.enterContext(patch("socket.getaddrinfo",side_effect=AssertionError("No networking")))
        self.enterContext(patch("socket.create_connection",side_effect=AssertionError("No networking")))
        self.cfg,self.sr,self.sm=sample(self.now)
        self.path=self.home/"providers.json"
        self.game=self.cfg["fixtures"][0]
        self.keys={v:"offlineOnlyExample_"+v for v in p.SOURCES}
        self.capture=Mock()
        self.enterContext(patch.dict(sys.modules,wire_commentary=SimpleNamespace(capture=self.capture)))

    def credentials(self,vendors=p.SOURCES):
        folder=self.home/"providers"
        folder.mkdir(exist_ok=True)
        for vendor in vendors:p.vault.write(folder/(vendor+".dpapi"),self.keys[vendor])

    def discovery(self):
        cfg=dict(enabled=True,rights={"sportmonks":self.cfg["rights"]["sportmonks"]},
                 discovery=dict(enabled=True,sources=["sportmonks"],days=3,interval_minutes=120,max_pages=4))
        cfg["rights"]["sportmonks"].update(schedule_storage_display=True,private_storage_display_and_model_use=False)
        return cfg

    def get(self,url,headers):
        return json.dumps(self.sr if "sportradar" in url else self.sm).encode()

    def test_defaults_then_explicit_permissions(self):
        first=activation.status(self.home)
        self.assertFalse(first["enabled"] or first["configured"])
        self.assertEqual(first["state"],"Off")
        self.assertFalse(self.path.exists())
        disabled=activation.save(self.home,{"enabled":False})
        self.assertEqual(disabled,first)
        with self.assertRaises(ValueError):activation.save(self.home,self.cfg)
        self.assertFalse(self.path.exists())
        self.credentials()
        self.assertEqual(activation.status(self.home)["state"],"Off")
        result=activation.save(self.home,self.cfg)
        self.assertEqual(result["state"],"Configured")
        self.assertTrue(result["enabled"] and result["independent"])
        self.assertEqual(result["fixtures"],1)
        self.assertFalse(result["discovery"])
        for name in p.SOURCES:
            v=result["providers"][name]
            self.assertTrue(v["key"] and v["live"] and not v["schedule"])
        self.assertFalse(result["providers"]["opencricket"]["live"])
        for key in [*self.keys.values(),"offline test","permission_ref","wire-test1","Alpha"]:
            self.assertNotIn(key,json.dumps(result))
        self.assertFalse((self.home/"provider-quota.db").exists())
        self.assertEqual(activation.save(self.home,{"enabled":False})["state"],"Off")
        old=json.loads(self.path.read_bytes())
        self.assertEqual(old["fixtures"],self.cfg["fixtures"])
        self.assertFalse(old["enabled"])
        with self.assertRaises(ValueError):activation.save(self.home,{"enabled":True})

    def test_schedule_without_score_authorization(self):
        cfg=self.discovery()
        self.credentials(["sportmonks"])
        result=activation.save(self.home,json.dumps(cfg))
        self.assertEqual(result["sources"],["sportmonks"])
        self.assertEqual(result["state"],"Configured")
        self.assertTrue(result["discovery"])
        self.assertEqual(result["days"],3)
        self.assertEqual(result["fixtures"],0)
        self.assertFalse(result["providers"]["sportmonks"]["live"])
        stored=discovery.configuration(self.home)
        self.assertEqual(set(stored.pop("_approved_keys")),{"sportmonks"})
        self.assertEqual(stored,cfg)
        self.assertEqual(p.poll(self.home,self.get)["status"],"Off")
        with patch("time.time",return_value=self.now+301):
            self.assertEqual(activation.status(self.home)["state"],"Blocked")
            with self.assertRaises(ValueError):activation.save(self.home,cfg)

    def test_disabled_or_missing_rights_cannot_turn_on(self):
        cfg=self.discovery()
        for changes in [dict(enabled=False),dict(sources=[]),dict(sources=["other"]),
                        dict(days=0),dict(max_pages=21),dict(interval_minutes=True)]:
            with self.subTest(field=list(changes)),patch.dict(cfg["discovery"],changes):
                with self.assertRaises(ValueError):activation.save(self.home,cfg)
        for changes in [dict(schedule_storage_display=False),dict(permission_ref=""),
                        dict(auto_renew=True),dict(overages=True),dict(schedule_storage_display=1),
                        dict(expires=iso(self.now+32*86400)),dict(max_calls=1001)]:
            with self.subTest(field=list(changes)),patch.dict(cfg["rights"]["sportmonks"],changes):
                with self.assertRaises(ValueError):activation.save(self.home,cfg)
        self.assertFalse(self.path.exists())

    def test_invalid_settings_are_atomic_and_do_not_expose_secrets(self):
        self.credentials()
        activation.save(self.home,self.cfg)
        saved=self.path.read_bytes()
        secret=self.keys["sportradar"]
        other=self.home/"other.json"
        bad=deepcopy(self.cfg)
        bad["fixtures"][0]["sportmonks"]["url"]=secret
        cases=[bad,dict(self.cfg,path=str(other)),dict(self.cfg,independent=False),
               dict(self.cfg,independence_ref=secret),dict(self.cfg,independence_ref="api_token="+secret),
               dict(self.cfg,fixtures=[dict(self.game,id="../other")]),
               dict(self.cfg,fixtures=[dict(self.game,regular_conditions_confirmed=False)]),
               dict(self.cfg,credentials={}),dict(self.cfg,enabled=1),'{"enabled":true,"enabled":false}']
        for cfg in cases:
            with self.assertRaises(ValueError) as exc:activation.save(self.home,cfg)
            self.assertNotIn(secret,str(exc.exception))
            self.assertEqual(self.path.read_bytes(),saved)
        self.assertFalse(other.exists())
        self.assertEqual(sorted(p.name for p in self.home.iterdir()),["providers","providers.json"])

    def test_invalid_file_link_not_used(self):
        self.credentials()
        self.path.write_text('{"enabled":false}')
        orig=Path.stat
        def fake(path,*args,**kwargs):
            result=orig(path,*args,**kwargs)
            return SimpleNamespace(st_mode=result.st_mode,st_nlink=2) if path==self.path else result
        with patch.object(Path,"stat",new=fake):
            with self.assertRaises(ValueError):activation.save(self.home,self.cfg)
            self.assertEqual(activation.status(self.home)["state"],"Blocked")
        self.assertEqual(self.path.read_text(),'{"enabled":false}')

    def test_key_replacement_requires_explicit_approval(self):
        self.credentials()
        self.cfg["discovery"]=dict(enabled=True,sources=["sportmonks"],days=3,interval_minutes=120,max_pages=4)
        self.cfg["rights"]["sportmonks"]["schedule_storage_display"]=True
        activation.save(self.home,self.cfg)
        with self.assertRaises(ValueError):p.allow_key_change(self.home)
        with self.assertRaises(ValueError):activation.save(self.home,json.loads(self.path.read_bytes()))
        self.keys["sportmonks"]="differentAccountExample"
        self.credentials(["sportmonks"])
        request=Mock(side_effect=AssertionError("withdrawn"))
        self.assertEqual(activation.status(self.home)["state"],"Blocked")
        self.assertEqual(p.poll(self.home,request)["status"],"Blocked")
        self.assertEqual(discovery.poll(self.home,request)["attempted"],0)
        request.assert_not_called()
        activation.save(self.home,{"enabled":False})
        p.allow_key_change(self.home)
        self.assertEqual(activation.save(self.home,self.cfg)["state"],"Configured")

    def test_legacy_settings_cannot_approve_a_later_key(self):
        self.path.write_text(json.dumps(self.cfg))
        self.assertEqual(activation.status(self.home)["state"],"Blocked")
        self.credentials()
        os.utime(self.path,(self.now-60,self.now-60))
        req=Mock()
        self.assertEqual(p.poll(self.home,req)["status"],"Blocked")
        self.assertEqual(activation.status(self.home)["state"],"Blocked")
        req.assert_not_called()

    def test_prepaid_has_independent_controls_and_no_signup(self):
        self.credentials()
        right=self.cfg["rights"]["sportradar"]
        right.update(free=False,total_inr=1,hourly_calls=1800,prepaid=True,owner_approved=True,
                     approval_ref="offline agreement")
        self.assertEqual(activation.save(self.home,self.cfg)["state"],"Configured")
        for k,v in [("owner_approved",False),("prepaid",False),("approval_ref",""),
                    ("hourly_calls",2001),("total_inr",0)]:
            with patch.dict(right,{k:v}),self.assertRaises(ValueError):
                activation.save(self.home,self.cfg)
        self.assertFalse((self.home/"provider-quota.db").exists())

    def test_mapped_namespace_and_contradictions(self):
        self.sr["sport_event"]["id"]="sr:sport_event:999"
        with self.assertRaises(ValueError):p.sportradar(self.game,self.sr)
        self.game["sportradar"]["event_id"]="sr:sport_event:999"
        p.validate(self.cfg,self.now)
        self.assertIn("/sr:match:123/",p.calls(self.game,self.keys)[0][0])
        self.assertEqual(len(p.sportradar(self.game,self.sr)["balls"]),3)
        event=self.sr["sport_event"]
        board=self.sr["sport_event_status"]["period_scores"][0]
        for obj,delta in [(event,dict(status="closed")),(event,dict(start_time_tbd=True)),
                          (event["competitors"][0],dict(virtual=True)),
                          (event["competitors"][1],dict(gender="male")),
                          (board,dict(display_overs=.3)),(board,dict(display_score="5/0"))]:
            with patch.dict(obj,delta),self.assertRaises(ValueError):p.sportradar(self.game,self.sr)
        with patch.dict(self.game["sportradar"],event_id="sr:match:999"),self.assertRaises(ValueError):
            p.validate(self.cfg,self.now)

    def test_wide_and_noball_alternate_encoding_is_bounded(self):
        score=self.sm["data"]["balls"][0]["score"]
        with patch.dict(score,runs=1):
            self.assertEqual(p.sportmonks(self.game,self.sm)["balls"][0]["wide"],1)
        for delta in (dict(runs=99),dict(bye=1),dict(noball_runs=1),dict(leg_bye=1)):
            with patch.dict(score,delta),self.assertRaises(ValueError):p.sportmonks(self.game,self.sm)
        self.game["sportmonks"]["scores"]["1"]=["No ball",0,1,0,1,False,1]
        score.update(name="No ball",runs=1,noball=1,noball_runs=1,ball=True)
        converted=p.sportmonks(self.game,self.sm)["balls"][0]
        self.assertEqual((converted["noball"],converted["legal"],converted["bat"]),(1,False,0))
        for delta in (dict(runs=0),dict(bye=1),dict(noball_runs=0)):
            with patch.dict(score,delta),self.assertRaises(ValueError):p.sportmonks(self.game,self.sm)

    def test_scoreboards_and_composite_score_dictionary(self):
        board=self.sm["data"]["runs"][0]
        board.update(inning="S1",score=6)
        score=self.sm["data"]["balls"][1]["score"]
        score.update(name="Synthetic byes",runs=4,leg_bye=5,four=False,six=False)
        mapped=["Synthetic byes",0,5,0,0,False]
        self.game["sportmonks"]["scores"]["2"]=mapped
        with self.assertRaises(ValueError):p.sportmonks(self.game,self.sm)
        mapped.append(4)
        p.validate(self.cfg,self.now)
        imported=p.sportmonks(self.game,self.sm)
        self.assertEqual(imported["balls"][1]["runs"],5)
        self.assertEqual(imported["balls"][1]["bat"],0)
        self.assertNotIn("event_times",imported)
        for delta in (dict(runs=5),dict(four=True),dict(leg_bye=4)):
            with patch.dict(score,delta),self.assertRaises(ValueError):p.sportmonks(self.game,self.sm)
        with patch.dict(board,inning="S2"),self.assertRaises(ValueError):
            p.sportmonks(self.game,self.sm)

    def test_nonboundary_must_match_and_commentary_requires_published_pair(self):
        self.credentials()
        activation.save(self.home,self.cfg)
        self.sr["timeline"][2]["batting_params"]["hit_to_boundary"]=False
        self.assertEqual(p.poll(self.home,self.get)["published"],0)
        self.capture.assert_not_called()
        self.sm["data"]["balls"][1]["score"].update(four=False,six=False)
        self.capture.side_effect=ValueError("test only")
        with patch("time.time",return_value=self.now+22):
            result=p.poll(self.home,self.get)
        self.assertEqual(result["published"],1)
        self.assertEqual(result["status"],"Checked")
        self.capture.assert_called_once()
        home,game,cfg,payload,pair=self.capture.call_args.args
        self.assertEqual(set(cfg.pop("_approved_keys")),set(p.SOURCES))
        self.assertEqual((home,game,cfg,payload),(self.home,self.game,self.cfg,self.sr))
        self.assertEqual([x["source"] for x in pair],list(p.SOURCES))
        self.assertTrue(all(x["balls"][1]["non_boundary"] for x in pair))

    def test_latest_page_shape_never_follows_links(self):
        cfg=self.discovery()
        pages=[dict(data=[],meta=dict(current_page=n,last_page=2),
                    links=dict(next="https://example.invalid/untrusted")) for n in (1,2)]
        get=Mock(side_effect=pages)
        self.assertEqual(len(list(discovery.pages("sportmonks","example",cfg,self.now,get))),2)
        for call in get.call_args_list:
            self.assertTrue(call.args[0].startswith("https://cricket.sportmonks.com/api/v2.0/fixtures?"))
        pages[0]["meta"]["total_pages"]=1
        with self.assertRaises(ValueError):
            list(discovery.pages("sportmonks","example",cfg,self.now,Mock(side_effect=pages)))

