"""Trial only. No real network connections. Temporary profile and simulated HTTPS."""
import json,sqlite3,time,unittest
from contextlib import closing
from unittest.mock import patch
import test_radar19 as t, activation,radar19 as r,core,worker
from test_gemini_live import Response

class Pilot(unittest.TestCase):
    setUp=t.Timeline.setUp
    set_daily=t.Timeline.set_daily
    setup_request=t.Timeline.setup_request
    send=t.Timeline.send
    sign=t.Timeline.sign
    def pilot(self,code=200,**args):
        return self.setup_request(dict(action='radar19',op='trial',secret=self.sample,approved=True,
            included=True,limit=1000)|args,code).get('trial',{})
    def schedule(self,event='sr:match:921'):
        return dict(sport_events=[dict(id=event,status='live',tournament={'type':'odi','id':'sr:tournament:92'},
           coverage=dict(sport_event_property=dict(level='advanced')))])
    def fake(self,*obj):
        self.http.getresponse.side_effect=[Response(json.dumps(v).encode())for v in obj]
    def test_actual_request_paths_and_duplicate_block(self):
        p=t.payload();p['sport_event']['id']='sr:match:921'
        p['timeline'][1]['commentary'][0]['text']=self.sample
        self.fake(self.schedule(),p)
        self.set_daily(1)
        with core.db() as db:db.execute('insert into usage values(?,?,0,?)',(worker.day(),'other',time.time()))
        activation.credential(core.DATA,'sportradar',None)
        out=self.pilot()
        self.assertEqual(r.receipt24(r._pin(),time.time()),out)
        self.assertIsNone(r.receipt24('different',time.time()))
        self.assertIsNone(r.receipt24(r._pin(),time.time()+r.WINDOW+1))
        self.assertNotIn(self.sample,json.dumps(out))
        self.assertEqual(out['timeline']['counts']['edge'],1)
        self.assertEqual(out['schedule']['formats'],dict(odi=1))
        self.assertEqual(out['timeline']['delivery_events'],2)
        self.assertIsNotNone(out['timeline']['last_event_age_s'])
        self.assertEqual(out['attempts'],2)
        self.assertEqual(out['meter']['fixtures'],1)
        self.assertEqual(out['meter']['used'],2)
        self.assertEqual(out['meter']['attempts'],2)
        self.assertEqual(out['meter']['reserve'],50)
        self.assertFalse(out['timeline']['independent'])
        self.assertEqual(activation.key_state(core.DATA,'sportradar'),'Saved')
        self.assertEqual([x.args[1] for x in self.http.request.call_args_list],[
            '/cricket-t2/en/schedules/'+worker.day()+'/schedule.json','/cricket-t2/en/matches/sr:match:921/timeline.json'])
        with core.db()as db:
            self.assertEqual(worker.general_calls(db),1)
            self.assertEqual(db.execute("select calls from call_costs where service='sportradar'").fetchone()[0],2)
        worker.NEXT_REQUEST.clear()
        self.assertIn('stop',self.pilot(secret=''))
        self.assertEqual(self.http.request.call_count,2)
    def test_denial_inactive_uncapped_or_billable(self):
        self.pilot(400,limit=1001)
        self.pilot(400,limit=2)
        self.pilot(400,approved=False)
        self.pilot(400,included=False)
        self.pilot(400,plan='prepaid')
        self.pilot(400,match='sr:match:1')
        self.set_daily(0)
        self.assertIn('stop',self.pilot())
        self.set_daily(1)
        with core.db()as c:c.execute('update live_controls set paused=1')
        self.assertIn('stop',self.pilot())
        self.http.request.assert_not_called()
    def test_empty_day_and_no_forecast(self):
        self.fake({'sport_events':[]})
        out=self.pilot()
        self.assertNotIn('timeline',out)
        self.assertEqual(out['schedule']['fixtures'],0)
        self.assertEqual(out['meter']['fixtures'],0)
        self.assertFalse((core.DATA/r.CONFIG).exists())
    def test_namespace_strict(self):
        self.fake(self.schedule('sr:sport_event:991'),t.payload())
        x=self.pilot()
        self.assertEqual(self.http.request.call_args.args[1],'/cricket-t2/en/matches/sr:sport_event:991/timeline.json')
        self.assertNotIn('fields',x['timeline'])
        self.assertIn('identity',x['timeline']['reason'])
    def test_quota_rejection(self):
        self.http.getresponse.return_value=Response(b'{}',429,**{'x-amzn-errortype':'LimitExceededException'})
        r1=self.pilot()
        self.assertIn('quota exceeded',r1['schedule']['reason'])
        self.assertGreater(r1['meter']['wait_until']-time.time(),60000)
        self.assertNotIn('timeline',r1)
    def test_cross_key_rolling_caps(self):
        with closing(sqlite3.connect(r._path()))as db,db:
            r._tables(db)
            db.executemany('insert into radar_trial22 values(?,?)',[(time.time()-90000-i,'old')for i in range(6)])
        self.assertIn('stop',self.pilot(secret='replacement_fake_key'))
        self.http.request.assert_not_called()

