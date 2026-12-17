"""Small offline tests for before/after chronology and horizon bookkeeping."""
import unittest
from contextlib import closing
from unittest.mock import patch
import memory37 as m, horizon38 as h, core
from pathlib import Path
from tempfile import TemporaryDirectory

def position(day='2026-02-01',p=5.,y=7):
    return ((1.,)*19,p,y,day,'m',1,1,0,10,True)

class Paired(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(core,'DATA',Path(self.enterContext(TemporaryDirectory()))))
        self.c=self.enterContext(closing(m.open_db()))
        h.ledger.init(self.c)
        h.learn.init(self.c)
    def sample(self,key,day,score=4,g='T20/male'):
        row=dict(game=key,sha='a'*64,day=day,end=day,cohort=g,ground='X',competition='T',attempts=2)
        ball=['a','p','z',1,score,score,0,0,'',None,int(score==4)]
        obj=[['A',score,1,0,[ball]],['Z',0,1,0,[['z','p','a',1,0,0,0,0,'',None,0]]]]
        with self.c:
            m.incoming(self.c,row,h.ar.pack(obj),{i:m.empty()for i in 'apz'},'https://cricsheet.org/',key)
            self.c.execute('insert into check37 values(?,?,?,0,1,?,?)',(key,key,h.ledger.MODEL,'sha',b''))
    def test_dates_and_pairs(self):
        for key,date in [('old','2024-02-27'),('first','2024-02-28'),('last','2026-02-27'),
                         ('target','2026-02-28'),('future','2026-10-31'),('sealed','2026-11-01')]:
            self.sample(key,date)
        self.sample('another','2025-03-01',g='ODI/male')
        self.assertEqual([a[0]for a in h.candidates(self.c)],['last','target','future'])
        r,w,n=h.pair(self.c,'a','z','T20/male','2026-02-28',{})
        self.assertEqual(n,2);self.assertAlmostEqual(r,6/32)
        self.assertEqual(h.pair(None,None,'z','T20/male','2026-02-28',{}),(0.,0.,0))
        self.assertEqual(h.run(self.c),'Waiting for prefix matrix')
    def test_probabilities(self):
        self.assertEqual(h.label('match',{'Away':.1,'tie':.1,'Home':.8},'Away',['Home','Away']),((.8,.1,.1),1))
        with self.assertRaises(ValueError):h.label('match',{'Away':.8,'Home':.2},'Away',['Home','Away'])
        val=position(p=(.4,.6),y=0)
        self.assertAlmostEqual(h.error(val[1],0,'chase'),.36)
        self.assertAlmostEqual(h.error(val[1],0,'ball'),.72)
        q=h.infer(val,[[100],[-100]],1)
        self.assertAlmostEqual(sum(q),1);self.assertTrue(min(q)>0)
        self.assertEqual(h.infer(val,[],0),val[1])
        self.assertEqual(h.infer(position(),[[100]],1),10)
        self.assertEqual(h.infer(position(),[[-100]],1),0)
    def test_selection_cannot_read_test_values(self):
        fit=[position()]*80
        x=h.candidate('current',[fit,fit,fit,[position(y=0)]])
        y=h.candidate('current',[fit,fit,fit,[position(y=10)]])
        self.assertEqual(x,y)
        self.assertNotEqual(x['selected'],'A')
        blocked=h.candidate('current',[fit,fit,[position(y=1)]*40,fit])
        self.assertEqual(blocked['selected'],'A')
        self.assertEqual(len(x['models']['F'][0][0]),19)
    def test_confidence_cluster(self):
        rows=[position(day='2026-09-%02d'%i,y=7) for i in range(1,13)]*3
        saved=[]
        change=h.compare(rows,'current',([[1]],1.),saved)
        self.assertEqual(change,dict(days=12,delta=-1.,day_cluster_se=0.))
        self.assertEqual(len(saved),36);self.assertEqual(saved[0][-4:],(5.,6.,7,-1.))
    def test_restart_digest(self):
        self.assertEqual(h.report(self.c),{})
        self.assertEqual(h.run(self.c),'Waiting for checkpoints')
        self.sample('test','2026-08-01')
        plan=[('test','test','2026-08-01','2026-08-01','T20/male','sha',1,'sig')]
        stamp=m.ident([h.REV,plan])
        raw=h.ar.pack([])
        self.c.execute('insert into horizon38 values(?,?,0,1,2,?,?,?,?,?)',
              (stamp,h.REV,raw,h.ar.digest(raw),'{}',raw,h.ar.digest(raw)))
        with patch.object(h,'plan',return_value=plan):
            self.assertEqual(h.run(self.c),'Unchanged')
            self.c.execute("update horizon38 set receipts=X'00'")
            self.assertRaises(ValueError,h.run,self.c)
    def test_ledger_identifiers_are_excluded(self):
        x,n=h.feature(self.c,[1,1,'m',None,None,[0.]*29,[.04]*6,1],'T20/male','2026-02-28',{})
        self.assertEqual(len(x),19);self.assertEqual(x,(0.,)*19)
        self.assertEqual(n,0)

if __name__=='__main__':unittest.main()
