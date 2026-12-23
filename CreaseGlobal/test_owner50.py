"""An isolated request from the actual web handler to the test server profile."""
import sys,os,json,subprocess,secrets,unittest
from pathlib import Path
from unittest.mock import patch

import core,test_instance49,manager35,sync35
class Pair(unittest.TestCase):
    def test_form(self):
        case=test_instance49.Fresh('test_new_profile')
        self.addCleanup(case.doCleanups)
        case.setUp()
        self.assertEqual(case.send(case.request(case.code())),{'ok':True})
        nonce=case.send(dict(op='challenge'))['challenge']
        signed=test_instance49.browser48.message(case.app.server.gateway.origin,nonce)
        sig=test_instance49.crypto40.attest(case.seed,signed)[1].hex()
        self.assertTrue(case.send(dict(op='prove',challenge=nonce,signature=sig))['ok'])
        cookie=case.app.headers['Set-Cookie'].split(';')[0]
        self.assertIn(case.app.folder,core.DATA.parents)
        (core.DATA/'server35.flag').write_bytes(b'inference-only')
        (core.DATA.parent/'FILES.sha256').write_bytes((core.ROOT/'FILES.sha256').read_bytes())
        dll='runtime/libcrypto-3.dll'
        (core.DATA.parent/'runtime').mkdir(exist_ok=True)
        (core.DATA.parent/dll).write_bytes((core.ROOT/dll).read_bytes())
        self.enterContext(patch.object(core,'ROOT',core.DATA.parent))
        def submit(flag,expected,password=case.secret):
            q=dict(op='pair49',key=secrets.token_hex(32),transfer=flag,confirm=True,current=password)
            return case.app.call(q,web=True,status=expected,cookie=cookie,
                headers=dict(PATH_INFO='/api/desk',HTTP_SEC_FETCH_SITE='same-origin'))
        submit(False,400)
        submit(True,400,'incorrect')
        self.assertFalse(manager35.status()['paired'])
        for invalid in ('false','on','true',None,0,1):
            submit(invalid,400)
        resp=case.app.call(dict(op='pair49',current=case.secret,confirm=True,key=secrets.token_hex(32)),
            web=True,status=400,cookie=cookie,headers=dict(PATH_INFO='/api/desk',HTTP_SEC_FETCH_SITE='same-origin'))
        self.assertIn('transfer',resp['error'].lower())
        self.assertFalse(manager35.status()['paired'])
        submit(True,200)
        self.assertTrue(manager35.status()['automatic'])
        self.assertEqual(sync35.config()['role'],'Server')
        out=case.app.call(dict(op='probe50'),web=True,status=200,cookie=cookie,
            headers=dict(PATH_INFO='/api/desk',HTTP_SEC_FETCH_SITE='same-origin'))
        self.assertIn('Waiting',out['message'])
        child="import sys,pathlib,core,sync35;core.DATA=pathlib.Path(sys.argv[1]);q=sync35.config();assert q['role']=='Server' and q['transfer'] is True"
        subprocess.run([sys.executable,'-B','-c',child,str(core.DATA)],check=True)
        submit(True,400)

    def test_windows_removal(self):
        import hashlib,test_shield41,instance49,shield41
        h=test_shield41.Shield('test_unlink_local_only')
        self.addCleanup(h.doCleanups)
        h.setUp()
        h.password()
        seed=secrets.token_bytes(20)
        shield41.enroll(h.current,seed,shield41.totp(seed,h.now//shield41.PERIOD))
        h.now+=2
        local=h.local|{'crease.private':True,'REMOTE_ADDR':'127.0.0.1','crease.tls':True,'HTTP_SEC_FETCH_SITE':'same-origin'}
        self.enterContext(patch.object(instance49,'CONTROL',h.root))
        self.enterContext(patch.object(instance49,'separate',return_value=True))
        digits=str(secrets.randbelow(100000000)).zfill(8)
        salt=secrets.token_hex(16)
        digest=hashlib.sha256((salt+'|'+digits).encode()).hexdigest()
        q=dict(h.q,action='unlink',factor=digits,confirm=True,current=h.current)
        p=h.root/'factor.sha256'
        p.write_text('|'.join((str(h.now-181),salt,digest)))
        self.assertRaises(shield41.Denied,shield41.dispatch,local,q)
        p.write_text('|'.join((str(h.now),salt,digest)))
        self.assertRaises(shield41.Denied,shield41.dispatch,local|{'crease.external':True},q)
        self.assertEqual(shield41.dispatch(local,q)['method'],'Windows')
        self.assertTrue(h.status()['mandatory'])
