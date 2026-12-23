"""Disposable Windows profiles and historical replay. Never provider grants."""
import unittest,time,json,secrets
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
import test_relay38,relay38 as relay,core,manager35,sync35

class Confirm(unittest.TestCase):
    def setUp(self):
        self.h=h=test_relay38.Handoff('test_increment_and_reconnect')
        self.addCleanup(h.doCleanups)
        h.setUp()
    def test_backup_failure_retry_restore_cleanup(self):
        h=self.h
        h.replay()
        h.poll()
        original=relay.verify50
        calls=[]
        def interrupt(*args):
            calls.append(1)
            if len(calls)==2:raise OSError()
            return original(*args)
        with patch.object(relay,'verify50',interrupt):
            r=h.poll(False)
        self.assertEqual(len(calls),2)
        self.assertFalse(r['last_sync'])
        self.assertFalse((h.share/'ack38-sm.cg35').exists())
        self.assertEqual(h.poll()['pending'],41)
        r=h.poll(False)
        self.assertEqual(r['received'],41)
        with patch.object(core,'DATA',h.laptop):
            a,b=relay.copies50()
            a.rename(a.with_suffix('.detached'))
            relay.restore50()
            self.assertEqual(len(list(relay.as_of('sm',time.time()))),41)
            self.assertRaises(ValueError,relay.restore50)
        after=h.poll()
        self.assertEqual(after['pending'],0)
        self.assertEqual(after['last_backup_ack']['batch'],r['last_archive']['batch'])
        with closing(relay.connect()) as db:
            self.assertEqual(db.execute('select items,removed from receipts50').fetchall(),[(41,41)])
        self.assertEqual(h.poll()['acknowledged'],41)
        with patch.object(core,'DATA',h.laptop):
            relay.expire50({},time.time())
            for p in (a,b):
                with closing(relay.history_db(p,True)) as db:
                    self.assertEqual(db.execute('select count(*) from records').fetchone()[0],0)
    def test_challenge_not_a_batch(self):
        h=self.h
        self.assertFalse(h.poll()['roundtrip'])
        self.assertFalse(h.poll(False)['roundtrip'])
        self.assertTrue(h.poll()['roundtrip'])
        r=h.poll(False)
        self.assertTrue(r['roundtrip'])
        self.assertFalse(r['acknowledged'] or r['last_sync'])
        self.assertNotIn('nonce',r['peer'])
    def test_laptop_switch(self):
        h=self.h
        with patch.object(core,'ROOT',h.laptop/'Training'),patch.object(core,'DATA',h.laptop):
            call=manager35.connector50
            saved=sync35.config()
            call(dict(action='pace',mode='Balanced'))
            self.assertEqual(manager35.resources50()[0],1)
            add=dict(action='add',label='second',transfer=True,key=secrets.token_hex(32))
            self.assertRaises(ValueError,call,dict(add,transfer='false'))
            self.assertRaises(ValueError,call,dict(add,label='../x'))
            call(add)
            self.assertEqual(sync35.config()['role'],'Laptop')
            self.assertEqual(call(dict(action='list'))['active'],'second')
            call(dict(action='use',label='primary',transfer=True))
            self.assertEqual(sync35.config(),saved)
            self.assertFalse(any(h.share.iterdir()))
        self.assertRaises(ValueError,manager35.connector50,dict(action='pace',mode='High'))
