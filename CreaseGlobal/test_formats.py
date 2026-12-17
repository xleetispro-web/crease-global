"""Long-form and T10 regression tests. No network calls or private database writes."""
from copy import deepcopy
from hashlib import sha256
from tempfile import TemporaryDirectory
from pathlib import Path
from statistics import fmean
from unittest import TestCase, skipUnless
from unittest.mock import patch
import gzip
import json
import math

import formats as f
import world

TRAINER=(f.ROOT/'formats_train.py').is_file()
if TRAINER:
    import formats_train as ft
ARCHIVE=TRAINER and (f.ROOT/'all_json.zip').is_file() and (f.ROOT/'world.db').is_file()
RESEARCH=ARCHIVE and all((f.ROOT/file).is_file() for file in (
    'formats_models.json.gz','formats_replay.json.gz','formats_report.json'))


DOT=dict(runs=0,bat=0,legal=True,wicket=False,extras=0,bowler='one')
NB=dict(DOT,runs=1,extras=1,noball=1,legal=False)
WIDE=dict(DOT,runs=1,extras=1,wide=1,legal=False)
FIRST=dict(format='Test',gender='male',date='2025-03-02',teamA='A',teamB='B',batting='A',
           prior=[],legal=0,score=0,wickets=0)


def closed(team,runs,balls=500,declared=False):
    return dict(batting=team,score=runs,legal=balls,wickets=6 if declared else 10,declared=declared,closed=True)


