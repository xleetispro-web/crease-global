"""Offline, synthetic-grant regressions for the two-machine and off-site paths."""
from contextlib import closing,nullcontext
from pathlib import Path
from unittest.mock import patch
import base64,gzip,json,os,tempfile,time,unittest
import bootstrap,core,incremental31 as inc,intake31,offsite38,relay38 as relay,supervisor,sync35 as wire,vault
import test_relay38,test_offsite38

class RelayRecovery(unittest.TestCase):
    setUp=test_relay38.Handoff.setUp
    poll=test_relay38.Handoff.poll
    replay=test_relay38.Handoff.replay

    def test_overflow_and_expiry_report(self):
        self.replay()
        self.poll()
        now=time.time()
        with closing(relay.connect())as c,c:
            c.execute('update queue set at=?',(now-relay.AGE-90,))
        state=self.poll()
        self.assertEqual(state['pending'],0)
        self.assertEqual(state['ttl_purged'],41)
        self.assertTrue(state['alerts'])
        self.assertIsNone(state['earliest_expiry'])
        self.assertEqual(state['unsentExpiredBySource']['sm'],41)
        (self.server/'sportmonks-research31.json').unlink()
        state=self.poll()
        self.assertEqual(state['unacknowledged_purged'],41)
        self.assertEqual(state['last_purge']['source'],'sm')
        self.assertEqual(state['pending'],0)
        self.assertEqual(self.poll()['unacknowledged_purged'],41)

    def test_repair_unsent_record_from_identical_observation(self):
        self.replay()
        self.poll()
        frame=self.share/'move38-sm.cg35'
        frame.unlink()
        with closing(relay.connect())as c,c:
            first=c.execute('select id from queue order by rowid limit 1').fetchone()[0]
            c.execute("update queue set payload=x'00' where id=?",(first,))
        state=self.poll()
        self.assertIn('sm transfer',state['held'])
        self.assertEqual(state['damaged'],['sm'])
        self.assertFalse(frame.exists())
        state=self.poll()
        self.assertEqual(state['damaged'],[])
        self.assertEqual(state['repaired'],1)
        self.assertEqual(state['added']['sm'],0)
        self.assertEqual(self.poll(False)['received'],41)
        self.assertEqual(self.poll()['acknowledged'],41)

    def test_replacement_pairing_during_disconnection(self):
        self.replay()
        self.poll()
        frame=self.share/'move38-sm.cg35'
        original=frame.read_bytes()
        key=os.urandom(32).hex()
        for role,folder in [('Server',self.server),('Laptop',self.laptop)]:
            with patch.object(core,'DATA',folder):wire.configure(self.share,role,key,True)
        self.assertEqual(self.poll(False)['received'],0)
        self.assertEqual(self.poll()['pending'],41)
        self.assertNotEqual(frame.read_bytes(),original)
        self.assertEqual(self.poll(False)['received'],41)
        self.assertEqual(self.poll()['acknowledged'],41)

    def test_withdraw_settled_card_before_later_research(self):
        self.replay()
        now=time.time()
        grant=inc.rights(self.server,now)
        card=intake31.BOX['fixtures'][self.fixture]
        card.update(status='Completed',changed=now-172810,time=now-172810)
        for x,items in card['rows'].values():x['start']-=172810
        self.assertIn(self.fixture,inc.buffer(self.server,{self.fixture:card},grant,now))
        self.poll()
        self.assertEqual(self.poll(False)['received'],0)
        self.poll()
        # Seed a pre-upgrade laptop study to check withdrawal of the original licensed copy.
        self.assertIn(self.fixture,inc.buffer(self.laptop,{self.fixture:card},grant,now))
        # Simulate a correction arriving before the hourly settled buffer refresh.
        card.update(changed=time.time()-1,time=time.time(),rows={})
        self.assertEqual(self.poll()['pending'],1)
        self.assertEqual(self.poll(False)['received'],1)
        self.assertNotIn(self.fixture,inc.buffer(self.laptop,{},grant,time.time()))
        self.assertEqual(self.poll()['pending'],0)
        with patch.object(core,'DATA',self.server):
            self.assertEqual(wire.export_closed(wire.config()),0)

    def test_scope_must_include_every_fixture(self):
        grant=inc.rights(self.server,time.time())
        rows=[[self.fixture,'2026-12-01','ODI','male',1,1,1,2,0,0,1]]
        cfg=wire.config()
        self.assertRaises(ValueError,wire.release,'closed',rows,cfg,grant['end']+1,grant['token'])
        rows[0][0]+=1
        self.assertRaises(ValueError,wire.release,'closed',rows,cfg,time.time()+120,grant['token'])
        self.assertFalse((self.share/'closed.cg35').exists())

