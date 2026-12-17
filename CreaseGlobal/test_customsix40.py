"""Synthetic mechanics tests only. No scored claim or access to the installed library."""
import datetime as dt,json,sqlite3,unittest,random
from unittest.mock import patch
import archive29,customsix40 as research,features29,manager35,train29
from sync35 import sha,enc

class CustomSix(unittest.TestCase):
    def setUp(self):
        self.c=c=sqlite3.connect(':memory:');self.addCleanup(c.close)
        manager35.table(c)
        c.execute('create table importgames40(game integer primary key,digest text)')
        self.assertEqual(research.train(c)['status'],'pending')
    def fill(self,site=True,coarse=False,number=160):
        c=self.c
        for m in range(1,number+1):
            day=(dt.date(2019,1,1)+dt.timedelta(days=m//2)).isoformat()
            rows=[];rng=random.Random(m)
            wickets=set(rng.sample(range(1,120),6))
            a=1;z=2;inc=3
            for j in range(1,121):
                runs=0 if j in wickets else rng.choice((0,1,2,4,0,1,6))
                rows.append([m,day,'T20','female',1,j,a,100+(j-1)//6%5,runs,int(j in wickets),1])
                meta=dict(non_striker=z)
                if not coarse:meta['bat']=runs
                if site and j==1:meta.update(ground='Ground '+str(m%5),competition='Sample',team='Side '+str(m%4))
                c.execute('insert into evidence40 values(?,?,?,?)',(m,1,j,json.dumps(meta)))
                if j in wickets:a=inc;inc+=1
                if (runs%2==1)!=(j%6==0):a,z=z,a
            self.assertEqual(manager35.ingest(c,rows,'synthetic'),120)
            c.execute('insert into importgames40 values(?,?)',(m,sha(enc(m//20))))
    def test_full(self):
        self.fill()
        c=self.c
        out=research.train(c)
        self.assertEqual(out['status'],'trained',out.get('groups',{}))
        self.assertTrue(out['changed'])
        group=out['groups']['T20/female']
        self.assertEqual(group['engines'],list(features29.NAMES))
        self.assertAlmostEqual(sum(group['weights'].values()),1.)
        self.assertEqual(group['test'],sum(z['test']for z in out['files'].values()))
        self.assertEqual(group['fit'],sum(z['fit']for z in out['files'].values()))
        self.assertEqual(group['cal'],sum(z['cal']for z in out['files'].values()))
        self.assertEqual(19200,sum(x['features']for x in out['files'].values()))
        chronology=group['chronology']
        for a,b in zip(research.PHASES,research.PHASES[1:]):
            self.assertLess(chronology[a][1],chronology[b][0])
        for name in features29.NAMES:self.assertEqual(group['scores'][name]['n'],group['test'])
        self.assertFalse(group['promoted'])
        self.assertFalse(c.execute('select * from selected').fetchone())
        with patch.object(train29,'merge',side_effect=AssertionError('repeated training')):
            cached=research.train(c)
        self.assertFalse(cached['changed'])
        self.assertEqual(cached['files'],out['files'])
        artifact=c.execute('select artifact from custommodels40').fetchone()[0]
        self.assertEqual(sha(artifact),group['artifact'])
        model=archive29.unpack(artifact)
        self.assertTrue(model['trees'] and model['six'] and model['boot'] and model['context'])
        self.assertNotIn('over',model)
        # Changing outcomes exclusively in the holdout cannot change the fitted artifact.
        game=c.execute('select body,day from games where id=160').fetchone()
        innings=json.loads(game[0]);record=innings[0][1][-1]
        record[2]=0;record[3]=1
        c.execute("update games set body=?,hash=? where id=160",(json.dumps(innings),sha(enc([game[1],'T20','female',innings]))))
        c.execute("""update evidence40 set meta='{"bat":0}' where game=160 and attempt=120""")
        again=research.train(c)
        self.assertTrue(again['changed'])
        updated=again['groups']['T20/female']
        self.assertEqual(updated['artifact'],group['artifact'])
        self.assertNotEqual(updated['scores']['Combined']['events'],group['scores']['Combined']['events'])
    def test_reduced(self):
        self.fill(site=False,coarse=True)
        out=research.train(self.c)
        g=out['groups']['T20/female/no-site/total-only']
        self.assertEqual(g['status'],'trained')
        self.assertNotIn('Context',g['weights'])
        self.assertNotIn('Context',g['scores'])
        self.assertEqual(len(g['weights']),5)
        self.assertEqual(sum(x['eligible']for x in out['files'].values()),19200)
    def test_insufficient_and_bad_data(self):
        self.fill(number=5)
        c=self.c
        c.execute('delete from importgames40 where game=1')
        c.execute("update games set hash='' where id=2")
        c.execute("""update evidence40 set meta='{"wide":1}' where game=3 and attempt=12""")
        c.execute("""update evidence40 set meta='{"target":4}' where game=4 and attempt=12""")
        out=research.train(c)
        self.assertEqual(out['status'],'pending')
        self.assertEqual(sum(out['rejected_matches'].values()),3)
        self.assertEqual(sum(z['rows']for z in out['files'].values()),480)
        self.assertEqual(sum(z['fit']for z in out['files'].values()),0)
        self.assertEqual(sum(z['eligible']for z in out['files'].values()),120)
        self.assertFalse(c.execute('select * from custommodels40').fetchone())
