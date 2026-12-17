"""Historical and deterministic isolated diagnostics. No live provider, account or billing."""
import json,math,unittest
from unittest.mock import patch
import world,behaviour19 as bh,horizons as hz

class Runs(unittest.TestCase):
    def setUp(self):
        self.m=world.replay('1512842',1)
        self.b=self.m.pop('balls')[:8]
        self.rows=hz.forecast(self.m,self.b)['horizons']
    def test_no_mutation_or_double_count(self):
        m,b,rows=self.m,self.b,self.rows
        before=json.dumps([m,b,rows],sort_keys=True)
        out=bh.evaluate(m,b,rows,.05)
        self.assertEqual(out['status'],'Experimental')
        self.assertEqual(out['weight'],0)
        self.assertEqual(out['support']['ground'],63)
        self.assertEqual(out['support']['pair_weight'],0)
        self.assertEqual(out['support']['bat'],112)
        self.assertEqual(out['observed']['runs'],5)
        self.assertEqual(out['observed']['faced'],4)
        self.assertEqual(out['reference_wicket'],.05)
        self.assertEqual(out['forecasts']['baseline'],rows['ball']['value'])
        self.assertEqual(set(out['forecasts']),{'baseline','behaviour','combined','pitch'})
        for p in out['forecasts'].values():
            self.assertTrue(all(math.isfinite(v) and 0<=v<=1 for v in p.values()))
            self.assertEqual(set(p),set(hz.BINS))
            self.assertAlmostEqual(sum(p.values()),1)
        self.assertAlmostEqual(out['forecasts']['combined']['0'],.394,places=3)
        self.assertEqual(before,json.dumps([m,b,rows],sort_keys=True))
        # Appending publisher text to metadata cannot supply a new numerical signal.
        self.assertEqual(out,bh.evaluate(dict(m,weather='wet',shot='drive',news='retired opinion'),b,rows,.05))
    def test_eligibility(self):
        for change in (dict(revised=True),dict(date='2026-04-30'),dict(gender='Unknown'),dict(number=2),dict(limit=110)):
            x=bh.evaluate(dict(self.m,**change),self.b,self.rows,.05)
            self.assertFalse(x['forecasts'])
        for rows in ({},{'ball':dict(value={},status='Withheld')},{'ball':dict(value={k:1. for k in hz.BINS})}):
            self.assertFalse(bh.evaluate(self.m,self.b,rows,.05)['forecasts'])
        with patch.object(bh,'_model',side_effect=ValueError):
            self.assertEqual(bh.evaluate(self.m,self.b,self.rows,.05)['status'],'Withheld')
    def test_pressure_and_termination(self):
        balls=[dict(bat=1,runs=1,legal=True,wicket=i in (5,15),extras=0)for i in range(90)]
        for fmt,left,required_rate in [('T20',30,18.2),('ODI',210,2.6)]:
            m=dict(format=fmt,date='2026-12-15',target=181,number=2,gender='female')
            o=bh.evaluate(m,balls,{},.05)['observed']
            self.assertEqual((o['score'],o['lost'],o['required'],o['remaining'],o['required_rate']),(90,2,91,left,required_rate))
            self.assertEqual(o['stand_balls'],74)
            self.assertIsNone(o['striker'])
            self.assertIsNone(o['runs'])
            self.assertFalse(bh.evaluate(dict(m,target=90),balls,{},.05)['observed'])
    def test_missing_history_and_unsupported_attempt(self):
        x=bh.evaluate(dict(self.m,venue='Unverified venue'),self.b,self.rows,.05)
        self.assertEqual(set(x['forecasts']),{'baseline','behaviour'})
        self.assertEqual(x['support']['ground'],0)
        events=[dict(b,batter_id=None,non_striker_id=None)for b in self.b]
        self.assertFalse(bh.evaluate(self.m,events,self.rows,.05)['forecasts'])
        nb=dict(self.b[-1],runs=5,noball=1,extras=1,legal=False)
        self.assertTrue(bh.evaluate(self.m,self.b[:-1]+[nb],self.rows,.05)['observed']['free_hit'])
        self.assertFalse(bh.evaluate(self.m,self.b[:-1]+[nb],self.rows,.05)['forecasts'])
        out=dict(self.b[-1],runs=0,bat=0,wicket=True)
        self.assertFalse(bh.evaluate(self.m,self.b[:-1]+[out],self.rows,.05)['forecasts'])
    def test_future_form_fails_closed(self):
        record=dict(last=self.m['date'],bat_balls=44,bat_pace=2.,bat_form=2.)
        with patch.object(bh.sm,'_form',return_value=record):
            self.assertFalse(bh.evaluate(self.m,self.b,self.rows,.05)['forecasts'])
    def test_real_pair(self):
        m=world.replay('1535465',1)
        b=m.pop('balls')[:10]
        d=bh.evaluate(m,b,hz.forecast(m,b)['horizons'],.049)
        self.assertEqual(d['support']['pair'],43)
        self.assertAlmostEqual(d['support']['pair_weight'],43/123)
        self.assertLess(d['support']['batter_through'],m['date'])
        self.assertLess(d['support']['bowler_through'],m['date'])
        self.assertNotEqual(d['forecasts']['combined'],d['forecasts']['pitch'])
