"""Synthetic timing, budget, calibration, drift and leakage exercises. No provider calls."""
import datetime as dt,time,unittest,json,tempfile,sqlite3,os
from unittest.mock import patch
from pathlib import Path
import test_condition_ledger as demo
import core,worker,condition_ledger,live_validation as lab,live_costs as costs,news_trial as models

class Prospective(unittest.TestCase):
    setUp=demo.LiveResearch.setUp
    send=demo.LiveResearch.send
    report=demo.LiveResearch.report
    def observed(self):
        now=self.t+4*86400
        with core.db() as c:
            return lab.compute(c,now,condition_ledger._policy(self.home,now))
    def test_exclude_late_revision_and_gap(self):
        self.report(6,wet_ball='yes')
        lab.publish(self.key)
        self.report(17,wet_ball='no')
        lab.publish(self.key)
        self.clock.return_value=self.t+25
        self.send(2)
        result=self.observed()
        self.assertEqual((result['eligible'],result['games'],result['recent'][0][2]),(1,1,2))
        self.assertEqual(result['recent'][0][3:6],[self.t+6,self.t+15,self.t+25])
        self.assertEqual(result['p95'],10)
        self.assertTrue(any(row[0]=='innings · simulation' for row in result['metrics']))
        with lab._guard:self.assertEqual(lab.dashboard({})['intake']['missed'],1)
        with core.db() as c:
            self.assertEqual(lab.permitted_positions(c,self.home,self.t+4*86400),{(self.key,0)})
            with self.assertRaises(sqlite3.IntegrityError):c.execute('update live_issues set available=0')
    def test_missing_clock_training_ineligible(self):
        self.clock.return_value=self.t+24;self.send(2,clock=False)
        result=self.observed()
        self.assertEqual(result['eligible'],0)
        self.assertGreaterEqual(result['excluded']['no_clock'],1)
        self.policy.unlink()
        self.assertEqual(self.observed()['games'],0)
    def test_unwitnessed_pre_event_revision(self):
        self.report(11,wet_ball='yes')
        self.clock.return_value=self.t+15
        lab.publish(self.key)
        self.clock.return_value=self.t+25;self.send(2)
        self.assertEqual(self.observed()['eligible'],0)
    def test_mismatched_clocks(self):
        self.clock.return_value=self.t+25
        self.send(2,skew=4)
        self.assertEqual(self.observed()['eligible'],0)
    def test_reject_a_retroactive_license(self):
        self.clock.return_value=self.t+17;self.send(1)
        self.clock.return_value=self.t+24;self.send(2)
        self.assertEqual(self.observed()['eligible'],2)
        self.config['rights_ref']='Replacement'
        self.policy.write_text(json.dumps(self.config))
        self.assertEqual(self.observed()['eligible'],0)

