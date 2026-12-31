"""Scoped pattern evidence and live-prefix checks. No provider, network or installed profile."""
import sqlite3
import time
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
import league76 as lg, memory37 as mem, roanuz66 as r, rz_archive66 as arc, rz_match69 as mx
import test_hooks72

def played(n,runs=0,**kwargs):
    return dict(dict(id=str(n),runs=runs,extras=0,bat=runs,legal=True,boundary=runs in (4,6),wicket=False,
                     batter='A',bowler='B',partner='C'),**kwargs)

class Patterns(unittest.TestCase):
    def setUp(self):
        self.bb=[played(n)for n in range(6)]
        self.t=time.time()
        self.m=dict(mid='ref',last='5',striker='A',bowler='B',ground='G',league='Big Bash League',
            start=self.t,current='a_1',tour='t',format='T20',gender='male',overs=[20,0],
            periods=[dict(innings='a_1',legal=6,done=False,runs=0,wickets=0)])
    def flow(self):return lg.live_flow(self.m,self.bb,'x')
    def test_illegals_and_roles(self):
        self.bb.insert(3,played(9,1,bat=0,legal=False,extras=1))
        self.bb[-1]=played(5,4,batter='C',partner='A')
        x=self.flow()
        self.assertEqual((x['runs'],x['extras'],x['dots'],x['boundaries']),(5,1,5,1))
        self.assertEqual(x['pair'],dict(bat=0,balls=5,dots=5))
        self.m['bowler']='D'
        self.assertNotIn('pair',self.flow())
        self.m['last']='wrong'
        self.assertIsNone(self.flow())
    def test_revisions_and_pressure(self):
        self.assertEqual(self.flow()['key'],'1/early/0/bat/squeeze')
        self.bb[-1]['wicket']=True
        self.assertEqual(self.flow()['key'],'1/early/0/bat/wicket')
        self.m['periods'].insert(0,dict(done=True))
        self.m['target']=dict(runs=150,balls=120)
        self.assertEqual(self.flow()['key'],'2/early/0/mid/wicket')
        self.m['target']['dl_applied']=True
        self.assertNotIn('key',self.flow())
        self.m['target']['dl_applied']=False
        self.m['periods'][-1]['legal']=115
        self.assertNotIn('key',self.flow())
        self.bb=self.bb[:-1]
        self.m['last']='4'
        self.assertIsNone(self.flow())
    def test_compatible_history_only(self):
        m=self.m;z=self.flow()
        x=dict(flow81=z,revision52='x',innings=1)
        k=z['key']
        h=dict(reference=r.digest(['t','G','Big Bash League',m['start']]),before=r.day(self.t),format='T20',
               gender='male',scope='Domestic',samples={k:['home',8,15,10,3,104]})
        self.assertEqual(lg.public_flow(m,x,h,self.t)['games'],8)
        for other in (dict(h,gender='female'),dict(h,format='ODI'),dict(h,before='2099-01-01'),dict(h,reference='moved'),
                      dict(h,samples={k:['league',7,15,12,1,0]})):
            self.assertIsNone(lg.public_flow(m,x,other,self.t))
        self.assertIsNone(lg.public_flow(m,dict(x,revision52='new'),h,self.t))
    def test_no_outcome_in_key(self):
        block=[['s','p','b',1,0,0,0,0,'',None,0]for _ in range(12)]
        frames=[['A',0,12,0,block],['B',1,1,0,[['a','z','k',1,1,1,0,0,'',None,0]]]]
        first=lg.past_flow(frames,120)
        block[-1][4]=block[-1][5]=4;block[-1][-1]=1;frames[0][1]=4
        second=lg.past_flow(frames,120)
        self.assertEqual(first[0][0],second[0][0]);self.assertNotEqual(first[0][1],second[0][1])
        block.pop()
        self.assertFalse(lg.past_flow(frames,120))
    def test_archive_readback_preserves_original_and_ignores_noncricsheet(self):
        c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row;self.addCleanup(c.close)
        c.executescript('create table books(id,game,version,end,hash,provider,g,body);create table current37(id);')
        year='2015-01-01';group='T20/male'
        def insert(n,provider):
            c.execute('insert into books values(?,?,?,?,?,?,?,?)',(n,'game',str(n),year,'hash',provider,group,b'x'))
            c.execute('delete from current37');c.execute('insert into current37 values(?)',(n,))
        allowed={'game':['day',year,'','','','',0,1,'game']}
        with tempfile.TemporaryDirectory()as root,patch.object(mem,'decoded',return_value=[['A',0,0,0,[]],['B',1,1,0,[['a','z','k',1,1,1,0,0,'',None,0]]]])as decode:
            def read():return list(lg.permanent_flow(c,Path(root),group,120,allowed))
            insert(1,'Roanuz');self.assertEqual(read(),[])
            insert(2,'Cricsheet');self.assertEqual(len(read()),1)
            old=next(Path(root).glob('*.gz'));prior=old.read_bytes()
            self.assertEqual(len(read()),1);self.assertEqual(decode.call_count,1)
            insert(3,'Cricsheet');read()
            self.assertEqual(len(list(Path(root).glob('*.gz'))),2);self.assertEqual(old.read_bytes(),prior)
            self.assertEqual(decode.call_count,2)
    def test_warm_scope_and_repeat(self):
        m=dict(self.m,status='Live',ids=['a','b']);c=sqlite3.connect(':memory:');r.init(c);self.addCleanup(c.close)
        r.put(c,'snap:ref:match',dict(value=m),self.t+600)
        def db(_):
            x=sqlite3.connect(':memory:');x.execute('create table revisions(id)');return x
        with patch.object(mem,'open_db',db),patch.object(Path,'is_file',lambda p:p.name=='memory37.db'),patch.object(lg,'flow_tables',return_value={'sample':1})as build:
            arc.prepare_patterns81(c,self.t);arc.prepare_patterns81(c,self.t)
            self.assertEqual(build.call_count,1)
            self.assertEqual(r.get(c,'historyFlow81:ref')['scope'],mx.cohort(m))

    def test_no_borrowed_delivery_or_partial_horizon(self):
        self.bb.insert(0,played('wide',1,bat=0,legal=False,extras=1))
        self.assertEqual(self.flow()['extras'],1)
        self.bb.insert(0,played('previous',4))
        self.assertEqual(self.flow()['runs'],1)
        self.m['periods'][-1]['legal']=118
        self.assertNotIn('key',self.flow())

