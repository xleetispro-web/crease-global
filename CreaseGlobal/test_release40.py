"""Isolated Windows update permissions, real signatures and failure recovery."""
import unittest,tempfile,sqlite3,time,json,os,hashlib
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import release31 as rel,supervisor,crypto40

class Release(unittest.TestCase):
    def setUp(self):
        self.root=d=Path(self.enterContext(tempfile.TemporaryDirectory()))
        (d/'runtime').mkdir()
        (d/'private').mkdir()
        self.db=d/'private'/'crease.db'
        with closing(sqlite3.connect(self.db))as c,c:
            c.execute('create table users(role text)')
            c.execute("insert into users values('owner')")
        self.stage=d/'staging31';self.stage.mkdir()
        self.old=['Start.cmd','bootstrap.py','install.py','DATA.sha256','server.py','runtime/python.exe','backup.py','restore.py','supervisor.py','tls_settings.py','app.js']
        for name in self.old:(d/name).write_bytes(b'old')
        self.manifest(d,self.old)
        (self.stage/'app.js').write_bytes(b'new')
        (self.stage/'view40.py').write_bytes(b'v=4')
        self.files=self.old+['view40.py','release40.json']
        self.package({'notes':'New dashboard','tables':{'cg_ext_alerts':{'v_note':'TEXT'}}})
        self.enterContext(patch('backup.create',return_value=(d/'safe.cgb','test',0)))
        self.enterContext(patch('backup.unpack'))
    def manifest(self,d,names):
        rows=[]
        for name in names:
            p=d/name
            if not p.exists():p=self.root/name
            rows.append(rel.digest(p)+'  '+name)
        (d/'FILES.sha256').write_text('\n'.join(rows))
    def package(self,meta):
        (self.stage/'release40.json').write_text(json.dumps(meta))
        self.manifest(self.stage,self.files)
    def authorize(self):
        rel.authorize(self.root,rel.current(self.stage))
        info=rel.report(self.root)
        self.assertTrue(info['compatible'])
        self.assertIn('Ed25519',info['signature'])
        self.assertEqual(info['notes'],'New dashboard')
        return info['approval']
    def install(self):
        rel.request(self.root,self.authorize())
        self.assertTrue(rel.apply(self.root))
        self.assertEqual((self.root/'app.js').read_bytes(),b'new')
    def test_signature_and_auth(self):
        token=self.authorize()
        old=rel.state(self.root)
        for k,v in [('notes','other'),('edits',[]),('signature','00'*64),('source','undo31-'+'0'*32)]:
            rel.save(self.root,dict(old,**{k:v}))
            self.assertRaises(ValueError,rel.request,self.root,token)
        rel.save(self.root,old)
        (self.stage/'view40.py').write_bytes(b'tampered')
        self.assertRaises(ValueError,rel.request,self.root,token)
        self.assertFalse(rel.pending(self.root))
    def test_rollback_reinstalls_old_files_preserves_new_records(self):
        self.install()
        d=self.root
        rel.confirm(d)
        with closing(sqlite3.connect(self.db))as c,c:
            c.execute("insert into cg_ext_alerts values('record','after switch')")
            c.execute("insert into users values('customer')")
        info=rel.report(d)
        self.assertIn('rollback',info)
        self.assertEqual(info['backup'],'safe.cgb')
        rel.request(d,info['rollback'])
        self.assertRaises(ValueError,rel.request,d,info['rollback'])
        self.assertTrue(rel.apply(d))
        rel.confirm(d)
        self.assertEqual((d/'app.js').read_bytes(),b'old')
        self.assertFalse((d/'view40.py').exists())
        self.assertEqual(len(rel.report(d)['history']),1)
        with closing(sqlite3.connect(self.db))as c:
            self.assertEqual(c.execute('select count(*) from users').fetchone()[0],2)
            self.assertEqual(c.execute('select v_note from cg_ext_alerts').fetchone()[0],'after switch')
    def test_early_boot_failure(self):
        self.install()
        with patch.object(supervisor,'ROOT',self.root),patch.object(supervisor,'_monitor',side_effect=[RuntimeError(),'restored']):
            self.assertEqual(supervisor.monitor('foreground'),'restored')
        self.assertEqual((self.root/'app.js').read_bytes(),b'old')
        self.assertFalse((self.root/'release40.json').exists())
        self.assertEqual(rel.report(self.root)['status'],'Rolled back')
    def test_bad_migrations_refused_before_approval(self):
        for tables in [{'users':{'v_secret':'TEXT'}},{'cg_ext_x':{'id':'TEXT'}},{'cg_ext_x':{'v_col':'TEXT UNIQUE'}}]:
            self.package({'tables':tables})
            self.assertRaises(ValueError,rel.authorize,self.root,rel.current(self.stage))
        with closing(sqlite3.connect(self.db))as c:
            self.assertEqual(c.execute('select name from sqlite_master').fetchall(),[('users',)])
    def test_expired_and_recheck(self):
        key=self.authorize()
        with patch.object(time,'time',return_value=time.time()+86500):
            self.assertRaises(ValueError,rel.request,self.root,key)
        rel.request(self.root,key)
        (self.stage/'view40.py').write_bytes(b'altered')
        self.assertFalse(rel.apply(self.root))
        self.assertEqual((self.root/'app.js').read_bytes(),b'old')
    def test_no_model_channel(self):
        (self.stage/'candidate.json').write_text('{}')
        self.manifest(self.stage,[*self.files,'candidate.json'])
        self.assertRaises(ValueError,rel.authorize,self.root,rel.current(self.stage))
    def test_signer(self):
        pub,sig=crypto40.attest(os.urandom(32),b'pm')
        crypto40.authenticate(pub,b'pm',sig)
        self.assertRaises(ValueError,crypto40.authenticate,pub,b'x',sig)
        self.assertRaises(ValueError,crypto40.authenticate,pub,b'pm',sig[::-1])
