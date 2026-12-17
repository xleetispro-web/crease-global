"""Temporary owner and viewer profiles only. Never use an installed profile for reset tests."""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from http.cookies import SimpleCookie
import io, json, secrets, time, unittest
from unittest.mock import patch
import core, owner_password as p, server, test_sessions04


class Passwords(unittest.TestCase):
    def setUp(self):
        # Isolate the original password verifier's own limits from the stricter durable gate tested separately.
        self.enterContext(patch('shield41.begin',return_value=None))
        self.app=test_sessions04.Sessions('test_cookie_lifetime_web_and_logout')
        self.addCleanup(self.app.doCleanups)
        self.app.setUp()
        self.enterContext(patch.object(p,'attempts',deque()))
        self.first=secrets.token_urlsafe(20)
        self.second=secrets.token_urlsafe(23)
        self.base=self.app.folder

    def http(self, body, *, cookie=None, headers=None, expected=200, raw=None):
        g=server.gateway
        env=dict(HTTP_HOST=g.host, HTTP_ORIGIN=g.origin,HTTP_X_CREASE_CLIENT='web',HTTP_SEC_FETCH_SITE='same-origin',
                 CONTENT_TYPE='application/json',REMOTE_ADDR='127.0.0.1',PATH_INFO='/api/owner-password',REQUEST_METHOD='POST')
        import shield41
        if not g.secure:env.update(HTTP_HOST='localhost:8765',HTTP_ORIGIN='http://localhost:8765')
        if not hasattr(self,'factor'):self.factor=shield41.issue_local()
        env['HTTP_X_CREASE_FACTOR']=self.factor
        if cookie:env['HTTP_COOKIE']=cookie
        if g.secure:env['HTTP_X_CREASE_GATEWAY']=g._proof
        env.update(headers or {})
        env['wsgi.input']=io.BytesIO(json.dumps(body).encode() if raw is None else raw)
        out=[]
        result=b''.join(server.app(env,lambda code,h:out.append((int(code[:3]),dict(h)))))
        code,head=out[0]
        self.assertEqual(head['Cache-Control'],'no-store')
        if expected is not None:self.assertEqual(code,expected)
        for value in (self.first,self.second,self.app.owner,self.app.viewer):
            self.assertFalse(value.encode() in result)
        if code!=200:
            self.assertNotIn('Set-Cookie',head)
            return code
        if hasattr(self,'factor'):del self.factor
        self.assertEqual(json.loads(result),dict(ok=True))
        self.assertIn('HttpOnly',head['Set-Cookie'])
        self.assertIn('SameSite=Strict',head['Set-Cookie'])
        if g.secure:self.assertIn('; Secure',head['Set-Cookie'])
        return head['Set-Cookie'].split(';')[0]

    def reset(self, code=None, password=None):
        pwd=password or self.first
        return dict(op='reset',code=code or p.issue_local(self.base),password=pwd,confirm=pwd)

    def login(self):
        return dict(op='login',password=self.first)

    def test_no_secret_and_real_session(self):
        before=(self.base/'owner.dpapi').read_bytes()
        q=self.reset()
        session=self.http(q)
        self.assertTrue(self.app.call(dict(panel='Admin'),cookie=session,web=True)['owner'])
        self.http(q,expected=403)
        self.assertTrue((self.base/'owner.dpapi').read_bytes()==before)
        record=p.vault.read(self.base/p.FILE)
        self.assertFalse(self.first in record or q['code'] in record or 'challenge' in record)
        self.app.call(dict(op='logout'),cookie=session,web=True)
        self.app.call({},cookie=session,web=True,status=401)
        self.app.gateway(True)
        session=self.http(self.login())
        self.assertTrue(self.app.call(dict(panel='Forecasts'),cookie=session,web=True)['owner'])

    def test_change_invalidates_sessions_and_codes(self):
        first=self.http(self.reset())
        other=self.http(self.login())
        challenge=self.reset()
        viewer=self.app.action(self.app.viewer)['session']
        q=dict(op='change',current=self.first,password=self.second,confirm=self.second)
        self.http(q,expected=403)
        self.http(q,cookie='crease_local='+viewer,expected=403)
        self.http(dict(q,current=self.second),cookie=first,expected=403)
        new=self.http(q,cookie=first)
        self.http(self.login(),expected=403)
        self.http(challenge,expected=403)
        for old in (first,other):
            self.app.call({},cookie=old,web=True,status=401)
        self.assertTrue(self.app.call(dict(panel='Admin'),cookie=new,web=True)['owner'])
        self.assertFalse(self.app.action(viewer)['owner'])
        self.assertTrue(self.app.action(self.app.owner)['owner'])
        self.http(dict(op='login',password=self.second))

    def test_invalid_and_expired(self):
        q=self.reset()
        self.http(dict(q,confirm='mismatch'),expected=400)
        self.http(dict(q,password='x',confirm='x'),expected=400)
        for i in range(5):
            self.http(dict(q,code='bad'),expected=403)
        self.http(q,expected=403)
        q=self.reset()
        with patch.object(p.time,'time',return_value=time.time()+610):
            self.http(q,expected=403)
        newer=self.reset()
        self.http(q,expected=403)
        self.http(newer)
        self.http(self.login())

    def test_reset_login_limits(self):
        q=self.reset()
        for i in range(6):self.http(self.login(),expected=403)
        self.http(self.login(),expected=429)
        self.http(q)
        self.http(self.login())

    def test_boundaries(self):
        q=self.reset()
        for header in [dict(HTTP_HOST='example.invalid'),dict(HTTP_ORIGIN='http://localhost'),
                       dict(HTTP_X_CREASE_CLIENT=''),dict(HTTP_SEC_FETCH_SITE='cross-site'),
                       dict(REMOTE_ADDR='192.0.2.1'),dict(CONTENT_TYPE='text/plain'),
                       dict(QUERY_STRING='test=test'),dict(HTTP_AUTHORIZATION='Bearer '+self.app.owner)]:
            self.http(q,headers=header,expected=403)
        self.http(q,headers=dict(REQUEST_METHOD='GET'),expected=404)
        self.http(q,raw=b'[]',expected=400)
        self.http(q,raw=b'{"op":"login","op":"reset"}',expected=400)
        self.http(q,raw=b'X'*4097,expected=413)
        self.http(dict(op='issue'),expected=400)
        self.http(dict(q,role='owner'),expected=400)
        self.http(q)

    def test_key_binding(self):
        self.http(self.reset())
        key=secrets.token_urlsafe(32)
        import shield41
        self.factor=shield41.issue_local()
        p.vault.write(self.base/'owner.dpapi',key)
        self.http(self.login(),expected=503)
        with core.db() as db:db.execute("UPDATE users SET token=? WHERE role='owner'",(core.digest(key),))
        self.http(self.login(),expected=403)
        self.http(self.reset(password=self.second))

    def test_single_use_race(self):
        q=self.reset()
        with ThreadPoolExecutor(2) as pool:
            out=list(pool.map(lambda n:self.http(q,expected=None),range(2)))
        self.assertEqual(sum(isinstance(v,str) for v in out),1)
        self.assertIn(403,out)

    def test_write_failure_and_lost_password(self):
        old=self.http(self.reset())
        q=self.reset(password=self.second)
        with patch.object(p.os,'replace',side_effect=OSError('offline')):
            self.http(q,expected=503)
        self.http(self.login())
        self.http(q)
        self.app.call({},cookie=old,web=True,status=401)
        self.http(self.login(),expected=403)
        self.http(dict(op='login',password=self.second))

    def test_original_settings(self):
        def snapshot():
            with core.db() as db:
                return [list(map(tuple,db.execute('select * from '+t))) for t in ('settings','users','access_rules')]
        before=snapshot()
        self.http(self.reset())
        self.assertTrue(before==snapshot())
        source=(core.ROOT/'app.js').read_text('utf-8')
        self.assertIn('data-do="passwordReset"',source)
        self.assertIn('data-do="passwordChange"',source)
        self.assertNotIn('clipboard',source.split('function passwordFields')[1].split('async function api(')[0])
