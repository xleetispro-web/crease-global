"""Offline tests of paired release decisions. Ephemeral identities only."""
import base64,io,os,secrets,tempfile,time,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import pc_follow as f
import auto37

class PairedUpdate(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.r=self.root/'private'
        self.r.mkdir()
        self.runtime=f.core.ROOT/'runtime'
        self.manifest=self.root/'FILES.sha256'
        self.manifest.write_bytes(b'approved test base')
        self.cfg=dict(role='Laptop',transfer=True,key=secrets.token_hex(32),folder=str(self.root))
        self.server=dict(self.cfg,role='Server')
        self.now=time.time()
        self.m=dict(stamp=self.now,expires=self.now+2000,app='e'*64)
        self.d=dict(pcMajor=20,pcMinor=88,pcFollow=1)
        for obj,attr,val in ((f.core,'DATA',self.r),(f.core,'ROOT',self.root),(f.gh,'VERSION','20.87')):
            ctx=patch.object(obj,attr,val)
            ctx.start()
            self.addCleanup(ctx.stop)
    def test_catchup_uses_only_new_verified_tickets(self):
        import relay38
        first=({},dict(ticket='A',rows=512))
        second=({},dict(ticket='B',rows=20))
        with patch.object(auto37,'disabled',return_value=False),patch.object(f.wire,'config',return_value=self.cfg),\
             patch.object(f.wire,'receive',side_effect=[first,second,second,second]) as receive,\
             patch.object(relay38,'tick',return_value=dict(roanuz='Checked')) as tick:
            self.assertEqual(f.catch_up(self.server,dict(roanuz='Checked')),0)
            self.assertEqual(f.catch_up(self.cfg,dict(roanuz='Paused')),0)
            receive.assert_not_called()
            self.assertEqual(f.catch_up(self.cfg,dict(roanuz='Checked')),1)
            tick.assert_called_once_with()
    def test_live_counts_separate_and_expiring(self):
        import sqlite3,roanuz66 as rz
        c=sqlite3.connect(':memory:')
        self.addCleanup(c.close)
        self.assertFalse(f.delivery(c,100))
        c.execute("create table cg_ext_roanuz66(id text primary key,v_body blob,v_count integer,v_at real,v_end real)")
        c.execute("insert into cg_ext_roanuz66 values('count:acked',null,512,90,0)")
        c.executemany("insert into cg_ext_roanuz66 values(?,null,0,20,?)",[('batch:A',99),('batch:B',110)])
        c.execute("insert into cg_ext_roanuz66 values('receipt',?,0,90,110)",(rz.pack(dict(eligible=0,training='Waiting',path='omit')),))
        d=f.delivery(c,100)
        self.assertEqual((d['accepted'],d['pending'],d['eligible'],d['state']),(512,1,0,'Waiting'))
        self.assertNotIn('path',d)
        self.assertIsNone(f.delivery(c,110)['eligible'])
    def test_only_fresh_higher_opted_in(self):
        self.assertEqual(f.requested(self.m,self.d,self.now),'v20.88')
        for fields in (dict(pcFollow=0),dict(pcMinor=87),dict(pcMinor=86),dict(pcMajor=18)):
            self.assertIsNone(f.requested(self.m,dict(self.d,**fields),self.now))
        for delta in (-61,901,2001):
            self.assertIsNone(f.requested(self.m,self.d,self.now+delta))
        with self.assertRaises(ValueError):f.requested(self.m,dict(self.d,pcMinor='88'),self.now)
    def test_encrypted_metadata_only(self):
        # The test manifest belongs to a scratch root. Load only the installed runtime DLL.
        cipher=f.wire.cipher
        def installed(*args):
            with patch.object(f.core,'ROOT',self.runtime.parent):return cipher(*args)
        ctx=patch.object(f.wire,'cipher',installed)
        ctx.start()
        self.addCleanup(ctx.stop)
        f.wire.release('disk38-Server',self.d,self.server,self.now+1000)
        self.manifest.write_bytes(b'older build')
        m,d=f.peer(self.cfg)
        self.assertEqual(d,self.d)
        with self.assertRaises(ValueError):f.wire.receive('disk38-Server',self.cfg)
        with self.assertRaises(ValueError):f.peer(dict(self.cfg,key=secrets.token_hex(32)))
        p=self.root/'disk38-Server.cg35'
        raw=p.read_bytes()
        p.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        with self.assertRaises(ValueError):f.peer(self.cfg)
    def test_preference_bound_to_pair(self):
        with patch.object(f.wire,'config',return_value=self.server):
            with self.assertRaises(ValueError):f.enable(True)
            (self.r/'server35.flag').touch()
            f.enable(True)
            self.assertTrue(f.opt(self.server))
            self.assertFalse(f.opt(dict(self.server,key=secrets.token_hex(32))))
            with patch.object(f.rel,'state',return_value=dict(status='Verifying')):
                self.assertNotIn('pcFollow',f.stamp(self.server))
            with patch.object(f.rel,'state',return_value=dict(status='Healthy')):
                self.assertEqual(f.stamp(self.server)['pcFollow'],1)
            f.enable(False)
            self.assertFalse(f.opt(self.server))
    def test_archive_and_worker_signatures(self):
        seed=secrets.token_bytes(32)
        def sign(raw):return f.crypto40.attest(seed,raw)[1].hex()
        pub=f.crypto40.attest(seed,b'')[0]
        base=f.rel.current(self.root)
        tree='a'*40
        target='e'*64
        proof=dict(key=pub.hex(),tree=tree,base=base,target=target,sig=sign(f.pack.proof(tree,base,target)))
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w') as z:z.writestr(f.pack.PROOF,f.wire.enc(proof))
        archive=buffer.getvalue()
        files={k:b'# '+target.encode() for k in f.FILES}
        ctrl=dict(version='20.88',target=target,tree=tree,files={k:f.wire.sha(files[k]) for k in f.FILES[-4:-1]})
        files[f.FILES[-1]]=f.wire.enc(dict(details=ctrl,signature=sign(b'Crease/PC-Workers/20.88\0'+f.wire.enc(ctrl))))
        meta=dict(version='v20.88',target=target,tree=tree,base=base,archive=f.wire.sha(archive),
                  files={k:f.wire.sha(b) for k,b in files.items()})
        obj=dict(metadata=meta,publisher=pub.hex(),signature=sign(f.material(meta)),
                 data={k:base64.b64encode(b).decode() for k,b in files.items()})
        def check(a=archive,t=target):return f.validate_assets(f.wire.enc(obj),a,'v20.88',t,self.root)
        with self.assertRaises(ValueError):check()
        with patch.object(f.gh,'PIN',f.wire.sha(pub)):
            self.assertEqual(check()['laptop_cycle.py'],files['laptop_cycle.py'])
            with self.assertRaises(ValueError):check(archive+b'X')
            with self.assertRaises(ValueError):check(t='c'*64)
            obj['data']['laptop_cycle.py']=''
            with self.assertRaises(ValueError):check()
            obj['data']['../other']=''
            with self.assertRaises(ValueError):check()
    def test_recheck_opt_out_and_retry_budget(self):
        info=(self.m,self.d)
        with patch.dict(os.environ,CREASE_OFFLINE='0'),patch.object(auto37,'disabled',return_value=False),\
             patch.object(f.wire,'config',return_value=self.cfg),patch.object(f,'peer') as peer,\
             patch.object(f.bootstrap,'verify_app'),patch.object(f,'fetch',return_value=(b'x',{})) as fetch,\
             patch.object(f,'install') as install:
            peer.side_effect=[info,(self.m,dict(self.d,pcFollow=0)),info]
            self.assertFalse(f.follow(self.root))
            self.assertFalse(f.follow(self.root))
            fetch.assert_called_once()
            install.assert_not_called()
            f.state_path().unlink()
            peer.side_effect=[info,info]
            self.assertTrue(f.follow(self.root))
            install.assert_called_once()
            self.assertEqual(f.read_state()['code'],3)
