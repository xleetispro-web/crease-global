import unittest,sqlite3,time,json,math,copy
from contextlib import closing
from unittest.mock import patch
import radar27 as scheduler,radar19 as r,providers,phase27,engine_global,world
import test_radar22 as prior,test_radar19 as base

class Audit(unittest.TestCase):
    setUp=prior.Pilot.setUp
    set_daily=prior.Pilot.set_daily
    setup_request=prior.Pilot.setup_request
    send=prior.Pilot.send
    sign=prior.Pilot.sign
    fake=prior.Pilot.fake
    schedule=prior.Pilot.schedule
    def test_account_cycle(self):
        self.assertIsNone(scheduler.tick())
        self.set_daily(10)
        q=dict(action='radar19',op='enable27',limit=1000,remaining=998,period=30,expires=base.iso(86400*29),included=True)
        self.setup_request(q|dict(included=False),400)
        a=self.setup_request(q)['radar']['allowance27']
        self.assertEqual(a['available'],998)
        self.assertEqual(a['sampleRoom'],898)
        self.http.request.assert_not_called()
        p=base.payload();p['sport_event']['id']='sr:match:921'
        self.fake(self.schedule(),p)
        self.assertTrue(scheduler.tick()['sampled'])
        self.assertEqual(self.http.request.call_count,2)
        self.assertIsNone(scheduler.tick())
        detail=self.setup_request(dict(action='radar19',op='status'))['radar']
        self.assertTrue(detail['last_trial']['automatic'])
        self.assertEqual(detail['allowance27']['day'],2)
        with closing(sqlite3.connect(r._path())) as db:
            self.assertIsNone(r._schedule(self.schedule(),time.time(),scheduler.unseen(db,time.time()))[1])
        off=self.setup_request(dict(action='radar19',op='stop27'))['radar']
        self.assertIsNone(off['allowance27'])
        self.assertIsNone(scheduler.tick())
    def test_cap(self):
        now=time.time()
        with closing(sqlite3.connect(':memory:')) as db:
            r._tables(db)
            a=dict(at=now-1000,expiry=now+86400,limit=1000,remaining=1000,period=1)
            self.assertEqual(scheduler.caps(db,a,now)['available'],500)
            db.executemany("insert into attempts values('a',?)",[(now-i-1,) for i in range(499)])
            self.assertEqual(scheduler.caps(db,a,now)['available'],1)
            db.execute("insert into scheduled values('sportradar',?)",(now-1,))
            self.assertEqual(scheduler.caps(db,a,now)['available'],0)
            self.assertRaises(ValueError,providers.quota,db,dict(rights={'sportradar':dict(max_calls=1000)}),'sportradar',now)
            self.assertRaises(ValueError,scheduler.caps,db,a,a['expiry'])
class Study(unittest.TestCase):
    def test_clock_labels(self):
        import pair27
        row=dict(shot=None,contact='good',variation=None,px=3,py=6,event=101,updated=98)
        summary=pair27.summarize([row,row|dict(updated=106)])
        self.assertEqual(summary['negative'],1)
        self.assertEqual(summary['median_update_difference'],1)
        self.assertEqual(summary['missing']['shot'],2)
        self.assertFalse(summary['independent'])
    def test_locked(self):
        self.assertRaises(ValueError,phase27.fit,[('2025-01-01',)])
        art,sha=phase27.artifact()
        self.assertEqual(sum(x['status']=='Shadow eligible' for x in art['groups'].values()),1)
        self.assertTrue(all(math.isclose(sum(x['weights']),1) for x in art['groups'].values() if 'weights' in x))
    def test_replay(self):
        import review17
        m=world.replay('1512842',1);b=m.pop('balls')[:106]
        trace={}
        res,probe=review17.run(m,b,False,trace)
        self.assertTrue(res)
        doc=review17.build(m,b,*res,trace,probe)
        copy0=copy.deepcopy(doc)
        result=phase27.shadow(doc)
        self.assertEqual(result['weight'],0)
        self.assertEqual(doc,copy0)
        self.assertEqual(result['status'],'Research only')
        self.assertAlmostEqual(result['reference'],res[0]['probs']['wicket'])
        self.assertEqual(phase27.shadow(doc|dict(review_status='BLOCKED'))['status'],'Withheld')
        print('Real replay',result['group'],result['wicket'],result['reference'],doc['review_status'],doc['review_ms'])
