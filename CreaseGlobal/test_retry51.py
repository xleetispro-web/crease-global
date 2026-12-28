"""Isolated updater transaction and owner access regression tests."""
import time
import unittest
from unittest.mock import patch

import github44
import retry51
import test_activation
import test_release40
import release31 as rel


class InterruptedLedger(unittest.TestCase):
    def test_shutdown_recovers_known_wal_and_still_blocks_live_writer(self):
        import sqlite3, tempfile, subprocess, sys
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            data=root/'private'
            data.mkdir()
            f=data/'dispatch44.sqlite'
            subprocess.run([sys.executable,'-I','-B','-c',
                "import sqlite3,sys,os; c=sqlite3.connect(sys.argv[1]); c.execute('pragma journal_mode=wal'); "
                "c.execute('create table events(seq integer)'); c.execute('insert into events values(11)'); "
                "c.commit(); os._exit(0)",str(f)],check=True)
            self.assertTrue((data/'dispatch44.sqlite-wal').exists())
            with patch('backup.protect'),patch('backup.validate'):
                self.assertIsNone(retry51.preflight(root))
                conn=sqlite3.connect(f)
                try:
                    self.assertEqual(conn.execute('select * from events').fetchall(),[(11,)])
                    conn.execute('begin immediate')
                    self.assertIn('journal',retry51.preflight(root))
                    self.assertTrue((data/'dispatch44.sqlite-wal').exists())
                finally:conn.close()
                self.assertIsNone(retry51.preflight(root))
                (data/'unknown.db-wal').write_bytes(b'untouched')
                self.assertIn('journal',retry51.preflight(root))
                self.assertEqual((data/'unknown.db-wal').read_bytes(),b'untouched')


class Retry(unittest.TestCase):
    setUp = test_release40.Release.setUp
    manifest = test_release40.Release.manifest
    package = test_release40.Release.package
    authorize = test_release40.Release.authorize

    def blocked(self):
        key = self.authorize()
        self.enterContext(patch.object(retry51, 'proof_ok'))
        self.preflight = self.enterContext(patch.object(retry51, 'preflight', return_value=None))
        retry51.arm(self.root, {}, 'test')
        rel.request(self.root, key)
        with patch('backup.create', side_effect=PermissionError):
            self.assertFalse(rel.apply(self.root))
        self.assertEqual(rel.state(self.root)['status'], retry51.BLOCKED)
        return rel.state(self.root)

    def test_repeat_only_one_request(self):
        prior = self.blocked()
        self.assertIn('Retrying', retry51.resume(self.root,'test'))
        self.assertTrue(rel.pending(self.root))
        self.assertEqual(rel.state(self.root)['signature'],prior['signature'])
        with patch('backup.create',side_effect=PermissionError):
            self.assertFalse(rel.apply(self.root))
        self.assertIn('exhausted',retry51.resume(self.root,'test'))
        self.assertFalse(rel.pending(self.root))
        self.preflight.assert_called_once()
        retry51.retire(self.root, rel.state(self.root))
        self.assertEqual(rel.current(self.root/('installed44-'+prior['id'])), prior['version'])

    def test_changed_file_cannot_retry(self):
        plan = self.blocked()
        (self.stage/'app.js').write_bytes(b'wrong')
        self.assertIn('paused', retry51.resume(self.root,'test'))
        with self.assertRaises(ValueError):
            retry51.retire(self.root,plan)
        self.assertTrue(self.stage.is_dir())
        self.assertFalse(rel.pending(self.root))

    def test_no_retry_on_old_request(self):
        self.blocked()
        with patch('time.time', return_value=time.time()+601):
            self.assertIn('expired',retry51.resume(self.root,'test'))
        self.assertFalse(rel.pending(self.root))

    def test_no_retry_on_partial_undo(self):
        plan=self.blocked()
        (self.root/('undo31-'+plan['id'])).mkdir()
        self.assertIn('Partial undo',retry51.resume(self.root,'test'))
        self.assertFalse(rel.pending(self.root))

    def test_inventory_error_is_redacted(self):
        self.blocked()
        self.preflight.side_effect = PermissionError('Sensitive private file')
        message=retry51.resume(self.root,'test')
        self.assertIn('PermissionError', message)
        self.assertNotIn('Sensitive', message)
        self.assertFalse(rel.pending(self.root))

    def test_private_directory_outside_release(self):
        import backup
        flag=self.root/'private'/backup.tls.REVIEW
        flag.write_text('pending')
        self.assertIn('restore review', retry51.preflight(self.root))

    def test_broken_publisher(self):
        with self.assertRaises(ValueError):
            retry51.proof_ok({},dict(key='00'*32),github44.PIN)


class Owner(unittest.TestCase):
    setUp=test_activation.OwnerSetup.setUp
    sign=test_activation.OwnerSetup.sign
    send=test_activation.OwnerSetup.send

    def test_only_check_is_read_only(self):
        with patch.object(github44,'CONFIG',self.root/'github.dpapi'), patch.object(github44,'start') as go:
            q=dict(op='github44',action='check')
            self.send(q,403,path='/api/beta')
            self.send(q,200,self.owner,'/api/beta')
            self.send(q,200,self.owner,'/api/beta')
            go.assert_called_once_with()
            self.send(dict(q,action='install'),400,self.owner,'/api/beta')
            self.send(dict(q,action='configure',auto=True),400,self.owner,'/api/beta')
            self.assertFalse(github44.config()['auto'])

    def test_reconnect_only_sign_in_page(self):
        import server
        req=dict(HTTP_HOST='localhost:8765', PATH_INFO='/admin/updates',REQUEST_METHOD='GET',
                 REMOTE_ADDR='127.0.0.1',HTTP_SEC_FETCH_DEST='document')
        codes=[]
        def run():
            return b''.join(server.app(req,lambda status,h:codes.append(status[:3])))
        html=run()
        self.assertIn(b'data-destination="/admin/updates"',html)
        self.assertNotIn(b'desk40.js',html)
        self.assertNotIn(self.private.encode(),html)
        req.pop('HTTP_SEC_FETCH_DEST')
        run()
        self.assertEqual(codes,['200','401'])
