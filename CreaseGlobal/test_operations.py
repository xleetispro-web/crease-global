"""Offline operations tests. Never issues certificates or registers Windows tasks."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch, Mock
from contextlib import closing
import json
import os
import sqlite3
import subprocess
import sys
import xml.etree.ElementTree as ET
import backup, bootstrap, core, install, restore, supervisor, tls_settings as tls, vault


class Recovery(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.src=self.folder/'original'
        self.dest=self.folder/'copy'
        for root in (self.src,self.dest):
            root.mkdir()
            for name in ('FILES.sha256','DATA.sha256'):
                (root/name).write_text(name)
        data=self.src/'private'
        self.data=data
        p=patch.object(core,'DATA',data)
        p.start()
        self.addCleanup(p.stop)
        core.init()
        with core.db() as db:
            core.action(db,dict(name='Owner',role='owner'),dict(op='view'))
        (data/'empty directory').mkdir()
        (data/'extra.bin').write_bytes((b'private test fixture\n')*55000)
        (data/'empty').write_bytes(b'')
        vault.write(data/'token.dpapi','local-test-only')

    def test_whole_recovery(self):
        original=backup.inventory(self.data)
        path,pin,head=backup.create(self.src)
        self.assertGreaterEqual(head['n'],1)
        self.assertNotIn(b'private test fixture',path.read_bytes())
        self.assertNotIn(b'owner.dpapi',path.read_bytes())
        with self.assertRaises(ValueError):
            backup.restore(self.src,path,pin)
        info=backup.restore(self.dest,path,pin)
        self.assertEqual(info['ledger'],head)
        new=self.dest/'private'
        self.assertTrue((new/'empty directory').is_dir())
        self.assertEqual(vault.read(new/'token.dpapi'),'local-test-only')
        for name,meta in original.items():
            if meta is not None:
                self.assertEqual(tls.sha(self.data/name),tls.sha(new/name))
        with self.assertRaises(ValueError):
            tls.load(new)
        with patch('builtins.input',return_value='REVIEWED'):
            backup.review(self.dest)
        self.assertFalse(tls.load(new).secure)
        self.assertEqual(original,backup.inventory(self.data))

    def test_pin_and_tampering(self):
        path,pin,_=backup.create(self.src)
        with self.assertRaises(ValueError):
            backup.restore(self.dest,path,'0'*64)
        (self.dest/'DATA.sha256').write_bytes(b'wrong')
        with self.assertRaises(ValueError):
            backup.restore(self.dest,path,pin)
        (self.dest/'DATA.sha256').write_text('DATA.sha256')
        data=bytearray(path.read_bytes())
        data[-32]^=1
        path.write_bytes(data)
        with self.assertRaises((OSError,ValueError)):
            backup.restore(self.dest,path,tls.sha(path))
        self.assertFalse((self.dest/'private').exists())

    def test_database_pin_and_safety(self):
        with core.db() as db:
            core.action(db,dict(name='Owner',role='owner'),dict(op='backup'))
        dbfile=next((self.data/'backups').glob('*.db'))
        before=tls.sha(self.data/'crease.db')
        with self.assertRaises(ValueError):
            restore.restore(dbfile,'0'*64)
        self.assertEqual(before,tls.sha(self.data/'crease.db'))
        restore.restore(dbfile,tls.sha(dbfile))
        self.assertEqual(before,tls.sha(next(self.data.glob('before-*.db'))))

    def test_pending_writers(self):
        (self.data/'crease.db-wal').write_bytes(b'test')
        with self.assertRaises(ValueError):
            backup.create(self.src)
        for invalid in ('../test','C:/copy','NUL','test:stream','/abs','x/../y','x\\y'):
            with self.assertRaises(ValueError):
                backup.safe_name(invalid)


class Boundary(TestCase):
    def test_host_origin_and_headers(self):
        g=tls.Gateway()
        env=dict(HTTP_HOST=g.host,HTTP_ORIGIN=g.origin)
        self.assertTrue(g.accepts(env))
        for bad in [dict(REMOTE_ADDR='192.0.2.1'),dict(HTTP_HOST='localhost:8765'),
                    dict(HTTP_X_FORWARDED_HOST=g.host),dict(HTTP_FORWARDED='x'),
                    dict(HTTP_X_REAL_IP='127.0.0.1'),dict(HTTP_X_CREASE_GATEWAY='x'),
                    dict(HTTP_ORIGIN='https://example.invalid')]:
            self.assertFalse(g.accepts(dict(env,**bad)))
        secure=tls.Gateway({})
        s=dict(HTTP_HOST=secure.host,HTTP_ORIGIN=secure.origin,REMOTE_ADDR='127.0.0.1')
        self.assertFalse(secure.accepts(s))
        self.assertFalse(secure.accepts(dict(s,HTTP_X_CREASE_GATEWAY='unexpected')))
        self.assertTrue(secure.accepts(dict(s,HTTP_X_CREASE_GATEWAY=secure._proof)))
        self.assertFalse(tls.Gateway({}).accepts(dict(s,HTTP_X_CREASE_GATEWAY=secure._proof)))

    def test_bad_profile_fails_closed(self):
        with TemporaryDirectory() as tmp:
            data=Path(tmp)
            vault.write(data/tls.CONFIG,'{}')
            with self.assertRaises(ValueError):
                tls.load(data)

    def test_gateway_template_pins(self):
        # Only render the template. None of the fixture files is run or changed.
        paths={'proxy':tls.ROOT/'runtime/python.exe','cert':tls.ROOT/'server.py','key':tls.ROOT/'install.py'}
        files={name:[str(p),tls.sha(p)] for name,p in paths.items()}
        gateway=tls.Gateway(dict(files=files,leaf='test'))
        # Fixture paths may be inside the test runner's placeholder directories.
        with patch.object(tls,'memory_handshake',return_value='test'), patch.object(tls,'safe_file',side_effect=Path):
            args,config=gateway._arguments('run')
            self.assertNotIn(gateway._proof,' '.join(args))
            self.assertIn(b'bind 127.0.0.1',config)
            self.assertIn(b'auto_https off',config)
            self.assertIn(b'header_up -X-Forwarded-*',config)
            files['proxy'][1]='0'*64
            with self.assertRaises(ValueError):
                gateway._arguments('run')

    def test_health_fails_closed(self):
        conn=Mock()
        conn.getresponse.return_value.status=302
        with patch('http.client.HTTPConnection',return_value=conn):
            self.assertFalse(tls.Gateway().ready())
            conn.getresponse.return_value.status=200
            conn.getresponse.return_value.read.return_value=b'{"up":true}'
            self.assertTrue(tls.Gateway().ready())

    def test_watchdog(self):
        proc=Mock(pid=42)
        proc.poll.return_value=None
        proc.wait.side_effect=subprocess.TimeoutExpired('test',.1)
        gateway=Mock(secure=False)
        gateway.ready.side_effect=[False,False,True,False,False,False,False]
        with patch.object(supervisor,'record'):
            self.assertEqual(supervisor.watch(proc,gateway,False,.01),'health failure')
        self.assertEqual(gateway.ready.call_count,7)

    def test_job_and_mutex(self):
        with supervisor.exclusive():
            with self.assertRaises(ValueError):
                with supervisor.exclusive():pass
        p=subprocess.Popen([sys.executable,'-B','-c','import time; time.sleep(20)'],
                           creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            with tls.job(p):
                self.assertIsNone(p.poll())
            p.wait(timeout=4)
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()

    def test_startup_identity(self):
        self.assertEqual(install.PRODUCT,'CreaseGlobal-0.5')
        task=ET.fromstring(supervisor.xml('S-1-5-21-1000'))
        self.assertEqual(task.findtext('.//{*}RunLevel'),'LeastPrivilege')
        self.assertEqual(task.findtext('.//{*}LogonType'),'InteractiveToken')
        self.assertEqual(task.findtext('.//{*}ExecutionTimeLimit'),'PT0S')
        redirected=b'<?xml version="1.0" encoding="UTF-16"?><Task><Name>local</Name></Task>'
        self.assertEqual(supervisor.registered_task(redirected).findtext('Name'),'local')