class BackupIntegrity(unittest.TestCase):
    setUp=test_offsite38.Offsite.setUp
    first=test_offsite38.Offsite.first

    def test_damaged_derivation_salt_blocks_new_receipt(self):
        b=offsite38
        a=self.first()
        marker=self.dest/'cg38.id'
        data=marker.read_bytes()
        marker.write_bytes(bytes([data[0]^1])+data[1:])
        with patch.object(time,'time',return_value=a['next']+1):
            self.assertIn('Retry',b.tick()['state'])
        self.assertEqual(a['sha'],b.report()['sha'])
        self.assertEqual(len(list(self.dest.rglob('*.cg38'))),1)
        marker.write_bytes(data)
        self.assertEqual(b.recover(a['location'],self.secret,a['sha'])['files'],a['files'])

    def test_failed_activation_returns_supplied_assets(self):
        b=offsite38
        a=self.first()
        self.data.rename(self.data.parent/'original')
        world=b.ROOT/'world.db'
        world.rename(b.ROOT/'old.world')
        original=Path.rename
        def interrupted(path,target):
            if target==self.data:raise OSError('Interrupted before activating profile')
            return original(path,target)
        with patch.object(Path,'rename',interrupted):
            self.assertRaises(OSError,b.recover,a['location'],self.secret,a['sha'],True)
        self.assertFalse(world.exists())
        self.assertFalse(self.data.exists())
        self.assertTrue(b.recover(a['location'],self.secret,a['sha'],True)['activated'])
        self.assertTrue(world.exists())

    def test_generation_contains_current_model_code(self):
        b=offsite38
        code=b.ROOT/'league39.py'
        code.write_bytes(b'# model schema')
        with (b.ROOT/'FILES.sha256').open('ab')as f:f.write((wire.sha(code.read_bytes())+'  league39.py\n').encode())
        self.assertIn('assets/league39.py',[name for name,_,_ in b.files()])

