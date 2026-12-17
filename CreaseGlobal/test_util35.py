"""Isolated approval, response and cost guard checks. No live request."""
import copy,time,unittest,sqlite3
from unittest.mock import patch
import util35 as u, core, test_major_schedule as h, major_cache as cache, policy29, atmos25

class Manager(unittest.TestCase):
    setUp0=h.Scheduler.setUp
    def setUp(self):
        self.setUp0()
        self.enterContext(patch.object(u.worker,'offline',return_value=False))
        self.enterContext(patch.object(policy29,'active',return_value=True))
        self.enterContext(patch.object(u.live,'enabled',return_value=True))
        t=time.time()
        self.full=dict(h.recorded(h.GAMES[0],40,self.start),status='Finished',live=False)
        self.missing=copy.deepcopy(self.full)
        del self.missing['balls'][8]
        with core.db() as c:
            row=cache.store(c,self.missing,t-1200,True)
            self.assertEqual(row['diagnostics'],['Delivery gap'])
            c.execute("update major_ctl set next_live=?,last_live=?,next_schedule=?,next_leagues=?",(t+100,t-10,t+600,t+600))
            c.execute("update major_windows set due=?",(t+DAY,))
            c.execute("insert into major_calls(resource,started,finished,http,remaining,reason) values('fixtures',?,?,200,1800,'OK')",(t-20,t-19))
            c.execute('update live_controls set paused=0')
            self.assertTrue(u.capacity(c,t))
    def test_repair_completed_and_dedupe(self):
        self.fetch.return_value=self.full,dict(ms=85)
        with core.db() as c:
            self.assertEqual(u.run(c),'Reconciled')
            self.assertEqual(u.run(c),'No new eligible gap')
            self.assertEqual(c.execute('select count(*) from sm_publication').fetchone()[0],0)
        self.fetch.assert_called_once()
        r=u.report()
        self.assertEqual(r['summary']['gaps'],0)
        self.assertEqual(r['summary']['training_candidates'],0)
        self.assertEqual(r['endpoints'][0]['remaining'],1800)
    def test_no_repeated_failure(self):
        self.fetch.return_value=None,dict(http=429,retry=time.time()+600)
        with core.db() as c:
            now=time.time()
            self.assertEqual(u.run(c),'Provider hold')
            self.assertIsNone(u.choose(c,now+500,{}))
            self.assertEqual(u.choose(c,now+610,{})[-1],2)
            c.execute("update util35_jobs set due=0,attempts=2");c.commit()
            self.assertEqual(u.run(c),'Provider hold')
            self.assertEqual(u.run(c),'No new eligible gap')
            self.assertEqual(self.fetch.call_count,2)
    def test_background_reserve(self):
        with core.db() as c:
            now=time.time()
            c.execute("update major_calls set remaining=201")
            self.assertTrue(u.capacity(c,now))
            stmt="insert into major_calls(resource,started,finished,http,reason) values('fixtures',?,?,503,'missing header')"
            c.execute(stmt,(now-2,now-1))
            self.assertFalse(u.capacity(c,now))
            c.execute("update major_calls set remaining=2000 where remaining is not null")
            c.executemany(stmt,[(now-2,now-1)]*1797)
            self.assertTrue(u.capacity(c,now))
            c.execute(stmt,(now-2,now-1))
            self.assertFalse(u.capacity(c,now))
            self.fetch.assert_not_called()
    def test_guard(self):
        with core.db() as c:
            c.execute('update major_calls set remaining=100')
            self.assertEqual(u.run(c),'Preserving live quota')
            c.execute('update major_calls set remaining=1300')
            c.execute('update live_controls set paused=1')
            self.assertEqual(u.run(c),'Budget hold')
            c.execute('update live_controls set paused=0')
            c.execute('update major_ctl set next_live=0')
            self.assertEqual(u.run(c),'Foreground has priority')
            self.fetch.assert_not_called()
    def test_no_extra_domains_or_unknown_credentials(self):
        self.fetch.return_value=self.missing,dict(ms=43)
        with core.db() as c:
            self.assertEqual(u.run(c),'No confirmed improvement')
            self.assertIsNone(u.choose(c,time.time()+86400,{}))
            self.assertEqual(u.choose(c,time.time(),{'ids':{23}})[1]['id'],23)
        self.assertEqual(self.fetch.call_args.args[0],'fixtures/'+str(h.GAMES[0]))

DAY=86400
class Utility(unittest.TestCase):
    def test_count(self):
        with patch.object(u,'SEEN',u.collections.OrderedDict()),patch.object(u,'COUNTS',u.collections.defaultdict(u.collections.Counter)):
            u.observe('livescores',[{'id':1,'status':'NS'}])
            u.observe('livescores',[{'id':1,'status':'NS','updated_at':'refresh'}])
            u.observe('livescores',[{'id':1,'status':'Live'},{}])
            self.assertEqual(u.COUNTS['livescores'],dict(new=1,same=1,changed=1,requests=3,held=1))
    def test_weather(self):
        when='2026-12-16T12:00'
        r=dict(time=when,interval=900,rain=1,precipitation=1,relative_humidity_2m=97)
        obj=dict(current=r,current_units=dict(interval='seconds',rain='mm',precipitation='mm',relative_humidity_2m='%'))
        w=atmos25.parse(obj,atmos25.instant(when))
        self.assertEqual(w['rows'][0]['grid_wetting_proxy'],'liquid rain')
        self.assertEqual(w['rows'][0]['rain_interval_min'],15)
        self.assertNotIn('dew_probability',w['rows'][0])
        self.assertEqual(atmos25.parse(obj,atmos25.instant(when)+1801)['rows'],[])
        conn=sqlite3.connect(':memory:');self.addCleanup(conn.close)
        conn.execute('create table usage(host,stamp)')
        conn.executemany('insert into usage values(?,?)',[(u.worker.WEATHER,1)]*199)
        policy29.weather(conn,10)
        conn.execute('insert into usage values(?,?)',(u.worker.WEATHER,1))
        with self.assertRaises(ValueError):policy29.weather(conn,10)
