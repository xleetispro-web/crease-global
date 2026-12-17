"""Test in temporary owner profile only. No provider credentials or outbound requests."""
import unittest,io,secrets,time,json
from unittest.mock import patch
from contextlib import closing
import server,core,test_activation,owner_password,audience40 as audience,portal40,accounts40,desk40
class Desk(unittest.TestCase):
    setUp=test_activation.OwnerSetup.setUp
    sign=test_activation.OwnerSetup.sign
    send=test_activation.OwnerSetup.send
    def call(self,q,code=200):
        return self.send(q,code,self.owner,'/api/desk')
    def test_access(self):
        q={'op':'analytics'}
        self.send(q,401,path='/api/desk')
        self.send(q,403,self.owner,'/api/desk',HTTP_ORIGIN='https://example.invalid')
        self.send(q,403,self.owner,'/api/desk',HTTP_X_FORWARDED_FOR='1.2.3.4')
        self.send(q,403,self.owner,'/api/desk',QUERY_STRING='action=admin')
        self.call({'op':'reveal','confirm':True,'current':'unauthorized'},400)
        self.assertFalse(self.call(q)['visitors']['full'])
        for v in ('Admin','Intelligence','Training','EngineHealth','Budget','Operations'):
            self.assertIn('cost',self.call(dict(op='summary',view=v)))
        self.send(dict(op='signup',email='a@example.invalid',name='Private Tester',password=(p:=secrets.token_hex(19)),code=''),path='/api/beta')
        self.send(dict(op='approve',id=1),200,self.owner,'/api/beta')
        self.send(dict(op='login',email='a@example.invalid',password=p),path='/api/beta')
        sid=self.headers['Set-Cookie'].split(';')[0]
        self.send(q,403,sid,'/api/desk')
        self.send({'op':'users40'},403,sid,'/api/beta')
    def test_consent(self):
        q=dict(page='Results',consent=True,source='Search')
        self.send(q,path='/api/visit',HTTP_USER_AGENT='Mozilla Chrome/1')
        cookie=self.headers['Set-Cookie'].split(';')[0]
        self.send(q,200,cookie,'/api/visit')
        self.send(q|dict(page='?password=example'),400,cookie,'/api/visit')
        audience.convert(dict(HTTP_COOKIE=cookie),False)
        d=self.call(dict(op='analytics'))['visitors']
        self.assertEqual(d['windows'][0],[1,1])
        self.assertEqual(d['converted'],1)
        self.assertEqual(d['groups']['source'][0][0],'Search')
        self.send(q,200,cookie,'/api/visit',HTTP_SEC_GPC='1')
        self.assertEqual(self.call(dict(op='analytics'))['visitors']['windows'][0],[0,0])
    def test_mask_expiry(self):
        env=dict(REMOTE_ADDR='127.0.0.1',HTTP_X_CREASE_PEER='192.0.2.9',PATH_INFO='/api/password=notreal',HTTP_USER_AGENT='Hidden contact details')
        self.assertTrue(audience.audience(env,False));self.assertEqual(env['crease.ip'],'127.0.0.1')
        self.assertTrue(audience.audience(env,True));audience.record(env,402)
        with core.db()as c:
            q=dict(op='block',ip='192.0.2.9',hours=1,confirm=True)
            audience.change(c,q);c.commit()
            self.assertFalse(audience.audience(env,True))
            d=audience.report(c)
            self.assertEqual(d['logs'][0]['ip'],'192.0.2.0/24')
            self.assertNotIn('notreal',str(d));self.assertNotIn('Hidden',str(d))
            with patch('time.time',return_value=time.time()+3601):self.assertTrue(audience.audience(env,True))
            audience.change(c,q|dict(op='unblock'));c.commit()
            self.assertTrue(audience.audience(env,True))
            self.assertRaises(ValueError,audience.change,c,q|dict(ip='127.0.0.1'))
            self.assertRaises(ValueError,audience.change,c,q|dict(ip='::ffff:127.0.0.1'))
            audience.change(c,dict(op='retention',confirm=True,days=1))
            with patch('time.time',return_value=time.time()+86401):self.assertFalse(audience.report(c)['logs'])
    def test_seo(self):
        template=b'<title>Simple</title><body>'
        domain='example.invalid'
        obj=portal40.DEFAULT|dict(index=True,canonical='https://'+domain,title='<img onerror=bad>')
        with core.db()as c:
            self.assertRaises(ValueError,portal40.settings,c,obj|dict(fixtures=True),domain)
            self.assertRaises(ValueError,portal40.settings,c,obj|dict(canonical='https://example.invalid:9'),domain)
            portal40.settings(c,obj,domain)
        def page(path,host=domain):
            env={}
            return portal40.page(path,env,lambda *r:r,template,host)
        self.assertNotIn(b'<img',page('/')[1]);self.assertIn(b'&lt;img',page('/')[1])
        self.assertEqual(page('/match/12')[0],'404 Not Found')
        self.assertNotIn(b'admin',page('/sitemap.xml')[1])
        self.assertNotIn(b'https:',page('/sitemap.xml',None)[1])
        self.assertIn(b'Disallow: /',page('/robots.txt',None)[1])
    def test_windows_boot(self):
        import boot40,xml.etree.ElementTree as ET
        raw=boot40.template('S-1-5-21-45678')
        root=ET.fromstring(raw)
        self.assertEqual(root.findtext('.//{*}LogonType'),'Password')
        self.assertEqual(root.findtext('.//{*}RunLevel'),'LeastPrivilege')
        self.assertEqual(root.findtext('.//{*}BootTrigger/{*}Delay'),'PT1M')
        self.assertEqual(root.findtext('.//{*}RestartOnFailure/{*}Count'),'5')
        self.assertNotIn(self.private,raw.decode('utf-16'))
    def test_manager_acl(self):
        with core.db()as c:
            with self.assertRaises(ValueError):desk40.manager(c,'train',{'crease.ip':'192.0.2.1'})
            with self.assertRaises(ValueError):desk40.manager(c,'./custom',{'crease.ip':'127.0.0.1'})
            (core.DATA/'server35.flag').touch()
            with self.assertRaises(ValueError):desk40.manager(c,'custom',{'crease.ip':'127.0.0.1'})
