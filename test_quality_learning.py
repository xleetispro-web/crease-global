import datetime,json,time,unittest,tempfile
from unittest.mock import patch
from pathlib import Path
import quality_learning as q,retrain

class Comparison(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        (self.root/'models').mkdir()
        def spec(n):
            return dict(version=retrain.VERSION,through='2025-12-31',groups={'T20/male':dict(context={'key':n},method='form')})
        self.a,self.b=spec(151),spec(160)
        self.rows=[]
        for i in range(70):
            day=(datetime.date(2026,1,1)+datetime.timedelta(days=i)).isoformat()
            self.rows.append(dict(date=day,end=day,id=str(i),reason='',format='T20',gender='male',scope='Domestic',vid='x',code='x',competition='x',team1='X',team2='Y',innings='[["X",160]]'))
    def test_chronology(self):
        def check(rows):return q.assess(rows,self.a,self.b,'2025-12-31','2026-03-31')
        with patch.object(retrain,'projected',side_effect=lambda s,x:s['context']['key'] if s['method']=='form' else 155):
            self.assertEqual(check(self.rows)['action'],'Eligible')
            self.assertEqual(check(self.rows[:59])['action'],'Waiting')
            with self.assertRaises(ValueError):check(self.rows*2)
            self.a,self.b=self.b,self.a
            self.assertEqual(check(self.rows)['action'],'Drift')
            with self.assertRaises(ValueError):q.assess(self.rows,self.a,self.b,'2025-12-30','2026-03-31')
        with patch.object(retrain,'projected',return_value=160):
            self.assertEqual(check(self.rows)['action'],'Reject')
    def test_freeze_advance_and_revert(self):
        retrain.save(self.a,self.root/'models'/'opening.json')
        now=time.time()
        q.cycle(self.root,self.b,now)
        self.assertEqual(retrain.current(self.root),self.a)
        with patch.object(q,'assess',return_value=dict(action='Eligible',groups={})),patch.object(q,'store',side_effect=OSError):
            with self.assertRaises(OSError):q.cycle(self.root,self.b,now+89*86400)
        self.assertEqual(retrain.current(self.root),self.a)
        with patch.object(q,'assess',return_value=dict(action='Eligible',groups={})):q.cycle(self.root,self.b,now+90*86400)
        self.assertEqual(retrain.current(self.root),self.b)
        with patch.object(q,'assess',return_value=dict(action='Drift',groups={})):q.cycle(self.root,self.b,now+190*86400)
        self.assertEqual(retrain.current(self.root),self.a)
        self.assertEqual(q.status(self.root)['action'],'Rolled back')
        q.path(self.root).write_text('{}')
        self.assertEqual(q.status(self.root)['action'],'Review watch integrity')
