import unittest,sqlite3,json,tempfile,io,threading
from pathlib import Path
from unittest.mock import patch
import core,world,server,integrity,worker,vault,feed,engine_global,intelligence
class IndexTests(unittest.TestCase):
    def test_index(self):
        facets=world.facets()
        self.assertEqual(facets['games'],23605)
        self.assertEqual(facets['attempts'],11877036)
        self.assertEqual(facets['venues'],550)
        rows=world.coverage()['items']
        self.assertEqual(sum(int(x['matches']) for x in rows),facets['games'])
        self.assertEqual(sum(int(x['replay_candidates']) for x in rows),facets['candidates'])
        self.assertEqual(world.game('wi_211979')['country'],'Guyana')
        with world.database() as c:
            pairs=dict(c.execute('select distinct vid,country from games'))
            self.assertEqual(pairs,json.loads((core.ROOT/'venue_countries.json').read_bytes()))
            with self.assertRaises(sqlite3.OperationalError):c.execute("update games set date=date where 0")
        self.assertTrue(set(world.gps()).issubset(pairs))
    def test_card(self):
        for fmt in world.facets()['format']:
            a=world.search(dict(format=fmt))['items'][0]
            self.assertEqual(a['format'],fmt)
            g=world.scorecard(a['id'],1)
            self.assertEqual(g['game']['id'],a['id'])
            if fmt in ('Test','First-class'):
                self.assertRaises(ValueError,world.replay,a['id'],1)
        with self.assertRaises(ValueError):world.raw('../README')
        self.assertTrue(world.scorecard('1160280',2)['game']['innings'][1][6])
        self.assertEqual(world.scorecard('1150537',2)['penalty']['pre'],10)
    def test_groups(self):
        for fmt in ('T20','ODI','Hundred','List A'):
            for gender in ('male','female'):
                g=world.search(dict(ready='yes',format=fmt,gender=gender))['items'][0]
                for n in (1,2):
                    m=world.replay(g['id'],n)
                    b=m['balls'][:10]
                    forecast=engine_global.forecast(b,fmt,m['target'],trials=24,**{k:m[k] for k in ('gender','date','venue','team','competition')})
                    self.assertTrue(integrity.valid(forecast,m,b))
                    self.assertEqual(len(forecast['engines']),5)
    def test_asof(self):
        with world.database() as c:
            g=world.game('1422119')
            prior=world.previous(c,g,'vid=?',(g['vid'],))
            self.assertTrue(prior)
            self.assertTrue(all(a['end']<g['date'] for a in prior))
        self.assertEqual(world.context('1422119')['n'],75)
        self.assertEqual(world.search(dict(gender='female',format='Test'))['total'],25)
        self.assertFalse(world.search(dict(format='T10'))['items'])
class SafetyTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p=patch.object(core,'DATA',Path(d.name))
        p.start();self.addCleanup(p.stop)
        core.init()
        self.u=dict(name='Owner',role='owner')
    def test_private_key(self):
        f=core.DATA/'owner.dpapi'
        self.assertNotIn(vault.read(f).encode(),f.read_bytes())
        self.assertFalse((core.DATA/'owner.key').exists())
    def test_seals(self):
        with core.db() as c:
            a=core.action(c,self.u,{})
            self.assertEqual(len(a['balls']),74)
            a.update(evidence=[])
            self.assertEqual(len(intelligence.status(a)),18)
            b=core.action(c,self.u,dict(op='next',pos=74))
            self.assertEqual(integrity.verify(c)['n'],3)
            c.execute('drop trigger protect_predictions_UPDATE')
            c.execute("update predictions set model='tampered'")
            with self.assertRaises(ValueError):integrity.verify(c)
    def test_roles(self):
        with core.db() as c:
            core.action(c,self.u,dict(op='settings',viewer_simulator=0,monthly_cents=200,daily_requests=0))
            user=dict(name='viewer',role='viewer')
            for q in [dict(op='entry',event='0',stake=2,pos=74),dict(op='open',game='1422119',number=1),dict(op='backup'),dict(op='verify')]:
                with self.assertRaises(ValueError):core.action(c,user,q)
    def test_budget(self):
        self.assertRaises(ValueError,worker.reserve,'test')
        self.assertEqual(worker.run()['status'],'Off')
        with core.db() as c:c.execute("update settings set value=1 where key='daily_requests'")
        worker.reserve('example.org',250)
        self.assertRaises(ValueError,worker.reserve,'example.org')
        with core.db() as c:self.assertEqual(worker.usage(c)['estimated_usd'],.00025)
        for url in ['https://127.0.0.1','https://[::1]','http://example.com','https://127.0.0.1:8000']:
            with self.assertRaises(ValueError):worker.external(url)
    def test_reader_and_backup(self):
        with core.db() as c:core.action(c,self.u,{})
        with core.db() as reader:
            reader.execute('begin')
            reader.execute('select * from predictions').fetchone()
            # A second read-only connection can back up a stable committed image.
            with core.db() as source:
                dest=sqlite3.connect(':memory:')
                try:
                    source.backup(dest)
                    self.assertEqual(integrity.verify(dest)['n'],1)
                finally:dest.close()
    def test_unclassified_illegal(self):
        row=dict(core.demo('T20'),id='test',stamp=100.,source='a',team='Delhi')
        row['balls']=[dict(row['balls'][0],runs=1,bat=0,extras=1,legal=False,seq=1)]
        f=core.DATA/'inbox/a.json';f.write_text(json.dumps(row))
        with self.assertRaises(ValueError):feed.read(f,'test',100)
        row['balls'][0].update(wide=1)
        f.write_text(json.dumps(row));feed.read(f,'test',100)
