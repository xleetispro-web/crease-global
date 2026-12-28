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
    def test_recover_provisioned_profiles_without_replacing_local_data(self):
        import player54
        pins={}
        for name in b.compact_pins():
            src=b.ROOT/name
            src.write_bytes(os.urandom(200))
            pins[name]=b.backup.tls.sha(src)
        with patch.object(b,'compact_pins',return_value=pins):
            a=self.first()
            self.data.rename(b.ROOT/'prior')
            (b.ROOT/'open54.sqlite').rename(b.ROOT/'saved')
            (b.ROOT/'style54.json').write_bytes(b'newer')
            with self.assertRaises(ValueError):b.recover(a['location'],self.secret,a['sha'],True)
            self.assertFalse(self.data.exists())
            self.assertFalse((b.ROOT/'open54.sqlite').exists())
            self.assertEqual((b.ROOT/'style54.json').read_bytes(),b'newer')
            (b.ROOT/'style54.json').rename(b.ROOT/'newer')
            b.recover(a['location'],self.secret,a['sha'],True)
            for name,pin in pins.items():b.compact_ok(b.ROOT/name,pin)
    def test_no_unpinned_or_writable_profile_export(self):
        p=b.ROOT/'open54.sqlite'
        p.write_bytes(b'not an approved profile')
        with self.assertRaises(ValueError):list(b.files())
        with patch.object(b,'compact_pins',return_value={p.name:b.backup.tls.sha(p)}):
            (b.ROOT/'open54.sqlite-wal').write_bytes(b'busy')
            with self.assertRaises(ValueError):list(b.files())
    def test_open_wal_recovers_sealed_prediction_and_policy_only(self):
        # Deliberately leave an uncommitted write and an ephemeral feed record.
        # A straight file copy would miss the committed journal on this connection.
        import json,major_research,sports_news
        policy={'review':'test-only','limit':31}
        (self.data/'policy.json').write_text(json.dumps(policy))
        forecast='{"wicket":0.072,"kind":"controlled"}'
        with closing(sqlite3.connect(self.data/'crease.db')) as origin:
            self.assertEqual(origin.execute('pragma journal_mode=wal').fetchone()[0],'wal')
            origin.executescript("""
                create table matches(id primary key,meta);
                insert into matches values('sample','controlled replay');
                drop table chain;
                create table chain(seq integer primary key,kind,id,pos,hash);
                alter table predictions add column data;
            """)
            major_research.init(origin)
            sports_news.init(origin)
            with origin:
                origin.execute("insert into sm_shadow values(1,1,1,1,1,1,1,2,'short-lived','sample')")
                origin.execute("insert into sm_publication values(1,1,'sample')")
                origin.execute("insert into news(number,summary) values(1,'short-lived')")
                origin.execute("insert into predictions values('sample',42,?)",(forecast,))
                b.integrity.append(origin,'predictions','sample',42)
            head=b.integrity.verify(origin)
            origin.execute("insert into predictions values('sample',43,'uncommitted')")
            receipt=self.first()
            origin.rollback()
            for table in ('sm_shadow','sm_publication','news'):
                self.assertEqual(origin.execute('select count(*) from '+table).fetchone()[0],1)
                with self.assertRaisesRegex(sqlite3.IntegrityError,'append only'):
                    origin.execute('delete from '+table)
        self.data.rename(self.data.parent/'original')
        out=b.recover(receipt['location'],self.secret,receipt['sha'],True)
        self.assertEqual(out['ledger'],1)
        self.assertEqual(json.loads((self.data/'policy.json').read_bytes()),policy)
        with closing(sqlite3.connect((self.data/'crease.db').as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(b.integrity.verify(db),head)
            self.assertEqual(db.execute('select * from predictions').fetchall(),[('sample',42,forecast)])
            for table in ('sm_shadow','sm_publication','news'):
                self.assertEqual(db.execute('select count(*) from '+table).fetchone()[0],0)
            self.assertEqual(db.execute('pragma integrity_check').fetchall(),[('ok',)])
        with closing(sqlite3.connect(self.data/'crease.db')) as db:
            db.execute("insert into sm_shadow values(1,1,1,1,1,1,1,2,'new','sample')")
            db.execute("insert into sm_publication values(1,1,'sample')")
            db.execute("insert into news(number,summary) values(1,'new')")
            for table in ('sm_shadow','sm_publication','news'):
                with self.assertRaisesRegex(sqlite3.IntegrityError,'append only'):
                    db.execute('delete from '+table)
            db.rollback()
    def test_unexpected_cache_trigger_still_blocks_export(self):
        with closing(sqlite3.connect(self.data/'crease.db')) as db:
            db.execute("""create trigger refuse before delete on major_fixtures
                          begin select raise(abort,'unexpected'); end""")
        b.configure(self.dest,self.secret,True)
        self.assertIn('Retry',b.tick()['state'])
        self.assertFalse(list(self.dest.rglob('*.cg38')))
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
