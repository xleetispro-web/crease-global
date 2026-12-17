"""Offline tests. Synthetic cases exercise state mechanics only."""
from pathlib import Path
import sys,json,unittest,math
from unittest.mock import patch
import situation_model as s

def scenario(fmt='T20'):
    m=dict(format=fmt,gender='male',date='2026-12-16',target=181)
    events=[dict(runs=1,bat=1,legal=True,wicket=i in (10,29),extras=0,wide=0,noball=0) for i in range(90)]
    return m,events

class TestSituation(unittest.TestCase):
    def test_scenarios(self):
        for fmt,left,rate in [('T20',30,18.2),('ODI',210,2.6)]:
            m,balls=scenario(fmt)
            f=s.features(m,balls)
            self.assertEqual(f['wickets'],2);self.assertEqual(f['remaining'],left)
            self.assertEqual(f['required'],91);self.assertAlmostEqual(f['required_rate'],rate)
            self.assertEqual(f['stand_balls'],60)
            self.assertIsNone(f['pair_n']);self.assertIsNone(f['depth'])
            p=s.predict(f,.05);self.assertEqual(p['status'],'Shadow')
            self.assertAlmostEqual(p['wicket'],s.er.sigmoid(s.er.logit(.05)+sum(p['effects'].values())))
            json.dumps([f,p],allow_nan=False)
            print(fmt,left,f['x']['required'],p['wicket'],p['effects']['pressure'])
    def test_blocks(self):
        m,balls=scenario()
        f=s.features({**m,'date':'2026-12-14'},balls)
        self.assertEqual(s.predict(f,.04)['status'],'Unavailable')
        for edits in ({'limit':96},{'target':95},{'format':'Test'},{'date':'2022-12-31'},{'format':'T10'}):
            self.assertEqual(s.features({**m,**edits},balls)['status'],'Unavailable')
        for p in [float('nan'),0,1,None,'bad']:
            self.assertEqual(s.predict(s.features(m,balls),p)['status'],'Unavailable')
        balls[-1].update(noball=1,extras=1,bat=0,legal=False)
        self.assertEqual(s.features(m,balls)['status'],'Unavailable')
    def test_future_form(self):
        rows=[('2026-12-17',100,60,1,40,24,4),('2026-12-16',150,60,1,40,24,4),
              ('2026-12-15',10,12,1,16,12,2),('2020-01-01',80,40,0,20,12,4)]
        with patch.object(s,'_prior',return_value=rows):
            r=s._form('0000abb1','T20','male','2026-12-16',.037,1.25)
            self.assertEqual(r['last'],'2026-12-15');self.assertEqual(r['bat_balls'],12)
            self.assertLess(r['weighted_bat'],12);self.assertGreater(r['weighted_bat'],11)
        s._form.cache_clear()
    def test_real_prefix(self):
        with s.world.database() as db:
            key=db.execute("""select id from games where reason='' and format='ODI' and gender='female'
                and date>='2026-01-01' order by date desc limit 1""").fetchone()[0]
        import engine_train
        m=engine_train.parse(s.world.raw(key),key)[0]
        b=m['balls'][:43]
        f=s.features(m,b)
        self.assertEqual(f['status'],'Ready')
        self.assertEqual(f['cohort'],'ODI/female')
        for role in ('recent_batter','recent_bowler'):
            if f[role]:self.assertLess(f[role]['last'],m['date'])
        self.assertEqual(s.predict(f,.04)['status'],'Unavailable')
        self.assertEqual(f,s.features(m,b))
    def test_shrinkage(self):
        m,balls=scenario()
        a,b='aabbccdd','eeeebbbb';m.update(striker_id=a,current_bowler_id=b)
        model={'T20/male':dict(rate=.05,stats={a+':'+b:[5,1]})}
        with patch.object(s.eg,'models',return_value=model),patch.object(s,'_form',return_value=None):
            f=s.features(m,balls);self.assertEqual(f['pair_n'],5)
            self.assertAlmostEqual(f['pair_weight'],5/85)
            self.assertAlmostEqual(f['x']['direct'],(.2-.05)*5/85/.05)
            self.assertEqual(s.features({**m,'striker_id':'name'},balls)['x']['direct'],0)
if __name__=='__main__':unittest.main()
