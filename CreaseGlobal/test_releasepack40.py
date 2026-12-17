"""Generate isolated local Git objects. No remote, commit hooks, private source or real account required."""
from pathlib import Path
import shutil,tempfile,unittest,json
import releasepack40 as pack,test_release40,release31 as rel

@unittest.skipUnless(shutil.which('git'),'packaging host requires Git')
class Package(unittest.TestCase):
    manifest=test_release40.Release.manifest
    package=test_release40.Release.package
    def setUp(self):
        test_release40.Release.setUp(self)
        self.stage.rename(self.root/'earlier')
        self.folder=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.repo=self.folder/'source';self.repo.mkdir()
        self.out=self.folder/'approved'
        git=pack.git
        git(self.repo,'init','--bare','--quiet')
        blob=git(self.repo,'hash-object','-w','--stdin',data=b'new').strip()
        self.tree=git(self.repo,'mktree',data=b'100644 blob '+blob+b'\tapp.js\n').strip().decode()
        commit=git(self.repo,'-c','user.name=local','-c','user.email=test@example.invalid','-c','commit.gpgsign=false',
                  'commit-tree',self.tree,'-m','offline unit test').strip().decode()
        for branch in ('main','staging'):git(self.repo,'update-ref','refs/heads/'+branch,commit)
    def test_pin_and_receive(self):
        self.assertRaises(ValueError,pack.package,self.root,self.repo,'0'*40,self.out)
        pin=pack.package(self.root,self.repo,self.tree,self.out)
        self.assertRaises(ValueError,pack.receive,self.root,self.out,self.tree,'0'*64)
        signed=self.out/pack.PROOF
        record=json.loads(signed.read_bytes())
        signed.write_text(json.dumps(dict(record,sig='00'*64)))
        self.assertRaises(ValueError,pack.receive,self.root,self.out,self.tree,pin)
        signed.write_text(json.dumps(record))
        p=self.out/'app.js';p.write_bytes(b'tamper')
        self.assertRaises(ValueError,pack.receive,self.root,self.out,self.tree,pin)
        self.assertFalse(self.stage.exists())
        p.write_bytes(b'new')
        result=pack.receive(self.root,self.out,self.tree,pin)
        self.assertEqual(rel.report(self.root)['available'],result)
        self.assertEqual((self.stage/'app.js').read_bytes(),b'new')
        self.assertFalse(rel.pending(self.root))
    def test_no_extra_payload(self):
        pin=pack.package(self.root,self.repo,self.tree,self.out)
        (self.out/'unknown.py').write_bytes(b'')
        self.assertRaises(ValueError,pack.receive,self.root,self.out,self.tree,pin)
