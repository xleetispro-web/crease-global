import os,sys,time,tempfile,unittest,datetime as dt,sqlite3
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
import core,archive29 as ar,memory37 as m,learn37 as l,live38,adjust38,cycle38 as cy,owner38 as owner,forward38 as fw,timeline38 as tl
class Test(unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',root))
        self.c=self.enterContext(closing(m.open_db()))
        l.init(self.c);cy.init(self.c);live38.init(self.c)
        self.day='2024-02-29';self.g='T20/male'
    def add(self,k='one',rev='v',day=None,t=100):
        day=day or self.day
        item=dict(game=k,sha='a'*64,day=day,end=day,cohort=self.g,ground='Home',competition='X',attempts=1)
        fr=[['Side',2,1,0,[['aaaa0000','bb000000','cccc0000',1,2,2,0,0,'',None,0]]]]
        stats=m.empty();stats[0]=1;stats[2]=2
        with self.c,patch.object(m.time,'time',return_value=t):
            m.incoming(self.c,item,ar.pack(fr),dict(aaaa0000=stats,cccc0000=m.empty()),'local',rev)
    def test_clocks(self):
        self.add();self.add(rev='replacement',t=250);c=self.c
        self.assertEqual(list(tl.snapshot(c,'2024-03-01',50)),[])
        self.assertEqual(list(tl.snapshot(c,self.day,255)),[])
        for at,version in [(150,'v'),(251,'replacement')]:
            v=list(tl.snapshot(c,'2024-03-01',at))[0];self.assertEqual(v['version'],version)
            self.assertEqual(next(owner.at(c,'aaaa0000',self.g,'2024-03-01',at))['version'],version)
            clock=tl.clocks(c,'one','2024-03-01',at)
            self.assertEqual(clock['corrected'],250 if at>250 else None)
            self.assertIsNone(clock['event'])
        with c:c.execute("insert into revisions(stamp,game,before,reason) values(300,'one',2,'withdrawal')")
        self.assertEqual(list(tl.snapshot(c,'2024-03-01',350)),[])
    def test_prefix(self):
        self.add();v=next(tl.snapshot(self.c,'2025-01-01'))
        roll=tl.Rolling();roll.add(v)
        self.assertRaises(ValueError,roll.view,v,set(),[],[],{})
        self.assertEqual(tl.back(self.day,12),tl.ordinal('2023-02-28'))
        f=roll.view(dict(day='2026-03-01',site='home',comp='X'),['aaaa0000'],[('aaaa0000','cccc0000')],[1],{})
        vec=tl.vector(f,'aaaa0000','cccc0000',1,[0.]*29,[.04]*6)
        self.assertEqual(len(vec),adjust38.WIDTHS[-1])
        self.assertEqual(vec[16],0)
    def test_owner(self):
        self.add()
        q=dict(pid='aaaa0000',bowler='cccc0000',day='2025-01-01',g=self.g)
        self.assertTrue(owner.lookup(dict(q,clock='50'))['empty'])
        self.assertEqual(owner.lookup(q)['pair'][0][2],1)
        for k,v in [('pid','../'),('bowler','aaaa0000'),('clock','inf'),('clock','nan'),('extra','test')]:
            self.assertRaises(ValueError,owner.lookup,dict(q,**{k:v}))
    def test_small_sample(self):
        self.assertEqual(tl.classify([(730000,30,0)]*4,'bat')['state'],'Insufficient')
        self.assertEqual(owner.delta([(730000,2,0,4)],self.day)['state'],'Sparse direct evidence')
        self.assertEqual(tl.pairvec([],700000,.03),[0.]*4)
    def test_review(self):
        self.add();fw.screen(self.c);fw.screen(self.c)
        self.assertEqual(self.c.execute('select count(*)from journal where kind="72h review"').fetchone()[0],1)
        with patch.object(fw.time,'time',return_value=time.time()+260000):fw.screen(self.c)
        self.assertEqual(self.c.execute('select count(*)from journal where kind="72h review"').fetchone()[0],2)
    def test_forward(self):
        c=self.c
        self.assertFalse(fw.gate(c))
        import history36,deep36
        with closing(sqlite3.connect(core.DATA/'deep36.db'))as d:
            d.executescript("create table seal(rev,stamp,decision);create table eval36(g,rev);create table forward(game)")
            d.execute("insert into seal values(?,0,'Collecting')",(deep36.REV,))
            d.execute("insert into eval36 values('combined',?)",(deep36.REV,));d.commit()
            gate=fw.gate(c)
            self.assertFalse(gate(self.g,'2026-11-01'))
            for i in range(5):
                self.add(str(i),str(i),'2026-09-0'+str(i+1))
            with c:c.execute('update books set n=221')
            gate=fw.gate(c)
            with patch.object(fw.dt,'datetime',wraps=dt.datetime) as clock:
                clock.now.return_value=dt.datetime(2027,1,5,tzinfo=dt.timezone.utc)
                gate=fw.gate(c)
                self.assertTrue(gate(self.g,'2026-11-01'))
                self.assertFalse(gate(self.g,'2026-12-19'))
                self.assertFalse(gate(self.g,'2027-01-09'))
            d.execute("update seal set decision='Revision hold'");d.commit()
            self.assertFalse(fw.gate(c))
    def test_strict_validation(self):
        art=dict(mixture={'all':[1.,0,0,0,0,0]},select=[5,0,0,0,0,0])
        self.assertEqual(adjust38.final([.02]*6,[.05]*6,'p',art),[.05]+[.02]*5+[.05])
    def test_warm(self):
        self.add()
        self.c.execute("insert into jobs38 values('j',?,'r',1,2,'complete',null,null,'{}',null)",(self.g,))
        day=dt.date.today().isoformat()
        with self.c:self.c.execute("insert into ask38 values(?,?,?)",(self.g,day,time.time()))
        live38.warm(self.c,lambda:False)
        sha=self.c.execute('select sha from warm38').fetchone()[0]
        self.assertIn('aaaa0000',live38.cached(str(core.DATA),self.g,sha)['bat'])
        self.assertFalse(self.c.execute('select * from ask38').fetchall())
    def test_cold_shadow_request(self):
        import govern37
        self.add()
        day=dt.date.today().isoformat()
        m.store(self.c,'pending',0)
        with closing(ar.connect(core.DATA))as src,src:
            ar.save(src,'progress',dict(complete=True))
        with self.c:
            self.c.execute("insert into runs values('r',?,1,1,'complete',?,'[]',null,null,null,null)",(self.g,'{"revision":1}'))
            self.c.execute("insert into jobs38 values('j',?,'r',1,2,'complete',null,null,'{}',null)",(self.g,))
        with patch.object(govern37,'unpack',return_value=dict(cut='2000-01-01')),patch.object(govern37,'vote',return_value=dict(version='r')):
            old=govern37.shadow(self.g,dict(date=day),[],None,None,None,'state',time.time())
        self.assertNotIn('held38',old)
        self.assertEqual(self.c.execute('select g from ask38').fetchone()[0],self.g)
        live38.warm(self.c,lambda:False)
        self.assertEqual(self.c.execute('select count(*)from warm38').fetchone()[0],1)
    def test_empty_memory(self):
        self.assertFalse(owner.report()['groups'])
        self.assertTrue(fw.gate(self.c)is False)
