"""Synthetic, isolated pair-to-evidence checks. No provider traffic."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from unittest import TestCase
from unittest.mock import patch,Mock

import activation_cricket
import conditions
import core
import feed
import providers
import wire_commentary as wire
from test_providers import sample,iso


class TestTimeline(TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(core,"DATA",self.root))
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE="0"))
        self.enterContext(patch.object(wire,"_pending",{}))
        self.enterContext(patch("socket.getaddrinfo",side_effect=AssertionError("no network")))
        self.enterContext(patch("socket.create_connection",side_effect=AssertionError("no network")))
        core.init()
        self.now=time.time()
        self.clock=self.enterContext(patch("time.time",return_value=self.now))
        self.cfg,self.sr,self.sm=sample(self.now)
        self.game=self.cfg["fixtures"][0]
        self.key="live-"+self.game["id"]
        self.channel=dict(enabled=True,source="commentary",family="sportradar",matches=[self.key],
                          host="developer.sportradar.com",licensed=True,model_use=True,free=True,
                          rights_ref="simulated local grant",expires=iso(self.now+210),cost_usd_micros=0,
                          poll_seconds=15)
        self.file=self.root/"condition_sources.json"
        self.sr["timeline"][2]["commentary"]=[dict(text="The ball is wet.")]
        (self.root/"providers").mkdir()
        for v in providers.SOURCES:
            providers.vault.write(self.root/"providers"/(v+".dpapi"),"dummyFixtureOnly_"+v)
        self.allow()
        self.setting(5)

    def setting(self,n):
        with core.db() as c:
            c.execute("update settings set value=? where key='daily_requests'",(n,))

    def allow(self,**changes):
        self.file.write_text(json.dumps(dict(sportradar=dict(self.channel,**changes))))

    def get(self,url,headers):
        return json.dumps(self.sr if "sportradar" in url else self.sm).encode()

    def run_pair(self):
        activation_cricket.save(self.root,self.cfg)
        result=providers.poll(self.root,self.get)
        self.assertEqual(result["published"],1,result)
        self.assertIn(feed.scan()[self.game["id"]],("Live","Unchanged"))

    def records(self):
        with core.db() as c:
            return [json.loads(r[0]) for r in c.execute("select payload from ground_observations where fixture=?",(self.key,))]

    def test_literal_report_from_approved_pair_is_uncertain_and_cannot_refresh(self):
        self.sr["timeline"][1]["commentaries"]=[dict(text="Maybe the ball is dry.")]
        self.sr["timeline"][3]["commentary"]=dict(text="The pitch is slow.")
        self.run_pair()
        self.assertEqual(wire.flush()["saved"],2)
        rows=self.records()
        self.assertEqual(len(rows),2)
        self.assertEqual({list(r["values"])[0] for r in rows},{"wet_ball","pitch"})
        for r in rows:
            self.assertEqual((r["source"],r["family"],r["kind"],r["mode"]),
                             ("commentary","sportradar","reported","automatic"))
            self.assertEqual(r["received"],self.now)
            self.assertIsNone(r["issued"])
            self.assertLess(r["observed"],r["received"])
            self.assertEqual(r["position"],3)
            self.assertEqual(r["uncertainty"],"high")
        with core.db() as c:
            meta=json.loads(c.execute("select meta from matches where id=?",(self.key,)).fetchone()[0])
            snap=conditions.snapshot(c,self.key,meta,self.now)
        self.assertIsNone(snap["values"]["wet_ball"])
        self.assertEqual([r["status"] for r in snap["records"]],["uncertain"]*2)
        self.clock.return_value=self.now+21
        self.run_pair()
        self.assertEqual(wire.flush()["saved"],0)
        self.assertEqual(self.records(),rows)

    def test_approval_missing_or_disabled_means_no_retrieval(self):
        request=Mock(side_effect=AssertionError("No approval"))
        self.assertEqual(providers.poll(self.root,request)["status"],"Off")
        no_rights=dict(self.cfg,independent=False)
        (self.root/"providers.json").write_text(json.dumps(no_rights))
        self.assertEqual(providers.poll(self.root,request)["status"],"Blocked")
        request.assert_not_called()
        self.allow(licensed=False)
        with patch.object(wire,"reports") as parser:
            self.run_pair()
            parser.assert_not_called()
        self.assertFalse(wire._pending)
        self.assertEqual(wire.flush()["saved"],0)
        self.assertFalse(self.records())

    def test_withdrawal_after_publication(self):
        self.run_pair()
        job=wire._pending[self.key]
        for override in (dict(model_use=False),dict(matches=["live-another"]),dict(enabled=False),
                         dict(source="expert"),dict(family="other"),dict(host="example.com"),
                         dict(expires=iso(self.now-10))):
            self.allow(**override)
            wire._pending[self.key]=job
            self.assertEqual(wire.flush()["saved"],0)
        self.allow()
        self.setting(0)
        wire._pending[self.key]=job
        self.assertEqual(wire.flush()["saved"],0)
        self.setting(5)
        providers.vault.write(self.root/"providers"/"sportradar.dpapi","AnotherDummyAccount")
        wire._pending[self.key]=job
        self.assertEqual(wire.flush()["saved"],0)
        activation_cricket.save(self.root,{"enabled":False})
        wire._pending[self.key]=job
        self.assertEqual(wire.flush()["saved"],0)
        self.assertFalse(self.records())

    def test_reverse_order_still_binds_to_sportradar(self):
        self.cfg.update(primary="sportmonks",secondary="sportradar")
        self.run_pair()
        self.assertEqual(wire.flush()["saved"],1)
        row=self.records()[0]
        self.assertEqual(row["family"],"sportradar")
        self.assertTrue(row["values"]["wet_ball"])

    def test_stale_different_or_suspended_live_prefix(self):
        self.run_pair()
        job=wire._pending[self.key]
        for delay in (-1,31,125):
            self.clock.return_value=self.now+delay
            wire._pending[self.key]=job
            self.assertEqual(wire.flush()["saved"],0)
        self.clock.return_value=self.now
        with core.db() as c:
            original=c.execute("select stamp,pos,balls,status from matches where id=?",(self.key,)).fetchone()
        for field,value in (("stamp",self.now-91),("pos",4),("balls","[]"),("status","Conflict")):
            with core.db() as c:c.execute("update matches set "+field+"=? where id=?",(value,self.key))
            wire._pending[self.key]=job
            self.assertEqual(wire.flush()["saved"],0)
            with core.db() as c:c.execute("update matches set "+field+"=? where id=?",(original[field],self.key))
        providers.suspend(self.root/"inbox",self.game["id"])
        wire._pending[self.key]=job
        self.assertEqual(wire.flush()["saved"],0)
        self.assertFalse(self.records())

    def test_disagreement_does_not_enqueue(self):
        self.sm["data"]["balls"][-1]["score"]["name"]="Contradiction"
        activation_cricket.save(self.root,self.cfg)
        self.assertEqual(providers.poll(self.root,self.get)["published"],0)
        self.assertFalse(wire._pending)
        self.assertEqual(wire.flush()["saved"],0)

    def test_report_claim_filters(self):
        ev=self.sr["timeline"][2]
        for update in (dict(time=iso(self.now+2)),dict(time=iso(self.now-conditions.TTL["reported"]-1)),
                       dict(inning=2),dict(id="wrong"),dict(commentary=[dict(text="The ball might get wet")]),
                       dict(commentary=[dict(text="The ball is wet and dry")])):
            with patch.dict(ev,update):
                self.assertEqual(list(wire.reports(self.game,self.sr,self.now)),[])
        with patch.dict(self.sr["sport_event"],id="sr:match:999999"):
            with self.assertRaises(ValueError):list(wire.reports(self.game,self.sr,self.now))

