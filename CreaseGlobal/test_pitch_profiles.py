"""Local public data only. Full archive assertions run when the optional profile DB is installed."""
from pathlib import Path
from contextlib import closing
from unittest import TestCase,skipUnless
from unittest.mock import patch
import json,sqlite3
import pitch_profiles as p

class Aggregation(TestCase):
    def test_attempt_rate_matches_clusters_and_legals(self):
        rows=[('a','2026-01-01',7,6,10,2,1,1),('a','2026-01-01',6,6,8,4,1,0)]
        x=p.summary(rows)
        self.assertEqual((x['matches'],x['attempts'],x['legal'],x['rpo']),(1,13,12,9))
        self.assertEqual(x['wicket'],round(1/13,6))
        self.assertEqual(x['boundary'],round(2/13,6))
        self.assertIsNone(x['rpo_ci95'])
        self.assertIsNone(p.summary([])['boundary'])
        self.assertIsNone(p.summary([('b','2026-01-01',1,0,1,0,0,0)])['rpo'])

    def test_unknown_scope_and_bad_dates(self):
        for args in [('a167b335','T20','unknown','2026-03-01'),('a167b335','T10','male','2026-03-01'),
            ('a167b335','T20','male','2026-02-30'),('a167b335','T20','male','2026'),(None,'ODI','female','2026-03-01')]:
            self.assertEqual(p.profile(*args)['status'],'unavailable')
        self.assertEqual(p.fixture({'id':1,'venue':'A stadium'})['status'],'unavailable')

    def test_invalid_index_and_country_conflict(self):
        with patch.object(p,'DB',Path(__file__).resolve()):
            self.assertEqual(p.profile('dea6641b','T20','male','2026-06-01')['status'],'unavailable')
        with patch.object(p.quality_venues,'resolve',return_value=dict(vid='a167b335',country='India',status='matched')):
            with patch.object(p,'profile',return_value=dict(country='Bangladesh')):
                self.assertEqual(p.fixture({})['reason'],'Location conflict')
            self.assertEqual(p.fixture(dict(start=1,date='2026-01-01'))['reason'],'Fixture date mismatch')

    def test_small_samples_no_percentiles(self):
        r=p.distribution([('a','2026-01-01',12,11,12,3,0,0,12)])
        self.assertEqual(r['mean'],12)
        self.assertIsNone(r['p90'])

@skipUnless(p.DB.is_file() or (p.DB.parent.parent/p.DB.name).is_file(),'Separate pitch archive not installed')
class Data(TestCase):
    def setUp(self):
        if not p.DB.is_file():
            self.enterContext(patch.object(p,'DB',p.DB.parent.parent/p.DB.name))

    def test_ipl_game_never_sees_its_own_match(self):
        key='dea6641b','T20','male','2026-05-31','Indian Premier League',('b4b99816','2e81a32d')
        a=p.profile(*key)
        self.assertEqual(a['status'],'available')
        self.assertEqual(a['competition']['matches'],50)
        self.assertEqual(a['ground']['matches'],70)
        self.assertEqual(a['ground']['last'],'2026-05-21')
        self.assertEqual(a['ground']['attempts'],16691)
        self.assertEqual(a['ground']['attempts'],sum(s['attempts'] for s in a['phases'].values()))
        self.assertEqual(a['ground']['attempts'],sum(s['attempts'] for s in a['innings'].values()))
        self.assertNotIn('1535465',a['examples'])
        self.assertEqual(a['ground']['matches'],a['recent']['matches']+a['older']['matches'])
        self.assertEqual(a['ground']['matches'],sum(a['chasing'].values()))
        self.assertEqual(len(a['players']),2)
        self.assertEqual(a['players'][0]['years'][-1]['runs'],722)
        self.assertTrue(all(year['last']<key[3] for player in a['players'] for year in player['years']))
        self.assertTrue(a['contrasts']['competition']['matches'])
        a['ground']['matches']=999
        self.assertEqual(p.profile(*key)['ground']['matches'],70)
        self.assertEqual(p.profile(*key[:3],'2026-06-01')['ground']['matches'],71)

    def test_regional_pool_excludes_home_venue(self):
        a=p.profile('05ceed33','ODI','female','2026-12-16')
        self.assertEqual(a['ground']['matches'],3)
        self.assertTrue(a['ground']['sparse'])
        self.assertIsNone(a['innings']['1']['p10'])
        self.assertEqual(a['fallback'],'national')
        self.assertGreater(a['regional']['matches'],10)
        with closing(sqlite3.connect(p.DB.as_uri()+'?immutable=1&mode=ro',uri=True)) as c:
            n=c.execute("select count(*) from games where gender='female' and fmt='ODI' and reason='' and region='Southern Africa' and end<'2026-12-16'").fetchone()[0]
            self.assertEqual(n,a['regional']['matches']+a['ground']['matches'])
        b=p.profile('4414dcff','ODI','female','2026-12-15')
        self.assertEqual(b['ground']['matches'],0)
        self.assertIsNone(b['ground']['rpo'])
        self.assertEqual(b['fallback'],'regional')

    def test_multiday_excludes_fictitious_phases(self):
        a=p.profile('c6e9ea3f','Test','male','2026-12-15')
        self.assertGreater(a['ground']['matches'],20)
        self.assertEqual(a['phases'],{})
        self.assertEqual(a['contrasts'],{})
        self.assertNotIn('chasing',a)
        self.assertTrue(a['innings']['4']['matches'])

    def test_source_reconstruction(self):
        with closing(sqlite3.connect(p.DB.as_uri()+'?immutable=1&mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('select count(*),sum(attempts) from games').fetchone(),(23605,11877036))
            self.assertEqual(db.execute('''select count(*) from games g join
                (select id,sum(n) n from phases group by id) p using(id) where p.n<>g.attempts''').fetchone()[0],0)
            with closing(sqlite3.connect((p.core.ROOT/'world.db').as_uri()+'?mode=ro&immutable=1',uri=True)) as w:
                for key in ['1535465','1304086']:
                    inn=json.loads(w.execute('select innings from games where id=?',(key,)).fetchone()[0])
                    a=db.execute('select batting,score,wickets,legal from innings where id=? order by inn',(key,)).fetchall()
                    self.assertEqual(a,[tuple(i[:4]) for i in inn])
