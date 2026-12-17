import unittest,sqlite3,math
from unittest.mock import patch
import pitch23 as p
import test_permitted22 as replay22

class SameScore(unittest.TestCase):
    setUp=replay22.LocalRecord.setUp
    poll=replay22.LocalRecord.poll
    @unittest.skipUnless(p.pp.DB.is_file(),'Separate profile index required')
    def test_sealed_direct_observation(self):
        # Recorded prefix with synthetic venue and local permitted dry-pitch note.
        import core,major_live,situation,activation,time
        self.enterContext(patch('worker.offline',return_value=False))
        k=replay22.replay.GAMES[0]
        d=replay22.replay.recorded(k,40,self.start)
        d['venue']=dict(id=12,name='Manuka Oval',city='Manuka,  Canberra, Australian Capital Territory',country_id=98)
        self.poll([d])
        with core.db() as c:
            f=major_live.status(c,fixture=k)['detail']
            prior=situation.valid(situation._last(c,k))
            self.assertEqual(prior['pitch']['strip_sensitivity']['status'],'Withheld')
        activation.process(replay22.submission(k,f['evidence'],time.time()),{})
        with core.db() as c:
            new=situation.valid(situation._last(c,k))
            self.assertEqual(new['baseline'],prior['baseline'])
            self.assertEqual(c.execute('select count(*) from sm_publication').fetchone()[0],1)
        branch=p.report({'op':'pitch'})['observations'][0]['branch']
        self.assertEqual(branch,new['pitch']['strip_sensitivity'])
        self.assertEqual(branch['mode'],'persistent')
        self.assertEqual(branch['evidence'],new['evidence'])
        self.assertNotEqual(branch['rows'][0]['five'],branch['rows'][2]['five'])

class Library(unittest.TestCase):
    def test_no_stale_inference(self):
        for e in ({},{'values':{'humidity':99}},{'values':{'ground_dew':True}},{'values':{'pitch':'dry'},'conflicts':['pitch']}):
            self.assertIsNone(p.hypothesis(e))
        for m in [dict(format='ODI'),dict(format='T20',number=1,revised=True),dict(format='T20',number=2)]:
            self.assertEqual(p.stress(m,None,None,None,None,dict(values={'pitch':'dry'}))['status'],'Withheld')
        for q in [dict(op='pitch',day='2099-01-01'),dict(op='pitch',role='owner'),dict(op='pitch',experiment='on')]:
            with self.assertRaises(ValueError):p.report(q)
    def test_persistence(self):
        d=p.Surface(8,.02,True)
        self.assertEqual([d.regime(i,None,None) for i in (8,13,14,19,20,25,26,27)],[0,0,1,1,2,2,3,3])
        self.assertEqual(p.Surface(8,.02,False).regime(115,None,None),0)
    @unittest.skipUnless(p.pp.DB.is_file(),'Separate profile index required')
    def test_replay(self):
        with p.closing(sqlite3.connect(':memory:')) as db,patch('core.db',return_value=db),patch('socket.getaddrinfo',side_effect=AssertionError()):
            z=p.report(dict(op='pitch',query='Chelmsford',vid='4f19260e',day='2026-07-01',experiment=True))
        self.assertGreaterEqual(z['count'],550)
        self.assertLess(z['profile']['ground']['last'],z['day'])
        x,y=z['experiment']
        self.assertNotEqual(x['fingerprint'],y['fingerprint'])
        self.assertEqual(x['rows'][1],y['rows'][1])
        for r in (x,y):
            self.assertEqual(r['weight'],0)
            self.assertTrue(all(math.isclose(w['wicket'],r['rows'][1]['wicket']) for w in r['rows']))
            self.assertLess(r['rows'][0]['five'],r['rows'][2]['five'])
            self.assertGreater(r['rows'][0]['transitions'],1000)
