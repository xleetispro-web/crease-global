"""End-to-end HTTP handler tests in a new local DPAPI profile. No real network, keys or permissions."""
import io,json,os,tempfile,time,unittest
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import patch
import server,core,activation,worker,vault

class OwnerSetup(unittest.TestCase):
    def setUp(self):
        temp=self.enterContext(tempfile.TemporaryDirectory())
        self.root=Path(temp)
        self.enterContext(patch.object(core,'DATA',self.root))
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE="1"))
        self.enterContext(patch("socket.getaddrinfo",side_effect=AssertionError("offline only")))
        self.enterContext(patch.dict(server.sessions,clear=True))
        self.enterContext(patch.dict(activation.ATTEMPTS,clear=True))
        core.init()
        self.private=vault.read(self.root/'owner.dpapi')
        self.sample='DEMO_TOKEN_AB_18xyc5076'
        self.owner=self.sign(self.private)
    def send(self,q,code=200,cookie='',path='/api/activation',**extra):
        env=dict(REQUEST_METHOD='POST',HTTP_HOST=server.HOST,PATH_INFO=path,HTTP_X_CREASE_CLIENT='web',
                 HTTP_COOKIE=cookie,CONTENT_TYPE='application/json',HTTP_ORIGIN=server.ORIGIN,HTTP_SEC_FETCH_SITE='same-origin')
        if (path in ('/api/activation','/api/owner-password','/api/desk','/api/assistant','/api/shield41') or
                cookie.startswith(('crease_control=','__Host-crease_control=')) or extra.get('HTTP_AUTHORIZATION')):
            if not server.gateway.secure:
                env.update(HTTP_HOST='localhost:'+str(server.gateway.port),HTTP_ORIGIN='http://localhost:'+str(server.gateway.port))
            if path=='/api/owner-password' or (path=='/api' and extra.get('HTTP_AUTHORIZATION')=='Bearer '+self.private):
                import shield41
                env.update(HTTP_X_CREASE_FACTOR=shield41.issue_local())
        env.update(extra)
        env['wsgi.input']=io.BytesIO(q if isinstance(q,bytes) else json.dumps(q).encode())
        self.headers={}
        def response(status,headers):
            self.headers.update(headers)
            self.assertEqual(int(status[:3]),code)
        raw=server.app(env,response)[0]
        self.assertEqual(self.headers['Cache-Control'],'no-store')
        self.assertNotIn(self.private.encode(),raw)
        self.assertNotIn(self.sample.encode(),raw)
        return json.loads(raw)
    def sign(self,key):
        self.send({'panel':'Forecasts'},path='/api',HTTP_AUTHORIZATION='Bearer '+key)
        return self.headers['Set-Cookie'].split(';')[0]
    def setup_request(self,q,code=200,**kw):
        return self.send(q,code,self.owner,**kw)
    def test_authentication_csrf_and_viewer(self):
        q=dict(action='saveKey',kind='sportmonks',secret=self.sample)
        self.send(q,401)
        self.send(q,403,HTTP_AUTHORIZATION='Bearer '+self.private)
        self.setup_request(q,403,HTTP_ORIGIN='https://example.org')
        self.setup_request(q,403,HTTP_SEC_FETCH_SITE='same-site')
        self.setup_request(q,401,HTTP_X_CREASE_CLIENT='')
        self.setup_request(q,403,CONTENT_TYPE='text/plain')
        self.setup_request(q,403,QUERY_STRING='token=x')
        token=self.setup_request(dict(op='add',name='TestViewer'),path='/api')['token']
        viewer=self.sign(token)
        self.send(q,403,viewer)
        self.send(dict(action='status'),403,viewer)
        action=dict(action='newsWeather',op='status',args={})
        self.send(action,403,viewer)
        self.setup_request(action,403,HTTP_ORIGIN='https://not.example')
        self.send(action,403,HTTP_AUTHORIZATION='Bearer '+self.private)
        for action in ('laboratory','budget','pauseStudy','rollbackStudy'):
            self.send(dict(action=action),403,viewer)
        self.setup_request(dict(action='laboratory'),403,HTTP_ORIGIN='https://example.org')
        self.assertFalse((self.root/'providers').exists())
        self.setup_request({'op':'logout'},path='/api')
        self.setup_request(q,401)
    def test_owner_lab_policy(self):
        def budget():return self.setup_request(dict(action="laboratory"))['laboratory']['budget']
        b=budget()
        self.assertEqual((b['cap'],b['target']),(9000,75))
        q=dict(action='budget',settings=dict(cap=7000,month=b['month'],alert=75,target=60,higher=False))
        self.setup_request(q)
        self.assertEqual(budget()['cap'],7000)
        q['settings']['cap']=14000
        self.setup_request(q,400)
        self.assertEqual(budget()['cap'],7000)
    def test_no_leak_windows_dpapi_revoke(self):
        s=self.setup_request({'action':'status'})['status']
        self.assertEqual(s['daily'],0)
        self.assertTrue(all(x=='Missing' for x in s['keys'].values()))
        for name in activation.NAMES:
            secret=('12345678:' if name=='telegram' else 'oc_live_' if name=='opencricket' else '')+self.sample
            result=self.setup_request(dict(action='saveKey',kind=name,secret=secret))
            self.assertEqual(result['status']['keys'][name],'Saved')
            p=self.root/'providers'/(name+'.dpapi')
            self.assertEqual(vault.read(p),secret)
            self.assertNotIn(secret.encode(),p.read_bytes())
            self.assertFalse(result['status']['cricket']['enabled'])
            self.setup_request(dict(action='removeKey',kind=name),400)
            self.setup_request(dict(action='removeKey',kind=name,confirm=True))
            self.assertFalse(p.exists())
    def test_rejection_and_redaction(self):
        for name in ('../owner','telegram/..','unknown',None):
            self.setup_request(dict(action='saveKey',kind=name,secret=self.sample),400)
        self.setup_request(dict(action='saveKey',kind='gnews',secret=' '+self.sample),400)
        self.setup_request(dict(action='saveKey',kind='gnews',secret=None),400)
        self.setup_request(b'{"action":"status","action":"status"}',400)
        self.setup_request(b' '*(activation.MAX+1),413)
        self.setup_request(b' '*4100,413,path='/api')
        self.setup_request(dict(action='saveKey',kind='gnews',secret=self.sample))
        self.setup_request(dict(action='configure',kind='study',config={'rights_ref':self.sample}),400)
        with patch.object(vault,'transform',side_effect=OSError(self.sample)):
            self.setup_request(dict(action='saveKey',kind='sportmonks',secret=self.sample),403)  # second-factor vault unavailable
    def test_manual_check_consent_and_offline(self):
        q=dict(action='check',kind='telegram')
        with patch('activation_telegram.probe',return_value={'ok':True}) as call:
            self.setup_request(q,400)
            q.update(confirm=True)
            self.setup_request(q,400)
            call.assert_not_called()
            with patch.dict(os.environ,CREASE_OFFLINE='0'):
                self.setup_request(q)
                self.setup_request(q,400)
                call.assert_called_once()
                self.setup_request(dict(action='check',kind='cricket',confirm=True),400)
    def test_approved_study_and_daily_quota(self):
        for n in [False,1.5,10000001,-1]:
            self.setup_request(dict(action='configure',kind='limit',config={'daily':n}),400)
        x=self.setup_request(dict(action='configure',kind='limit',config={'daily':10}))
        self.assertEqual(x['status']['daily'],10)
        self.assertTrue(x['status']['offline'])
        cfg=dict(enabled=True,approved=True,matches=['live-wire-a'],sources={'sportradar':'Scorer A','sportmonks':'Scorer A'},
                 rights_ref='Fictional agreement',expires=datetime.fromtimestamp(time.time()+3600,timezone.utc).isoformat())
        q=dict(action='configure',kind='study',config=cfg)
        self.setup_request(q,400)
        cfg['sources']['sportmonks']='Scorer B'
        self.assertTrue(self.setup_request(q)['status']['study'])
        q['config']={'enabled':False}
        self.assertFalse(self.setup_request(q)['status']['study'])
