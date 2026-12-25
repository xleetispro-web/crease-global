"""Isolated encrypted relay. Recorded IPL delivery data, test clocks and grants only."""
import time, json, unittest
from contextlib import closing
from unittest.mock import patch
import backup,core,intake31,relay38 as relay,sync35 as wire,test_relay38,test_major_schedule as games

class Lease(unittest.TestCase):
    setUp=test_relay38.Handoff.setUp
    poll=test_relay38.Handoff.poll
    replay=test_relay38.Handoff.replay

    def test_expire_without_ack_even_paused_or_restarted(self):
        self.replay()
        now=intake31.BOX['fixtures'][self.fixture]['time']
        move=self.share/'move38-sm.cg35'
        self.assertEqual(self.poll()['pending'],41)
        with closing(relay.connect()) as c:
            self.assertEqual(relay.get(c,'move38-sm')['until'],now+48*3600)
        self.assertNotIn('manager35/relay38.db',backup.inventory(self.server))
        with patch.object(time,'time',return_value=now+47*3600+1):
            move.unlink() # Simulate temporary exchange loss. Retry may not reset the clock.
            state=self.poll()
            self.assertEqual(state['pending'],41)
            self.assertEqual(state['earliest_expiry'],now+48*3600)
            self.assertTrue(state['alerts'])
            self.assertEqual(wire.receive('move38-sm',wire.config())[0]['expires'],now+48*3600)
        with patch.object(time,'time',return_value=now+48*3600):
            (wire.local()/'pause').touch()
            partial=self.share/'.move38-sm.cg35.12345678.partial54'
            partial.write_bytes(move.read_bytes())
            other=self.share/'unrelated.tmp'
            other.write_bytes(b'opaque')
            state=self.poll()
            self.assertEqual((state['pending'],state['unsentExpiredBySource']['sm']),(0,41))
            self.assertFalse(move.exists() or partial.exists())
            self.assertEqual(other.read_bytes(),b'opaque')
            self.assertEqual(self.poll()['unacknowledged_purged'],41)
            self.assertEqual(self.poll(False)['received'],0)
            (wire.local()/'pause').unlink()
            self.assertEqual(self.poll()['pending'],0)

    def test_short_grant_expires_both_copies_and_frames(self):
        self.replay()
        deadline=int(time.time()+250)
        for folder in [self.server,self.laptop]:
            (folder/'sportmonks-research31.json').write_text(json.dumps(dict(self.permit,delete_by=games.iso(deadline))))
        self.assertEqual(self.poll()['earliest_expiry'],deadline)
        self.assertEqual(self.poll(False)['received'],41)
        with patch.object(time,'time',return_value=deadline):
            self.assertEqual(self.poll()['pending'],0)
            self.poll(False)
            self.assertFalse(list(self.share.glob('*38-sm.cg35')))
            with patch.object(core,'DATA',self.laptop):
                for path in relay.copies50():
                    with closing(relay.history_db(path,True)) as db:
                        for table in ('records','manifest'):
                            self.assertEqual(db.execute('select count(*) from '+table).fetchone()[0],0)

    def test_transport_expires_while_licensed_history_survives(self):
        self.replay()
        now=intake31.BOX['fixtures'][self.fixture]['time']
        self.poll()
        self.assertEqual(self.poll(False)['received'],41)
        self.assertEqual(self.poll()['acknowledged'],41)
        with patch.object(time,'time',return_value=now+48*3600):
            self.poll();self.poll(False)
            with patch.object(core,'DATA',self.laptop),closing(relay.connect()) as c:
                self.assertEqual(c.execute('select count(*) from queue').fetchone()[0],0)
                self.assertEqual(len(list(relay.as_of('sm',time.time(),'delivery'))),40)
                primary,_=relay.copies50()
                scratch=primary.with_name('history50.pending54')
                scratch.write_bytes(primary.read_bytes())
                relay.expire50(relay.rights(time.time())[0],time.time())
                self.assertFalse(scratch.exists())
                primary.unlink()
                relay.restore50()
                self.assertEqual(len(list(relay.as_of('sm',time.time(),'delivery'))),40)
            self.assertFalse((self.share/'ack38-sm.cg35').exists())

    def test_correction_link_and_deduplication(self):
        self.replay()
        game=intake31.BOX['fixtures'][self.fixture]
        self.poll();self.poll(False);self.poll()
        x,balls=game['rows'][1]
        replacement=list(balls)
        replacement[0]=(balls[0][0],999,*balls[0][2:])
        game['rows'][1]=(x,replacement)
        game['time']=game['changed']=time.time()
        server=self.poll()
        self.assertEqual(server['pending'],2)
        self.assertEqual(server['transport54']['sm']['newAttempts'],40)
        self.assertEqual(server['transport54']['sm']['revisedAttempts'],1)
        self.assertEqual(self.poll(False)['transport54']['sm']['dualCopyVerified'],43)
        self.assertEqual(self.poll()['transport54']['sm']['archiveAcknowledged'],43)
        with patch.object(core,'DATA',self.laptop):
            attempts=list(relay.as_of('sm',time.time(),'delivery'))
            self.assertEqual(len(attempts),41)
            self.assertEqual(attempts[-1]['replaces'],attempts[0]['proof'])
            self.assertEqual(attempts[-1]['data']['extras'],attempts[-1]['data']['runs']-attempts[-1]['data']['bat'])
        self.assertEqual(self.poll()['pending'],0)

