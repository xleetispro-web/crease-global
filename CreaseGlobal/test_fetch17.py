"""Private temporary profiles and socket-free transport. No production credential reads."""
import json,time,unittest
from unittest.mock import patch
import core,worker,major_live as live,major_cache as cache,major_schedule as jobs,major_http as http
import test_major_match as fixtures,test_major_live as wire,test_major_schedule as replay
from test_gemini_live import Response

def card(status='Finished'):
    d=fixtures.fixture()
    for team in (d['localteam'],d['visitorteam']):team.pop('women')
    for name,pid,side in [('C',100,1),('D',200,2)]:
        d['lineup'].extend(dict(id=pid+i,fullname=f'{name} Player {i}',
            lineup=dict(team_id=side,fixture_id=d['id'],substitution=False)) for i in range(1,11))
    for p in d['lineup']:
        p.update(gender='m')
        p['lineup']['substitution']=False
    d.update(starting_at=fixtures.iso(time.time()-600),status=status,live=False,note='Test result')
    return d

def thin(d):
    return {k:v for k,v in d.items() if k not in ('balls','lineup','batting','bowling','scoreboards')}

class Fetch(unittest.TestCase):
    setUp=replay.Scheduler.setUp
    poll=replay.Scheduler.poll
    read=replay.Scheduler.read
    def test_list_to_sealed_forecast_and_real_shadow(self):
        game=replay.GAMES[0]
        self.poll([replay.recorded(game,40,self.start)])
        with core.db() as c:
            a=live.status(c,fixture=game)
            f=a['detail'];r=f['research'];doc=r['forecast']['review']
            self.assertEqual(a['rows'][0]['roles']['bowler'],doc['outlook']['bowler'])
            self.assertNotIn('events',a['rows'][0])
            self.assertEqual(a['rows'][0]['outlook']['review'],doc['review_status'])
            self.assertEqual(doc['state']['id'],f['situation']['state']['id'])
            self.assertEqual(doc['forecast_id'],f['situation']['result']['review17']['issued_forecast'])
            self.assertEqual(doc['published'],r['issued'])
            self.assertLess(doc['published'],doc['expires'])
            self.assertFalse(doc['independent'])
            self.assertEqual(r['credit'],0)
            self.assertEqual(len(doc['proof']['engines']),5)
            self.assertEqual(doc['proof']['selected']['wicket'],r['forecast']['wicket'])
            with patch.object(time,'time',return_value=time.time()+92):
                self.assertFalse(live.status(c,fixture=game)['detail']['research']['forecast'])
    def test_keep_completed_and_upcoming_cards(self):
        for status in ('NS','Finished'):
            with self.subTest(status=status),core.db() as c:
                full=card(status)
                if status=='NS':full.update(starting_at=fixtures.iso(time.time()+3600),note='',balls=[],runs=[])
                first=cache.store(c,full,time.time(),True)
                self.assertEqual(first['gender'],'male')
                self.assertTrue(first['xi_confirmed'])
                old=c.execute('select due,lineup_at from major_watch where id=321').fetchone()
                self.assertIsNone(cache.store(c,thin(full),time.time()))
                self.assertEqual(tuple(old),tuple(c.execute('select due,lineup_at from major_watch where id=321').fetchone()))
                self.assertEqual(self.read(321),first)
        with core.db() as c:
            self.assertEqual(c.execute('select count(*) from major_results').fetchone()[0],1)
            self.assertEqual(c.execute('select count(*) from major_watch where due is not null').fetchone()[0],0)
    def test_conflicting_gender_never_replaced_by_weak_schedule(self):
        d=card()
        d['league']['name']='Women Regional Cup'
        with core.db() as c:
            first=cache.store(c,d,time.time(),True)
            self.assertEqual(first['gender_evidence'],'conflict')
            self.assertIsNone(cache.store(c,thin(d),time.time()))
            self.assertEqual(self.read(321)['gender_evidence'],'conflict')
    def test_result_dedupe_preserves_real_changes(self):
        d=card()
        with core.db() as c:
            cache.store(c,d,time.time(),True)
            c.execute('''insert into major_results(fixture,received,score,result,provider_status,periods,source)
                select fixture,received,score,result,provider_status,periods,source from major_results where fixture=321''')
            c.commit()
            self.assertEqual(len(jobs.results(c,321)),1)
            cache.store(c,dict(thin(d),note='Corrected result'),time.time())
            self.assertEqual(c.execute('select reason from major_watch where id=321').fetchone()[0],'Reconcile result')
            cache.store(c,d,time.time(),True)
            self.assertEqual([x['result'] for x in jobs.results(c,321)],['Test result','Corrected result','Test result'])
            self.assertEqual(c.execute('select count(*) from sm_publication').fetchone()[0],0)
    def test_legacy_result_recovery_one_job_no_backfill(self):
        d=card()
        now=time.time()
        with core.db() as c:
            c.execute("insert into major_fixtures values(321,?,'Completed','Regional',?,'{}',null)",(now-86400*19,now-900))
            live.setup(c)
            live.setup(c)
            self.assertEqual(c.execute('select count(*) from major_watch where due is not null').fetchone()[0],1)
            c.execute('update major_ctl set next_live=?,next_schedule=?',(now+60,now+600))
        self.fetch.return_value=d,dict(ms=2)
        self.assertTrue(live.tick())
        self.assertEqual(self.fetch.call_args.args[0],'fixtures/321')
        self.assertEqual(self.read(321)['result'],'Test result')
        with core.db() as c:
            live.setup(c)
            self.assertEqual(c.execute('select count(*) from major_watch where due is not null').fetchone()[0],0)
            self.assertEqual(c.execute('select count(*) from sm_publication').fetchone()[0],0)
    def test_restart_fresh_first_poll_and_cooldown(self):
        self.poll([])
        with core.db() as c:
            c.execute('update major_ctl set last_live=?,next_schedule=?,next_leagues=?',(time.time()-70,time.time()+3600,time.time()+3600))
        self.assertTrue(live.tick(startup=True))
        self.assertEqual(self.fetch.call_args.args[0],'livescores')
        with core.db() as c:
            c.execute('update major_ctl set last_live=?',(time.time()-70,))
            c.execute("insert into major_calls(started,retry,http) values(?,?,429)",(time.time(),time.time()+400))
        self.assertIsNone(live.tick(startup=True))
        self.assertEqual(self.fetch.call_count,2)
        with core.db() as c:
            feed=live.status(c)['feed']
            self.assertFalse(feed['quiet'])
            self.assertGreater(feed['next_attempt'],time.time()+390)
    def test_empty_stale_failed_and_paginated(self):
        self.poll([])
        with core.db() as c:
            data=live.status(c)
            self.assertTrue(data['feed']['quiet'])
            self.assertEqual(data['feed']['last_count'],0)
            with patch.object(time,'time',return_value=time.time()+241):
                stale=live.status(c)['feed']
                self.assertTrue(stale['stale'])
                self.assertFalse(stale['quiet'])
        a,b=[replay.recorded(k,35,self.start) for k in replay.GAMES[:2]]
        self.poll([a],2)
        with core.db() as c:
            z=live.status(c)['feed']
            self.assertTrue(z['in_progress'])
            self.assertFalse(z['quiet'])
        self.poll([b],2)
        with core.db() as c:
            z=live.status(c)['feed']
            self.assertEqual(z['last_count'],2)
            self.assertFalse(z['in_progress'])
            self.assertFalse(z['quiet'])
    def test_stale_live_cursor_restarts_first_page(self):
        self.poll([],2)
        with core.db() as c:c.execute("update major_pages set started=? where kind='live'",(time.time()-120,))
        self.poll([])
        self.assertEqual(self.fetch.call_args.args[2],1)
        self.assertEqual(http.pagination({'meta':{'pagination':{'links':{'next':'opaque'}}}},1),2)
        with self.assertRaises(ValueError):http.pagination({'meta':{'last_page':1}},2)

