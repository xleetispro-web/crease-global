"""Synthetic mechanics tests in fresh databases only. Never furnish these examples to a real evaluator."""
import json,math,sqlite3,tempfile,unittest
from pathlib import Path
import reward42 as rw

class Rewards(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.c=self.open()
        self.now=1765000000
    def open(self):
        c=sqlite3.connect(self.root/'isolated.db')
        c.row_factory=sqlite3.Row
        self.addCleanup(c.close)
        return c
    def item(self,j,workers=(1,),scenario='win',task='wicket',**kwargs):
        def metrics(n):
            doc=dict(calibration=.05*n,ms=20*n)
            if task in ('wicket','match','next-ball'):doc.update(brier=.12*n,loss=.21*n)
            else:doc['mae']=.8*n
            return doc
        base=metrics(2);test=metrics(1 if scenario=='win'else 3 if scenario=='loss'else 2)
        end=self.now-(j+10)*2
        record=dict(workers=list(workers),match='synthetic-'+str(self.now)+'-'+str(j),task=task,
                version='demo-x',strategy='paired test',source='live',independent=True,integrity=True,
                authorized=True,stable=True,paired=True,complete=True,issued=end-1,outcome=end,
                verified=end+1,n=15 if task not in ('match','innings') else 1,base=base,test=test,
                useful=1,examined=1,successful=20,attempts=20)
        if len(workers)>1:record['alone']={str(i):metrics(1.5)for i in workers}
        return record|kwargs
    def batch(self,workers=(1,),count=24,**kw):
        for i in range(count):self.assertTrue(rw.record(self.c,self.item(i,workers,**kw)))
    def review(self,enabled=True):return rw.review(self.c,self.now,adaptive=enabled)
    def test_unavailable_empty_database(self):
        empty=rw.snapshot(self.c,self.now)
        self.assertEqual(set(empty),set(range(1,19)))
        self.assertTrue(all(x['score']is x['level']is None and x['allocation']==1 for x in empty.values()))
        self.assertEqual(self.review(),empty)
        self.assertEqual(rw.reset(self.c,self.now),empty)
        json.dumps(empty,allow_nan=False)
        self.batch(count=23)
        self.assertIsNone(self.review()[1]['score'])
        future=self.item(23,verified=self.now+1)
        self.assertTrue(rw.record(self.c,future))
        self.assertIsNone(self.review()[1]['level'])
        self.now+=2
        d=self.review()[1]
        self.assertEqual((d['level'],d['score'],d['history'][0]['matches']),(1,100,24))
    def test_admission_and_replay(self):
        a=self.item(2)
        for b in [dict(source='historical'),dict(source='replay'),dict(source='lab'),dict(paired=False),
                dict(independent=False),dict(authorized=False),dict(integrity=False),dict(complete=False),
                dict(independent=1),dict(verified=True),dict(issued=a['outcome']),dict(n=0),dict(workers=[0]),
                dict(workers=[1,1]),dict(workers=[1,2]),dict(version=''),dict(examined=0),dict(successful=80),
                dict(cost_saving=55),dict(test=dict(a['test'],ms=float('nan'))),
                dict(base=dict(a['base'],brier=3)),dict(score=100),dict(test=dict(mae=1,ms=1,calibration=.05))]:
            self.assertRaises(ValueError,rw.record,self.c,a|b)
        self.assertTrue(rw.record(self.c,a))
        self.assertFalse(rw.record(self.c,a))
        self.assertRaises(ValueError,rw.record,self.c,a|dict(version='later'))
        self.assertRaises(ValueError,rw.record,self.c,self.item(2,(1,2)))
        self.assertIsNone(self.review()[1]['score'])
        with self.assertRaises(sqlite3.IntegrityError):self.c.execute("update r42_evidence set body='{}'")
        with self.assertRaises(sqlite3.IntegrityError):self.c.execute("delete from r42_evidence")
    def test_exact_formula_and_reset(self):
        for i in range(24):
            x=self.item(i,useful=1,examined=2)
            x['test']['calibration']=x['base']['calibration']
            rw.record(self.c,x)
        report=self.review()
        w=report[1]
        self.assertEqual(w['score'],85)
        self.assertEqual(w['points'],85)
        self.assertEqual(w['history'][0]['parts'],dict(accuracy=100,calibration=50,speed=100,
                                                      intelligence=50,reliability=100))
        self.assertEqual((w['allocation'],w['expires']),(2,self.now+rw.PERIOD))
        self.assertEqual(self.review(),report)
        self.c.commit();self.c=self.open()
        self.assertEqual(self.review(),report)
        self.assertEqual(rw.snapshot(self.c,self.now+rw.PERIOD)[1]['allocation'],1)
        before=w['history']
        cleared=rw.reset(self.c,self.now)[1]
        self.assertEqual(cleared['allocation'],1)
        self.assertEqual(cleared['history'],before)
        self.assertEqual(self.review()[1],cleared)
        self.now+=rw.PERIOD
        self.batch()
        d=self.review(False)[1]
        self.assertEqual((d['allocation'],d['level'],d['previous'],d['trend']),(1,2,85,'up'))
    def test_sustained_promotion_and_demotions(self):
        for rank in (1,2,2,3,3,4,4,5):
            self.batch()
            d=self.review()[1]
            self.assertEqual(d['level'],rank)
            self.assertTrue(d['allocation']<=3)
            self.assertEqual(d['allocation'],3 if rank>=4 else 2)
            self.now+=rw.COOLDOWN
        self.assertEqual(d['level'],5)
        self.now+=365*rw.DAY
        unchanged=self.review()[1]
        self.assertEqual(unchanged['level'],5)
        self.assertEqual(unchanged['score'],d['score'])
        self.assertEqual(unchanged['points'],d['points'])
        self.assertEqual(unchanged['allocation'],1)
        self.batch(scenario='loss')
        self.assertEqual(self.review()[1]['level'],5)
        self.now+=rw.PERIOD
        self.batch(scenario='loss')
        weaker=self.review()[1]
        self.assertEqual(weaker['level'],4)
        self.assertTrue(weaker['history'][0]['demoted'])
        self.assertEqual(weaker['points'],d['points'])
    def test_cooldown_and_independence(self):
        for day,level in ((0,1),(3,2),(6,2),(9,2),(12,3)):
            self.now=1765000000+day*rw.DAY
            self.batch()
            d=self.review()[1]
            self.assertEqual(d['level'],level)
            self.assertLess(d['history'][0]['p'],d['history'][0]['alpha'])
        self.batch((4,),strategy='other')
        self.assertEqual(self.review()[4]['level'],1)
        self.now+=rw.PERIOD
        self.batch((4,),strategy='different')
        self.assertEqual(self.review()[4]['level'],1)
    def test_weak_evidence_and_stability(self):
        for i in range(24):
            rw.record(self.c,self.item(i,scenario='win'if i<17 else 'loss'))
        self.batch((2,),stable=False)
        self.batch((3,),n=1)
        self.batch((4,),successful=15)
        self.batch((5,),scenario='tie')
        for i in range(24):
            x=self.item(i,(6,))
            x['test']['loss']=x['base']['loss']+.02
            rw.record(self.c,x)
        report=self.review()
        self.assertGreater(report[1]['score'],60)
        for i in range(1,7):
            self.assertEqual(report[i]['points'],0)
            self.assertEqual(report[i]['allocation'],1)
        self.assertIsNone(report[3]['score'])
        self.assertAlmostEqual(rw.tail(17,24),sum(math.comb(24,k)for k in range(17,25))/2**24)
    def test_direct_collaboration(self):
        self.batch((9,8,7))
        for n in range(24):
            r=self.item(n,(6,5))
            r['alone']['5']=dict(r['test'])
            rw.record(self.c,r)
        d=self.review()
        self.assertEqual(d[8]['history'][0]['workers'],[7,8,9])
        self.assertAlmostEqual(sum(d[i]['points']for i in (7,8,9)),100,places=5)
        self.assertEqual(d[6]['points'],0)
        self.assertEqual(d[5]['points'],0)
        self.assertTrue(all(d[k]['allocation']==1 for k in range(10,19)))
    def test_tasks_expiry_and_bonus_ceiling(self):
        for i,task in enumerate(rw.MIN_ROWS,1):self.batch((i,),task=task)
        d=self.review()
        self.assertEqual(list(sorted(a['history'][0]['task']for a in d.values()if a['history'])),sorted(rw.MIN_ROWS))
        self.assertEqual(d[6]['history'][0]['primary'],'mae')
        self.assertGreater(d[1]['history'][0]['alpha'],d[6]['history'][0]['alpha'])
        self.assertEqual(len(d),18)
        self.now+=rw.DAY
        self.batch((1,))
        self.assertEqual(self.review()[1]['points'],100)
        self.now+=rw.PERIOD
        self.assertEqual(self.review()[1]['points'],200)
        self.batch((18,))
        self.now+=rw.DAY*60
        self.assertEqual(self.review()[18]['points'],0)
    def test_weak_worker_diagnostic_and_expiry(self):
        self.batch((12,),scenario='loss')
        self.batch((13,),scenario='loss',stable=False)
        state=self.review()
        self.assertEqual(state[12]['allocation'],2)
        self.assertEqual(state[12]['points'],0)
        self.assertEqual(state[13]['allocation'],1)
        self.assertTrue(all(1<=x['allocation']<=3 for x in state.values()))
        self.now+=rw.PERIOD
        self.batch((12,),scenario='loss')
        self.assertEqual(self.review()[12]['allocation'],1)
        self.assertEqual(rw.snapshot(None,self.now)[1]['score'],None)
    def test_separated_scopes_and_low_magnitude_wins(self):
        for i in range(24):
            a=self.item(i)
            # Tiny but directionally consistent gains do not win points.
            a['test']['brier']=a['base']['brier']*.995
            rw.record(self.c,a)
            rw.record(self.c,self.item(i,(2,),version='first'if i<12 else 'second'))
        state=self.review()
        self.assertEqual(state[1]['points'],0)
        self.assertEqual(state[1]['allocation'],1)
        self.assertIsNone(state[2]['score'])
        self.assertEqual(state[2]['pending'],24)
        self.assertEqual(state[1]['history'][0]['paired_win_ci95'][1],1.)
