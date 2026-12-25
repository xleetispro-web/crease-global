"""Two temporary Windows profiles. Historical scorebook replay with test-only clocks and permissions."""
import unittest,tempfile,json,os,sqlite3,time
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import core,relay38 as relay,sync35 as wire,incremental31 as inc,intake31 as ip
import test_major_schedule as games,major_match,policy29,memory37

class Handoff(unittest.TestCase):
    def setUp(self):
        temp=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.server=temp/'Server';self.laptop=temp/'Laptop';self.share=temp/'transfer'
        self.share.mkdir()
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('offline tests')))
        self.enterContext(patch.object(core,'DATA',self.server))
        self.enterContext(patch.object(ip,'BOX',ip.empty()))
        self.start=int(time.time())-1500
        self.fixture=games.GAMES[0]
        self.key=os.urandom(32).hex()
        self.permit=dict(owner_approved=True,retention=True,private_transfer=True,internal_model_training=True,commercial_use=False,
            start=games.iso(self.start-4*86400),delete_by=games.iso(self.start+9*86400),
            fixtures=[self.fixture],written_basis='Test-only replay. No production permission.')
        for role,folder in [('Server',self.server),('Laptop',self.laptop)]:
            with patch.object(core,'DATA',folder):
                wire.configure(self.share,role,self.key,True)
                (wire.local()/'auto').write_bytes(b'on')
                (folder/'provider-policy29').write_bytes(policy29.POLICY)
                (folder/'sportmonks-research31.json').write_text(json.dumps(self.permit))
    def poll(self,server=True):
        with patch.object(core,'DATA',self.server if server else self.laptop):
            result=relay.tick()
            self.assertIn(result['status'],('Checked','Partial','Paused'),result)
            return relay.report()
    def replay(self,n=40):
        raw=games.recorded(self.fixture,n,self.start)
        x=major_match.normalize(raw,time.time())
        self.assertTrue(x['consistent'])
        ip.observe(x,raw)
        self.assertEqual(len(ip.BOX['fixtures'][self.fixture]['rows'][1][1]),n)
    def test_local_training_grant_does_not_authorize_relay(self):
        self.permit.pop('private_transfer')
        (self.server/'sportmonks-research31.json').write_text(json.dumps(self.permit))
        with patch.object(core,'DATA',self.server):
            grants,sm=relay.rights(time.time())
            self.assertTrue(sm)
            self.assertNotIn('sm',grants)
    def test_increment_and_reconnect(self):
        self.replay()
        with patch.object(relay,'dispatch',side_effect=OSError('temporarily offline')):
            result=self.poll()
            self.assertEqual(result['pending'],41,result)
        first=self.poll();self.assertEqual(first['added']['sm'],0)
        self.assertEqual(first['pending'],41)
        packet=self.share/'move38-sm.cg35'
        self.assertNotIn(b'batting_team',packet.read_bytes())
        self.assertNotIn(b'batting_team',relay.ledger().read_bytes())
        self.assertFalse((self.share/'ack38-sm.cg35').exists())
        original=relay.apply
        with patch.object(relay,'apply',side_effect=OSError('interrupted')):
            self.assertEqual(self.poll(False)['pending'],41)
        self.assertFalse((self.share/'ack38-sm.cg35').exists())
        self.assertIs(relay.apply,original)
        self.assertEqual(self.poll(False)['received'],41)
        self.assertEqual(self.poll(False)['peer']['role'],'Server')
        self.assertEqual(self.poll(False)['peer']['pending'],41)
        self.assertEqual(self.poll(False)['received'],41)
        self.assertEqual(self.poll()['acknowledged'],41)
        self.assertFalse(packet.exists())
        self.replay(41)
        self.assertEqual(self.poll()['pending'],2)
        self.assertEqual(self.poll(False)['received'],43)
        self.assertEqual(self.poll()['pending'],0)
        self.assertEqual(self.poll()['acknowledged'],43)
    def test_tamper_integrity_and_out_of_order_receipt(self):
        self.replay();self.poll()
        p=self.share/'move38-sm.cg35'
        v=bytearray(p.read_bytes());v[-1]^=1;p.write_bytes(v)
        self.assertEqual(self.poll(False)['received'],0)
        self.assertEqual(self.poll()['pending'],41)
        self.assertEqual(self.poll(False)['received'],41)
        ack=self.share/'ack38-sm.cg35';a=ack.read_bytes()
        self.poll()
        self.replay(41);self.poll()
        ack.write_bytes(a)
        self.assertEqual(self.poll()['pending'],2)
        self.poll(False);self.assertEqual(self.poll()['pending'],0)
    def test_ttl_ack_expiry_and_deferred(self):
        self.replay();self.poll()
        now=time.time()
        with closing(relay.connect())as c:
            rules,sm=relay.rights(now)
            self.assertEqual(relay.AGE,48*3600)
            relay.prune(c,rules,now+47*3600)
            self.assertEqual(c.execute('select count(*) from queue').fetchone()[0],41)
            with c:c.execute('update queue set verified=? where kind="delivery"',(now,))
            relay.prune(c,rules,now+relay.AGE+3)
            self.assertEqual(c.execute('select count(*) from queue').fetchone()[0],0)
            self.assertEqual(relay.get(c,'unacknowledged_purged'),1)
            relay.prune(c,rules,now+10*86400)
            self.assertEqual(c.execute('select count(*) from queue').fetchone()[0],0)
        self.assertTrue((self.server/'sportmonks-research31.json').exists())
    def test_revoke_or_no_space(self):
        self.replay()
        with patch.object(relay,'space',return_value=False):
            self.assertEqual(self.poll()['pending'],0)
        self.assertEqual(self.poll()['pending'],41)
        (self.laptop/'sportmonks-research31.json').unlink()
        self.assertEqual(self.poll(False)['received'],0)
        (self.server/'sportmonks-research31.json').unlink()
        v=self.poll()
        self.assertEqual(v['rights_purged'],41)
        self.assertFalse((self.share/'move38-sm.cg35').exists())
    def test_weather_retained_separately(self):
        at=time.time()-10
        key='Open-Meteo-private-CC-BY-4'
        item=relay.doc(key,'atmosphere',at,['Ground',at],dict(source='https://open-meteo.com/',grid=[0.,1.],
            blocks=[dict(valid=at+120,kind='forecast',values=dict(temperature_2m=23.5))]))
        with patch.object(relay,'weather',return_value=[item]):
            self.assertEqual(self.poll()['pending'],1)
            self.assertEqual(self.poll(False)['received'],1)
            self.assertEqual(self.poll()['pending'],0)
        with patch.object(core,'DATA',self.laptop),closing(memory37.open_db(True))as db:
            body,received=db.execute("select features,received from facts where kind='atmosphere38'").fetchone()
            self.assertEqual(json.loads(body)['server_received'],at)
            self.assertGreater(received,at)
    def test_closed_temporal_buffer(self):
        self.replay()
        now=time.time()
        grant=inc.rights(self.server,now)
        game=ip.BOX['fixtures'][self.fixture];game.update(status='Completed',changed=now-172810,time=now-172810)
        for x,items in game['rows'].values():x['start']-=172810
        self.assertIn(self.fixture,inc.buffer(self.server,ip.BOX['fixtures'],grant,now))
        # Existing eligible history survives migration but never refreshes the transport TTL.
        self.assertEqual(self.poll()['added']['sm'],0)
        self.assertEqual(self.poll(False)['received'],0)
        self.assertIn(self.fixture,inc.buffer(self.server,{},grant,now))
        self.assertFalse((self.share/'move38-sm.cg35').exists())
        self.assertFalse((self.laptop/'memory37.db').exists())
    def test_unpaired(self):
        with patch.object(core,'DATA',self.server/'unpaired'):
            self.assertEqual(relay.tick()['status'],'Unpaired')
            self.assertFalse(relay.report()['paired'])
            self.assertFalse(core.DATA.exists())
    def test_clock_and_corrections(self):
        self.replay();cut=time.time()
        self.poll();self.poll(False);self.poll()
        x,rows=ip.BOX['fixtures'][self.fixture]['rows'][1]
        changed=list(rows)
        changed[0]=tuple([rows[0][0],999,*rows[0][2:]])
        ip.BOX['fixtures'][self.fixture]['rows'][1]=(x,changed)
        ip.BOX['fixtures'][self.fixture]['time']=time.time()
        self.assertEqual(self.poll()['pending'],1)
        self.poll(False)
        with patch.object(core,'DATA',self.laptop):
            self.assertEqual(list(relay.as_of('sm',cut)),[])
            records=list(relay.as_of('sm',time.time(),'delivery'))
            self.assertEqual(len(records),41)
            self.assertIsNone(records[0]['data']['event'])
            self.assertEqual(records[-1]['data']['batter'],999)
            self.assertTrue(records[-1]['available']>=records[-1]['change_received'])
            self.assertNotEqual(records[0]['proof'],records[-1]['proof'])
    def test_unrelated_grant_not_blocked(self):
        self.replay()
        now=time.time()
        rights,sm=relay.rights(now)
        rights.update(sr={'fixture-grant':now+240},words={'feed-grant':now+240})
        fields=dict(shot='defensive',contact='inside_edge',event=now-15,updated=now-5)
        item=relay.doc('fixture-grant','obs',now,['fixture',1,1,now],fields)
        tags=relay.doc('feed-grant','commentary',now,['sm-1',1,'123'],dict(training=0))
        with patch.object(relay,'rights',return_value=(rights,sm)),patch.object(relay,'radar',return_value=[item]),patch.object(relay,'words',return_value=[tags]):
            self.assertEqual(self.poll()['pending'],43)
            (self.share/'move38-sm.cg35').write_bytes(b'damaged')
            self.assertEqual(self.poll(False)['received'],2)
            with patch.object(core,'DATA',self.laptop):
                self.assertEqual(next(relay.as_of('sr',time.time()))['data'],fields)
                self.assertFalse(list(relay.as_of('words',time.time())))
            self.assertEqual(self.poll()['pending'],41)
            self.assertEqual(self.poll(False)['received'],43)
            self.assertEqual(self.poll()['pending'],0)
    def test_stale_inbox_rejected(self):
        self.replay();self.poll()
        p=self.share/'move38-sm.cg35'
        old=p.read_bytes()
        self.poll(False);self.poll()
        self.replay(41);self.poll();self.poll(False)
        p.write_bytes(old)
        self.assertIn('sm transfer',self.poll(False)['held'])
    def test_restart_mid_batch_and_disk_integrity(self):
        self.replay()
        with patch.object(relay,'BATCH',9):
            self.assertEqual(self.poll()['pending'],18)
            self.assertEqual(self.poll(False)['received'],9)
            self.assertEqual(self.poll()['acknowledged'],9)
            for _ in range(5):
                self.poll(False);state=self.poll()
            self.assertEqual((state['acknowledged'],state['pending']),(41,0))
            self.assertEqual(self.poll(False)['received'],41)
            self.replay(41);self.poll()
            with patch.object(relay,'apply',side_effect=ValueError('power loss')):
                self.assertEqual(self.poll(False)['pending'],2)
            with patch.object(core,'DATA',self.laptop),closing(relay.connect())as c,c:
                c.execute("update queue set payload=x'00' where verified is null")
            with patch.object(relay,'unpack',side_effect=ValueError('integrity failure')):
                self.assertEqual(self.poll(False)['received'],41)
            self.assertEqual(self.poll()['pending'],2)
            self.assertEqual(self.poll(False)['received'],43)
            self.assertEqual(self.poll()['pending'],0)