class Budget(unittest.TestCase):
    def setUp(self):
        self.temp=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',self.temp))
        core.init()
        self.t=dt.datetime(2026,1,31,18,29,tzinfo=dt.timezone.utc).timestamp()
        self.enterContext(patch('time.time',return_value=self.t))
        with core.db() as c:c.execute("update settings set value=100 where key='daily_requests'")
    def update(self,**q):
        with core.db() as c:costs.approve(c,dict(month='2026-01',**q),self.t)
    def test_alert_and_cutoff(self):
        self.update(cap=5000,alert=80,target=75,higher=False)
        self.update(key='gnews',committed=4000,actual=None,per_thousand=1000000)
        worker.reserve('gnews.io')
        with self.assertRaises(ValueError):worker.reserve('gnews.io')
        with core.db() as c:
            b=costs.screen(c,self.temp,self.t)
            self.assertEqual((b['level'],b['estimated'],b['reported']),('Stop',5000,0))
            self.assertEqual(worker.usage(c)['calls'],1)
            self.assertEqual(costs.month(self.t+60),'2026-02')
            new=costs.screen(c,self.temp,self.t+60)
            self.assertEqual(new['estimated'],0)
            self.assertEqual(new['previous'][0]['estimated'],5000)
            costs.reserve(c,self.temp,'gnews.io',self.t+60)
            self.assertEqual(costs.screen(c,self.temp,self.t+60)['estimated'],1000)
    def test_approval_and_double_counting(self):
        with self.assertRaises(ValueError):self.update(cap=10001,alert=80,target=50,higher=False)
        with self.assertRaises(ValueError):self.update(cap=9001,alert=80,target=50,higher=True)
        self.update(cap=9000,alert=80,target=50,higher=False)
        self.update(key='sportmonks',committed=7000,actual=8100,per_thousand=0)
        with core.db() as c:
            b=costs.screen(c,self.temp,self.t)
            self.assertEqual((b['estimated'],b['level']),(8100,'Alert'))
        (self.temp/'providers.json').write_text(json.dumps(dict(enabled=True,rights={'sportmonks':dict(free=False,total_inr=9000)})))
        with self.assertRaises(ValueError):worker.reserve('cricket.sportmonks.com')
        (self.temp/'providers.json').write_text(json.dumps(dict(enabled=True,rights={'sportmonks':dict(free=False,total_inr=8900)})))
        worker.reserve('cricket.sportmonks.com')
        (self.temp/'providers.json').unlink()
        with core.db() as c:self.assertEqual(costs.screen(c,self.temp,self.t)['estimated'],8900)
    def test_zero_pauses(self):
        self.update(cap=0,alert=90,target=500,higher=False)
        with self.assertRaises(ValueError):worker.reserve('api.open-meteo.com')
    def test_major_provision_and_limits20(self):
        self.update(key='sportmonks',committed=3625,actual=None,per_thousand=0)
        with core.db() as c:
            c.execute('update live_controls set cap=10000')
            costs.init(c)
            for t in (self.t,self.t+59,self.t+60,self.t+60*86400):
                v=costs.screen(c,self.temp,t)
                self.assertEqual((v['cap'],v['alert_inr'],v['fixed'],v['uncommitted']),(9000,7200,3625,4875))
            self.assertEqual(v['previous'][0]['estimated'],3625)
        self.update(key='sportmonks',committed=3625,actual=3198,per_thousand=0)
        with core.db() as c:
            self.assertEqual(costs.budget(c,self.temp,self.t)['estimated'],3198)
            self.assertEqual(costs.budget(c,self.temp,self.t+60)['estimated'],3625)
        self.update(key='other',committed=4002,actual=None,per_thousand=2000000)
        with core.db() as c:
            self.assertEqual(costs.budget(c,self.temp,self.t)['level'],'Alert')
            with self.assertRaises(ValueError):costs.reserve(c,self.temp,'cricsheet.org',self.t)
    def test_invoice_cannot_hide_new_costs20(self):
        e=dict(key='ai',committed=0,actual=499,per_thousand=1000)
        self.update(**e)
        with core.db() as c:
            costs.reserve(c,self.temp,'generativelanguage.googleapis.com',self.t)
        self.update(**e)
        with core.db() as c:
            self.assertEqual(costs.budget(c,self.temp,self.t)['gemini']['remaining'],0)
            with self.assertRaises(ValueError):costs.reserve(c,self.temp,'generativelanguage.googleapis.com',self.t)
            self.assertEqual(costs.budget(c,self.temp,self.t+60)['gemini']['remaining'],500)

def rows():
    data=[]
    for date in range(64):
        for i in range(16):
            flag=i%2
            data.append(dict(game='g'+str(date),day=str(date+100),cut=date*1000,settled=date*1000+900,
                  base={'wicket':.25,'runs':2.0},actual={'wicket':flag,'runs':flag+2},
                  facts=['bat_injured'] if flag else [],opinions=[]))
    return data

class Study(unittest.TestCase):
    def test_holdout_reuse_and_bad_candidate(self):
        data=rows()
        report,spec=models.run_trial(data,None,'')
        self.assertTrue(spec)
        self.assertEqual(report['split'],[35,13,16])
        self.assertTrue(all(v<0 for v in report['holdout']['facts']['upper']))
        self.assertIsNone(models.run_trial(data,None,report['consumed'])[1])
        for r in data[-16*16:]:r['actual']={'wicket':0,'runs':1}
        self.assertIsNone(models.run_trial(data,None,'')[1])
        self.assertIsNone(models.run_trial(data[:100],None,'')[1])
    def test_inference_and_rollback(self):
        temp=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',temp));core.init()
        report,spec=models.run_trial(rows(),None,'')
        now=time.time()
        with core.db() as c:
            models.append(c,now-5,'T20 · female','a','Shadow',report['consumed'],report,spec)
            v=dict(format='T20',gender='female')
            x=models.infer(c,v,{'wicket':.25,'runs':2},{'facts':['bat_injured']},'a',now)
            self.assertGreater(x['predictions']['facts']['wicket'],.25)
            self.assertIsNone(models.current(c,'T20 · female','b',now))
            self.assertIsNone(models.current(c,'T20 · female','a',now+30*86400))
        lab.control({'action':'rollbackStudy','confirm':True},{})
        with core.db() as c:
            c.execute('update live_controls set paused=0')
            self.assertIsNone(models.current(c,'T20 · female','a',now))
    def test_drift_known_inputs(self):
        s=lab.Summary()
        for k in range(20):s.days[str(100+k)]=[1,.01 if k<10 else .1,0.,0.]
        self.assertEqual(s.report()['drift']['state'],'Review deterioration')
