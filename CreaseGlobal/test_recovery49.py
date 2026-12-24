"""IPL replay with shifted clock, temporary profiles. No live service or private data."""
import json,time,unittest
from unittest.mock import patch
import core,channels44,collector34,major_live as live,major_schedule
import test_collector34 as base,test_major_schedule as cases
from test_gemini_live import Response

class Resume(unittest.TestCase):
    setUp=base.Collector.setUp
    def test_vendor_cooldown_survives_local_reset(self):
        import http.client
        reset=(int(time.time()//86400)+1)*86400
        clock=self.enterContext(patch.object(time,'time',return_value=reset-20))
        collector34.save('sportmonks',base.SYNTHETIC,1200,'major')
        sent=self.enterContext(patch.object(http.client.HTTPConnection,'request'))
        receive=self.enterContext(patch.object(http.client.HTTPConnection,'getresponse'))
        denied=Response(b'{}',**{'Retry-After':'180','X-RateLimit-Reset':'300','X-RateLimit-Remaining':'0'})
        denied.status=429
        receive.return_value=denied
        self.assertFalse(live.tick())
        clock.return_value=reset+5
        self.assertFalse(live.tick())
        snap=collector34.summary('sportmonks')
        self.assertEqual(snap['remaining'],1200)
        self.assertEqual(snap['detail']['header_retry'],reset+160)
        self.assertEqual(snap['detail']['vendor'][1],reset+280)
        self.assertGreaterEqual(snap['detail']['earliest'],reset+280)
        self.assertEqual(sent.call_count,1)
        clock.return_value=reset+281
        receive.return_value=Response(b'{"data":[]}')
        self.assertTrue(live.tick())
        self.assertEqual(sent.call_count,2)
        self.assertEqual(collector34.summary('sportmonks')['detail']['pages_today'][:3],[1,1,1])

    def test_clock(self):
        import worker,major_http
        reset=(int(time.time()//86400)+1)*86400
        clock=self.enterContext(patch.object(time,'time',return_value=reset-130))
        collector34.save('sportmonks',base.SYNTHETIC,1200,'major')
        import http.client
        sent=self.enterContext(patch.object(http.client.HTTPConnection,'request'))
        receive=self.enterContext(patch.object(http.client.HTTPConnection,'getresponse'))
        def page(n):
            game=cases.recorded(cases.GAMES[0],n,reset-130-1471)
            for i,b in enumerate(game['balls'][40:]):
                b['updated_at']=cases.iso(reset-10+2*i)
            receive.return_value=Response(json.dumps({'data':[game]}).encode(),**{'X-RateLimit-Remaining':'159','X-RateLimit-Reset':'1000'})
        page(40)
        self.assertTrue(live.tick())
        def forecast():
            with core.db() as c:
                return live.status(c,fixture=cases.GAMES[0])['detail']['research']['forecast']
        first=forecast()
        self.assertTrue(first)
        import guest44
        access=dict(online=True,guests=True,maintenance=False,fixtures=True,scores=True,
            forecasts=True,history=False,until=reset+600,sources34=['sportmonks'])
        def see(p):
            env={'crease.site':p,'PATH_INFO':'/guest/feed/'+str(cases.GAMES[0]),'QUERY_STRING':''}
            status,body=guest44.page(env,lambda *a:a)
            self.assertEqual(status,'200 OK')
            return body['match']
        clock.return_value+=1
        one=see(access)['forecast']
        self.assertNotIn('forecast',see(dict(access,forecasts=False)))
        self.assertTrue(see(dict(access,forecasts=False))['periods'])
        name=collector34.name_for('sportmonks')
        from contextlib import closing
        with closing(channels44.ledger()) as cx,cx:
            cx.execute("update meter set runs=1200 where name=?",(name,))
        clock.return_value=reset-1
        page(43)
        self.assertFalse(live.tick())
        self.assertFalse(forecast())
        self.assertNotIn('forecast',see(access))
        snap=collector34.summary('sportmonks')
        self.assertEqual((snap['remaining'],snap['reset'],snap['detail']['vendor'][0]),(0,reset,159))
        self.assertEqual(sent.call_count,1)
        clock.return_value=reset+2
        self.assertTrue(live.tick())
        second=forecast()
        self.assertTrue(second)
        clock.return_value+=1
        with patch.object(major_http,'fetch',side_effect=AssertionError('customer called Sportmonks')):
            customers=[see(access)['forecast'] for _ in range(500)]
        after=customers[0]
        self.assertEqual(len({x['id'] for x in customers}),1)
        self.assertNotEqual(after['id'],one['id'])
        self.assertGreater(after['published'],one['expires'])
        self.assertGreater(after['expires'],after['published'])
        self.assertEqual(sent.call_count,2)
        print('Replay public forecast for 500 reads, zero upstream reads from visitors',
            [{k:r[k] for k in ('id','published','expires','wicket')} for r in (one,after)])
        self.assertNotEqual(first,second)
        self.assertEqual(collector34.snapshot('sportmonks',time.time())['used'],1)
        audit=collector34.summary('sportmonks')['detail']['recovery']
        self.assertEqual((audit['used'],audit['reset'],audit['sweep'],audit.get('issued')),(1200,reset,reset+2,after['published']))
        with core.db() as c:
            raw=c.execute("select detail from major_fixtures where id=?",(cases.GAMES[0],)).fetchone()[0]
            self.assertEqual(len(json.loads(raw)['events']),43)
            self.assertEqual(c.execute('select count(*) from sm_publication').fetchone()[0],2)

    def test_window_union(self):
        start=int(time.time()//86400)*86400
        state=dict(remaining=1200,reset=start+86400,detail=dict(windows={},gap=1))
        with core.db() as c:
            def plan(n=1):return major_schedule.calendar_plan(c,state,start,n)
            no_calendar=plan()
            for fid in range(2):
                c.execute('insert into major_fixtures values(?,?,?,?,?,?,NULL)',(fid,start+3600,'Upcoming','T20',start,json.dumps(dict(format='T20'))))
                self.assertEqual(plan()[3],14700)
            self.assertLess(plan()[0],no_calendar[0])
            self.assertGreater(plan(2)[0],plan()[0])
            print('Replay, 1200/day, uniform / calendar live and quiet / two pages:',no_calendar,plan(),plan(2))
