"""Release verification on isolated data and the read-only historical files."""
import sqlite3,unittest,json,time,tempfile
from pathlib import Path
from unittest.mock import patch
import core,directory,world,make_data,telegram_bot,sports_news as news,intelligence,oversight
class ArchiveTests(unittest.TestCase):
    def test_reference_counts_and_filters(self):
        counts=directory.counts()
        self.assertEqual(counts,dict(Players=13860,Grounds=550,Results=1140,Seasons=403))
        self.assertEqual(directory.query(dict(term="Ranji Trophy"))["total"],251)
        self.assertEqual(directory.query(dict(term="Vijay Hazare Trophy"))["total"],283)
        self.assertEqual(directory.query(dict(format="T10"))["total"],48)
        self.assertTrue(directory.query(dict(gender="female"))["total"]>=31)
        for d in counts:
            with self.assertRaises(ValueError):directory.query(dict(directory=d,page=-1))
            self.assertFalse(directory.query(dict(directory=d,term="' or 1=1 --"))['items'])
        with self.assertRaises(ValueError):directory.query(dict(directory='unknown'))
    def test_profile_integrity_and_replay(self):
        for tab,code in (('Players','pid'),('Grounds','vid')):
            entries=directory.query(dict(directory=tab))['items']
            p=directory.profile(dict(directory=tab,entity=entries[0][code]))
            self.assertEqual(len(p['recent']),12)
            self.assertGreater(len(p['stats']),0)
            self.assertEqual(p['profile']['games'],entries[0]['games'])
        with self.assertRaises(ValueError):directory.profile(dict(directory="Players",entity="unknown"))
    def test_references_have_attribution(self):
        with make_data.database() as db:
            for table in ('summaries','honours'):
                self.assertEqual(db.execute("select count(*) from "+table+" left join attributions on source=url where sha256 is null or length(sha256)<>64 or source not like 'https://en.wikipedia.org/wiki/%'").fetchone()[0],0)
    def test_archived_pretoss_invariant_to_score_and_batting_order(self):
        g=world.scorecard('1535465',1)
        case=dict(g['game'],teams=g['info']['teams'])
        f=oversight.preview(case)
        self.assertEqual(f['status'],'Enabled')
        self.assertEqual(f,oversight.preview(dict(case,result='impossible',toss='bogus',target=1,team='none',innings=[])))
        self.assertAlmostEqual(f['win1']+f['win2']+f['tie'],1.)
    def test_bot_queries(self):
        s=telegram_bot.Session()
        for cmd,word in [('/results Ranji','Ranji Trophy'),('/seasons T10','Abu Dhabi'),('/player Kohli','Kohli'),('/venue Chennai','Chennai')]:
            ans=s.reply(None,cmd)
            self.assertIn(word,ans)
            self.assertLess(len(ans),4096)
    def test_preview_four_formats_and_forecast_shapes(self):
        with tempfile.TemporaryDirectory() as d,patch.object(core,'DATA',Path(d)):
            core.init()
            with core.db() as db:
                for key,num in [('1535465',1),('1535657',1),('1521230',2),('1544856',1)]:
                    m=world.replay(key,num)
                    core.register(db,'qa-'+key,dict(m,indexed=True),'Replay',33)
                    s=core.action(db,dict(role='owner',name='qa'),dict(id='qa-'+key))
                    s['evidence']=[]
                    self.assertEqual(len(intelligence.status(s)),18)
                    f=s['forecast']
                    self.assertTrue(f['verified'] and f['review']['checked'])
                    self.assertEqual(f['clock'],oversight.clock(s['balls']))
                    self.assertEqual(len(f['engines']),5)
                    self.assertTrue(s['splits'])
                    for v in f['expanded']['horizons'].values():
                        if v['status']=='Enabled':self.assertLess(v['loss'],v['baseline_loss'])
class ContextTests(unittest.TestCase):
    def setUp(self):
        self.folder=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.row_factory=sqlite3.Row
        news.init(self.db)
        self.now=int(time.time())
        for pub in ['north','south']:
            news.submit(self.db,'live-demo',dict(category='Former player',claim='bowling',side='ground',subject='New ball',speaker='Former '+pub,publisher=pub,summary='Observation '+pub,
              link='https://'+pub+'.example.org/fact',published=news.iso(self.now-120),rights='yes'),self.now)
    def test_review_and_inventory(self):
        current=news.resolve(news.read(self.db,'live-demo',self.now),self.now)
        self.assertEqual(current['features'],['Former player|ground|bowling'])
        board=dict(current=current)
        self.assertIn('Corroborated',intelligence.opinions(dict(newsBoard=board),[]))
        audit=news.reliability(board)
        self.assertEqual(len(audit),2)
        self.assertTrue(all(r[2:]==[1,1,0,2.] for r in audit))
    def test_large_or_malformed_evidence_cannot_move_probabilities(self):
        batch=news.read(self.db,'live-demo',self.now)
        self.assertFalse(news.resolve(batch*251,self.now)['features'])
        store=self.folder/'models';store.mkdir()
        for bad in [[],{'groups':[]},{'groups':{'T20/male/Former player|ground|bowling':dict(enabled=True,games=300,offset='0.2')},'trained':self.now-1}]:
            (store/'news.json').write_text(json.dumps(bad))
            self.assertEqual(news.freeze(self.db,'live-demo',dict(format='T20',gender='male'),self.folder,self.now)['offset'],0)
if __name__=='__main__':unittest.main()
