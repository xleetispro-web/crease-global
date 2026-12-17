"""Offline contracts and dated real-source audit, without new calls."""
import unittest,json,sqlite3,time,hashlib
from unittest.mock import patch
from contextlib import closing
from tempfile import TemporaryDirectory
from pathlib import Path
import core,language32 as lang,field32 as store,words_ai32 as ai,study32,commentary32 as board,corpus32 as cp
import test_major_match as m

class TextStudy(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup);self.path=Path(tmp.name)
        self.rule=dict(start=100,end=300,ids={12},scope='s',fit=True,url='https://example.org/terms')
        self.grants=dict(permitted=self.rule,duplicate=self.rule)
        self.item=dict(fixture=12,observed=m.iso(150),published=m.iso(151),innings=1,attempt=1,delivery=315,
                       batter=10,bowler=11,venue=13,live=True,text='Yorker, outside off. Extra bounce.',source_url=self.rule['url'])
        self.rows=[[315,10,11],[317,10,11],[318,10,11]]
    def test_scope_and_conflict(self):
        s=lang.extract('Not a yorker. Might be a wet ball. Seams away. The batter plays and misses.')
        self.assertIn('length/yorker',s['negated']);self.assertIn('pitch/wet ball',s['opinion'])
        self.assertEqual(set(s['literal']),{'movement/seam','contact/miss'})
        self.assertFalse(lang.extract('Good length or a yorker?')['literal'])
        self.assertEqual(len(lang.extract('Extra bounce. Low bounce.')['conflicts']),2)
        self.assertFalse(lang.extract('Great cricket!')['literal'])
        self.assertFalse(lang.extract('He goes for a six.')['literal'])
    def test_no_fake_conditions(self):
        self.assertEqual(lang.from_words('Wicket falls.'),'W')
        for text in ['One run.','Dot ball.','Boundary four.','No ball.','Six off the bat.','Wide delivery.']:
            self.assertTrue(all(t.startswith('outcome/') for t in lang.extract(text)['literal']))
        s=lang.Prefix();previous=s.features();s.add('B',6);self.assertNotEqual(s.features(),previous)
    def test_temporal_controls_and_dedup(self):
        with closing(store.conn(self.path)) as c,c:
            for feed in self.grants:
                self.assertEqual(store.ingest(c,self.grants,feed,self.item,152),1)
                self.assertEqual(store.ingest(c,self.grants,feed,self.item,155),0)
            rows=c.execute('select * from observations').fetchall()
            def calc(rows,when=200):
                return store.prefix_join(rows,dict(venue_id=13),self.rows,{0:150,1:152,2:156},self.grants,when)
            result=calc(rows)
            self.assertEqual(set(result),{2});self.assertEqual(result,calc(rows[:1]))
            self.assertEqual(sum(result[2]),3);self.assertEqual(calc(rows,300),{})
            store.ingest(c,self.grants,'permitted',dict(self.item,text='Bouncer'),160)
            self.assertEqual(calc(c.execute("select * from observations where feed='permitted'").fetchall()),{})
            self.rows[0][1]=14
            self.assertFalse(calc(rows))
            store.expire(c,{},170)
            self.assertEqual(c.execute("select count(*) from observations").fetchone()[0],0)
    def test_rights_fail_closed(self):
        with closing(store.conn(self.path))as c,c:
            with self.assertRaises(KeyError):store.ingest(c,{},'permitted',self.item,155)
            for r in [dict(self.item,fixture=13),dict(self.item,observed=m.iso(153)),dict(self.item,published=m.iso(170)),dict(self.item,venue=-1)]:
                with self.assertRaises(ValueError):store.ingest(c,self.grants,'permitted',r,155)
            store.ingest(c,self.grants,'permitted',dict(self.item,published=None),160)
            self.assertEqual(c.execute('select training from observations').fetchone()[0],0)
    def test_licensed_extraction_only(self):
        self.assertEqual(store.archive(self.path),11)
        self.assertEqual(store.archive(self.path),0)
        view=board.facts(self.path,time.time())
        self.assertEqual((view['deliveries'],view['matches'],view['player'],view['eligible']),(11,5,3,0))
        self.assertEqual(view['tags']['length/yorker'],1)
    def test_gemini_batch_controls(self):
        labels=['contact/miss','length/yorker']
        payload=ai.packet(labels);self.assertNotIn(b'fixture',payload);self.assertNotIn(b'player',payload)
        with self.assertRaises(KeyError):ai.packet(['contact/miss','free text'])
        def body(v):return json.dumps(dict(candidates=[dict(finishReason='STOP',content=dict(parts=[dict(text=json.dumps(v))]))],usageMetadata=dict(promptTokenCount=30,candidatesTokenCount=12)))
        self.assertEqual(ai.parse(body(['contact','length']),labels)[:3],(2,30,12))
        with self.assertRaises(ValueError):ai.parse(body(['contact']),labels)
        with self.assertRaises(ValueError):ai.parse(body(['contact','other']),labels)
        with patch.object(ai.worker,'offline',return_value=True):self.assertEqual(ai.run(self.path),'Offline')
    def test_chronology(self):
        self.assertEqual(study32.split('2026-06-30','2026-07-01'),-1)
        self.assertEqual(study32.split('2026-08-31','2026-09-01'),-1)
        self.assertEqual(study32.split('2026-09-01','2026-09-01'),2)
        with closing(cp.connect(self.path))as db:
            self.assertFalse(study32.train(db))
            with self.assertRaises(ValueError):board.evolution(db,'../admin','bat','2026-01-01')
            with self.assertRaises(ValueError):board.evolution(db,'72cb3e36','admin','2026-01-01')
            self.assertEqual(board.evolution(db,'72cb3e36','bat','2026-01-01')['games'],0)
    def test_same_ball_held_for_missing_time(self):
        with closing(store.conn(self.path))as c,c:
            store.ingest(c,self.grants,'permitted',dict(self.item,live=False),152)
            self.assertFalse(store.prefix_join(c.execute('select * from observations').fetchall(),dict(venue_id=13),self.rows,{0:150,1:156},self.grants,200))
    def test_packet_rollback(self):
        f=self.path/'commentary-permitted.json'
        f.write_text(json.dumps(dict(items=[self.item,dict(self.item,venue=0)])))
        with patch.object(store,'grants',return_value=self.grants),patch.object(store.time,'time',return_value=165):
            store.sweep(self.path)
            with closing(store.conn(self.path))as db:self.assertEqual(db.execute('select count(*) from observations').fetchone()[0],0)
            f.write_text(json.dumps(dict(items=[self.item])))
            store.sweep(self.path);store.sweep(self.path)
            with closing(store.conn(self.path))as db:self.assertEqual(db.execute('select count(*) from observations').fetchone()[0],1)
