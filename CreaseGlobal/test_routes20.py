"""Route and privacy tests with an isolated Windows profile and simulated browser requests."""
import io,json,time,unittest
from http.cookies import SimpleCookie
from unittest.mock import patch
import test_sessions04 as base
import core,membership

class Routes(unittest.TestCase):
    def setUp(self):
        self.fixture=base.Sessions()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.server=self.fixture.server
        self.cookies={}
        for k in ('owner','viewer'):
            self.fixture.call(dict(op='home'),getattr(self.fixture,k),web=True)
            self.cookies[k]=self.fixture.headers['Set-Cookie'].split(';',1)[0]
    def get(self,path,name=None,code=200):
        g=self.server.gateway
        env=dict(PATH_INFO=path,REQUEST_METHOD='GET',HTTP_HOST='localhost:8765',REMOTE_ADDR='127.0.0.1',
                 HTTP_COOKIE=self.cookies.get(name,''),**{'wsgi.input':io.BytesIO(b'')})
        out=[]
        body=b''.join(self.server.app(env,lambda status,headers:out.extend((int(status[:3]),dict(headers)))))
        self.assertEqual(out[0],code,path)
        if not path.endswith('.js'):self.assertEqual(out[1]['Cache-Control'],'no-store')
        return body
    def post(self,path,role,q,code=200,**headers):
        return self.fixture.call(q,cookie=self.cookies.get(role),web=True,status=code,headers=dict(PATH_INFO=path,**headers))
    def test_pages(self):
        for u in self.server.ADMIN_ROUTES:
            if u in ('/admin','/admin/login'):self.assertIn(b'/signin41.js',self.get(u))
            else:self.get(u,None,401)
            self.assertIn(b'/app.js',self.get(u+'/',"owner"))
            self.assertNotIn(b'/app.js',self.get(u,'viewer',403))
        self.get('/admin/unknown','owner',404)
        for u in self.server.ADMIN_ASSETS:
            self.get(u,None,401)
            self.get(u,'viewer',403)
            self.assertTrue(self.get(u,'owner'))
    def test_legacy_and_api(self):
        for path in ('/api/activation','/api/matches'):
            self.post(path,None,{},401)
            self.post(path,'viewer',dict(action='matchCentre'),403)
            self.post(path,'owner',{},403,HTTP_ORIGIN='https://invalid.example')
        for op in self.server.CONTROL_OPS:
            self.post('/api','viewer',dict(op=op),403)
        self.post('/api','viewer',dict(panel='Admin'),403)
        self.post('/api','viewer',dict(panel='Engines'),403)
        self.post('/api/matches','owner',dict(action='saveKey'),400)
        self.post('/api/matches','owner',dict(action='major'),400)
    def test_session_logout_and_controls(self):
        for role in ('viewer','owner'):
            for q in ({},dict(panel='Forecasts'),dict(op='home')):
                record=self.post('/api',role,q)
                self.assertFalse(set(record)&base.PRIVATE_FIELDS)
        self.assertIn('settings',self.post('/api','owner',dict(panel='Admin')))
        self.assertIn('chain',self.post('/api','owner',dict(panel='Admin',op='verify')))
        self.post('/api','owner',dict(op='logout'))
        self.get('/activation.js','owner',401)
        self.post('/api/activation','owner',{},401)
    def test_expiry(self):
        sid=core.digest(self.cookies['owner'].split('=',1)[1])
        self.server.active_until[sid]=time.monotonic()-10
        self.get('/activation.js','owner',401)
        self.post('/api','owner',dict(panel='Admin'),401)
    def test_public_projection(self):
        listing=self.post('/api/matches','owner',dict(action='matchCentre',filter='Live',fixture=0,page=1))['major']
        self.assertTrue('rows' in listing)
        self.assertFalse({'cost','remaining','usage','requests_today','health','access','permissions','keys'} & set(listing))
        doc=self.post('/api/matches','owner',dict(action='reviewCase',sample='early'))['review']
        def check(d):
            if isinstance(d,dict):
                self.assertFalse({'seal','inputs','raw','token','proof','records_used','review_packet','audit19'}&set(d))
                for v in d.values():check(v)
            elif isinstance(d,list):
                for v in d:check(v)
        check(doc)
        self.assertIn('ball',doc['rows'])
        self.assertIn('5',doc['rows'])
