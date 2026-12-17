"""No network, external cloud credentials or live data. Exercise the real encrypted archive and restore."""
from contextlib import closing
from urllib.parse import parse_qs,urlsplit,unquote
from unittest.mock import patch
from pathlib import Path
import json,os,sqlite3,unittest
import test_offsite38,firebase40 as f,offsite38 as b,backup

def policy(conf):
    return dict(name=conf['bucket'],storageClass='STANDARD',
        iamConfiguration=dict(publicAccessPrevention='enforced',uniformBucketLevelAccess=dict(enabled=True)),
        lifecycle=dict(rule=[dict(action={'type':'Delete'},
          condition={'matchesPrefix':[conf['prefix']],'age':conf['retention_days']+7})]))

class Cloud(unittest.TestCase):
    first=test_offsite38.Offsite.first
    def setUp(self):
        test_offsite38.Offsite.setUp(self)
        self.cfg=dict(key={'private_key':'never-export-this-fake-value'},enabled=True,bucket='test-quota.firebasestorage.app',
            prefix='crease-test/',retention_days=14,calls=10000,storage=20*f.MB,egress=900*f.MB)
        self.docs=policy(self.cfg);self.values={};self.written=[]
        self.bucket=f.Bucket(self.cfg,{},True)
        self.stop_after=None;self.bad_readback=False
        fetch=self.fetch
        self.enterContext(patch.object(f.Bucket,'call',lambda bucket,*a,**k:fetch(*a,**k)))
    def connect(self):
        self.cfg['root_salt']=b.config()['salt']
        b.save(f.CFG,self.cfg);b.save(f.STATUS,dict(destination=self.bucket.url))
    def fetch(self,method,path,body=None,limit=f.MB):
        parts=urlsplit(path);query=parse_qs(parts.query)
        def meta(name):
            value=self.values[name]
            return dict(name=name,size=len(value),md5Hash=f.md5(value),generation=1)
        if method=='POST':
            self.assertEqual(parts.path,'/upload'+self.bucket.path+'/o')
            self.assertEqual(query['ifGenerationMatch'],['0'])
            if self.stop_after is not None and len(self.values)>=self.stop_after:raise TimeoutError()
            name=query['name'][0]
            self.assertNotIn(name,self.values)
            self.values[name]=body;self.written.append(name)
            return b.backup.encode(meta(name))
        self.assertEqual(method,'GET')
        if path==self.bucket.path:return b.backup.encode(self.docs)
        if parts.path==self.bucket.path+'/o':
            self.assertEqual(query['prefix'],[self.cfg['prefix']])
            names=list(self.values)
            if len(names)>2 and 'pageToken' not in query:
                return b.backup.encode(dict(items=[meta(k)for k in names[:2]],nextPageToken='page+2'))
            return b.backup.encode(dict(items=[meta(k)for k in names[2 if 'pageToken' in query else 0:]]))
        name=unquote(parts.path.split('/o/')[1])
        self.assertEqual(query,{'alt':['media']})
        data=self.values[name]
        self.assertLessEqual(len(data),limit)
        return b'bad' if self.bad_readback else data

    def test_remote_simulation_roundtrip_privacy_and_reuse(self):
        a=self.first()
        self.connect()
        b.tick()
        s=b.report()
        self.assertTrue(s['remote_confirmed'])
        self.assertTrue(self.written[-1].endswith('.cg38'))
        count=len(self.written)
        for raw in self.values.values():
            self.assertNotIn(b'private person',raw)
            self.assertNotIn(self.key.encode(),raw)
        self.assertNotIn('never-export',json.dumps(s))
        suffix=s['firebase']['location'].removeprefix(self.bucket.url)
        dest=self.dest.parent/'differentpc';dest.mkdir()
        path=f.retrieve(self.bucket,suffix,a['sha'],self.secret,dest)
        self.assertEqual(b.recover(path,self.secret,a['sha'])['files'],a['files'])
        self.assertEqual(b.report()['recovery']['sha'],a['sha'])
        b.tick()
        self.assertEqual(len(self.written),count)
        b.notify()
        b.tick()
        second=b.report()
        self.assertTrue(second['remote_confirmed'])
        self.assertNotEqual(second['sha'],a['sha'])
        self.assertLess(second['firebase']['uploaded'],count)
        for title,p,digest in b.files():self.assertNotIn(p.name,(f.CFG,f.STATUS))
        (self.data/'models/conditions/state.json').write_bytes(b'{"new":1}')
        b.tick()
        self.assertNotEqual(second['sha'],b.report()['sha'])

    def test_stalled_upload_and_bad_manifest_retry(self):
        a=self.first()
        self.connect()
        self.stop_after=2;b.tick()
        self.assertFalse(b.report()['remote_confirmed'])
        self.assertTrue(b.report()['firebase']['state'].startswith('Retry'))
        self.assertFalse(any(k.endswith('.cg38')for k in self.values))
        self.stop_after=None
        self.bad_readback=True
        b.save(f.STATUS,dict(b.config(f.STATUS),next=0));b.tick()
        self.assertFalse(b.report()['remote_confirmed'])
        self.assertEqual(b.report()['sha'],a['sha'])
        self.bad_readback=False
        b.save(f.STATUS,dict(b.config(f.STATUS),next=0));b.tick()
        self.assertTrue(b.report()['remote_confirmed'])
        self.assertEqual(b.report()['firebase']['uploaded'],0)
        self.assertEqual(len(set(self.written)),len(self.written))
    def test_denials(self):
        self.first()
        self.connect()
        self.assertRaises(ValueError,self.bucket.path_for,'../other')
        self.assertRaises(ValueError,f.destination,'private.example.com','crease-laptop/')
        for key,val in (('storageClass','COLDLINE'),('softDeletePolicy',{'retentionDurationSeconds':600}),
                        ('versioning',{'enabled':True}),('iamConfiguration',{}),('lifecycle',{})):
            self.assertRaises(f.Retention,f.valid_policy,self.cfg,dict(self.docs,**{key:val}))
        self.docs['storageClass']='ARCHIVE'
        b.tick()
        self.assertIn('Retention',b.report()['firebase']['state'])
        self.assertEqual(self.written,[])
        self.assertRaises(f.Budget,f.budget,self.cfg,{},'calls',9001)
        self.assertRaises(f.Budget,f.budget,self.cfg,{},'egress',901*f.MB)
        conf=dict(self.cfg,storage=200)
        self.docs=policy(conf)
        self.assertRaises(f.Budget,f.replicate,f.Bucket(conf,{},True),b.config(),b.report())
        self.assertEqual(self.written,[])
    def test_private_snapshot_and_offsite_scrub(self):
        (self.data/'audience40.db').write_bytes(b'IP history')
        with closing(sqlite3.connect(self.data/'crease.db'))as c,c:
            for t in backup.EPHEMERAL|{'portal40','account40','orders40'}:
                c.execute('create table '+t+'(message text)')
                c.execute('insert into '+t+' values (?)',(t,))
        output,pin,head=backup.create(b.ROOT)
        copy=b.ROOT/'readback';copy.mkdir()
        backup.unpack(b.ROOT,output,pin,copy)
        self.assertFalse((copy/'audience40.db').exists())
        self.first()
        with b.snapshot(self.data/'crease.db',copy)as snapshot:
            for path in (snapshot,copy/'crease.db'):
                with closing(sqlite3.connect(path))as c:
                    for t in backup.EPHEMERAL:self.assertEqual(c.execute('select * from '+t).fetchall(),[])
                    for t in ('account40','portal40','orders40'):self.assertEqual(c.execute('select * from '+t).fetchall(),[(t,)])
        with closing(sqlite3.connect(self.data/'crease.db'))as c:
            self.assertEqual(c.execute('select count(*) from logins40').fetchone()[0],1)
if __name__=='__main__':unittest.main()
