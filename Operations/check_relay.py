"""Offline paired-profile test. Only synthetic commentary and temporary grants."""
import json, sys, time, unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import core, field32, relay38, test_relay38, licensed_window, relay_status


class Commentary(unittest.TestCase):
    def test_two_way_receipt(self):
        pair=test_relay38.Handoff('test_unpaired')
        self.addCleanup(pair.doCleanups)
        pair.setUp()
        now=time.time()
        end=now+8*86400
        rules,sm=relay38.rights(now)
        rules['words']={'sample':end}
        with closing(field32.conn(pair.server)) as c,c:
            for i in (0,1):
                c.execute('insert into observations values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    ('sample','sm-42',1,i+1,str(i+1),'1','2','3',now-5,now-4,'2020-01-01',
                     now-3,end,'private source','sample'+str(i),
                     json.dumps(dict(literal=['line/outside off','outcome/wicket'])),i,'sample'))
        with patch.object(relay38,'rights',return_value=(rules,sm)):
            self.assertEqual(pair.poll()['pending'],2)
            packet=pair.share/'move38-words.cg35'
            self.assertNotIn(b'outside off',packet.read_bytes())
            a=pair.poll(False)
            state={}
            self.assertTrue(relay_status.summarize(state,a,a,time.time()))
            self.assertIn('2 new verified rows',state['words'])
            self.assertIn('UTC',state['contact'])
            self.assertEqual(pair.poll(False)['received'],2)
            with patch.object(core,'DATA',pair.laptop):
                rows=list(relay38.as_of('words',time.time(),'commentary'))
                self.assertEqual(len(rows),1)
                self.assertNotIn('source',rows[0]['data'])
                scoped={('words','sample'):(end,{'sm-42'})}
                word,_=licensed_window.window(pair.laptop,scoped,time.time(),[('words',rows[0])])
                self.assertEqual(len(word),1)
                self.assertEqual(json.loads(word[0]['data']['features'])['literal'],['line/outside off'])
                self.assertEqual(licensed_window.window(pair.laptop,scoped,now+4*86400)[0],word)
            self.assertEqual(pair.poll()['acknowledged'],2)
            self.assertFalse(packet.exists())

    def test_partial_transfer(self):
        state={}
        now=time.time()
        report=dict(peer=dict(role='Server',at=now-3600,pending=2))
        result=dict(channels=dict(words='Waiting',sr='Waiting',sm='Waiting'),status='Partial',
                    held={'weather transfer':'OSError'})
        self.assertTrue(relay_status.summarize(state,result,report,now))
        self.assertIn('stale',state['contact'])
        result['held']={'words transfer':'OSError'}
        self.assertFalse(relay_status.summarize(state,result,report,now))
        self.assertFalse(relay_status.summarize(state,dict(status='Checked'),{'damaged':['sr']},now))


if __name__=='__main__':unittest.main()