class ModelFailure(unittest.TestCase):
    def setUp(self):
        self.tmp=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',self.tmp/'profile'))
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('offline')))
        share=self.tmp/'transfer';share.mkdir()
        self.cfg=dict(role='Server',folder=str(share),key=os.urandom(32).hex(),transfer=True)

    def test_same_day_research_profiles_and_authenticated_withdrawal(self):
        # Synthetic validation proof for exercising the staging path only.
        import archive29,datetime as dt,govern37 as gov,learn37,live_validation,memory37 as m
        now=time.time();day=dt.datetime.fromtimestamp(now,dt.timezone.utc).date()
        iso=lambda stamp:dt.datetime.fromtimestamp(stamp,dt.timezone.utc).isoformat()
        old=(day-dt.timedelta(days=2)).isoformat()
        role=wire.local()
        (core.DATA/'condition-study.json').write_text(json.dumps(dict(owner_approved=True,
            training_and_retention=True,rights_ref='isolation test',sources={},matches=[],
            start=iso(now-600),expires=iso(now+900))))
        scope=live_validation.journal._policy(core.DATA,now)['token']
        g='T20/male'
        model=dict(group=g,schema=learn37.REV,cut=old,targets=[],base='base',beta=[[0.]*29]*6,
            cal=[[0.,1.]]*6,choice=[0]*6,regimes=[],weights={'all':[1.,0.,0.,0.,0.,0.]})
        proof=dict(action='Promote research model',bias=[.001,.003],games=85,n=8000,dates=52,bands=[[-.01,-.001]]*4)
        packed=archive29.pack(model)
        with closing(m.open_db())as c,c:
            learn37.init(c)
            for i,stamp in enumerate((old,day.isoformat())):
                row=dict(game=str(i),sha=str(i)*64,day=stamp,end=stamp,cohort=g,ground='Site '+str(i),
                         competition='Test event',attempts=1)
                m.incoming(c,row,archive29.pack([['A',1,1,0,[]]]),{'person'+str(i):m.empty()},
                           'https://cricsheet.org/',m.version(row))
            m.store(c,'pending',0)
            c.execute("insert into runs values('x',?,?,?,'complete',?,null,?,?,?,null)",
                (g,now-1,now,json.dumps(dict(revision=2)),packed,archive29.digest(packed),'{"support":{}}'))
            c.execute("insert into champions values(?,'x',null,?,?)",(g,now,scope))
            c.execute("insert into watch37 values('x',?,?,?,?)",(g,now,proof['action'],json.dumps(proof)))
        laptop=dict(self.cfg,role='Laptop')
        self.assertIn('sent',gov.exchange(laptop,scope))
        with patch.object(gov.sx,'cached',return_value=(dict(group=g),)):
            self.assertIn('Accepted',gov.exchange(self.cfg,scope))
            pkg=gov.staged(g,time.time())
            self.assertEqual(pkg['through'],(day-dt.timedelta(days=1)).isoformat())
            self.assertEqual(list(pkg['players']),['person0'])
            self.assertEqual(list(pkg['grounds']),[m.ground('Site 0')])
            (core.DATA/'server35.flag').write_bytes(b'inference-only')
            with patch.object(gov,'vote',return_value={'weight':0})as vote:
                self.assertEqual(gov.shadow(g,dict(date=day.isoformat()),[],None,None,None,'x',time.time()),{'weight':0})
                self.assertIsNone(gov.shadow(g,dict(date=pkg['through']),[],None,None,None,'x',time.time()))
                vote.assert_called_once()
            (core.DATA/'server35.flag').unlink()
        with closing(m.open_db())as c,c:
            c.execute("insert into revisions(stamp,game,before,reason)select ?,'0',id,'withdrawal' from books where game='0'",(time.time(),))
        self.assertIn('No qualified',gov.exchange(laptop,scope))
        self.assertIn('cleared',gov.exchange(self.cfg,scope))
        self.assertIsNone(gov.staged(g,time.time()))
        self.assertTrue((role/'memory-prior.dpapi').is_file())

    def test_staging_corruption_restores_previous_protected_slot(self):
        dest=wire.local()/'memory-stage.dpapi'
        prior=wire.local()/'memory-prior.dpapi'
        wire.commit_verified(dest,prior,dict(id='a'))
        first=dest.read_bytes()
        original=wire.save
        def damaged(p,data):
            if p==dest and data!=first:data=b'corrupt'
            original(p,data)
        with patch.object(wire,'save',side_effect=damaged):
            self.assertRaises(OSError,wire.commit_verified,dest,prior,dict(id='b'))
        self.assertEqual(first,dest.read_bytes())
        self.assertEqual(first,prior.read_bytes())
        self.assertEqual(json.loads(vault.read(dest))['id'],'a')

    def test_rejected_application_check_restores_previous_champion(self):
        name='engine_models.json.gz'
        dest=self.tmp/name
        old=gzip.compress(b'{"test":1}')
        new=gzip.compress(b'{"test":2}')
        dest.write_bytes(old)
        wire.release('pinned',{name:base64.b64encode(new).decode()},self.cfg,time.time()+120)
        def failure(root):
            self.assertEqual(dest.read_bytes(),new)
            raise bootstrap.SetupError('Unhealthy release')
        with patch.object(wire,'champions',return_value={name:wire.sha(new)}),\
             patch.object(bootstrap,'member',return_value=dest),\
             patch.object(bootstrap,'verify_app',side_effect=failure),\
             patch.object(supervisor,'exclusive',return_value=nullcontext()):
            self.assertRaises(bootstrap.SetupError,wire.deploy,self.cfg)
        self.assertEqual(dest.read_bytes(),old)

    def test_linked_or_corrupt_output_never_published(self):
        path=Path(self.cfg['folder'])/'closed.cg35'
        target=self.tmp/'another'
        target.write_bytes(b'original')
        os.link(target,path)
        self.assertRaises(ValueError,wire.release,'closed',[],self.cfg,time.time()+120)
        self.assertEqual(target.read_bytes(),b'original')
        path.unlink()
        with patch.object(os,'replace',side_effect=OSError('disk error')):
            self.assertRaises(OSError,wire.release,'closed',[],self.cfg,time.time()+120)
        self.assertEqual(list(path.parent.iterdir()),[])