class Accepted(unittest.TestCase):
    setUp=test_hooks72.Hooks.setUp
    sample_pull=test_hooks72.Hooks.sample_pull
    send=test_hooks72.Hooks.send
    subscribe=test_hooks72.Hooks.subscribe
    def test_hold_does_not_hide_facts_or_revive_a_forecast(self):
        import rz_live66 as live,rz_push72 as push,rz_collector66 as col
        self.d['play']['overs_per_innings']=[20,0]
        self.assertEqual(self.send(),200)
        self.assertTrue(push.apply_one(self.c,self.s,self.t+1))
        ident=col.ev.ident('abc')
        with patch.object(live,'model',return_value={'held':'Not eligible'}):
            live.infer(self.c,'abc')
        x=live.detail(self.c,self.s,ident,self.t+2)['match']
        self.assertEqual(x['flow81']['rev'],x['revision52'])
        self.assertNotIn('forecast',x)
        self.assertNotIn('flow81',live.detail(self.c,dict(self.s,forecast=False),ident,self.t+2)['match'])
        self.assertNotIn('flow81',live.detail(self.c,self.s,ident,self.t+100)['match'])
        with self.c:r.put(self.c,'complete:abc','different')
        self.assertNotIn('flow81',live.detail(self.c,self.s,ident,self.t+3)['match'])

if __name__=='__main__':unittest.main()
