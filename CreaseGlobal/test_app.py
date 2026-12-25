import unittest,tempfile,json,io,sqlite3,time
from pathlib import Path
from unittest.mock import patch
import core,server

class AppTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p=patch.object(core,'DATA',Path(tmp.name))
        p.start()
        self.addCleanup(p.stop)
        core.init()
        self.key=core.vault.read(core.DATA/'owner.dpapi')
    def call(self,status=200,key=None,origin=server.ORIGIN,**q):
        import shield41
        private='localhost:'+str(server.gateway.port)
        env=dict(PATH_INFO='/api',HTTP_HOST=private,HTTP_ORIGIN='http://'+private if origin==server.ORIGIN else origin,REQUEST_METHOD='POST',
                 HTTP_AUTHORIZATION='Bearer '+(key or self.key))
        if not key:env['HTTP_X_CREASE_FACTOR']=shield41.issue_local()
        env['wsgi.input']=io.BytesIO(json.dumps(q).encode())
        body=server.app(env,lambda s,h:self.assertEqual(int(s[:3]),status))[0]
        self.assertNotIn(self.key.encode(),body)
        return json.loads(body)
    def test_access(self):
        self.call(403,origin='https://example.org')
        self.call(401,key='invalid')
        self.call(400,id=20)
        v=self.call(op='add',name='Alice')['token']
        user=self.call(key=v)
        self.assertNotIn('audit',user)
        self.call(403,key=v,op='next',pos=74)
        self.call(op='revoke',name='Alice')
        self.call(401,key=user['session'])
        self.call(409,op='add',name='Alice')
    def test_launch(self):
        server.launch=('one-time',time.monotonic()+1)
        # Old launch strings no longer bypass private owner authentication.
        self.call(401,key='one-time')
        k=self.call()['session']
        self.call(key=k,op='logout')
        self.call(401,key=k)
    def test_replay(self):
        r=self.call()
        self.assertEqual(len(r['balls']),74)
        self.assertTrue(r['forecast']['verified'])
        q=dict(op='entry',event='1',stake=20,pos=74)
        self.assertEqual(self.call(**q)['lab'][0],980)
        self.call(409,**q)
        s=self.call(op='next',pos=74)
        self.assertEqual(s['metrics']['n'],1)
        self.assertIsNotNone(s['lab'][1][0]['pnl'])
        self.call(400,op='next',pos=74)
        with core.db() as c:
            self.assertRaises(sqlite3.IntegrityError,c.execute,'delete from predictions')
            self.assertLessEqual(c.execute('select min(created) from predictions').fetchone()[0],c.execute('select min(created) from outcomes').fetchone()[0])
    def test_backup(self):
        self.call()
        self.call(op='backup')
        f=next((core.DATA/'backups').glob('*.db'))
        c=sqlite3.connect(f)
        try:self.assertEqual(c.execute('pragma integrity_check').fetchone()[0],'ok')
        finally:c.close()

        import restore
        self.call(op='next',pos=74)
        restore.restore(f)
        self.assertEqual(self.call()['pos'],74)
