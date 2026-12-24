"""Offline application checks. No live permissions, upstream requests or chargeable services."""
import os,unittest,json,time,tempfile,sqlite3
from pathlib import Path
from unittest.mock import patch
import core,live_costs,major_http,major_match,guest44,chase48,receipt48
import test_view34,test_relay38

class Launch(unittest.TestCase):
    def test_primary_without_secondary_and_revised_retraction(self):
        g=test_view34.Guest();self.addCleanup(g.doCleanups);g.setUp()
        f=g.store()
        self.assertIn('forecast',g.show()['match'])
        self.assertIn('periods',g.show(forecasts=False)['match'])
        f.update(revised=True,rpc_target=131,rpc_overs=16,innings=2,provider_status='2nd Innings',events=[],
                 periods=[dict(innings=2,team='Batting',runs=98,wickets=4,overs='11.2')])
        with core.db() as c:
            c.execute('update major_fixtures set summary=?, detail=? where id=?',(json.dumps(f),json.dumps(f),f['id']))
            c.commit()
        m=g.show()['match']
        self.assertNotIn('forecast',m)
        self.assertEqual(m['equation']['required'],33)
        self.assertEqual(m['equation']['remaining'],28)
        self.assertAlmostEqual(m['equation']['rate'],33*6/28)
        self.assertNotIn('5',m['equation']['windows'])
        rev=m['equation']['revision']
        f['rpc_target']=141
        with core.db() as c:
            c.execute('update major_fixtures set summary=?, detail=? where id=?',(json.dumps(f),json.dumps(f),f['id']))
            c.commit()
        self.assertNotEqual(g.show()['match']['equation']['revision'],rev)
        self.assertEqual(g.show()['match']['equation']['required'],43)
    def test_decisions_and_corrected_no_ball(self):
        row=dict(format='T20',innings=2,rpc_target=44,rpc_overs=5,provider_status='2nd innings',
                 status='Live',periods=[dict(innings=2,overs='0.1',runs=2,wickets=0)])
        attempt=dict(runs=1,legal=True)
        row['events']=[attempt,dict(attempt,legal=False,noball=True)]
        self.assertEqual(chase48.read(row)['remaining'],29)
        self.assertIn('rate',chase48.read(row))
        self.assertNotIn('rate',chase48.read(dict(row,events=[attempt,attempt])))
        self.assertIsNone(chase48.read(dict(row,super_over=True)))
        for patch_ in [dict(changed=True),dict(gaps=1),dict(status='Completed'),dict(rpc_overs=21),
                      dict(rpc_target=None),dict(rpc_overs=None),dict(rpc_overs='3.6'),
                      dict(provider_status='Rain Delay'),dict(provider_status='abandoned')]:
            self.assertNotIn('rate',chase48.read(dict(row,**patch_)))
        self.assertEqual(guest44._display_phase(dict(provider_status='postp.')),'Postponed')
        r=iter([(1,False,False),(0,True,False)])
        self.assertEqual(chase48.simulate(2,1,5,6,lambda *a:next(r),1),([1],0,1))
    def test_customer_witness_and_replay_fanout(self):
        import watch46,concurrent.futures
        g=test_view34.Guest();self.addCleanup(g.doCleanups);g.setUp()
        g.store()
        class Edge:
            sock=True
            status=200
            def request(self,method,path,headers):self.path=path
            def getresponse(self):return self
            def read(self,n):return json.dumps(g.show(self.path)).encode()
        before=g.show()
        trace=watch46.witness(Edge(),dict(items=[dict(id='111',status='Live')]))
        self.assertEqual(trace['stage'],'Customer response observed')
        self.assertEqual(trace['trace'],before['match']['forecast']['trace'])
        self.assertNotIn('match',trace)
        self.assertEqual(watch46.witness(Edge(),dict(items=[dict(id='wbad',status='Live')]))['stage'],'No provider row')
        g.store(9)
        def read(_):
            x=g.show()['match']['forecast']
            return x['trace'],x['attempt']
        with patch.object(guest44,'_detail',wraps=guest44._detail) as detail:
            with concurrent.futures.ThreadPoolExecutor(8,thread_name_prefix='waitress') as pool:
                values=set(pool.map(read,range(100)))
            self.assertEqual(detail.call_count,1)
        self.assertEqual(len(values),1)
        digest,attempt=values.pop()
        self.assertEqual(attempt,10)
        self.assertNotEqual(trace['trace'],digest)
    def test_legacy_budget_never_silently_raised(self):
        c=sqlite3.connect(':memory:');self.addCleanup(c.close)
        c.execute('create table limits43(id,ceiling,gemini)')
        c.execute('insert into limits43 values(1,20000,800)')
        self.assertEqual(live_costs.limits(c),(9000,500))
        self.assertEqual(live_costs.saved_limits(c),(20000,800))
        c.execute('update limits43 set ceiling=3000,gemini=100')
        self.assertEqual(live_costs.limits(c),(3000,100))
    def test_private_term_requires_current_credential_and_term(self):
        c=sqlite3.connect(':memory:');self.addCleanup(c.close)
        major_http.init(c)
        c.execute("insert into major_ctl(k,pin,until,enabled) values(1,'key',?,0)",(major_http.STOP,))
        import datetime
        end=datetime.datetime.now(live_costs.IST)+datetime.timedelta(days=28)
        q=dict(previous=major_http.STOP,expiry=end.isoformat(timespec='minutes')[:16],reference='Trial fixture',verified=True)
        with patch.object(major_http,'pin',return_value='key'):
            for other in [dict(verified=False),dict(previous=1),dict(expiry='2020-01-01T00:00'),dict(expiry='2099-12-01T12:12')]:
                with self.assertRaises(major_http.activation.Problem):major_http.record_term(c,dict(q,**other))
            major_http.record_term(c,q)
            self.assertEqual(major_http.deadline(c=c),end.replace(second=0,microsecond=0).timestamp())
            self.assertEqual(c.execute('select enabled from major_ctl').fetchone()[0],0)
            with self.assertRaises(major_http.activation.Problem):major_http.record_term(c,q)
        with patch.object(major_http,'pin',return_value='different'):
            self.assertEqual(major_http.deadline(c=c),0)
    def test_signed_status_roundtrip_no_training_credit(self):
        t=test_relay38.Handoff();self.addCleanup(t.doCleanups);t.setUp()
        now=int(time.time())
        values=dict.fromkeys(receipt48.KEYS,0)
        values.update(wm48=now,w1_processed=673,w1_state=1,w1_new=673,w1_last_ok=now,w15_state=3)
        with patch.object(receipt48,'counters',return_value=values):
            t.poll(False);t.poll()
        import relay38
        peer=relay38.report()['peer']
        got=receipt48.projection(peer,time.time())
        self.assertEqual(got['workers'][0]['processed'],673)
        self.assertEqual(got['workers'][0]['training'],0)
        self.assertIn('permitted',got['workers'][14]['missing'])
        self.assertFalse(receipt48.projection(dict(peer,role='Server'),time.time()))
        self.assertFalse(receipt48.projection(dict(peer,w1_processed=-2),time.time()))
        self.assertTrue(receipt48.projection(peer,now+3600)['master']['stale'])
