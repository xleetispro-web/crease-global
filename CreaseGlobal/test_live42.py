"""Network disabled. IPL scoring prefixes have synthetic clocks, keys and match states."""
from contextlib import closing
import time,json,sqlite3,unittest,collections
from unittest.mock import patch
import core,major_live as live,major_schedule as sched,major_cache as cache,major_http as net
import test_major_schedule as h, radar19,radar27,util35

class Live(unittest.TestCase):
    setUp=h.Scheduler.setUp
    def details(self,c):
        t=time.time()
        rows=[dict(h.recorded(k,40,self.start),live=False,status='Finished') for k in h.GAMES]
        for r in rows:cache.store(c,dict(r,balls=[],lineup=[]),t)
        c.execute("update major_ctl set next_live=?,next_schedule=?,next_leagues=?",(t+120,t+1500,t+1500))
        c.execute("update major_windows set due=?",(t+1500,))
        c.commit()
        return rows

    def test_three_cards_one_response(self):
        with core.db() as c:
            rows=self.details(c)
            self.fetch.return_value=rows,dict(ms=120,pages=1)
            live.task_run(c,live._ctl(c),'detail',h.GAMES[0])
            self.assertEqual(self.fetch.call_count,1)
            self.assertEqual(self.fetch.call_args.args[:2],('fixtures',net.FULL))
            self.assertEqual(c.execute("select count(*) from major_watch where due is not null").fetchone()[0],0)
            self.assertEqual(c.execute("select count(*) from sm_publication").fetchone()[0],0)
            self.assertEqual(c.execute("select sum(json_array_length(detail,'$.events')) from major_fixtures").fetchone()[0],120)

    def test_gap_and_duplicate_fall_back_after_restart(self):
        with core.db() as c:
            a,b,d=self.details(c)
            self.fetch.return_value=[a,b,b,dict(d,balls=d['balls'][1:])],dict(ms=110,pages=1)
            live.task_run(c,live._ctl(c),'detail',a['id'])
        with core.db() as c:
            live.setup(c);c.commit()
            self.assertIsNone(sched.cohort(c,b['id'],time.time()))
            self.assertEqual(c.execute("select count(*) from major_watch where due is not null").fetchone()[0],2)
            self.assertEqual(c.execute("select count(detail) from major_fixtures").fetchone()[0],1)
            for row in (b,d):
                self.fetch.return_value=row,dict(ms=125)
                live.task_run(c,live._ctl(c),'detail',row['id'])
                self.assertEqual(self.fetch.call_args.args[0],'fixtures/'+str(row['id']))
            self.assertEqual(c.execute("select count(detail) from major_fixtures").fetchone()[0],3)

    def test_empty_live_then_fixture_discovery_and_detail(self):
        with core.db() as c:
            live.setup(c);t=time.time()
            c.execute("update major_ctl set next_schedule=?,next_leagues=?",(t+1500,t+1500))
            c.commit()
            self.fetch.return_value=[],dict(ms=50,pages=1)
            live.task_run(c,live._ctl(c),'live',None)
            self.assertTrue(live.status(c,1,'Live')['feed']['quiet'])
            c.execute('update major_ctl set last_live=last_live-40')
            initial=live._ctl(c)['last_live']
            c.execute('update major_pacing set other=0');c.commit()
            action,params=live.due(c,live._ctl(c),time.time())
            self.assertEqual((action,params),('window',(-1,1)))
            a=h.recorded(h.GAMES[0],40,self.start)
            self.fetch.return_value=[dict(a,balls=[],lineup=[])],dict(ms=70,pages=1)
            live.task_run(c,live._ctl(c),action,params)
            self.assertEqual(c.execute('select count(*) from sm_publication').fetchone()[0],0)
            c.execute('update major_pacing set other=0');c.commit()
            self.assertEqual(live.due(c,live._ctl(c),time.time()),('detail',a['id']))
            self.fetch.return_value=a,dict(ms=120)
            live.task_run(c,live._ctl(c),'detail',a['id'])
            self.assertEqual(c.execute('select count(*) from sm_publication').fetchone()[0],1)
            self.assertEqual(c.execute('select count(*) from live_receipts').fetchone()[0],0)
            self.assertEqual(live._ctl(c)['last_live'],initial)
            self.assertTrue(cache.health(c,a['id'],time.time())['eligible'])
            self.assertTrue(live.status(c,1,'Live')['rows'][0]['outlook'])
            self.assertFalse(cache.health(c,a['id'],time.time()+120)['eligible'])
            for _ in range(15):self.assertEqual(live.status(c,1,'Live')['counts']['Live'],1)
            self.assertEqual(self.fetch.call_count,3)
            self.assertLessEqual(live._ctl(c)['next_live'],time.time()+16)
            c.execute("update major_ctl set next_live=0")
            self.assertEqual(live.due(c,live._ctl(c),time.time()),('live',None))

    def test_change_without_new_id(self):
        with patch.object(util35,'SEEN',collections.OrderedDict()),patch.object(util35,'COUNTS',collections.defaultdict(collections.Counter)):
            for run in (1,1,4):
                util35.observe('livescores',[dict(id=1,balls=[dict(id=200,score_id=1,score=dict(runs=run))])])
            got=util35.COUNTS['livescores']
            self.assertEqual((got['new'],got['same'],got['changed']),(1,1,1))

    def test_early_start_and_trial_window(self):
        now=time.time()
        with core.db() as c:
            a=h.recorded(h.GAMES[0],40,self.start)
            cache.store(c,dict(a,status='NS',live=False,balls=[],runs=[],starting_at=h.iso(now+360)),now)
            self.assertAlmostEqual(sched.next_start(c,now,now+120,15),now+60,places=3)
            self.assertEqual(live.status(c,1,'Live')['soon'][0]['id'],a['id'])
            cache.store(c,a,time.time(),True)
        now=time.time()
        with closing(sqlite3.connect(':memory:')) as db:
            radar19._tables(db)
            last=now-11000
            auth=dict(at=last-5,limit=47,pin='test',included=True)
            room=dict(available=9,remaining_after_reserve=9,reserve=0)
            def prior(s):
                db.execute('delete from radar_receipt24')
                db.execute('insert into radar_receipt24 values(?,?,?)',(last,'test',json.dumps(dict(
                    schedule=dict(http=200,fixtures=21,**s),attempted=last,automatic=True))))
            prior(dict(status_schema=2))
            self.assertTrue(radar27.live_window(db,auth,room,now,last))
            self.assertFalse(radar27.live_window(db,auth,room,now+600,last))
            self.assertFalse(radar27.live_window(db,auth,dict(room,available=1),now,last))
            last=now-610
            prior(dict(statuses={'other':1}))
            self.assertEqual(radar27.live_window(db,auth,room,now,last),int(now//86400)==int(last//86400))
            prior(dict(statuses={'other':1},status_schema=2))
            self.assertFalse(radar27.live_window(db,auth,room,now,last))
            self.assertFalse(radar27.live_window(db,dict(auth,paused=True),room,now,last))

    def test_started_and_live_over_any_closed(self):
        def row(i,s,level):return dict(id='sr:match:'+str(i),status=s,coverage=dict(sport_event_property=dict(level=level)))
        records=[row(1,'closed','advanced'),row(2,'started','core'),row(3,'not_started','advanced'),row(4,'live','post'),row(5,'interrupted','core')]
        summary,k=radar19._schedule(dict(sport_events=records),time.time())
        self.assertEqual(k,'sr:match:2')
        self.assertEqual(summary['statuses']['started'],1)
        self.assertIsNone(radar19._schedule(dict(sport_events=records[2:]),time.time())[1])
        self.assertNotIn('sr:match:',json.dumps(summary))

    def test_crosscheck_throttled_by_short_daily_allowance(self):
        with core.db() as c:
            live.setup(c)
            t=time.time()
            c.execute("update major_ctl set next_live=?,next_schedule=?,next_leagues=?",(t+100,t+1200,t+2400))
            c.execute("update major_windows set due=? where first<>-1",(t+2400,))
            c.execute("update major_poll set n=0,success=?",(t-10,))
            c.commit()
            with patch('collector34.snapshot',return_value=dict(remaining=3,reset=t+8640)):
                self.assertEqual(live.due(c,live._ctl(c),t),('',None))
                self.assertEqual(live.due(c,live._ctl(c),t+101),('live',None))
            self.fetch.assert_not_called()

    def test_scoped_repair_preserves_legacy_caps(self):
        with core.db() as c:
            self.details(c)
            now=time.time()
            c.execute("update major_ctl set last_live=?",(now-14,))
            c.execute("update major_watch set due=null")
            c.execute("update live_controls set paused=0")
            c.execute("insert into major_calls(resource,started,finished,http,remaining,reason) values('fixtures',?,?,200,1800,'OK')",(now-35,now-33))
            c.commit()
            with patch.object(util35.policy29,'active',return_value=False),patch.object(util35.worker,'offline',return_value=False):
                self.assertEqual(util35.checkpoint(c,live._ctl(c),now),'')
                with patch.object(net,'WINDOW',1):
                    self.assertEqual(util35.checkpoint(c,live._ctl(c),now),'Preserving daily live capacity')
                c.execute("update major_ctl set mode='legacy'")
                self.assertIn('outside scope',util35.checkpoint(c,live._ctl(c),now))
            self.fetch.assert_not_called()
