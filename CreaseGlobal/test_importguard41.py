"""Local, inert import fixtures. No antivirus configuration changes or network requests."""
import csv,io,json,os,sqlite3,tempfile,time,unittest,zipfile
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import core,imports40 as loader,manager35
from sync35 import sha,enc

class Guard(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',self.root/'test-data'))
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('Offline test')))
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE='1'))
        self.av=self.enterContext(patch.object(loader,'_defender',return_value=None))
        self.path=self.root/'one.csv'
        self.header=','.join(loader.COLUMNS)
        self.values='1,2021-02-01,T20,male,1,1,2,3,1,0,1'
        self.row=(self.header+'\n'+self.values).encode()
        self.path.write_bytes(self.row)
    @staticmethod
    def archive(*files):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED)as z:
            for name,body in files:z.writestr(name,body)
        return buf.getvalue()
    def intake(self):return loader.intake(self.path,'Test approved synthetic fixture')
    def hold(self,name,content):
        with self.assertRaises(ValueError):list(loader.structured(name,content))
    def test_scan_nonremediation(self):
        self.av.return_value=self.root/'mock-local-scanner.exe'
        with patch.object(loader.subprocess,'run',return_value=SimpleNamespace(returncode=2))as run:
            self.assertRaises(ValueError,self.intake)
            args=run.call_args.args[0]
            self.assertIn('-DisableRemediation',args)
            self.assertIn('-ScanType',args)
            self.assertEqual(args[args.index('-ScanType')+1],'3')
            self.assertFalse(run.call_args.kwargs.get('shell'))
        self.assertEqual(self.path.read_bytes(),self.row)
        self.assertEqual(loader.report()['files'],[])
        with patch.object(loader.subprocess,'run',return_value=SimpleNamespace(returncode=0)):
            self.assertIn('Local Defender scan completed',self.intake())
            self.assertEqual(loader.report()['files'][0]['defender_scanned'],1)
        self.assertEqual(self.path.read_bytes(),self.row)
    def test_passive_evidence_only(self):
        text='Example curator note · review only'
        self.path.write_text(self.header+',commentary\n'+self.values+','+text,encoding='utf8')
        self.assertIn('No malware clearance',self.intake())
        row=loader.report()['files'][0]
        self.assertEqual((row['not_scanned'],row['commentary']),(1,1))
        with closing(manager35.openlab())as c:
            self.assertNotIn(text,c.execute('select body from games').fetchone()[0])
            self.assertEqual(json.loads(c.execute('select meta from evidence40').fetchone()[0])['commentary'],text)
        self.assertEqual(sorted(x.name for x in self.root.iterdir()),['one.csv','test-data'])
    def test_archive_and_docx(self):
        z=self.archive(('season/one.txt',self.row))
        self.assertEqual(list(loader.structured('season.zip',z))[0][0],self.values.split(','))
        doc='<document><p><t>'+self.header+'</t></p><p><t>'+self.values+'</t></p></document>'
        good=self.archive(('word/document.xml',doc))
        self.assertEqual(list(loader.structured('table.docx',good))[0][0],self.values.split(','))
        self.hold('unknown.docx',self.archive(('word/document.xml',doc),('embeddings/extra.bin',b'opaque')))
        self.hold('extra.zip',self.archive(('ONE.csv',self.row),('one.csv',self.row)))
        self.hold('inner.zip',self.archive(('other.zip',z)))
        self.hold('unsupported.zip',self.archive(('notes.md',b'plain text')))
        self.hold('wrong.zip',self.row)
        self.hold('double.csv',z)
        self.assertEqual(list(self.root.iterdir()),[self.path])
    def test_size_date_and_flat_schema(self):
        with patch.object(loader,'MAX_FILE',32):
            self.assertRaises(ValueError,self.intake)
        with patch.object(loader,'MAX_EXPANDED',32):
            self.assertRaises(ValueError,self.intake)
        sample=dict(zip(loader.COLUMNS,self.values.split(',')))
        self.hold('one.json',json.dumps([dict(sample,unknown='note')]).encode())
        self.hold('two.json',json.dumps([dict(sample,match=[1])]).encode())
        self.hold('future.json',json.dumps([dict(sample,at='2099-01-01T03:04:00Z')]).encode())
        self.hold('timezone.json',json.dumps([dict(sample,at='2021-01-01T02:00:00')]).encode())
        self.path=self.root/'events.json'
        self.path.write_text(json.dumps([dict(sample,at='2021-02-01T02:00:00Z'),
            dict(sample,attempt='2',at='2021-02-01T01:00:00Z')]),encoding='utf8')
        self.assertRaises(ValueError,self.intake)
    def test_changed_artifact(self):
        with closing(sqlite3.connect(':memory:'))as c:
            c.execute('create table custommodels40(job,cohort,sha,artifact,report,counts,proof)')
            blob=b'isolated synthetic artifact'
            h=sha(blob);g={'status':'trained','job':'case','artifact':h}
            group=enc(g).decode()
            c.execute('insert into custommodels40 values(?,?,?,?,?,?,?)',
                ('case','study',h,blob,group,'{}',sha(enc([h,group,'{}']))))
            report={'groups':{'study':g}}
            self.assertIs(loader._verified(c,report),report)
            c.execute("update custommodels40 set artifact=x'00'")
            self.assertRaises(ValueError,loader._verified,c,report)
