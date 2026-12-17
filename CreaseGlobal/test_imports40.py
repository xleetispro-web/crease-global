"""Temporary laptop profile. Synthetic legal deliveries test supervision, never accuracy."""
import csv,datetime as dt,json,os,random,tempfile,unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import auto37,core,imports40,manager35,customsix40
from sync35 import sha

class ManagerCycle(unittest.TestCase):
    basis='Synthetic fixtures for tests only'
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.root=Path(tmp)
        self.enterContext(patch.object(core,'DATA',self.root/'isolated'))
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE='1'))
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('Offline test')))
        self.inbox=self.root/'inbox';self.inbox.mkdir()
        self.manager=manager35.local()
    def write(self,name,site,number):
        path=self.inbox/name
        with path.open('w',encoding='utf8',newline='') as file:
            w=csv.writer(file)
            w.writerow(imports40.COLUMNS+(['competition','ground','team','bat','non_striker']if site else []))
            for m in range(1,number+1):
                i=m+(0 if site else 1000)
                day=(dt.date(2018,1,1)+dt.timedelta(days=m//2)).isoformat()
                rng=random.Random(i)
                wickets=set(rng.sample(range(1,120),6))
                a,z,next_id=1,2,3
                for j in range(1,121):
                    r=0 if j in wickets else rng.choice((0,1,1,2,4,6))
                    w.writerow([i,day,'T20','male'if site else 'female',1,j,a,30+(j-1)//6%5,r,int(j in wickets),1]+
                        (['Synthetic series','Site '+str(m%4),'Team '+str(m%3),r,z]if site else []))
                    if j in wickets:a=next_id;next_id+=1
                    if (r%2==1)!=(j%6==0):a,z=z,a
        return path
    def step(self):
        with manager35.guard():return imports40.tick()
    def test_queue_restart(self):
        full=self.write('full.csv',True,160)
        partial=self.write('reduced.txt',False,160)
        preview=imports40.intake(self.inbox,self.basis,preview=True)
        pin=preview.split('Review ID ')[-1]
        self.assertEqual(len(pin),64)
        self.assertEqual(imports40.report().get('files',[]),[])
        with self.assertRaises(ValueError):imports40.intake(self.inbox,self.basis,pin='0'*64)
        with closing(manager35.openlab())as c:
            self.assertEqual(c.execute('select count(*) from games').fetchone()[0],0)
        self.assertIn('38400 new attempts',imports40.intake(self.inbox,self.basis,pin=pin))
        self.assertEqual(imports40.report()['state'],'Training queued')
        self.assertEqual(self.step(),'Inactive')
        (self.manager/'auto').touch()
        (core.DATA/'server35.flag').touch()
        self.assertEqual(self.step(),'Inactive')
        (core.DATA/'server35.flag').unlink()
        (self.manager/'pause').touch()
        self.assertEqual(self.step(),'Inactive')
        (self.manager/'pause').unlink()
        self.assertFalse(auto37.disabled())
        with manager35.guard():
            self.assertEqual(auto37.step(),'trained')
        report=imports40.report()
        self.assertEqual(report['state'],'trained')
        self.assertEqual(len(report['groups']['T20/male']['engines']),6)
        self.assertEqual(len(report['groups']['T20/female/no-site/total-only']['engines']),5)
        self.assertEqual(len(report['files']),2)
        self.assertTrue(all(f['timestamps']==0 and f['at']>0 for f in report['files']))
        for path in (full,partial):
            audit=report['used'][sha(path.read_bytes())]
            self.assertEqual(audit['rows'],19200)
            self.assertEqual(audit['features'],audit['rows'])
            self.assertEqual(sum(audit[s]for s in customsix40.PHASES),audit['eligible'])
        with patch.object(customsix40,'train',side_effect=AssertionError('Repeated training')):
            self.assertEqual(self.step(),'Waiting')
            self.assertIn('0 new attempts',imports40.intake(self.inbox,self.basis))
            self.assertEqual(self.step(),'Waiting')
            with closing(manager35.openlab())as c,c:
                self.assertEqual(imports40.fit(c)['groups'],report['groups'])
                self.assertEqual(c.execute('select count(*)from fits40').fetchone()[0],1)
                self.assertEqual(c.execute('select count(*)from custommodels40').fetchone()[0],2)
                for checksum,blob in c.execute('select sha,artifact from custommodels40'):
                    self.assertEqual(checksum,sha(blob))
        self.assertFalse((core.DATA/'crease.db').exists())
    def test_retry_and_insufficient(self):
        self.write('few.csv',True,4)
        imports40.intake(self.inbox,self.basis)
        (self.manager/'auto').touch()
        with patch.object(customsix40,'train',side_effect=RuntimeError('injected worker interruption')):
            with self.assertRaises(RuntimeError):self.step()
        self.assertEqual(self.step(),'Waiting')
        with closing(manager35.openlab())as c,c:
            self.assertEqual(c.execute('select fail,error from backlog40').fetchone(),(1,'RuntimeError'))
            c.execute('update backlog40 set due=0')
        self.assertEqual(self.step(),'pending')
        self.assertEqual(self.step(),'Waiting')
        first=imports40.report()
        self.assertEqual(first['files'][0]['features'],0)
        self.assertEqual(first['groups']['T20/male']['status'],'pending')
    def test_parser(self):
        keys=imports40.COLUMNS
        values=['1','2019-02-07','T20','male','1','1','1','2','2','0','1']
        csvbody=(','.join(keys)+'\n'+','.join(values)).encode()
        raw=json.dumps([dict(zip(keys,values))]).encode()
        self.assertEqual(list(imports40.structured('small.json',raw)),[(values,{})])
        import zipfile,io
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w')as z:z.writestr('data.csv',csvbody)
        self.assertEqual(list(imports40.structured('one.zip',buf.getvalue())),[(values,{})])
        pdf=b'%PDF-1.4\n<<>>\nstream\n('+csvbody.replace(b'\n',b') Tj\n(')+b') Tj\nendstream\n%%EOF'
        self.assertEqual(list(imports40.structured('sample.pdf',pdf)),[(values,{})])
        with self.assertRaises(ValueError):list(imports40.structured('bad.pdf',pdf.replace(b'<<>>',b'<</Encrypt>>')))
        with self.assertRaises(ValueError):list(imports40.structured('bad.csv',csvbody.replace(b'match,',b'date,')))