class FormatsShort(TestCase):
    def test_caps(self):
        balls=[dict(DOT,bowler=str(i//6%5)) for i in range(60)]
        end=f.t10_state(balls,powerplay_overs=3)
        self.assertTrue(end['complete'] and end['abstained'])
        self.assertEqual(end['legal'],60)
        self.assertFalse(end['powerplay'])
        self.assertTrue(f.t10_state(balls[:17],powerplay_overs=3)['powerplay'])
        self.assertIsNone(f.t10_state(balls[:17])['powerplay'])
        with self.assertRaises(ValueError):
            f.t10_state(balls+[DOT])
        with self.assertRaises(ValueError):
            f.t10_state([DOT]*7)
        with self.assertRaises(ValueError):
            f.t10_state([dict(DOT,bowler=str(i//6%2)) for i in range(25)])

    def test_free_hits(self):
        self.assertTrue(f.t10_state([NB,WIDE])['free_hit'])
        self.assertFalse(f.t10_state([NB,WIDE,DOT])['free_hit'])
        self.assertTrue(f.t10_state([NB,WIDE],2)['complete'])
        with self.assertRaises(ValueError):
            f.t10_state([NB,dict(DOT,wicket=True,dismissal='caught')])
        with self.assertRaises(ValueError):
            f.t10_state([dict(NB,noball=0)])
        out=f.t10_state([NB,dict(DOT,wicket=True,dismissal='run out')])
        self.assertEqual(out['wickets'],1)


class FormatsTime(TestCase):
    @skipUnless(TRAINER,'Optional trainer absent')
    def test_date_partition(self):
        self.assertEqual(ft.partition('2023-12-25','2023-12-31'),'embargo')
        self.assertEqual(ft.partition('2023-12-25','2023-12-30'),'calibration')
        self.assertEqual(ft.partition('2024-01-01','2024-01-05'),'test')
        self.assertEqual(ft.partition('2020-12-31','2021-01-03'),'embargo')

    @skipUnless(TRAINER,'Optional trainer absent')
    def test_history_end_day(self):
        def mock(day,key):
            return dict(id=key,gender='male',format='Test',date=day,end=day,winner='A',a='A',b='B',
                        observed=[(f.state(**dict(FIRST,date=day)),[1,2,3])])
        data=[mock('2024-01-01','a'),mock('2024-01-05','b'),mock('2024-01-06','c'),mock('2024-01-07','d')]
        data[0]['end']='2024-01-05'
        rows,_=ft.examples(data)
        a=rows['Test/male/1/0']['test']
        self.assertEqual(a[0][2],a[1][2])
        self.assertEqual(a[0][2],a[2][2])
        self.assertNotEqual(a[0][2],a[3][2])

    @skipUnless(ARCHIVE,'Optional archive absent')
    def test_suffix_invariance(self):
        game=deepcopy(world.raw('1528711'))
        before=ft.observations(game)['observed']
        game['info']['outcome']={'result':'draw'}
        b=game['innings'][0]['overs'][-1]['deliveries'][-1]
        b['runs']['total']+=1
        b['runs']['batter']+=1
        # Earlier first-innings features cannot include the adjusted closing score.
        game['innings']=game['innings'][:1]
        after=ft.observations(game)['observed']
        for (first,y),(later,z) in zip(before,after):
            self.assertEqual(first,later)
            self.assertNotEqual(y[-1],z[-1])

    def test_follow_on(self):
        earlier=[closed('A',510,800,True),closed('B',170,310),closed('B',381,680)]
        s=f.state(**dict(FIRST,prior=earlier))
        self.assertTrue(s['followOn'])
        self.assertEqual(s['target'],42)
        self.assertEqual(s['declarations'],1)
        with self.assertRaises(ValueError):
            f.state(**dict(FIRST,prior=earlier,legal=180,score=42))
        with self.assertRaises(ValueError):
            f.state(**dict(FIRST,prior=[closed('B',350)]))
        with self.assertRaises(ValueError):
            f.state(**dict(FIRST,prior=[dict(earlier[0],closed=False)],batting='B'))
        with self.assertRaises(ValueError):
            f.state(**dict(FIRST,legal=181))

    @skipUnless(RESEARCH,'Optional research artifacts absent')
    def test_window_guard(self):
        p=f.forecast(**FIRST,session_balls=180,day_balls=540)['forecast']
        self.assertEqual(p['session']['additional'],p['next30'])
        self.assertEqual(p['day']['additional'],p['next90'])
        self.assertIsNone(f.forecast(**FIRST,session_balls=96)['forecast']['session'])
        self.assertFalse(f.forecast(**dict(FIRST,gender='female'))['available'])
        self.assertFalse(f.forecast(**dict(FIRST,date='2023-12-01'))['available'])
        self.assertIsNone(f.study('1422119'))
        self.assertFalse(f.study('1543896')['available'])


class FormatsLookup(TestCase):
    def test_no_pack(self):
        f._data.cache_clear()
        try:
            with TemporaryDirectory() as d, patch.object(f,'ROOT',Path(d)):
                self.assertIsNone(f.study('1528711'))
                self.assertFalse(f.forecast(**FIRST)['available'])
                self.assertEqual(list(Path(d).iterdir()),[])
        finally:
            f._data.cache_clear()

    @skipUnless((f.ROOT/'formats_replay.sqlite').is_file(),'Optional data pack absent')
    def test_index_lazy(self):
        with patch.object(f,'_data',side_effect=AssertionError('Unexpected full snapshot read')):
            self.assertTrue(f.study('1528711')['available'])
            self.assertIsNone(f.study('missing'))
            self.assertFalse(f.study('1543896')['available'])


@skipUnless(RESEARCH,'Optional research artifacts absent')
class FormatsReview(TestCase):
    def test_documented_artifacts(self):
        report=json.loads((f.ROOT/'formats_report.json').read_text())
        for suffix,key in [('replay','forecastDigest'),('models','modelDigest')]:
            raw=gzip.decompress((f.ROOT/f'formats_{suffix}.json.gz').read_bytes())
            self.assertEqual(sha256(raw).hexdigest(),report[key])
        models=f._data('models')['models']
        for name,model in models.items():
            v=model['validation']
            base=v['0.0']
            chosen=v[str(model['weight'])]
            self.assertLessEqual(chosen['brier'],base['brier'])
            self.assertLessEqual(chosen['logloss'],base['logloss'])
            self.assertGreaterEqual(model['training'],100)
            self.assertGreaterEqual(model['calibration'],15)
            self.assertNotIn('female',name)

    def test_replay_contract(self):
        data=f._data('replay')['games']
        for row in data.values():
            for frames in row['frames'].values():
                for p in frames:
                    self.assertNotIn('winner',p)
                    self.assertNotIn('actual',p)
                    self.assertIsNone(p['tie'])
                    self.assertAlmostEqual(sum(p[k] for k in ('winA','draw','winB')),1.)
                    self.assertTrue(0<=p['next30']<=p['next90']<=p['final']-p['score']+1e-8)
                    self.assertTrue(p['score']<=p['low']<=p['final']<=p['high'])
                    if p['target']:
                        self.assertLessEqual(p['high'],p['target']+5)
                        q=p['winA'] if p['batting']==row['teamA'] else p['winB']
                        self.assertLessEqual(p['score']+q*(p['target']-p['score']),p['final']+1e-8)
                        self.assertLessEqual(p['final'],p['target']-1+6*q+1e-8)

    def test_rebuild_from_visible_state(self):
        obj=world.raw('1528711')
        g=ft.observations(obj)
        for i,inn in enumerate(obj['innings'],1):
            prior=[ft.read_innings(x)[0] for x in obj['innings'][:i-1]]
            for p in f.study('1528711',i)['frames']:
                result=f.forecast(format=g['format'],gender=g['gender'],date=g['date'],teamA=g['a'],teamB=g['b'],
                                  prior=prior,batting=inn['team'],score=p['score'],wickets=p['wickets'],legal=p['legal'])
                actual=result['forecast']
                for k,v in p.items():
                    self.assertEqual(v,actual[k])

    def test_independent_opening_score(self):
        doc=json.loads((f.ROOT/'formats_report.json').read_text())
        data=f._data('replay')['games']
        for fmt in f.GROUPS:
            predictions=[]
            with ft.closing(ft.sqlite3.connect((f.ROOT/'world.db').as_uri()+'?immutable=1&mode=ro',uri=True)) as db:
                db.row_factory=ft.sqlite3.Row
                games=list(db.execute('select id,result,date from games where format=? and gender=?',(fmt,'male')))
            for game in games:
                row=data[game['id']]
                if not row['frames'].get('1') or game['result']=='tie':
                    continue
                self.assertGreaterEqual(game['date'],f.TEST)
                p=row['frames']['1'][0]
                probs=[p[k] for k in ('winA','draw','winB')]
                y=[row['teamA'],'draw',row['teamB']].index(game['result'])
                predictions.append((sum((q-(j==y))**2 for j,q in enumerate(probs)),-math.log(probs[y])))
            expected=doc['scores'][fmt+'/male/1/0']
            self.assertEqual(len(predictions),expected['outcomeTests'])
            self.assertAlmostEqual(fmean(v[0] for v in predictions),expected['brier'])
            self.assertAlmostEqual(fmean(v[1] for v in predictions),expected['logloss'])