class Transport(unittest.TestCase):
    setUp=wire.Check.setUp
    send=wire.Check.send
    sign=wire.Check.sign
    setup_request=wire.Check.setup_request
    start=wire.Check.start
    def request(self,status,body):
        worker.NEXT_REQUEST.clear()
        self.mock.getresponse.return_value=Response(json.dumps(body).encode(),status)
        return live.tick()
    def test_auxiliary_success_cannot_mask_live_error(self):
        self.start()
        self.assertTrue(self.request(200,dict(data=[])))
        with core.db() as c:
            good=live.status(c)['feed']
            c.execute("update major_ctl set next_live=0")
        self.assertFalse(self.request(503,{}))
        self.assertTrue(self.request(200,dict(data=[])))
        with core.db() as c:
            report=live.status(c)
            self.assertEqual(report['status'],'Review feed')
            self.assertEqual(report['feed']['http'],503)
            self.assertEqual(report['feed']['error'],'Provider error')
            self.assertEqual(report['last_ok'],good['last_success'])
            self.assertFalse(report['feed']['quiet'])
            self.assertNotIn(wire.K,json.dumps(report))
            c.execute('update major_ctl set next_live=0')
        self.assertTrue(self.request(200,dict(data=[])))
        with core.db() as c:
            self.assertTrue(live.status(c)['feed']['quiet'])
    def test_malformed_collection_not_a_quiet_sweep(self):
        self.start()
        self.assertTrue(self.request(200,dict(data=[])))
        with core.db() as c:
            when=live.status(c)['last_ok']
            c.execute('update major_ctl set next_live=0')
        self.assertFalse(self.request(200,dict(data=[{'id':-5}])))
        with core.db() as c:
            feed=live.status(c)['feed']
            self.assertFalse(feed['quiet'])
            self.assertEqual(feed['error'],'All live fixtures rejected')
            self.assertEqual(feed['last_success'],when)
    def test_auxiliary_error_is_local(self):
        self.start()
        self.assertTrue(self.request(200,dict(data=[])))
        self.assertFalse(self.request(503,{}))
        with core.db() as c:
            feed=live.status(c)['feed']
            self.assertTrue(feed['quiet'])
            self.assertEqual(feed['http'],200)
            self.assertEqual(feed['aux_error'],'Provider error')
            self.assertEqual(feed['error'],'')

if __name__=='__main__':unittest.main()

