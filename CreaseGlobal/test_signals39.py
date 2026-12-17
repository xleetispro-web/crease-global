"""Supervisor signal tests. No network or production state."""
import json
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import archive29 as ar
import core
import memory37 as m
import signals39 as s

A='aa000001'
B='bb000002'
C='cc000003'
Z='dd000004'


def ball(a=A,p=B,z=Z,v=0,wd=0,nb=0,kind='',out=None):
    return [a,p,z,int(not(wd or nb)),v,v+wd+nb,wd,nb,kind,out,int(v in (4,6))]


def frame(balls):
    return ['X',sum(x[5] for x in balls),sum(x[3] for x in balls),
            sum(bool(x[8]) for x in balls),balls]


class Signals(unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',root))
        self.c=self.enterContext(closing(m.open_db()))
        s.init(self.c)
        self.g='T20/female'
        self.day='2024-02-29'

    def add(self,k='a',version='1',day=None,stamp=100,r=1):
        day=day or self.day
        frames=[frame([ball(v=r),ball(kind='caught',out=A)])]
        rec=dict(game=k,sha='1'*64,day=day,end=day,cohort=self.g,attempts=2,competition='Test',ground='Here')
        bat=m.empty();bat[:6]=[2,2,r,int(r in (4,6)),1,1]
        with self.c,patch.object(m.time,'time',return_value=stamp):
            m.incoming(self.c,rec,ar.pack(frames),{A:bat},'local test',version)
        row=self.c.execute('select * from books where version=?',(version,)).fetchone()
        with self.c,patch.object(m.time,'time',return_value=stamp+5):
            counts=s.ingest(self.c,row,m.decoded(row))
        self.assertEqual(set(counts.values()),{2})
        return row

    def test_duplicate_and_corrupt(self):
        row=self.add()
        self.assertEqual(sum(s.ingest(self.c,row,m.decoded(row)).values()),0)
        self.assertEqual(self.c.execute('select count(*) from signals39').fetchone()[0],1)
        self.c.execute("update signals39 set sha='mismatch'")
        self.assertRaises(ValueError,s.ingest,self.c,row,m.decoded(row))
        self.assertRaises(ValueError,s.report,self.c,A,Z,'2024-03-01')

    def test_corrections_and_asof(self):
        self.add()
        self.add(version='2',stamp=200,r=6)
        self.assertEqual(self.c.execute('select count(*) from signals39').fetchone()[0],2)
        self.assertFalse(s.report(self.c,A,Z,self.day)['formats'])
        end='2024-03-01'
        self.assertFalse(s.report(self.c,A,Z,end,clock=102)['formats'])
        self.assertFalse(s.report(self.c,A,Z,end,clock=201)['formats'])
        for stamp,r in ((150,1),(210,6)):
            result=s.report(self.c,A,Z,end,clock=stamp)
            json.dumps(result,allow_nan=False)
            self.assertEqual(result['formats'][self.g]['form']['bat'][0][4],r)
            self.assertEqual(result['formats'][self.g]['pair'][0][4],r)
        self.c.execute("insert into revisions(stamp,game,before,reason) values(300,'a',2,'withdrawal')")
        self.assertFalse(s.report(self.c,A,Z,end,clock=301)['formats'])

    def test_windows(self):
        for i,d in enumerate(['2021-12-31','2022-02-28','2023-02-28','2023-03-01','2024-02-28']):
            self.add(str(i),str(i),d)
        data=s.report(self.c,A,Z,'2024-02-29',self.g)['formats'][self.g]
        for rows in [data['form']['bat'],data['pair']]:
            counts={v[0]:v[1] for v in rows}
            self.assertEqual([counts[k] for k in ['Career','24 months','12 months','6 months','Last 3']],[5,4,3,1,3])
        self.assertEqual(data['pair_change']['state'],'Sparse direct evidence')
        self.assertEqual(data['evolution']['bat']['state'],'Insufficient')
        self.assertEqual(data['partners'][0]['stands'],5)
        self.assertEqual(data['tactics'][-1]['previous_slot'],1)
        self.assertEqual(data['tactics'][-1]['added_batters'],[])
        self.assertEqual(data['splits']['role'][0][:5],['Test','bat','Opening pair',5,10])
        self.assertEqual(data['splits']['league'][0][6],5)
        self.assertFalse(s.report(self.c,A,Z,'2024-02-29',self.g,league='Missing')['formats'][self.g]['splits'])
        self.assertFalse(s.report(self.c,A,None,'2025-01-01','T20/male')['formats'])

    def test_live_prefix(self):
        rows=[ball(v=6),ball(wd=1),ball(kind='bowled',out=A)]
        a=s.live(rows,2,A,Z)
        self.assertEqual((a['bat']['runs'],a['bowl']['runs'],a['bat']['wickets'],a['bowl']['legal']),(6,7,0,1))
        self.assertEqual(a,s.live(rows[:2],2,A,Z))
        self.assertEqual(s.live(rows,0,None,None)['bat'],None)
        self.assertRaises(ValueError,s.live,rows,4,None,None)

    def test_partner_and_pressure(self):
        rows=[ball(v=1),ball(B,A,v=4),ball(B,A,kind='run out',out=A),ball(C,B,wd=1),ball(C,B,nb=1),
              ball(C,B,v=6)]
        out,counts=s._build([frame(rows)],{},True,True)
        x=out[0]
        self.assertEqual(counts[13],6)
        self.assertEqual((len(x['stands']),x['stands'][0][-1],x['stands'][1][-2]),(2,1,1))
        self.assertEqual(x['order'],{A:1,B:2,C:3})
        self.assertEqual(x['spells'][0],[Z,1,0,4,13,0,6])
        self.assertEqual(x['pressure']['after wicket'],[1,1,0,0,0])
        self.assertEqual(x['pressure']['after boundary'],[1,0,1,0,1])
        self.assertEqual(x['pressure']['dot chain 1'][0],1)

    def test_target_and_rule_guard(self):
        match=[frame([ball(v=4)]),frame([ball(wd=1),ball(v=6)])]
        rules=dict(limit=6,unit=6,revised=False,spans=[[],[[1,1]]],
                   targets=[{},dict(overs=1,runs=5)],powerplays=[[],[dict(type='mandatory')]])
        out,_=s._build(match,rules,True,True)
        self.assertEqual(out[1]['pressure']['need <= 1 per ball'][0],2)
        self.assertEqual(out[1]['pressure']['opening restriction'][0],1)
        out,_=s._build(match,dict(rules,revised=True),True,True)
        self.assertFalse(any(k.startswith('need') for k in out[1]['pressure']))
        self.assertIsNone(out[1]['target'])
        self.assertIsNone(out[1]['opening'])

    def test_partial_owner_columns(self):
        b=['owner:1',None,'owner:2',1,None,4,None,None,'',None,None]
        out,counts=s._build([frame([b])],{},False,False)
        self.assertEqual(counts[11],1)
        self.assertFalse(counts[3] or counts[5] or counts[16] or counts[6])
        self.assertIsNone(out[0]['boundaries'])
        self.assertEqual(out[0]['pairs'],[])
        self.assertRaises(ValueError,s.live,[b],1,'owner:1','owner:2')

    def test_reject_bad_request(self):
        self.assertRaises(ValueError,s.report,self.c,A,A,'2025-01-01')
        self.assertRaises(ValueError,s.report,self.c,A,B,'2025-01-01',clock=float('nan'))
        self.assertRaises(ValueError,s.report,self.c,'../',B,'2025-01-01')
        self.assertRaises(ValueError,s.report,self.c,A,B,'2025-02-29')

    def test_drift_requires_repeat_and_support(self):
        low=[(20,5),(20,6)]*5
        high=[(20,14),(20,16)]*5
        self.assertEqual(s._drift(low+high)['state'],'Rising')
        self.assertEqual(s._drift(high+low)['state'],'Falling')
        self.assertEqual(s._drift(high+high)['state'],'Unclear')
        self.assertEqual(s._drift(low[:9]+high)['state'],'Insufficient')
        self.assertEqual(s._drift([(1,1)]*10+high)['state'],'Insufficient')
