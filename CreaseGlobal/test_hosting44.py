"""Synthetic settings, network boundary fixtures and disposable Windows profiles."""
import tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
import core,hosting44 as h,guest44,channels44 as ch,shield41 as sh,test_shield41,gating44

class Hosting(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',self.root))
        self.enterContext(patch.object(h,'interfaces',return_value=['192.168.10.2']))
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('network disabled')))
        self.g=h.tls.Gateway()
        self.host='scores.example.org'
        self.ip='9.9.9.9'

    def change(self,a,**kw):
        return h.manage(self.g,dict(action=a,confirm=True,**kw))['policy']

    def test_domain(self):
        for bad in ['localhost','foo.local','https://foo.org','a.org:443','a.org\nrespond','*.foo.org','127.0.0.1']:
            self.assertRaises(ValueError,self.change,'add',host=bad)
        p=self.change('add',host=self.host)
        cfg={k:v for k,v in p.items() if k not in ('domains','primary')}
        cfg.update(bind='192.168.10.2',public=self.ip)
        self.change('save',settings=cfg)
        with patch.object(h,'dns',return_value=set()):
            self.assertFalse(self.change('enable',host=self.host)['domains'][self.host]['enabled'])
        with patch.object(h,'dns',side_effect=[{self.ip},set(),{'crease='+p['domains'][self.host]['proof']}]):
            self.change('enable',host=self.host)
        p=self.change('primary',host=self.host)
        self.assertTrue(h.verified(p))
        self.assertRaises(ValueError,self.change,'save',settings=cfg|dict(online=True))
        before=h.read()['policy']
        self.change('remove',host=self.host)
        restored=self.change('rollback')
        self.assertEqual(restored['primary'],before['primary'])
        self.assertFalse(h.verified(restored))
        self.assertFalse(restored['online'])
        p['domains']['www.example.org']=dict(p['domains'][self.host])
        text=h.public_config(p,'x'*48).decode()
        self.assertNotIn('/admin',text)
        self.assertEqual(text.count('reverse_proxy 127.0.0.1:8765'),2)
        p['canonical']=True
        self.assertIn(b'redir https://scores.example.org{uri} 308',h.public_config(p,'x'*48))

    def test_limits(self):
        p=h.defaults()
        p.update(primary=self.host,online=True,rpm=1,bind='192.168.10.2',public=self.ip,
                 domains={self.host:dict(enabled=True,verified=time.time(),proof='a'*40)})
        self.g.beta_host=self.host
        e={'HTTP_X_CREASE_PEER':'192.0.2.3'}
        with patch.object(h,'read',return_value=dict(policy=p)),patch.object(h,'RUNNING',h.key(p)),patch.dict(h.RATES,clear=True):
            self.assertFalse(h.access(self.g,e)['payments'])
            self.assertFalse(h.access(self.g,e))
            p['maintenance']=True
            self.assertFalse(h.access(self.g,dict(HTTP_X_CREASE_PEER='192.0.2.5')))

    def test_read_only_directory(self):
        core.init()
        respond=lambda *v:v
        with patch('portal40.permitted',return_value={'/match/12':('<abc>','Live'),'/competition/1':('private','Live')}) as titles:
            self.assertNotIn(b'/match/',guest44.directory(self.host,respond)[1])
            titles.assert_not_called()
            with patch('portal40.get',return_value=dict(index=True,canonical='https://'+self.host)):
                raw=guest44.directory(self.host,respond)[1]
                self.assertIn(b'&lt;abc&gt;',raw)
                self.assertNotIn(b'private',raw)
                self.assertNotIn(b'password',raw)
                self.assertNotIn(b'/match/',guest44.directory('invalid.example',respond)[1])
        e={'PATH_INFO':'/','crease.ip':'127.0.0.1','REMOTE_ADDR':'127.0.0.1','crease.private':True}
        for bad in ({'crease.external':True},{'crease.ip':'192.0.2.3'},{'REMOTE_ADDR':'192.0.2.3'}):
            self.assertTrue(guest44.local_view(self.g,e|bad,respond)[0].startswith('403'))
        with patch.object(guest44,'page') as view:
            raw=guest44.local_view(self.g,e,respond)[1]
            self.assertIn(b'Match centre',raw)
            view.assert_not_called()

    def test_guest(self):
        core.init()
        p=h.defaults()
        p.update(online=True,guests=True,fixtures=True,until=time.time()+300)
        e={'crease.site':p,'PATH_INFO':'/'}
        respond=lambda *v:v
        doc=dict(major=dict(enabled=True,status='Connected',rows=[dict(id=1,title='<test>',score='confidential',secret='sensitive')]))
        with patch('public20.beta',return_value=doc) as fetch:
            guest44.page(e,respond)
            fetch.assert_not_called()
            with core.db() as c:c.execute('update beta_policy set live=1')
            raw=guest44.page(e,respond)[1]
            self.assertIn(b'&lt;test&gt;',raw)
            self.assertNotIn(b'confidential',raw)
            self.assertNotIn(b'sensitive',raw)
            self.assertEqual(guest44.page(e|{'PATH_INFO':'/admin'},respond)[0][:3],'404')
            p['until']=0
            self.assertEqual(guest44.page(e,respond)[0][:3],'503')

    def test_training(self):
        cfg=dict(start=21,end=6,ram=2000,disk=2)
        ch.control(dict(op='manage44',action='training',channel='memory37',confirm=True,training=cfg))
        with patch('meta42.available_memory',return_value=3000*1024**2),patch('time.gmtime') as clock:
            clock.return_value.tm_hour=14
            self.assertFalse(ch.training_ready())
            clock.return_value.tm_hour=22
            self.assertTrue(ch.training_ready())
            with patch('meta42.available_memory',return_value=1024**3):self.assertFalse(ch.training_ready())

    def test_broker_rejects_untrusted_inputs(self):
        import edge44
        with patch('subprocess.run') as start:
            for line in ['restart','x'*48+' '+'a'*64+' extra','x'*48+' '+'a'*64]:
                self.assertRaises(ValueError,edge44.run,line)
            start.assert_not_called()
        import release31
        for path in ('engine_models.json.gz','private/models.db','historical.sqlite','private/owner.dpapi'):
            self.assertRaises(ValueError,release31.changes,self.root,self.root,{path:'old'},{path:'new'},False)

    def test_evidence(self):
        bank={}
        gate=dict(cohort=['ODI','female','middle','first'])
        r=dict(paired=True,key='a',pos=3,gate=gate,received=5,final=True,settled=10,
               game='game1',variant='frozen',actual=dict(wicket=0,next=7),base=dict(next=6),shadow=dict(next=8))
        for row in [r,r,dict(r,key='b',game='game2'),dict(r,key='c',paired=False)]:
            gating44.collect(bank,row,300000)
        self.assertEqual(len(bank),2)
        with patch.object(gating44,'BANK',None):
            policy=dict(token='study')
            gating44.publish(self.root,policy,300000,bank)
            for cut in (299999,300700):self.assertFalse(gating44.history(self.root,policy,cut))
            self.assertFalse(gating44.history(self.root,dict(token='other'),300001))
            data=gating44.history(self.root,policy,300001)
            output=lambda d:gating44.horizons(gate,r['base'],r['shadow'],'frozen',d)
            self.assertEqual(output(data)['next']['weights'],[.5,.5])
            self.assertFalse(output(data[:1]*2))

class Private(unittest.TestCase):
    setUp=test_shield41.Shield.setUp
    def test_scope(self):
        local=self.local|{'crease.private':True,'REMOTE_ADDR':'127.0.0.1'}
        q=dict(self.q,action='localFactor',current=self.current,confirm=True,mandatory=False,factor=sh.issue_local())
        self.assertRaises(sh.Denied,sh.dispatch,local|{'crease.external':True},q)
        self.assertFalse(sh.dispatch(local,q)['mandatory'])
        with sh.verification(local,password_login=True):pass
        self.assertRaises(sh.Denied,sh.factor,local)
        for e in [local|{'crease.external':True},local|{'crease.ip':'203.0.113.1'},self.local]:
            with self.assertRaises(sh.Denied):
                with sh.verification(e,password_login=True):pass
        self.assertTrue(sh.dispatch(local,dict(q,mandatory=True,factor=sh.issue_local()))['mandatory'])
