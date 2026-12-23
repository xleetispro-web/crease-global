"""Business permissions and session boundaries using a disposable Windows account fixture."""
import io,json,time,unittest,secrets
from unittest.mock import patch
import server,core,shield41,test_activation,manager35,accounts40 as a,assistant41

class Boundaries(unittest.TestCase):
    sign=test_activation.OwnerSetup.sign
    send=test_activation.OwnerSetup.send
    setUp=test_activation.OwnerSetup.setUp
    def get(self,path,host,status,cookie=''):
        heads=[]
        req=dict(HTTP_HOST=host,PATH_INFO=path,REQUEST_METHOD='GET',HTTP_COOKIE=cookie,REMOTE_ADDR='127.0.0.1')
        b=b''.join(server.app(req,lambda s,h:heads.extend([int(s.split()[0]),dict(h)])))
        self.assertEqual(heads[0],status)
        self.assertEqual(heads[1]['X-Frame-Options'],'DENY')
        self.assertNotIn(self.private.encode(),b)
        return b
    def test_match_start_without_owner_session(self):
        op='localhost:8765'
        for cookie in ('',self.owner):
            view=self.get('/',op,200,cookie).lower()
            for word in (b'match centre',b'live',b'upcoming',b'results'):self.assertIn(word,view)
            for word in (b'/admin',b'password',b'signin',b'/account',b'<form',b'owner'):self.assertNotIn(word,view)
        self.get('/guest/live/1',op,404)
        self.get('/app.js',op,401)
        self.get('/admin/updates',op,401)
        self.assertIn(b'/signin41.js',self.get('/admin',op,200))
        self.send({'op':'shield41','action':'status'},401,path='/api/shield41')

    def test_roles_and_origin(self):
        client=server.HOST
        op='localhost:8765'
        for path in ['/admin','/app.js','/assistant41.js','/desk40.js','/shield41.js','/signin41.html']:
            self.get(path,client,404,self.owner)
        for path in ['/','/privacy','/robots.txt','/sitemap.xml','/customer41.js','/site.json']:
            body=self.get(path,client,200,self.owner).lower()
            self.assertNotIn(b'/admin',body)
            self.assertNotIn(b'owner',body)
        self.get('/admin/assistant',op,401)
        self.get('/admin/assistant',op,200,self.owner)
        for endpoint in ['/api/assistant','/api/shield41']:
            self.send({'op':'status'},401,path=endpoint)
            self.send({'op':'status'},403,self.owner,endpoint,HTTP_HOST=client,HTTP_ORIGIN=server.ORIGIN)
        self.send({'op':'home'},403,self.owner.replace('crease_control=','crease_local='),'/api')
        (self.root/'portal41.txt').write_text('private-panel')
        self.get('/admin',op,404,self.owner)
        self.assertIn(b'/signin41.js',self.get('/private-panel',op,200))
        self.assertIn(b'/private-panel',self.get('/app.js',op,200,self.owner))
    def test_factor_admission(self):
        # Must go through both checks, even for a valid owner access key.
        h={'HTTP_AUTHORIZATION':'Bearer '+self.private}
        def attempt(code,expected):
            with patch.object(shield41,'issue_local',return_value=code):
                self.send({'op':'home'},expected,path='/api',**h)
        attempt('',403)
        nonce=shield41.issue_local()
        attempt(nonce,200)
        attempt(nonce,403)
        status=self.send({'op':'shield41','action':'status'},200,self.owner,'/api/shield41')
        self.assertTrue(status['mandatory'])
        state=self.send({'op':'status'},200,self.owner,'/api/assistant')
        self.assertIn('brier',state['actions'])
        self.assertIn('backup',state['actions'])
    def test_local_recovery_invalidates_old_factors(self):
        import backup,sqlite3
        from contextlib import closing
        shield41.issue_local()
        with shield41.store()as (db,doc):
            doc.update(mode='totp',seed=secrets.token_hex(20),recovery=[secrets.token_hex(16)])
            shield41.save(db,doc)
        name='shield41.db'
        with backup.durable(self.root,name,None)as (copy,n):
            with closing(sqlite3.connect(copy))as db:
                cfg=shield41.decode(db.execute('select seal from state').fetchone()[0])
                self.assertEqual(db.execute('select count(*)from windows').fetchone()[0],0)
                self.assertTrue(n>0 and 'seed' not in cfg and not cfg['recovery'])
        with shield41.store()as (_,doc):
            self.assertTrue(doc['mode']=='totp' and doc['recovery'])
    def test_locked_price(self):
        with core.db()as c:
            self.assertEqual(a.terms(c)['free'],3)
            c.execute("insert into orders40(ref,merchant,payment,status)values('test','ac','p','Paid')")
            c.execute("insert into orderprices41 values('test',27800)")
            self.assertEqual(a.quoted(c,'legacy'),19900)
            with self.assertRaises(ValueError):a.amount(dict(currency='INR',amount=19900),a.quoted(c,'test'))
            c.execute("insert into refunds40 values('ac','1','p',19900,?)",(time.time(),))
            self.assertEqual(a.refunds(c,'ac','p'),19900)
            self.assertEqual(c.execute("select status from orders40 where ref='test'").fetchone()[0],'Paid')
            c.execute("insert into refunds40 values('ac','2','p',7900,?)",(time.time(),))
            self.assertEqual(a.refunds(c,'ac','p'),27800)
            self.assertEqual(c.execute("select status from orders40 where ref='test'").fetchone()[0],'Refunded')
    def test_resume_without_manual_job(self):
        manager35.main('auto',dict(value=False))
        self.assertFalse(manager35.status()['automatic'])
        self.assertIn('resumed',manager35.main('resume',{}))
        self.assertTrue(manager35.status()['automatic'])
        self.assertFalse(manager35.status()['active'])
