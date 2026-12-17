"""Only temporary research storage. No downloads, owner settings or actual reward grants."""
import sqlite3,time,unittest,json,hashlib,tempfile
from pathlib import Path
from unittest.mock import patch
import core,arena42,meta42 as meta,experiment42 as lab,research43 as a

class Adjustments(unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',root))
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('Offline')))
        (root/'manager35').mkdir()
        (root/'manager35'/'auto').touch()
    def rows(self,start,n=450,flip=False):
        return [('game'+str(i//30),start+i//30,'League','middle',int((i+int(flip))%20==2),
                 [.05,.03,.07,.06,.04,.05],[.02*(i%7)]*27)for i in range(n)]
    def test_diagnostic_separation(self):
        fit,cal,val=self.rows(1),self.rows(20),self.rows(40)
        r=lab.evaluate(fit,cal,val)
        plan=a.freeze(cal,r['model'])
        frozen=a.ident(plan)
        rep=a.assess(val,r['model'],plan)
        modified=a.assess(self.rows(40,flip=True),r['model'],plan)
        self.assertEqual(modified['seal'],frozen)
        self.assertEqual(a.ident(plan),frozen)
        self.assertEqual(rep['weight'],0)
        self.assertEqual(set(rep['interaction']),set(a.COMBOS))
        for arm in rep['effects'].values():self.assertEqual(len(arm),6)
        self.assertEqual(rep['scores']['anchor']['brier'],r['old'][-1]['brier'])
        self.assertEqual(rep['scores']['phase42']['loss'],r['new'][-1]['loss'])
        self.assertRaises(InterruptedError,a.assess,val,r['model'],plan,lambda:True)
        corrupt=dict(r['model'],engine=10)
        self.assertRaises(ValueError,a.assess,val,corrupt,plan)
    def test_splits_and_guard(self):
        self.assertRaises(ValueError,a.sessions,None,[dict(part=3)])
        rows=[[dict(sig=i)]for i in range(3)]
        prior=dict(cases=[[(1,i)]for i in range(3)])
        self.assertFalse(meta.fresh_split(prior,rows))
        rows[2][0]['sig']=42
        self.assertTrue(meta.fresh_split(prior,rows))
        self.assertEqual(a.window_plan({'match':[(0,{'a':.8,'b':.2},'a')]}),{})
        self.assertEqual(a.window_eval({'current':[(1,15,7)]},{})['current']['before'],8)
    def test_advisor_dedup(self):
        with meta.db()as c:
            workers=[dict(i=7,label='Ground',missing='Pending')]
            sys=dict(live=0,ram=450000)
            for _ in range(2):meta.advisor(c,workers,sys)
            self.assertEqual(c.execute('select count(*) from advice').fetchone()[0],3)
            for lang in ('en','hi','hinglish'):
                tips=arena42.advice(c,lang)
                self.assertEqual(len(tips),3)
                self.assertTrue(all(t['proposal'] for t in tips))
            meta.check(not c.execute('select count(*)from r42_evidence').fetchone()[0])
            c.execute("insert into flags values('suggestions',0)")
            meta.advisor(c,[dict(i=7,label='Other',missing='Waiting')],sys)
            self.assertEqual(c.execute('select count(*)from advice').fetchone()[0],3)
    def test_supervised_development_cycle(self):
        mem=sqlite3.connect(':memory:')
        self.addCleanup(mem.close)
        mem.execute('create table experiment39(id text,g text,sha text,finished real)')
        mem.execute("insert into experiment39 values('one','T20/male','digest',1)")
        groups=['fit','cal','val']
        split=[[dict(game=k,day=k*20,end=k*20+5,sig=name,comp='Domestic',part=1 if k<2 else 2)]
               for k,name in enumerate(groups)]
        with patch.object(meta.control39,'details',return_value={}),patch.object(meta,'system_status',return_value={'free':2**34}),\
                patch.object(meta,'available_memory',return_value=None),patch.object(lab,'sources',return_value=('test',split,{})),\
                patch.object(lab,'samples',side_effect=[self.rows(1),self.rows(20),self.rows(40)]):
            self.assertEqual(meta.run(mem),'Evaluated')
            self.assertEqual(meta.run(mem),'Unchanged')
            mem.execute("insert into experiment39 values('changed-wrapper','T20/male','other',2)")
            self.assertEqual(meta.run(mem),'Unchanged')
        with meta.db()as c:
            self.assertEqual(c.execute('select count(*) from artifacts').fetchone()[0],1)
            record=json.loads(c.execute('select body from artifacts').fetchone()[0])
            self.assertEqual(record['correction43']['n'],450)
            self.assertEqual(len(arena42.jobs(c)[-1]['diagnostics43']['scores']),8)
            self.assertEqual(c.execute('select count(*) from r42_evidence').fetchone()[0],0)
            self.assertEqual(c.execute('select count(*) from registry').fetchone()[0],18)
if __name__=='__main__':unittest.main()
