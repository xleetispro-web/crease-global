"""Historical prefix, grouped evidence and rule-preserving transitions."""
import unittest,math
from unittest.mock import patch
import paths19 as p,pitch18,world,engine_global as eg

class PersistentVenue(unittest.TestCase):
    def setUp(self):
        self.m=world.replay('1512842',1)
        self.b=self.m.pop('balls')[:8]
        self.v=eg.prepare(self.b,'T20',None,None,*[self.m[k] for k in ('gender','date','competition','venue','team')])
        self.d=self.v[5]
        a=p.pm.artifact()[0]
        x=p.pm.prior(self.m,a['grounds']['male']['4f19260e'],a['players']['male'],self.b)
        self.delta=math.sumprod(x,a['models']['B']['innings'])
    def test_fit_and_sampling(self):
        fit,sha=p.fitted()
        self.assertLess(fit['reproduction_error'],1e-9)
        self.assertEqual(len(fit['draws']),120)
        self.assertEqual(len(sha),64)
        self.assertEqual(fit['through'],'2026-06-30')
    def test_one_draw_per_trajectory(self):
        path=p.Persistent(self.d,[-.02,.01,.04]);pr=eg.probabilities(self.d)
        for j in range(6):
            path.start()
            self.assertEqual(path.first_table(),path.initial[j%3])
            for used in range(8,120):
                r=path.regime(used,'striker','bowler')
                self.assertEqual(r,j%3)
                d=path.future(self.d,'middle',r)
                self.assertEqual(set(self.d),set(d))
                self.assertAlmostEqual(sum(d.values()),1.)
                self.assertAlmostEqual(eg.probabilities(d)['wicket'],pr['wicket'])
                free=eg.adjust(self.d,True)
                self.assertEqual(set(free),set(path.future(free,'death',r)))
        self.assertEqual(path.transitions,672)
    def test_replay(self):
        u=p.compare(self.m,self.b,self.v,self.d,self.delta)
        self.assertEqual(u['status'],'Experimental')
        self.assertEqual(u['draws'],120)
        self.assertEqual(u['regimes'],24)
        self.assertEqual(u['trials'],120)
        self.assertGreater(u['transitions'],1000)
        self.assertLess(u['delta_p10'],u['delta_p90'])
        self.assertEqual(u['checkpoints']['20'],u['innings'])
        self.assertEqual(u['wicket_change'],0)
        self.assertEqual(u,p.compare(self.m,self.b,self.v,self.d,self.delta))
    def test_abstain_and_original_intact(self):
        with patch('situation.runpaths',side_effect=AssertionError('Unsupported simulation')):
            for change in [dict(format='ODI'),dict(date='2026-05-31'),dict(target=211),dict(revised=True),dict(venue='Unknown')]:
                z=p.compare(dict(self.m,**change),self.b,self.v,self.d,self.delta)
                self.assertEqual(z['status'],'Withheld')
        with patch.object(p,'fitted',side_effect=ValueError):
            q=pitch18.compare_paths(self.m,self.b,self.v,eg.probabilities(self.d)['wicket'],self.delta)
            self.assertIn('before',q);self.assertIn('after',q)
            self.assertEqual(q['uncertainty']['status'],'Withheld')
