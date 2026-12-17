"""Offline two-directory recovery tests. Use only temporary databases and synthetic keys."""
from contextlib import closing
import os,sqlite3,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
import offsite38 as b,worker

class Offsite(unittest.TestCase):
    def setUp(self):
        scratch=Path(self.enterContext(tempfile.TemporaryDirectory()))
        root=scratch/'app';dest=scratch/'independent'
        self.data=root/'private';self.dest=dest
        self.data.mkdir(parents=True);dest.mkdir()
        self.enterContext(patch.object(b,'ROOT',root))
        self.enterContext(patch.object(b.core,'DATA',self.data))
        self.enterContext(patch.object(worker,'offline',return_value=False))
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('Test is local only')))
        def assets(p):
            return ''.join(b.backup.tls.sha(root/k)+'  '+k+'\n'for k in p).encode()
        for name in b.bootstrap.DATABASES:(root/name).write_bytes(os.urandom(100))
        (root/'DATA.sha256').write_bytes(assets(b.bootstrap.DATABASES))
        (root/'engine_models.json.gz').write_bytes(os.urandom(1050000))
        (root/'FILES.sha256').write_bytes(assets(['engine_models.json.gz','DATA.sha256']))
        self.secret=os.urandom(32).hex()
        self.key=os.urandom(32).hex()
        b.vault.write(self.data/'owner.dpapi',self.key)
        with closing(sqlite3.connect(self.data/'crease.db'))as db,db:
            db.executescript('''pragma user_version=2;
            create table chain(seq,kind,id,pos,hash);
            create table predictions(id,pos);
            create table outcomes(id,pos);
            create table users(role,token);
            create table beta_accounts(email,status);
            insert into beta_accounts values('private person','Premium');
            create table major_fixtures(body);
            insert into major_fixtures values('transient source');''')
            db.execute("insert into users values('owner',?)",(b.sync35.sha(self.key.encode()),))
        with closing(sqlite3.connect(self.data/'memory37.db'))as db:
            db.executescript("create table people(id);insert into people values(35);")
        (self.data/'research31.db').write_bytes(b'restricted')
        with closing(sqlite3.connect(self.data/'observed32.db'))as db:
            db.executescript("create table observations(feed,expires);insert into observations values('Wikinews',null),('temporary',55);")
        models=self.data/'models/conditions';models.mkdir(parents=True)
        (models/'state.json').write_bytes(b'{}')
        (models/'training.lock').write_bytes(b'')

    def first(self):
        b.configure(self.dest,self.secret,True)
        self.assertTrue(b.report()['configured'])
        self.assertEqual(b.tick()['state'],'Verified in synchronized folder')
        a=b.report()
        self.assertFalse(a['remote_confirmed'])
        self.assertEqual(b.tick()['state'],'Waiting')
        return a
    def test_schedule(self):
        a=self.first()
        self.assertGreater(a['bytes'],1000000)
        self.assertEqual(a['stored_bytes'],a['bytes'])
        self.assertEqual(a['bytes'],sum(p.stat().st_size for p in Path(a['location']).parent.iterdir()))
        self.assertEqual(a['kind'],'Full')
        for p in self.dest.rglob('*'):
            if p.is_file():
                self.assertNotIn(self.key.encode(),p.read_bytes())
                self.assertNotIn(b'private person',p.read_bytes())
        with closing(sqlite3.connect(self.data/'memory37.db'))as db,db:
            db.execute('insert into people values(36)')
        with patch.object(b.time,'time',return_value=a['next']+1):b.tick()
        c=b.report()
        self.assertEqual(c['kind'],'Incremental')
        self.assertLess(c['bytes'],a['bytes']//2)
        self.assertEqual(c['generation'],a['generation'])
        b.recover(c['location'],self.secret,c['sha'])
        self.assertEqual(b.report()['recovery']['sha'],c['sha'])
        with patch.object(b.time,'time',return_value=a['full']+8*b.DAY):b.tick()
        d=b.report()
        self.assertNotEqual(d['generation'],a['generation'])
        self.assertEqual(d['kind'],'Full')
        self.assertEqual(b.recover(a['location'],self.secret,a['sha'])['files'],a['files'])
    def test_corruption(self):
        a=self.first()
        p=next(self.dest.rglob('*.enc'))
        raw=p.read_bytes()
        p.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        self.assertRaises(ValueError,b.recover,a['location'],self.secret,a['sha'])
        self.assertRaises(ValueError,b.recover,a['location'],self.secret,'0'*64)
        self.assertRaises(ValueError,b.recover,a['location'],'wrong',a['sha'])
        with patch.object(b.time,'time',return_value=a['next']+1):b.tick()
        self.assertTrue(b.report()['state'].startswith('Retry'))
        self.assertEqual(a['sha'],b.report()['sha'])
        self.assertEqual(len(list(self.dest.rglob('*.cg38'))),1)
    def test_activate(self):
        a=self.first()
        self.assertRaises(ValueError,b.recover,a['location'],self.secret,a['sha'],True)
        original=(self.data/'owner.dpapi').read_bytes()
        self.data.rename(self.data.parent/'earlier')
        data=b.ROOT/'world.db'
        copy=data.read_bytes()
        data.rename(b.ROOT/'world.bak')
        transform=b.vault.transform
        def account_moved(raw,encrypt):
            if not encrypt and raw==original:raise OSError()
            return transform(raw,encrypt)
        with patch.object(b.vault,'transform',side_effect=account_moved):
            r=b.recover(a['location'],self.secret,a['sha'],True)
        self.assertNotEqual((self.data/'owner.dpapi').read_bytes(),original)
        self.assertTrue(r['activated'])
        self.assertEqual(copy,data.read_bytes())
        self.assertEqual((self.data/'models/conditions/state.json').read_bytes(),b'{}')
        self.assertFalse((self.data/'models/conditions/training.lock').exists())
        with closing(sqlite3.connect(self.data/'observed32.db'))as c:
            self.assertEqual(c.execute('select feed from observations').fetchall(),[('Wikinews',)])
        self.assertTrue((self.data/b.backup.tls.REVIEW).is_file())
        self.assertFalse((self.data/'research31.db').exists())
        self.assertFalse((self.data/b.CONFIG).exists())
        self.assertEqual(b.vault.read(self.data/'owner.dpapi'),self.key)
        with closing(sqlite3.connect(self.data/'crease.db'))as c:
            self.assertEqual(c.execute('select count(*) from major_fixtures').fetchone()[0],0)
            self.assertEqual(c.execute('select status from beta_accounts').fetchone()[0],'Premium')
        with closing(sqlite3.connect(self.data/'memory37.db'))as c:
            self.assertEqual(c.execute('select id from people').fetchone()[0],35)
    def test_wrong_owner(self):
        b.configure(self.dest,self.secret,True)
        b.vault.write(self.data/'owner.dpapi',os.urandom(32).hex())
        self.assertIn('Retry',b.tick()['state'])
        self.assertFalse(list(self.dest.rglob('*.cg38')))
    def test_consent(self):
        self.assertEqual(b.tick()['state'],'No scheduled destination')
        self.assertRaises(ValueError,b.configure,self.dest,self.secret,False)
        self.assertRaises(ValueError,b.configure,self.data,self.secret,True)
        self.assertRaises(ValueError,b.configure,self.dest,'short',True)
        self.assertFalse(b.report()['enabled'])
    def test_interrupted(self):
        b.configure(self.dest,self.secret,True)
        with patch.object(b,'publish',side_effect=OSError('Interrupted')):
            self.assertIn('Retry',b.tick()['state'])
        self.assertFalse(list(self.dest.rglob('*.cg38')))
        self.assertNotIn('Interrupted',str(b.report()))
        with patch.object(b.time,'time',return_value=b.report()['next']+1):
            self.assertEqual(b.tick()['state'],'Verified in synchronized folder')
