import unittest,tempfile,time,json
from pathlib import Path
from contextlib import closing
import research34 as r,core,archive29 as ar
class Learning(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.old=core.DATA;core.DATA=Path(self.t.name)
        self.c=r.connect()
    def tearDown(self):
        self.c.close();core.DATA=self.old;self.t.cleanup()
    def add(self,x):
        blob=ar.pack(x);v=ar.digest(blob)
        with self.c:
            self.c.execute("insert into results values(?,?,?,?,?,?,?)",(v,'T20/male',time.time(),'2026-08-01',x,blob,'{}'))
            r.switch(self.c,'T20/male',v,'test')
        return v
    def test_restart(self):
        v=self.add(1)
        self.c.close();self.c=r.connect();r.recover(self.c,'T20/male')
        self.assertEqual(self.c.execute('select ver from selected').fetchone(),(v,))
    def test_damaged(self):
        old=self.add(1);new=self.add(2)
        with self.c:self.c.execute("update results set model=x'00' where ver=?",(new,))
        r.recover(self.c,'T20/male')
        self.assertEqual(self.c.execute('select ver,prior from selected').fetchone(),(old,None))
    def test_gate(self):
        old=self.add(1);new=self.add(2)
        cases=[(f'2025-01-{i%30+1:02}',str(i%75),.01,.2,.25,0)for i in range(1500)]
        r.govern({new:cases[:-1]},'ok',time.time())
        self.assertNotIn('promoted',self.c.execute('select body from decisions').fetchone()[0])
        r.govern({new:cases},'ok',time.time())
        self.assertIn('promoted',self.c.execute('select body from decisions').fetchone()[0])
        bad=[(f'2027-02-{i%28+1:02}',str(i%75),.25,.01,.02,0)for i in range(1500)]
        r.govern({new:bad},'ok',time.time())
        self.assertEqual(self.c.execute('select ver from selected').fetchone()[0],new)
        bad=[(f'2027-03-{i%30+1:02}',str(i%75),.25,.01,.02,0)for i in range(1500)]
        r.govern({new:bad},'ok',time.time())
        self.assertEqual(self.c.execute('select ver from selected').fetchone()[0],old)
    def test_cut(self):
        for m in range(1,13):
            d=r.dates(f'2027-{m:02}-15')
            self.assertEqual(sorted(set(d)),list(d))
        self.assertFalse(r.valid({},None,0))
    def test_form(self):
        self.assertIsNone(r.change([(1,1,0)]*19,'bat'))
        self.assertEqual(r.change([(2,1,0)]*10+[(1,1,0)]*10,'bat')['signal'],'Higher')
        self.assertEqual(r.form([], 'bat',3),[0,0])
    def test_checkpoint(self):
        r.stage(self.c,'cycle',lambda:[1])
        self.c.close();self.c=r.connect()
        self.assertEqual(r.stage(self.c,'cycle',lambda:1/0),[1])
