"""Owner dashboard integration on disposable Windows profiles. Never contact a provider."""
import json, secrets, unittest
from unittest.mock import patch
import activation, channels44, collector34, core, test_owner_password


class Dashboard(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("socket.getaddrinfo",side_effect=AssertionError("network disabled")))
        p=test_owner_password.Passwords('test_no_secret_and_real_session')
        self.addCleanup(p.doCleanups)
        p.setUp()
        p.app.gateway(True)
        self.cookie=p.http(p.reset())
        self.password=p.first
        self.app=p.app
        self.secret='AQ.'+secrets.token_urlsafe(24)

    def call(self,q,status=200,owner=True):
        out=self.app.call(q,status=status,web=True,cookie=self.cookie if owner else None,
                          headers={'PATH_INFO':'/api/desk','HTTP_SEC_FETCH_SITE':'same-origin'})
        data=json.dumps(out)
        self.assertFalse(self.secret in data or self.password in data)
        return out

    def test_authorization_and_edit(self):
        read=dict(op='provider34',action='status')
        self.call(read,401,False)
        self.assertFalse(self.call({'op':'overview34'})['site']['ready'])
        with patch.object(collector34,'test_schedule',return_value={'http':200,'count':4}) as probe:
            self.assertTrue(self.call(read)['providers'])
            probe.assert_not_called()
            test=dict(read,action='test',provider='sportradar',confirm=True,current=self.password)
            self.call(dict(test,current='wrong'),400)
            probe.assert_not_called()
            self.assertEqual(self.call(test)['diagnostic']['http'],200)
            probe.assert_called_once_with('sportradar')
        for name in ('sportradar','gemini'):
            action=dict(read,provider=name,current=self.password,confirm=True)
            q=dict(action,action='save',secret=self.secret,daily=253)
            if name=='gemini':q['mode']='free'
            for bad in (dict(q,confirm=False),dict(q,current='wrong'),dict(q,daily=True),dict(q,daily=0)):
                self.call(bad,400)
            self.assertEqual(self.call(q)['provider']['key'],'Saved')
            path=activation.keypath(core.DATA,name)
            protected=path.read_bytes()
            self.assertFalse(self.secret.encode() in protected)
            self.assertEqual(self.call(dict(action,action='save',daily=154,secret=''))['provider']['limit'],154)
            self.assertTrue(path.read_bytes()==protected)
            self.assertTrue(self.call(dict(action,action='pause'))['provider']['paused'])
            self.assertTrue(channels44.paused('api_'+name))
            self.assertFalse(self.call(dict(action,action='resume'))['provider']['paused'])
            self.assertFalse(channels44.paused('api_'+name))
            self.assertEqual(self.call(dict(action,action='remove'))['provider']['key'],'Missing')
            self.assertFalse(path.exists())
            latest=next(row for row in self.call(read)['providers'] if row['name']==name)
            self.assertEqual(latest['limit'],154)
            self.assertFalse(latest['paused'])
