"""Isolated temporary profiles, synthetic rights and no provider connections."""
import json,time,unittest
from contextlib import closing
from unittest.mock import patch
import test_relay38,field32,relay38,core
from test_major_schedule import iso

class Transfer(unittest.TestCase):
    def setUp(self):
        t=self.t=test_relay38.Handoff('test_unpaired')
        self.addCleanup(t.doCleanups)
        t.setUp()
        self.now=now=time.time()
        self.grant=dict(written_basis='Offline test only',start=iso(now-1200),delete_by=iso(now+3600),
            fixtures=[t.fixture],automated=True,extraction=True,training=True,retention=True,
            source_url='https://example.org/fixture')
    def set(self,folder,**values):
        (folder/'commentary32.json').write_text(json.dumps(dict(private_only=True,owner_approved=True,sources=values)))
    def test_disjoint(self):
        self.set(self.t.server,bad={},sample=self.grant)
        allowed=field32.grants(self.t.server,self.now)
        self.assertEqual(list(allowed),['sample'])
        self.assertTrue(allowed['sample']['fit'])
        self.assertNotIn('words',relay38.rights(self.now)[0])
        self.set(self.t.server,sample=self.grant|dict(private_transfer=True))
        self.assertIn('words',relay38.rights(self.now)[0])
        (self.t.server/'sportmonks-research31.json').write_text(json.dumps(self.t.permit|dict(private_transfer=False)))
        self.assertNotIn('words',relay38.rights(self.now)[0])
    def test_laptop_inbox_only(self):
        t=self.t
        self.set(t.laptop,sportradar=self.grant|dict(private_transfer=True))
        (t.laptop/'providers.json').write_text(json.dumps(dict(observations26=dict(private_transfer=True))))
        with patch('observation26.grant',return_value=self.now+7200),patch('providers.approved_credentials') as check:
            self.assertFalse(field32.grants(t.laptop,self.now))
            self.assertTrue(field32.grants(t.laptop,self.now,inbox=True)['sportradar']['transfer'])
            self.assertTrue(check.called)
        with patch('providers.approved_credentials',side_effect=ValueError):
            self.assertFalse(field32.grants(t.laptop,self.now,inbox=True))
    def test_encrypted_transfer_and_hold(self):
        t=self.t;now=self.now;g=self.grant|dict(private_transfer=True)
        self.set(t.server,sample=g)
        self.set(t.laptop,sample=self.grant)
        item=dict(fixture=t.fixture,innings=1,attempt=1,delivery=12,batter=62,bowler=79,venue=11,
            observed=iso(now-10),published=iso(now-8),source_url=g['source_url'],text='Yorker outside off',live=True)
        with closing(field32.conn(t.server)) as db,db:
            grant=field32.grants(t.server,now)
            self.assertEqual(field32.ingest(db,grant,'sample',item,now),1)
            self.assertEqual(field32.ingest(db,grant,'sample',item,now),0)
        self.assertEqual(t.poll()['pending'],1)
        self.assertFalse((t.share/'ack38-words.cg35').exists())
        t.poll(False)
        self.assertFalse((t.share/'ack38-words.cg35').exists())
        self.set(t.laptop,sample=g)
        self.assertEqual(t.poll(False)['received'],1)
        self.assertEqual(t.poll(False)['received'],1)
        self.assertEqual(t.poll()['acknowledged'],1)
        with patch.object(core,'DATA',t.laptop):
            rows=list(relay38.as_of('words',time.time(),'commentary'))
            self.assertEqual(len(rows),1)
            self.assertNotIn('text',rows[0]['data'])
            self.set(t.laptop,sample=self.grant)
            self.assertFalse(list(relay38.as_of('words',time.time(),'commentary')))
