"""Isolated Windows training and two-profile transport checks. No provider calls."""
import time,tempfile,io,zipfile,unittest,json,sqlite3,os
from contextlib import closing
from unittest.mock import patch
from pathlib import Path
import manager35 as m,sync35 as s,core
class Manager(unittest.TestCase):
 def setUp(self):
    self.tmp=Path(self.enterContext(tempfile.TemporaryDirectory()))
    self.laptop=self.tmp/'Laptop A';self.rdp=self.tmp/'Server B';self.exchange=self.tmp/'shared storage'
    self.exchange.mkdir()
    self.enterContext(patch.object(core,'DATA',self.laptop))
    self.enterContext(patch("socket.getaddrinfo",side_effect=AssertionError('offline only')))
    self.key=os.urandom(32).hex()
    self.rows=[[i,'2024-03-0'+str(i),'ODI','female',1,j,77+j,55,j%3,int(j==5),1]for i in range(1,6) for j in range(1,6)]
    self.text=(','.join(m.COLUMNS)+'\n'+'\n'.join(','.join(map(str,row))for row in self.rows)).encode()
 def test_research_restore(self):
    path=self.tmp/'supplied.csv'
    path.write_bytes(self.text)
    params={'path':str(path),'basis':'Owner-2026','rights':False}
    self.assertIn('Held',m.main('import',params))
    params['rights']=True
    self.assertIn('25 new',m.main('import',params))
    self.assertIn('0 new',m.main('import',params))
    self.assertIn('fitted',m.main('train',dict(mode='Custom Dataset Training')))
    self.assertIn('Training 20',m.main('resume',{}))
    m.main('backup',{})
    with closing(m.openlab())as c,c:
        more=[[i,'2024-03-0'+str(i),*r[2:]]for i in [6,7]for r in self.rows[:5]]
        m.ingest(c,more,'test')
        m.custom(c)
    self.assertIn('restored',m.main('rollback',{}))
    self.assertIn('restored',m.main('restore',{}))
    with closing(m.openlab())as c:
        self.assertEqual(5,c.execute('select count(*) from games').fetchone()[0])
    bad=sorted(m.local().glob('backup-*.db'))[-1]
    bad.write_bytes(b'corrupt')
    self.assertRaises(ValueError,m.restore)
    m.main('pause',{})
    self.assertRaises(m.Paused,m.progress,'test')
 def test_files(self):
    doc=b'<d xmlns="urn:test">'+b''.join(b'<p><t>'+v+b'</t></p>'for v in self.text.splitlines())+b'</d>'
    def archive(name,body):
        f=io.BytesIO()
        with zipfile.ZipFile(f,'w') as z:z.writestr(name,body)
        return f.getvalue()
    for fn,body in [('a.txt',self.text),('a.json',json.dumps([dict(zip(m.COLUMNS,row))for row in self.rows]).encode()),
        ('a.zip',archive('a.csv',self.text)),('a.docx',archive('word/document.xml',doc))]:
        self.assertEqual(25,len(list(m.parse(fn,body))))
    with closing(m.openlab())as db:
        self.assertRaises(ValueError,m.ingest,db,self.rows[1:],'test')
        self.assertRaises(ValueError,m.ingest,db,[[*self.rows[0][:7],78,1,0,1]],'test')
    with self.assertRaises(ValueError):list(m.parse('a.zip',archive('credentials.key',b'blocked')))
 def test_transfer(self):
    s.configure(self.exchange,'Laptop',self.key,True)
    laptop=s.config()
    self.assertNotIn(self.key.encode(),(s.local()/'pair.dpapi').read_bytes())
    with patch.object(core,'DATA',self.rdp):
        s.configure(self.exchange,'Server',self.key,True)
        server=s.config()
        self.assertRaises(ValueError,m.train,'Incremental Training')
        self.assertIn('0 authorized',m.synchronize())
        import incremental31
        now=time.time()
        def iso(t):return time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime(t))
        permit=dict(owner_approved=True,retention=True,private_transfer=True,internal_model_training=True,commercial_use=False,
             start='2024-02-01T00:00:00Z',delete_by=iso(now+600),fixtures=list(range(1,6)),
             written_basis='Replay fixture in temporary directories only.')
        self.assertRaises(ValueError,s.release,'closed',self.rows,server,now+300)
        (self.rdp/'sportmonks-research31.json').write_text(json.dumps(permit))
        grant=incremental31.rights(self.rdp,now)
        s.release('closed',self.rows,server,now+300,grant['token'])
    self.assertIsNone(s.receive('closed',laptop))
    (self.laptop/'sportmonks-research31.json').write_text(json.dumps(permit))
    self.assertIn('25 authorized',m.synchronize())
    self.assertIn('No changed',m.synchronize())
    packet=self.exchange/'closed.cg35'
    self.assertNotIn(b'2024-03-01',packet.read_bytes())
    self.assertRaises(ValueError,s.receive,'closed',dict(laptop,key=os.urandom(32).hex()))
    data=bytearray(packet.read_bytes());data[-7]^=1;packet.write_bytes(data)
    self.assertRaises(ValueError,s.receive,'closed',laptop)
    self.assertIn('sent',s.deploy(laptop))
    self.assertIn('Verified current',s.deploy(server))
    s.release('pinned',{'bad':'unsafe'},laptop,time.time()+60)
    self.assertRaises(ValueError,s.deploy,server)
 def test_checkpoint(self):
    with m.guard():
        self.assertRaises(ValueError,m.main,'train',dict(mode='Incremental Training'))
    with patch('shutil.disk_usage')as check:
        check.return_value.free=1
        self.assertRaises(ValueError,m.space,1)
