"""Private HTTPS WSGI paths with disposable owner credentials and real Ed25519."""
import secrets, unittest
from unittest.mock import patch
import browser48, crypto40, server, shield41, test_owner_password


class Browser(unittest.TestCase):
    def setUp(self):
        p = test_owner_password.Passwords('test_no_secret_and_real_session')
        self.addCleanup(p.doCleanups)
        begin = shield41.begin
        p.setUp()
        # Restore the actual durable throttle patched in the password-only fixture.
        self.enterContext(patch.object(shield41,'begin',begin))
        self.p = p
        self.app = p.app
        self.app.gateway(True)
        self.owner = p.http(p.reset())
        self.enterContext(patch.object(server,'browser_sessions',{}))
        self.enterContext(patch.object(browser48,'PENDING',{}))
        self.seed = secrets.token_bytes(32)
        self.key = crypto40.attest(self.seed,b'fixture')[0].hex()

    def send(self,q,cookie='',status=200,path='/api/browser48',**extra):
        h=dict(PATH_INFO=path,HTTP_SEC_FETCH_SITE='same-origin')
        return self.app.call(q,web=True,cookie=cookie,status=status,headers=h|extra)

    def change(self,action,status=200,**extra):
        q=dict(op='shield41',action=action,current=self.p.first,confirm=True)
        if action!='forgetBrowser':q['factor']=shield41.issue_local()
        return self.send(q|extra,self.owner,status,'/api/shield41')

    def enroll(self):
        self.change('localFactor',mandatory=False)
        self.assertTrue(self.change('trustBrowser',publicKey=self.key)['browserUntil'])

    def prove(self,seed=None):
        nonce=self.send(dict(op='challenge'))['challenge']
        msg=browser48.message(server.gateway.origin,nonce)
        return dict(op='prove',challenge=nonce,signature=crypto40.attest(seed or self.seed,msg)[1].hex())

    def login(self):
        q=self.prove()
        self.assertEqual(self.send(q),dict(ok=True))
        cookie=self.app.headers['Set-Cookie']
        for flag in ('Secure','HttpOnly','SameSite=Strict'):
            self.assertIn(flag,cookie)
        return cookie.split(';')[0],q

    def test_login_replay_revoke(self):
        self.enroll()
        cookie,q=self.login()
        self.assertTrue(self.app.call(dict(panel='Admin'),web=True,cookie=cookie)['owner'])
        self.send(q,status=403)
        self.change('forgetBrowser')
        self.app.call({},web=True,cookie=cookie,status=401)
        self.send(self.prove(),status=403)

    def test_policy_and_proof(self):
        self.change('trustBrowser',403,publicKey=self.key)
        self.change('localFactor',mandatory=False)
        self.change('trustBrowser',403,publicKey=self.key,factor='')
        self.change('trustBrowser',403,publicKey=self.key,current='incorrect')
        self.send(self.prove(),status=403)
        with shield41.store() as (_,d):
            self.assertIsNone(browser48.current(d))

    def test_signature_and_mandatory_factor(self):
        self.enroll()
        self.send(self.prove(secrets.token_bytes(32)),status=403)
        q=self.prove()
        browser48.PENDING[q['challenge']]=(0,'expired')
        self.send(q,status=403)
        self.change('localFactor',mandatory=True)
        self.send(self.prove(),status=403)

    def test_reset(self):
        self.enroll()
        q=self.prove()
        self.p.http(self.p.reset(password=self.p.second))
        self.send(q,status=403)
        self.send(self.prove(),status=403)

    def test_private_page_and_anonymous_enrollment(self):
        def page(path,cookie=''):
            g=server.gateway
            env=dict(HTTP_HOST=g.host,HTTP_X_CREASE_GATEWAY=g._proof,HTTP_COOKIE=cookie,
                     REMOTE_ADDR='127.0.0.1',PATH_INFO=path,REQUEST_METHOD='GET')
            out=[]
            body=b''.join(server.app(env,lambda code,h:out.append((code,dict(h)))))
            self.assertEqual(out[0][0],'200 OK')
            self.assertEqual(out[0][1]['Cache-Control'],'no-store')
            return body
        self.assertNotIn(b'data-trusted=',page('/admin'))
        self.send(dict(op='shield41',action='trustBrowser',publicKey=self.key,
                       current=self.p.first,confirm=True,factor=shield41.issue_local()),
                  status=401,path='/api/shield41')
        self.enroll()
        self.assertIn(b'data-trusted="yes"',page('/admin'))
        self.assertIn(b'crypto.subtle.sign',page('/browser48.js'))
        cookie,_=self.login()
        self.assertNotIn(b'Owner sign-in',page('/admin',cookie))
        self.change('forgetBrowser')
        self.assertNotIn(b'data-trusted=',page('/admin',cookie))

    def test_origin_and_logout(self):
        self.enroll()
        cookie,_=self.login()
        for h in (dict(HTTP_ORIGIN='https://example.org'),dict(HTTP_SEC_FETCH_SITE='cross-site'),
                  dict(REMOTE_ADDR='192.0.2.8'),dict(HTTP_X_CREASE_GATEWAY='')):
            self.send(dict(op='challenge'),status=403,**h)
        out=[]
        server.app(dict(HTTP_HOST='example.org',PATH_INFO='/api/browser48',REQUEST_METHOD='POST'),
                   lambda code,h:out.append((code,dict(h))))
        self.assertEqual(out[0][0],'403 Forbidden')
        self.assertNotIn('Set-Cookie',out[0][1])
        self.app.call(dict(op='logout'),web=True,cookie=cookie)
        self.send(self.prove(),status=403)
        self.app.gateway(False)
        self.send(dict(op='challenge'),status=403)

    def test_expiry_and_restart(self):
        self.enroll()
        q=self.prove()
        browser48.PENDING.clear()
        server.sessions.clear()
        self.send(q,status=403)
        cookie,_=self.login()
        with shield41.store() as (c,d):
            d['browser']['start']-=8*86400
            shield41.save(c,d)
        self.app.call({},web=True,cookie=cookie,status=401)
        self.send(self.prove(),status=403)
