"""Synthetic text and permissions, isolated DB. No network or owner configuration."""
import hashlib,json,sqlite3,time,unittest
from datetime import datetime,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import core,pitch_text as p,rss_live as rss

class Text(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:')
        self.addCleanup(self.c.close)
        data=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',data))
        self.dir=data/'pitch-text'
        self.dir.mkdir()
        self.now=time.time()-1
        self.row=dict(fixture='1535465',venue='dea6641b',competition='Indian Premier League',
            date='2026-05-31',team='Royal Challengers Bengaluru',player_id='2e81a32d',
            url='https://board.example/one',source_type='report',speaker='',
            observed=1780185600,published=1780185601,text='in form; effective cutters')
        self.f=dict(id=17,venue_id=3,date=datetime.fromtimestamp(self.now,timezone.utc).date().isoformat(),
            league_id=12,gender='male',start=self.now,status='Upcoming',innings=1)
    def approve(self,*rows,**flags):
        raw=b''.join(json.dumps(r).encode()+b'\n' for r in rows)
        g=dict(host='board.example',publisher='Test Board',written_reference='demo test only',
               sha256=hashlib.sha256(raw).hexdigest(),until=self.now+3600,processing=True,
               retention=True,training=True)
        g['from']=self.now-100
        g.update(flags)
        self.file=self.dir/(g['sha256']+'.jsonl')
        self.file.write_bytes(raw)
        (self.dir/'rights.json').write_text(json.dumps([g]))
    def get(self,training=False):
        return p.history(self.c,time.time(),fixture='1535465',training=training)
    def test_real_registry_resume_dedup_and_cutoff(self):
        self.approve(*([self.row]*13))
        self.assertEqual(p.tick(self.c)['inserted'],2)
        self.assertEqual(p.tick(self.c)['processed'],1)
        self.assertEqual(p.tick(self.c)['processed'],0)
        self.assertEqual(p.player_years(self.c,'2e81a32d',self.now),{})
        self.assertEqual(len(p.player_years(self.c,'2e81a32d',time.time())['2026']),2)
        self.assertEqual(len(self.get(True)),2)
        self.assertEqual(p.training_features(self.c,'2e81a32d',time.time())['features'],
                         {'2026/form/in form':1,'2026/strength/effective cutters':1})
        (self.dir/'rights.json').unlink()
        self.assertFalse(self.get())
        self.assertEqual(p.tick(self.c)['purged'],2)
    def test_bad_metadata_and_outcomes(self):
        mods=[dict(player_id='deadbeef'),dict(team='Gujarat Titans'),dict(text='not in form'),
              dict(text='won by six wickets'),dict(url='https://board.example/a?token=x'),
              dict(published=self.now+60),dict(venue='bad'),dict(competition='wrong'),
              dict(url='https://other.example/one'),dict(speaker='',source_type='expert')]
        self.approve(*(self.row|r for r in mods))
        self.assertEqual(p.tick(self.c)['rejected'],len(mods))
        self.assertFalse(self.get())
    def test_grants(self):
        self.assertFalse(p.tick(self.c)['processed'])
        self.assertFalse(p._exists(self.c))
        self.approve(self.row,processing=False)
        self.assertFalse(p.tick(self.c)['processed'])
        self.approve(self.row,training=False)
        self.file.write_bytes(b'tampered')
        self.assertFalse(p.tick(self.c)['processed'])
        self.approve(self.row,training=False)
        self.assertEqual(p.tick(self.c)['inserted'],2)
        self.assertFalse(self.get(True))
        self.c.execute("update pitch_text_claim set body='{}'")
        with self.assertRaises(ValueError):self.get()
    def test_conflict_and_expert(self):
        self.approve(self.row, self.row|dict(url='https://board.example/b',text='out of form'),
             self.row|dict(source_type='expert',speaker='Test Expert',text='fit'),
             self.row|dict(source_type='postmatch',text='changed stance'))
        self.assertEqual(p.tick(self.c)['processed'],4)
        self.assertEqual(sum(r['status']=='Conflict' for r in self.get()),2)
        self.assertEqual([r['field'] for r in self.get(True)],['strength'])
    def test_training_excludes_late_text_and_same_day(self):
        with patch.object(p.time,'time',return_value=1780185610):
            self.now=time.time()
            self.approve(self.row)
            self.assertEqual(p.tick(self.c)['inserted'],2)
            self.assertEqual(len(self.get()),2)
            self.assertFalse(self.get(True))
            self.assertFalse(p.training_features(self.c,'2e81a32d',self.now-1)['features'])
    def test_rss_requires_separate_permission_and_unique_fixture(self):
        title='India vs England at Test Stadium on a dry pitch'
        cfg=dict(enabled=True,ai=False,ref='x',grant='y')
        cache=dict(grant='y',success=self.now,items=[dict(title=title,
              url='https://newsonair.gov.in/test/',published=self.now,received=self.now)]*2)
        m=dict(name='India vs England',venue='Test Stadium',gender='male',date=self.f['date'])
        with patch.object(rss,'SOURCES',{'akashvani':rss.SOURCES['akashvani']}), \
             patch.object(rss,'_cfg',return_value=cfg),patch.object(rss,'_read',return_value=cache) as read, \
             patch('major_context._games',return_value=[(17,m)]) as games:
            self.assertFalse(p.snapshot(self.c,self.f,self.now)['reports'])
            read.assert_not_called()
            cfg['ai']=True
            out=p.snapshot(self.c,self.f,self.now)
            self.assertEqual([i['value'] for i in out['reports']],['dry'])
            self.assertFalse(out['values'])
            games.return_value=[(17,m),(18,m)]
            self.assertFalse(p.snapshot(self.c,self.f,self.now)['reports'])
    def test_exact_live_scope_and_expiry(self):
        now=self.now;f=self.f|dict(status='Live')
        r=dict(scope=dict(fixture=17,venue=3,date=f['date'],competition=12,innings=1),
               proof='ok',source='Owner',reference='manual',field='pitch',value='dry',
               kind='report',claimed=now-3,published=now-2,received=now-1,expires=now+1,
               confidence='test',status='Experimental')
        ev=dict(binding='test',values={'pitch':'dry'},reports=[r])
        self.assertEqual(p.snapshot(self.c,f,now,ev)['values'],ev['values'])
        self.assertFalse(p.snapshot(self.c,f,now+1,ev)['values'])
        self.assertFalse(p.snapshot(self.c,f|dict(venue_id=4),now,ev)['reports'])
