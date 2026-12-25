"""Tests use isolated owner profiles, a fake public interface and no network."""
import unittest,tempfile,time,copy,os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import core,hosting44 as h,viewer_edge34 as v,launch43,stream43

class Viewer(unittest.TestCase):
    def setUp(self):
        path=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',path))
        (path/'server35.flag').write_bytes(b'inference-only')
        (path/h.tls.CONFIG).write_bytes(b'synthetic')
        self.ip='9.9.9.9'
        self.enterContext(patch.object(h,'interfaces',return_value=[self.ip]))
        self.enterContext(patch.object(h,'dns',side_effect=lambda host,k:{self.ip} if k=='A' else set()))
        self.enterContext(patch.object(v,'ports'))
        self.enterContext(patch.object(h,'preflight'))
        self.g=SimpleNamespace(secure=True,managed44=True,_profile={},beta_host=None,accepts=lambda e:True)
        self.q=dict(bind=self.ip,temporary=True,redirect=True,until=int(time.time())+1800,action='publishGuest',confirm=True)

    def test_no_rights_no_data(self):
        p=h.manage(self.g,self.q)['policy'];h.attach(self.g,p)
        self.assertTrue(launch43.profile(self.g))
        self.assertFalse(p['registration'] or p['fixtures'] or p['scores'] or p['history'] or p['forecasts'])
        t=h.public_config(p,'x'*44)
        for path in [b'/admin',b'/account',b'/api/payments',b'/api/desk',b'/health']:self.assertNotIn(path,t)
        self.assertIn(b'/guest/events',t)
        self.assertIn(b'308',t)
        self.assertIn(b'/robots.txt /sitemap.xml',t)
        with patch.object(h,'RUNNING',h.key(p)):
            def try_path(path,method='GET'):
                env=dict(HTTP_HOST=self.g.beta_host,PATH_INFO=path,REQUEST_METHOD=method,HTTP_X_CREASE_PEER='127.0.0.1',HTTP_COOKIE='fixture')
                result=[]
                launch43.run(self.g,env,lambda code,z:result.append(code),lambda e,s:result.append('ok'))
                if result==['ok']:self.assertNotIn('HTTP_COOKIE',env)
                return result
            for path in ['/admin','/owner','/api/desk','/api','/account','/guest/../admin','/guest/%2E%2E/admin','/health']:
                self.assertEqual(try_path(path),['403 Forbidden'])
            self.assertEqual(try_path('/','POST'),['403 Forbidden'])
            for path in ['/','/robots.txt','/sitemap.xml','/guest/feed','/view34.js','/guest/match/111','/guest/feed/s'+'a'*20]:self.assertEqual(try_path(path),['ok'])
        p['scores']=True
        self.assertFalse(v.ticket(self.g,p))

    def test_dns_and_expiry(self):
        with patch.object(h,'dns',return_value={'1.1.1.1'}):
            self.assertRaises(ValueError,h.manage,self.g,self.q)
        self.assertRaises(ValueError,h.manage,self.g,dict(self.q,fixtures=True))
        p=h.manage(self.g,dict(self.q,fixtures=True,rights=True,reference='isolated test'))['policy']
        h.attach(self.g,p)
        with patch('time.time',return_value=p['until']+1):self.assertFalse(launch43.profile(self.g))
        self.assertTrue(h.manage(self.g,dict(action='close',confirm=True))['policy']['online']==False)
        self.assertFalse(launch43.profile(self.g))

    def test_stream_split(self):
        raw=b'GET /guest/events HTTP/1.1\r\nHost: demo.test\r\nAccept: text/event-stream\r\n\r\n'
        self.assertIsNone(stream43.headers(raw,'demo.test')[0])
        self.assertRaises(ValueError,stream43.headers,raw.replace(b'/events',b'/eventstaff'),'demo.test')
        self.assertRaises(ValueError,stream43.headers,raw.replace(b'Accept:',b'Authorization: test\r\nAccept:'),'demo.test')
