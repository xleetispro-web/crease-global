"""Fresh-only authorization in disposable profiles with actual protected credentials."""
import hashlib,json,secrets,tempfile,time,unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import instance49 as inst, owner_password as pw, core, vault, crypto40, shield41, test_sessions04, server, browser48


class Fresh(unittest.TestCase):
    def setUp(self):
        self.app=test_sessions04.Sessions('test_cookie_lifetime_web_and_logout')
        self.addCleanup(self.app.doCleanups)
        self.app.setUp()
        self.app.gateway(True)
        self.base=core.DATA
        self.ctrl=self.base.parent/('approval-'+secrets.token_hex(8))
        self.ctrl.mkdir()
        self.addCleanup(self.ctrl.rmdir)
        self.addCleanup(lambda:(self.ctrl/'factor.sha256').unlink(missing_ok=True))
        self.enterContext(patch.object(inst,'CONTROL',self.ctrl))
        self.enterContext(patch.object(inst,'separate',return_value=True))
        self.enterContext(patch.object(inst,'ROOT',self.base))
        self.enterContext(patch.object(core,'DATA',self.base))
        self.secret=secrets.token_urlsafe(22)
        self.seed=secrets.token_bytes(32)
        self.key=crypto40.attest(self.seed,b'proof')[0].hex()
        self.base=self.base/'private'
        core.DATA=self.base
        core.init()
        with core.db()as db:
            vault.write(self.base/'instance49.dpapi',json.dumps(dict(owner=pw.owner(db,self.base),fresh=True)))
    def initial(self):
        return inst.initial()
    def code(self,age=0):
        digits=str(secrets.randbelow(100000000)).zfill(8)
        salt=secrets.token_hex(16)
        stamp=str(int(time.time())-age)
        check=hashlib.sha256((salt+'|'+digits).encode()).hexdigest()
        (self.ctrl/'factor.sha256').write_text('|'.join((stamp,salt,check)))
        return digits
    def send(self,q,status=200):
        return self.app.call(q,web=True,status=status,headers=dict(PATH_INFO='/api/browser48',HTTP_SEC_FETCH_SITE='same-origin'))
    def request(self,code,days=30):
        return dict(op='onboard',current=self.secret,factor=code,publicKey=self.key,days=days,confirm=True)
    def test_new_profile(self):
        code=self.code()
        q=self.request(code)
        self.assertEqual(self.send(q),{'ok':True})
        self.assertFalse(self.initial())
        server.sessions.clear()
        nonce=self.send(dict(op='challenge'))['challenge']
        sig=crypto40.attest(self.seed,browser48.message(server.gateway.origin,nonce))[1].hex()
        self.assertTrue(self.send(dict(op='prove',challenge=nonce,signature=sig))['ok'])
        self.send(q,403)
        with shield41.store()as(c,d):
            self.assertFalse(inst.windows_code(c,d,code))
            self.assertAlmostEqual(shield41.status(c,d)['browserUntil']-time.time(),2592000,delta=30)
            self.assertTrue(inst.windows_code(c,d,self.code()))
    def test_expired_and_wrong_duration(self):
        self.send(self.request(self.code(185)),403)
        self.send(self.request(self.code(),days=9999),403)
        self.assertTrue(self.initial())
    def test_existing_instance_denied(self):
        with patch.object(inst,'separate',return_value=False):
            self.send(self.request(self.code()),403)
        self.assertTrue(self.initial())
