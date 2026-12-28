"""Private validation ledger tests. Synthetic responses only. Never contact a provider."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch

import core
import intel38
import major_http as h
import major_research as mr
import providers as p
import quota54 as q
import test_providers as synthetic


def claim(db,now,left,cap,tag,until=1000,start=0):
    with db:
        db.execute('begin immediate')
        return q.lane(db,q.request_view(q.SR),now,until,[(start,cap,left)],consume=True,tag=tag)


class Ledger(unittest.TestCase):
    def test_examples(self):
        for total,left,expected in ((1200,1200,1200),(1200,1116,1116),(47,6,6)):
            with closing(sqlite3.connect(':memory:')) as db:
                q.schema(db)
                row=claim(db,100,left,total,'one')
                self.assertEqual(row['reserved'],expected)
                read=q.lane(db,q.request_view(q.SR),101,1000,[(0,total,left-1)])
                self.assertEqual((read['reserved'],read['used'],read['remaining']),(expected,1,expected-1))

    def test_nested_balance_restart_and_concurrent_workers(self):
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'quota.db'
            with closing(sqlite3.connect(file)) as db:q.schema(db)
            def compete(t):
                with closing(sqlite3.connect(file,timeout=8)) as db:
                    try:
                        with db:
                            db.execute('begin immediate')
                            now=time.time()
                            n=q.now_count(db,q.SR,0)
                            q.lane(db,q.request_view(q.SR),now,now+50,[(0,47,6-n)],consume=True,tag=str(t))
                        return 1
                    except ValueError as exc:
                        self.assertIn(str(exc),('Verified window ceiling reached','No confirmed units remaining'))
                        return 0
            with ThreadPoolExecutor(6) as pool:
                self.assertEqual(sum(pool.map(compete,range(16))),6)
            self.assertEqual(compete(17),0)
            with closing(sqlite3.connect(file)) as db:
                self.assertEqual(q.now_count(db,q.SR,0),6)

    def test_legacy_debits_survive_policy_change_and_nested_limits(self):
        with closing(sqlite3.connect(':memory:')) as db:
            q.schema(db)
            claim(db,100,6,47,'one')
            with db:db.execute('update validation54 set ceiling=3')
            self.assertEqual(claim(db,101,5,47,'two')['remaining'],5)
            view=q.lane(db,q.request_view(q.SR),102,1000,[(0,47,45),(0,3,2)])
            self.assertEqual((view['remaining'],view['used']),(1,2))
            self.assertEqual(claim(db,103,38,47,'three')['remaining'],4)
            self.assertEqual(q.now_count(db,q.SR,0),3)
            with self.assertRaisesRegex(ValueError,'not established'):
                q.lane(db,q.request_view(q.SR),104,1000,[(0,47,False)])

    def test_prior_rolling_spend_and_utc_reset(self):
        with closing(sqlite3.connect(':memory:')) as db:
            q.schema(db)
            claim(db,100,6,6,'a',until=102)
            claim(db,101,5,6,'b',until=102)
            self.assertEqual(claim(db,103,4,6,'c',until=110)['reserved'],4)
            for t in range(104,107):claim(db,t,6,6,str(t),until=110)
            with self.assertRaisesRegex(ValueError,'ceiling'):claim(db,107,6,6,'d',until=110)
            self.assertEqual(claim(db,112,6,6,'e',start=111)['reserved'],6)
            with self.assertRaisesRegex(ValueError,'Clock regression'):claim(db,111,6,6,'f')
            with self.assertRaisesRegex(ValueError,'already reserved'):claim(db,113,6,6,'e')
            self.assertEqual(q.now_count(db,q.SR,0),7)

    def test_holds_and_readonly_projection(self):
        with closing(sqlite3.connect(':memory:')) as db:
            q.schema(db)
            for limits,until in (([],1000),([(0,5,0)],1000),([(0,60,60)],99)):
                r=q.lane(db,q.request_view(q.SR),100,until,limits)
                self.assertTrue(r['hold'])
                self.assertEqual(r['reserved'],0)
            self.assertEqual(db.execute('select count(*) from validation54').fetchone()[0],0)


class Collector(unittest.TestCase):
    def setUp(self):
        dummy=synthetic.ProviderTests()
        dummy.setUp()
        self.addCleanup(dummy.doCleanups)
        self.fake=dummy
        dummy.setup_creds()
        t=dummy.now
        self.now=t
        self.data=dummy.data
        dummy.path.write_text(json.dumps(dummy.cfg))
        self.study=dict(owner_approved=True,training_and_retention=True,rights_ref='synthetic',
            sources={q.SM:'a',q.SR:'b'},matches=['live-'+dummy.game['id']],
            start=synthetic.iso(t-80),expires=synthetic.iso(t+260))
        self.write_rule()
        self.pin=h.pin(self.data)
        cred=dict(included=True,at=t-100,limit=47,period=30,remaining=6,expiry=t+250)
        for key,ret in (('radar27.account',cred),('major_http.deadline',t+240)):
            ctx=patch(key,return_value=ret)
            ctx.start()
            self.addCleanup(ctx.stop)
        self.record=dict(id=123,received=t,eligible=True,status='Live',consistent=True,target=None,
            diagnostics=[],stamp=t-5,innings=1,delivery_ids=[101,102,103],
            events=p.sportmonks(dummy.game,dummy.sm)['balls'],event_times=[t-45,t-25,t-5])
        rec=dict(forecast={'synthetic':True},revision=0,target=None,terminal=False,
            prefix=mr._digest([self.record['delivery_ids'][:2],self.record['events'][:2]]))
        values=[123,1,1,2,t-15,t-12,t+30,json.dumps(rec)]
        proof=mr._digest(values)
        with core.db() as c:
            h.init(c)
            mr.init(c)
            intel38.schema(c)
            c.execute('update live_controls set paused=0')
            c.execute('insert or replace into major_ctl(k,pin,enabled,until) values(1,?,1,?)',(self.pin,t+240))
            c.execute('insert into sm_shadow values(1,?,?,?,?,?,?,?,?,?)',(*values,proof))
            c.execute('insert into sm_publication values(1,?,?)',(t-10,mr._digest([1,proof,t-10])))
            c.execute("insert into sm_cursor values(123,1,?,1,'','{}')",(t-10,))
        self.save()

    def write_rule(self):
        (self.data/'condition-study.json').write_text(json.dumps(self.study))

    def save(self):
        with core.db() as c:
            c.execute("insert or replace into major_fixtures(id,received,status,detail) values(123,?,'Live',?)",
                      (self.now,json.dumps(self.record)))

    def panel(self):
        with core.db() as c:return q.report(c,self.now+.2)['providers']

    def test_shared_physical_call_and_duplicate(self):
        q.offer(123,self.record,self.fake.sm['data'],self.now,self.pin)
        self.assertTrue(q.candidate(self.data,self.fake.game,self.fake.cfg,self.now)['body'])
        self.assertEqual(self.fake.run_poll()['published'],1)
        self.assertEqual(self.fake.run_poll(at=self.now+1)['published'],0)
        self.assertEqual(self.fake.calls,['api.sportradar.com'])
        a,b=self.panel()
        self.assertEqual((a['reused'],b['reserved'],b['used'],b['remaining']),(1,3,1,2))
        self.assertEqual(b['providerRemaining'],5)
        self.assertEqual(b['responses'][0]['status'],'ok')
        self.assertNotIn(self.pin,json.dumps([a,b]))

    def test_unknown_balance_no_charge_and_real_header_binding(self):
        a,b=self.panel()
        self.assertTrue('fixture' in a['hold'],a)
        self.assertIn('primary fixture',b['hold'])
        self.assertIsNone(a['providerRemaining'])
        with core.db() as c:
            q.header(c,8,'livescores',self.pin,dict(http=200,remaining=60,reset=self.now+60),self.now)
            q.header(c,7,'fixtures','other',dict(http=200,remaining=12,reset=self.now+60),self.now)
        self.assertEqual(self.panel()[0]['liveRemaining'],60)
        self.assertEqual(self.fake.run_poll()['published'],0)
        self.assertEqual(self.fake.calls,[])
        self.assertEqual(self.panel()[1]['used'],0)
        with core.db() as c:
            q.header(c,9,'fixtures',self.pin,dict(http=200,remaining=10,reset=self.now+60),self.now)
        self.assertEqual(self.fake.run_poll()['published'],1)
        self.assertEqual(len(self.fake.calls),2)
        a,b=self.panel()
        self.assertEqual((a['providerRemaining'],a['used'],b['used']),(9,1,1))

    def test_no_spend_for_missing_clock_changed_prefix_or_late(self):
        for clocks in ([None]*3,[self.now-48,self.now-29,self.now-12]):
            self.record['event_times']=clocks
            self.save()
            self.assertEqual(self.fake.run_poll()['published'],0)
        self.record['event_times']=[self.now-48,self.now-29,self.now-3]
        self.record['delivery_ids'][0]=99
        self.save()
        self.assertEqual(self.fake.run_poll()['published'],0)
        self.assertEqual(self.fake.calls,[])

    def test_unknown_secondary_and_expired_shared_copy(self):
        q.offer(123,self.record,self.fake.sm['data'],self.now,self.pin)
        with patch('radar27.account',return_value=None):
            self.assertEqual(self.fake.run_poll()['published'],0)
            self.assertIn('Sportradar',self.panel()[1]['hold'])
        self.assertEqual(self.fake.run_poll(at=self.now+21)['published'],0)
        self.assertEqual(self.fake.calls,[])

    def test_network_error_debits_once(self):
        q.offer(123,self.record,self.fake.sm['data'],self.now,self.pin)
        def fail(url,headers):raise OSError('synthetic')
        self.assertEqual(self.fake.run_poll(request=fail)['published'],0)
        a,b=self.panel()
        self.assertEqual(b['used'],1)
        self.assertEqual(b['responses'][0]['status'],'unavailable')
        self.assertEqual(self.fake.run_poll()['published'],0)
        self.assertEqual(self.fake.calls,[])

    def test_offline_owner_panel_does_not_claim_or_change_schema(self):
        with core.db() as c:
            before=c.execute('pragma schema_version').fetchone()[0]
            with patch('radar27.account',return_value=None):
                self.assertEqual(len(q.report(c,self.now)['providers']),2)
            self.assertEqual(c.execute('pragma schema_version').fetchone()[0],before)
        self.assertFalse((self.data/'provider-quota.db').exists())
        self.assertEqual(self.fake.calls,[])

    def test_no_spend_for_same_upstream_group_or_owner_pause(self):
        self.study['sources'][q.SR]=' A '
        self.write_rule()
        self.assertEqual(self.fake.run_poll()['published'],0)
        self.study['sources'][q.SR]='b'
        self.write_rule()
        q.offer(123,self.record,self.fake.sm['data'],self.now,self.pin)
        with core.db() as c:c.execute('update live_controls set paused=1')
        self.assertEqual(self.fake.run_poll()['published'],0)
        self.assertIn('paused',self.panel()[1]['hold'])
        self.assertEqual(self.fake.calls,[])

    def test_cooldown_keeps_pair_atomic(self):
        with core.db() as c:
            q.header(c,8,'fixtures',self.pin,dict(http=200,remaining=50,reset=self.now+60),self.now)
            c.execute("insert into major_calls(resource,retry) values('fixtures',?)",(self.now+30,))
        self.assertEqual(self.fake.run_poll()['published'],0)
        a,b=self.panel()
        self.assertEqual(a['nextPoll'],self.now+30)
        self.assertEqual((b['used'],b['providerRemaining']),(0,6))
        self.assertEqual(self.fake.calls,[])

    def test_shared_slot_is_revoked_with_configuration(self):
        q.offer(123,self.record,self.fake.sm['data'],self.now,self.pin)
        self.assertEqual(self.fake.run_poll()['published'],1)
        self.fake.cfg['enabled']=False
        self.assertEqual(self.fake.run_poll()['status'],'Off')
        self.assertEqual(len(self.fake.calls),1)
        for slot in p.SLOTS:
            obj=p.configuration(p.location(self.data/'inbox',self.fake.game['id'],slot))
            self.assertEqual(obj['stamp'],0)
            self.assertNotIn('balls',obj)
