"""Offline Cricket v2 tests. Temporary profile, synthetic authority and no network."""
from contextlib import closing
import sqlite3,time,unittest,json
from unittest.mock import patch
import providers,radar19 as r,radar27 as quota,policy29
import test_radar22 as prior,test_radar19 as base
from test_gemini_live import Response

class Shared(unittest.TestCase):
    setup_request=prior.Pilot.setup_request
    send=prior.Pilot.send
    sign=prior.Pilot.sign
    set_daily=prior.Pilot.set_daily
    fake=prior.Pilot.fake
    schedule=prior.Pilot.schedule

    def setUp(self):
        prior.Pilot.setUp(self)
        self.enterContext(patch.object(policy29,'active',return_value=True))
        self.setup=dict(action='radar19',op='enable27',limit=1000,remaining=819,period=30,
                        expires=base.iso(86400*11),included=True,revision=None,spent=0)
        self.q={'rights':{'sportradar':dict(max_calls=1000,hourly_calls=100)}}

    def account(self,**kw):
        return self.setup_request(self.setup|kw)['radar']['saved27']

    def set_pause(self,a,paused):
        return self.setup_request(dict(action='radar19',op='stop27' if paused else 'resume27',
                                    revision=a['revision']))['radar']['saved27']

    def test_restart_pause_and_refresh(self):
        a=self.account()
        self.assertEqual(a['balance'],819)
        self.assertNotIn('pin',json.dumps(a))
        with closing(sqlite3.connect(r._path())) as db,db:
            db.execute("insert into scheduled values ('sportradar',?)",(time.time(),))
        paused=self.set_pause(a,True)
        self.assertTrue(paused['paused'])
        self.assertEqual(paused['balance'],818)
        self.assertIsNone(quota.tick())
        self.assertEqual(self.set_pause(paused,False)['revision'],a['revision'])
        self.assertEqual(quota.status()['spent'],1)
        self.setup_request(self.setup,400)
        self.setup_request(self.setup|dict(revision=a['revision']),400)
        b=self.account(revision=a['revision'],spent=1,remaining=800)
        self.assertEqual(b['balance'],800)
        self.assertEqual(b['day'],1)
        self.http.request.assert_not_called()

    def test_one_call_known_approved_route_no_duplicate(self):
        self.account(limit=47,remaining=6)
        self.assertEqual(quota.status()['sampleRoom'],1)
        self.assertIsNone(quota.tick())
        self.http.request.assert_not_called()
        base.Timeline.allow(self)
        self.assertTrue(quota.status()['knownTimeline'])
        self.fake(base.payload())
        self.assertTrue(quota.tick()['sampled'])
        self.assertEqual(self.http.request.call_count,1)
        self.assertEqual(self.http.request.call_args.args[1],'/cricket-t2/en/matches/sr:match:99/timeline.json')
        self.assertFalse(quota.status()['knownTimeline'])
        self.assertEqual(quota.status()['spent'],1)
        self.assertEqual(quota.status()['sampleRoom'],0)
        self.assertIsNone(quota.tick())
        self.assertEqual(self.http.request.call_count,1)

    def test_live_cache_bound_to_profile_and_revision(self):
        self.account(limit=47,remaining=6)
        now=time.time()
        a=quota.authority(now)
        ids=[]
        r._schedule(self.schedule(),now,live=ids)
        self.assertEqual(ids,['sr:match:921'])
        self.enterContext(patch.object(r,'_live_routes',(r.core.DATA,a,now,tuple(ids))))
        with closing(sqlite3.connect(r._path())) as db:
            self.assertIsNone(r.reusable(db,dict(a,at=a['at']-1),now))
            self.assertIsNone(r.reusable(db,dict(a,paused=True),now))
            self.assertEqual(r.reusable(db,a,now)[0],ids[0])
        sample=base.payload()
        sample['sport_event']['id']=ids[0]
        self.fake(sample)
        self.assertTrue(quota.tick()['sampled'])
        self.assertEqual(self.http.request.call_count,1)
        self.assertFalse(quota.status()['knownTimeline'])
        self.assertNotIn(ids[0],json.dumps(r.receipt24(a['pin'],time.time())))
        with closing(sqlite3.connect(r._path())) as db:
            self.assertIsNone(r.reusable(db,a,now+300))
            self.assertIsNone(r._live_routes)

    def test_known_route_revoked_between_reservation_and_request(self):
        self.account(limit=47,remaining=6)
        base.Timeline.allow(self)
        now=time.time()
        a=quota.authority(now)
        with closing(sqlite3.connect(r._path())) as db:
            reuse=r.reusable(db,a,now)
        self.assertTrue(reuse)
        cfg=dict(reuse=reuse,snapshot27=a)
        r._current_route(cfg,now)
        with patch.object(r,'_read',return_value={}):
            self.assertRaises(r.auth.Problem,r._current_route,cfg,now)
        self.http.request.assert_not_called()

    def test_aggregate_before_any_dispatch(self):
        a=self.account(remaining=2)
        self.assertEqual(a['sampleRoom'],0)
        self.assertIsNone(quota.tick())
        t=time.time()
        with closing(sqlite3.connect(r._path())) as db,db:
            db.execute("insert into scheduled values ('sportmonks',?)",(t,))
            providers.quota(db,self.q,'sportradar',t)
            db.execute("insert into scheduled values ('sportradar',?)",(t,))
            self.assertRaises(ValueError,providers.quota,db,self.q,'sportradar',t+.5)
            providers.quota(db,self.q,'sportradar',t+2)
            db.execute("insert into attempts values ('synthetic',?)",(t+2,))
        self.assertEqual(self.set_pause(a,True)['balance'],0)
        with closing(sqlite3.connect(r._path())) as db:
            self.assertRaises(ValueError,providers.quota,db,self.q,'sportradar',t+4)
            providers.quota(db,{'rights':{'sportmonks':{'max_calls':50}}},'sportmonks',t+4)
        self.assertRaises(ValueError,r._reserve,self.cfg,t+4)
        self.http.request.assert_not_called()

    def test_two_step_and_provider_failure(self):
        self.account()
        self.http.getresponse.side_effect=[Response(json.dumps(self.schedule()).encode()),Response(b'{}',429)]
        self.assertTrue(quota.tick()['stopped'])
        a=quota.status()
        self.assertEqual((a['spent'],a['balance'],a['stopped_http']),(2,817,429))
        self.assertTrue(a['paused'])
        self.assertIsNone(quota.tick())
        b=self.set_pause(a,False)
        self.assertFalse(b['paused'])
        self.assertEqual(b['balance'],817)
        with closing(sqlite3.connect(r._path())) as db:
            self.assertRaises(ValueError,providers.quota,db,self.q,'sportradar',time.time()+3)
        self.assertEqual(self.http.request.call_count,2)

    def test_expiry_and_binding(self):
        for kw in [dict(remaining=1001),dict(remaining=-1),dict(remaining=True),dict(included=False),
                   dict(period=2),dict(expires=base.iso(-60)),dict(expires='invalid')]:
            self.setup_request(self.setup|kw,400)
        a=self.account(remaining=0)
        self.assertEqual(a['balance'],0)
        self.assertRaises(ValueError,quota.account,a['accountExpiry'])
        with patch.object(r,'_pin',return_value='changed'):
            self.assertIn('Key changed',quota.status()['reason'])
            with closing(sqlite3.connect(r._path())) as db:
                self.assertRaises(ValueError,providers.quota,db,self.q,'sportradar',time.time())
        self.http.request.assert_not_called()

    def test_small_confirmed_window_on_legacy_host(self):
        # Three prior reservations, including one old pilot. No legacy daily
        # spreading of the new allocation, but live headroom and freshness bind.
        with patch.object(policy29,'active',return_value=False):
            t=time.time()-900
            with closing(sqlite3.connect(r._path())) as c,c:
                r._tables(c)
                c.executemany("insert into scheduled values('sportradar',?)",[(t-i,) for i in range(3)])
                c.execute("insert into radar_trial22 values(?,?)",(t,'old'))
            a=self.account(limit=49,remaining=10)
            self.assertEqual((a['available'],a['sampleRoom'],a['day']),(10,5,3))
            self.assertIsNone(a['retryAt'])
            self.fake({'sport_events':[]})
            self.assertEqual(quota.tick(),dict(checked=True,sampled=False))
            self.assertIsNone(quota.tick())
            self.assertEqual(quota.status()['balance'],9)
            self.assertEqual(quota.status()['sampleRoom'],4)
            self.assertGreater(quota.status()['retryAt'],time.time())
            self.assertEqual(self.http.request.call_count,1)

    def test_manual_fixture_uses_central_cap(self):
        a=self.account(limit=750,remaining=340)
        cfg={k:v for k,v in self.cfg.items() if k not in ('limit','hour')}
        q=dict(action='radar19',op='approve')
        self.setup_request(dict(q,cfg=cfg|dict(shared=0)),400)
        self.setup_request(dict(q,cfg=cfg|dict(shared=a['revision'],hour=10)),400)
        self.setup_request(dict(q,cfg=cfg|dict(shared=a['revision'],expires=base.iso(86400*12))),400)
        result=self.setup_request(dict(q,cfg=cfg|dict(shared=a['revision'])))['radar']
        self.assertEqual(result['meter']['limit'],750)
        self.assertEqual(result['saved27']['balance'],340)
        self.http.request.assert_not_called()

    def test_manual_uses_saved_quota_and_does_not_restart(self):
        a=self.account(limit=750,remaining=340)
        self.set_pause(a,True)
        self.fake({'sport_events':[]})
        q=dict(action='radar19',op='trial',secret='',approved=True,included=True,limit=750)
        t=self.setup_request(q)['trial']
        self.assertEqual(t['limit'],750)
        self.assertFalse(t['automatic'])
        self.assertEqual(t['schedule']['http'],200)
        self.assertEqual(quota.status()['balance'],339)
        self.assertIsNone(quota.tick())
        self.assertEqual(self.http.request.call_count,1)
