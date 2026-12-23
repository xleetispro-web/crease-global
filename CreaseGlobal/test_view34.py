"""Disposable, offline guest publication acceptance. No installed profile, API, or private ledger."""
import json,os,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
import core,guest44,major_research as study,major_http,test_major_research as samples

class Guest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE='1'))
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('offline')))
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',root))
        self.enterContext(patch.object(major_http,'pin',return_value='offline'))
        self.enterContext(patch.object(major_http,'STOP',samples.START+86400))
        self.clock=self.enterContext(patch('time.time',return_value=samples.START+300))
        self.enterContext(patch('public20.beta',side_effect=AssertionError('no member path')))
        self.enterContext(patch('major_http.fetch',side_effect=AssertionError('no upstream')))
        self.p=dict(online=True,guests=True,fixtures=True,scores=True,forecasts=True,history=True,
                    until=samples.START+5000,maintenance=False,sources34=['sportmonks'])
        with core.db() as c:
            major_http.init(c)
            study.init(c)
            c.execute("insert into major_ctl values (1,'offline',?,1,null,'',0,0,0,?,'Major scoped')",
                      (self.p['until'],time.time()))
    def show(self,path='/guest/feed/111',code='200 OK',query='',**rights):
        env={'crease.site':self.p|rights,'PATH_INFO':path,'QUERY_STRING':query}
        result=guest44.page(env,lambda *a:a)
        self.assertEqual(code,result[0])
        return result[1]
    def store(self,n=8,publish=True,**fields):
        f=samples.fixture(n,now=time.time(),**fields)
        f.update(legal=n,periods=[dict(innings=f['innings'],team=f['batting_team'],runs=n,wickets=0,overs=f'{n//6}.{n%6}')])
        f.update(private_notes='confidential',other=['sensitive'],provider_token='hidden')
        with core.db() as c:
            c.execute('insert or replace into major_fixtures values (?,?,?,?,?,?,?)',
                      (f['id'],f['start'],f['status'],f['league'],time.time(),json.dumps(f),json.dumps(f)))
            if publish:
                study.observe(c,f,time.time())
                c.commit()
                self.clock.return_value+=.1
                self.assertTrue(study.publish(c,f['id']))
        return f
    def test_live_models_and_exact_prefix(self):
        f=self.store()
        data=self.show()['match']
        self.assertEqual(len(data['deliveries']),8)
        x=data['forecast']
        self.assertAlmostEqual(sum(x['runs'].values()),1)
        self.assertEqual(set(x['runs']),{'0','1','2','3','4','6','other'})
        self.assertTrue(0<x['wicket']<1)
        self.assertEqual(x['attempt'],9)
        self.assertAlmostEqual(x['over']['total'],2+x['over']['runs'])
        self.assertEqual(x['window']['balls'],30)
        self.assertLess(x['inningsTotal']['low'],x['inningsTotal']['runs'])
        self.assertAlmostEqual(sum(x['win'][k] for k in ('win1','win2','tie')),1)
        self.assertLessEqual(x['generated'],x['published'])
        raw=json.dumps(data)
        for secret in ('sensitive','confidential','hidden','proof','evidence','source_id','provider_token','registry'):
            self.assertNotIn(secret,raw)
        for flags in [dict(forecasts=False),dict(scores=False)]:
            self.assertNotIn('forecast',self.show(**flags)['match'])
        self.assertNotIn('periods',self.show(scores=False)['match'])
        self.assertNotIn('deliveries',self.show(scores=False)['match'])
        self.clock.return_value+=.2
        self.store(9,False)
        self.assertNotIn('forecast',self.show()['match'])
        self.store(9)
        self.assertEqual(self.show()['match']['forecast']['attempt'],10)
        self.clock.return_value+=91
        self.assertNotIn('forecast',self.show()['match'])
        self.assertIn('Feed delayed',self.show()['match']['reason'])
    def test_short_window_and_chase(self):
        self.store(99)
        x=self.show()['match']['forecast']
        self.assertEqual(x['window']['balls'],21)
        self.assertAlmostEqual(x['window']['runs'],x['inningsTotal']['runs']-99)
        self.store(37,id=112,innings=2,target=155)
        y=self.show('/guest/feed/112')['match']['forecast']
        self.assertEqual(y['win']['chaser'],'India')
        self.assertTrue(0<y['win']['reach']<1)
        self.assertNotIn('tie',y['win'])
    def test_phases_and_grants(self):
        self.store(0,False,status='Upcoming',start=time.time()+2000)
        self.assertIn(b'/view34.js',self.show('/'))
        self.assertNotIn(b'/account',self.show('/'))
        self.assertNotIn('forecast',self.show()['match'])
        self.assertTrue(self.show(fixtures=False)['unavailable'])
        self.show(sources34=[],code='404 Not Found')
        self.show(guests=False,code='503 Service Unavailable')
        self.show(until=time.time(),code='503 Service Unavailable')
        self.show('/admin',code='404 Not Found')
        self.show('/guest/feed',query='token=123',code='400 Bad Request')
        self.store()
        self.assertIn('forecast',self.show()['match'])
        self.clock.return_value+=.2
        self.store(8,False,changed=True)
        self.assertNotIn('forecast',self.show()['match'])
        self.clock.return_value+=.2
        self.store(8,False,provider_status='Rain')
        self.assertNotIn('forecast',self.show()['match'])
        self.clock.return_value+=.2
        self.store(8,False,revised=True,rpc_target=105,innings=2)
        self.assertEqual(self.show()['match']['equation']['target'],105)
        self.assertNotIn('forecast',self.show()['match'])
        self.clock.return_value+=.2
        self.store(8,False,status='Completed',result='Final')
        self.assertEqual(self.show()['match']['result'],'Final')
        self.assertNotIn('forecast',self.show()['match'])
        self.show(history=False,code='404 Not Found')
    def test_schedule_scope_filter_and_pagination(self):
        for k in range(13):
            self.store(0,False,status='Upcoming',start=time.time()+500+k,id=100+k)
        row=dict(name='A vs B',provider_id='sr:match:123',start=time.time()+600,venue='Ground',
                 format='ODI',gender='female',competition='League',source='Sportradar',synced_at=time.time())
        with patch('discovery.read',return_value=[row,row.copy()]):
            rows=self.show('/guest/feed',query='Upcoming=2&team=india&format=T20')['sections']['Upcoming']
            self.assertEqual((rows['count'],rows['pages'],len(rows['items'])),(13,2,1))
            self.assertEqual(self.show('/guest/feed')['sections']['Upcoming']['count'],13)
            extra=dict(sources34=['sportmonks','sportradar'])
            new=self.show('/guest/feed',query='format=ODI',**extra)['sections']['Upcoming']
            self.assertEqual(new['count'],1)
            key=new['items'][0]['id']
            self.assertNotIn('sr:match',key)
            self.assertEqual(self.show('/guest/feed/'+key,**extra)['match']['title'],'A vs B')
            self.show('/guest/feed/'+key,code='404 Not Found')

    def test_no_grant_and_missing_coverage(self):
        self.assertIn(b'Match centre',self.show('/',fixtures=False))
        self.assertTrue(self.show('/guest/feed',fixtures=False)['unavailable'])
        self.store(0,False)
        item=self.show()['match']
        self.assertIn('Ball-by-ball',item['reason'])
        self.assertNotIn('forecast',item)
        self.clock.return_value+=1
        self.store(7,False,format='Test')
        self.assertIn('format',self.show()['match']['reason'])
        self.assertNotIn('forecast',self.show()['match'])
    def test_wide_does_not_consume_legal_delivery(self):
        f=samples.fixture(8)
        f['events'][-1].update(legal=False,bat=0,extras=1,wide=1)
        with core.db() as c:
            study.observe(c,f,time.time())
            c.commit()
            self.clock.return_value+=.1
            self.assertTrue(study.publish(c,f['id']))
            c.commit()
            x=guest44.forecast34.publication(c,f,time.time())
        self.assertEqual((x['attempt'],x['legal'],x['over']['balls'],x['window']['balls']),(9,7,5,30))
