"""Offline Sportmonks replay. Synthetic contracts and clocks, never live evidence."""
import http.client
import json
import time
import unittest
from unittest.mock import patch
import collector34,core,efficiency53 as e,gateway52,major_http as h,major_live as live,major_schedule as jobs,worker
import test_collector34 as base,test_major_schedule as cases
from test_gemini_live import Response


class Yield(unittest.TestCase):
    setUp=base.Collector.setUp

    def test_quota_lookup_preserves_52_startup_schema(self):
        # An undeclared index added during worker startup triggers supervisor rollback.
        with core.db() as c:
            h.init(c)
            self.assertEqual({r[1] for r in c.execute('pragma index_list(major_calls)')},
                             {'major_calls_started','major_call_route','major_call_retry'})
            before=c.execute('pragma schema_version').fetchone()[0]
            h.init(c)
            self.assertEqual(h.available(c,'livescores',time.time()),(None,None))
            self.assertEqual(c.execute('pragma schema_version').fetchone()[0],before)

    def test_overlap_and_tighter_clock(self):
        t=int(time.time()//86400)*86400
        def state(n):return dict(remaining=n,reset=t+86400,detail=dict(windows={},gap=1))
        with core.db() as c:
            for k in (1,2):
                c.execute("insert into major_fixtures values(?,?,'Upcoming','T20',?,?,NULL)",(k,t+1800,t,'{"format":"T20"}'))
            first=jobs.rolling(c,state(1200),t)
            self.assertEqual(first['windowSeconds'],14700)
            self.assertEqual(first['liveFixtures'],0)
            self.assertEqual(first['scheduledWindows'],2)
            self.assertEqual(first['activeSeconds'],15)
            self.assertGreater(first['repairReserve'],0)
            self.assertGreater(jobs.rolling(c,state(1200),t,2)['activeSeconds'],first['activeSeconds'])
            self.assertGreater(jobs.rolling(c,state(1000),t)['activeSeconds'],first['activeSeconds'])
            self.assertFalse(jobs.rolling(c,state(1),t,2)['completeSweepPossible'])
            c.execute("insert into major_calls(resource,remaining,finished,reset) values('livescores',3,?,?)",(t,t+600))
            self.assertEqual(jobs.rolling(c,state(1200),t)['activeSeconds'],200)
            self.assertLess(jobs.rolling(c,state(1200),t+601)['activeSeconds'],200)
            c.executemany("insert into major_calls(resource,started) values('livescores',?)",[(t+1,),(t+2,),(t+3,)])
            self.assertEqual(h.available(c,'livescores',t+4),(0,t+600))
            self.assertEqual(h.available(c,'fixtures',t+4),(None,None))
            self.assertEqual(h.available(c,'livescores',t+600),(None,None))
            # No reset means no assumed supplier day.
            c.execute("update major_calls set reset=null,remaining=1999")
            self.assertIsNone(jobs.rolling(c,state(1200),t)['headerReset'])

    def test_discovery_and_late_toss(self):
        t=time.time()
        with core.db() as c,patch('collector34.snapshot',return_value=dict(remaining=900,reset=t+84000)):
            live.setup(c)
            cfg=dict(next_live=t+120,next_schedule=t+7200,next_leagues=t+8400)
            c.execute("update major_poll set n=0,success=?",(t-3,))
            c.execute("insert into major_fixtures values(1,?,'Upcoming','T20',?,?,NULL)",(t+900,t,'{"format":"T20"}'))
            c.execute("update major_windows set due=? where first<>-1",(t+86400,))
            self.assertEqual(live.due(c,cfg,t),('window',(-1,1)))
            c.execute("update major_pacing set other=?",(t+1800,))
            c.execute("insert into major_watch(id,due) values(1,?)",(t-1,))
            self.assertEqual(live.due(c,cfg,t),('detail',1))
            self.assertEqual(live.due(c,dict(cfg,next_live=t),t),('live',None))
            c.execute("insert into major_calls(resource,started) values('fixtures',?)",(t-2,))
            self.assertEqual(live.due(c,cfg,t),('',None))
            self.assertEqual(live.due(c,cfg,t+63),('detail',1))
            c.execute("update major_fixtures set status='Live'")
            c.execute("update major_watch set reason='Delivery gap'")
            with patch('collector34.snapshot',return_value=dict(remaining=1)):
                self.assertEqual(live.due(c,cfg,t),('',None))
            with patch('collector34.snapshot',return_value=dict(remaining=2)):
                self.assertEqual(live.due(c,cfg,t),('detail',1))
            with patch('collector34.snapshot',return_value=dict(remaining=0)):
                self.assertEqual(live.due(c,dict(cfg,next_live=t),t),('',None))

    def test_corrected_attempts_and_new_innings(self):
        # A wide, a wicket with runs, a no-ball and a corrected boundary.
        old=dict(innings=1,events=[dict(wide=1),dict(wicket=True,runs=1),dict(runs=2)],delivery_ids=[7,8,9])
        update=dict(innings=1,events=[*old['events'][:2],dict(runs=4),dict(noball=1)],delivery_ids=[7,8,9,10],
                    consistent=True,duplicates=1,changed=True,gaps=0)
        delta=e.attempts(update,old)
        self.assertEqual([delta[k] for k in ('new','edits','repeated','corrections')],[1,1,3,1])
        self.assertEqual((delta['initialAttempts'],delta['additionalAttempts']),(0,1))
        restart=e.attempts(dict(update,innings=2),old)
        self.assertEqual((restart['new'],restart['initialAttempts'],restart['additionalAttempts']),(4,4,0))
        self.assertEqual(e.attempts(dict(update,consistent=False),old)['new'],0)

    def test_changes_do_not_conflate_with_repeats(self):
        cards=[dict(player_id=i,team='A',innings=1,runs=i) for i in (1,2)]
        old=dict(batting=cards,xi_confirmed=True,lineup=[dict(player_id=1,team_id=3)])
        self.assertEqual(e.changed_fields(dict(old,batting=cards[::-1]),old,old),(0,0))
        self.assertEqual(e.changed_fields(dict(old,batting=[cards[0],dict(cards[1],runs=3)]),old,old),(1,0))
        self.assertEqual(e.changed_fields(dict(old,xi_confirmed=False),old,old),(1,0))
        self.assertEqual(e.changed_fields(dict(xi_confirmed=False),old,old),(0,0))

    def test_receipts(self):
        # Same provider route and TLS reservation path, sockets disabled.
        t=int(time.time()//86400)*86400+3600
        clock=self.enterContext(patch.object(time,'time',return_value=t))
        collector34.save('sportmonks',base.SYNTHETIC,1200,'major')
        sent=self.enterContext(patch.object(http.client.HTTPConnection,'request'))
        rx=self.enterContext(patch.object(http.client.HTTPConnection,'getresponse'))
        start=t-1471
        a,b=cases.GAMES[:2]
        one=cases.recorded(a,40,start)
        second=cases.recorded(b,40,start)
        nxt=cases.recorded(a,41,start)
        bodies=[]
        for sweep in ([one,second],[one,second],[nxt,second]):
            packet=json.dumps(dict(data=sweep)).encode()
            bodies.append(len(packet))
            rx.return_value=Response(packet,**{'X-RateLimit-Remaining':'1999'})
            worker.NEXT_REQUEST.clear()
            with core.db() as c:c.execute('update major_ctl set next_live=0')
            self.assertTrue(live.tick())
            clock.return_value+=16
        with core.db() as c:
            view=gateway52.report(c)['efficiency53']
            stats=view['yield53']
            self.assertNotIn(base.SYNTHETIC,json.dumps(view))
            self.assertNotIn(one['lineup'][0]['fullname'],json.dumps(stats))
            self.assertIsNone(view['vendorReset'])
            self.assertEqual(view['headerRemaining'],1999)
            self.assertIsNone(view['sweepBudget']['datedBulkRemaining'])
            self.assertIsNone(view['sweepBudget']['datedFixtureRemaining'])
            self.assertEqual(view['sweepBudget']['localRemaining'],1197)
            self.assertEqual(stats['localReservations'],3)
            self.assertEqual(sent.call_count,3)
            got=stats['totals']
            self.assertEqual([got[k] for k in ('calls','bytes','new','repeated','noChange')],[3,sum(bodies),81,160,1])
            self.assertEqual(got['unchangedChecks'],1)
            bulk=stats['bulkYield']
            self.assertEqual([bulk[k] for k in ('initialAttempts','additionalAttempts','additionalPerCall','unclassifiedAttempts')],
                             [80,1,.333,0])
            self.assertGreaterEqual(got['productiveOverlap'],1)
            self.assertEqual(got['publications'],3)
            self.assertEqual(got['eligibleOrigins'],3)
            self.assertEqual(stats['perMatch'][str(a)]['new'],41)
            self.assertEqual(stats['perMatch'][str(b)]['new'],40)
            self.assertGreater(got['profiles'],0)
            self.assertIsNone(stats['supplierUnits'])
            self.assertIsNone(stats['times']['sourceMs'])
            self.assertEqual(e.report_yield(c,t+172801,{})['calls'],0)
            print('Historical IPL / artificial HTTP and clocks',json.dumps(got,sort_keys=True))

    def test_gap_recovery_keeps_last_valid_prefix(self):
        t=int(time.time()//86400)*86400+7200
        clock=self.enterContext(patch.object(time,'time',return_value=t))
        collector34.save('sportmonks',base.SYNTHETIC,1200,'major')
        self.enterContext(patch.object(http.client.HTTPConnection,'request'))
        rx=self.enterContext(patch.object(http.client.HTTPConnection,'getresponse'))
        initial=cases.recorded(cases.GAMES[0],40,t-1471)
        fixed=cases.recorded(cases.GAMES[0],42,t-1471)
        gap=dict(fixed,balls=fixed['balls'][:15]+fixed['balls'][16:])
        for game in (initial,gap,fixed):
            rx.return_value=Response(json.dumps(dict(data=[game])).encode())
            worker.NEXT_REQUEST.clear()
            with core.db() as c:c.execute('update major_ctl set next_live=0')
            self.assertTrue(live.tick())
            clock.return_value+=16
        with core.db() as c:
            stats=e.report_yield(c,time.time(),{})
            self.assertEqual(stats['totals']['gaps'],1)
            self.assertEqual(stats['totals']['recovered'],1)
            self.assertEqual(stats['totals']['new'],42)
            self.assertEqual(stats['recent'][0]['new'],2)
            self.assertEqual(stats['recent'][1].get('publications',0),0)
            self.assertEqual(stats['totals']['publications'],2)

    def test_rejections_and_cooldown(self):
        t=int(time.time()//86400)*86400+10800
        clock=self.enterContext(patch.object(time,'time',return_value=t))
        collector34.save('sportmonks',base.SYNTHETIC,1200,'major')
        sent=self.enterContext(patch.object(http.client.HTTPConnection,'request'))
        rx=self.enterContext(patch.object(http.client.HTTPConnection,'getresponse'))
        rx.return_value=Response(b'{}',429,**{'Retry-After':'150','X-RateLimit-Reset':'300'})
        self.assertFalse(live.tick())
        clock.return_value+=151
        self.assertFalse(live.tick())
        self.assertEqual(sent.call_count,1)
        with core.db() as c:
            v=gateway52.report(c)['efficiency53']
            self.assertIsNotNone(v['vendorRetry'])
            self.assertEqual(v['yield53']['totals']['failed'],1)
            self.assertEqual(v['yield53']['recent'][0]['retry'],t+300)
        clock.return_value=t+301
        worker.NEXT_REQUEST.clear()
        rx.return_value=Response(b'{"data":[]}')
        self.assertTrue(live.tick())
        self.assertEqual(sent.call_count,2)
