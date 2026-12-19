"""Disposable owner profiles and mocked network boundaries only."""
import http.client
import json
import secrets
import unittest
from unittest.mock import patch
import activation_sources as source
import channels44 as ch
import core
import owner_password
import rss_live
import test_activation_sources
import test_github44
import worker


class Controls(unittest.TestCase):
    setUp=test_github44.OwnerAccess.setUp
    send=test_github44.OwnerAccess.send
    sign=test_github44.OwnerAccess.sign

    def test_owner(self):
        pw,salt=secrets.token_hex(16),secrets.token_hex(16)
        with core.db() as c:
            owner_password.save(core.DATA,dict(v=1,binding=owner_password.owner(c,core.DATA),
                password=dict(digest=owner_password.derive(pw,salt),salt=salt)))
        def call(q,status=200):
            result=self.send(dict(q,current=pw),status,self.owner,'/api/beta')
            self.assertNotIn(pw,json.dumps(result))
            return result
        q=dict(op='manage44',channel='weather',action='configure',gap=30,cap=1)
        self.send(q,403,path='/api/beta')
        call(dict(q,cap=-1),400)
        call(q)
        self.assertTrue(ch.due('weather'))
        ch.observed('weather','Error')
        self.assertFalse(ch.due('weather'))
        call(dict(q,action='reset'),400)
        call(dict(q,action='reset',confirm=True))
        self.assertFalse(ch.due('weather'))
        rows=call(dict(op='channels44'))['channels']
        row=next(i for i in rows if i['name']=='weather')
        self.assertEqual((row['limits'],row['meter']['runs'],row['events'][0]['state']),([0,0],1,'Error'))
        rss_live.configure(dict(id='bbc',enabled=False,ai=False,interval=180))
        call(dict(op='source44',action='remove',kind='rss',name='bbc',confirm=True))
        self.assertEqual(rss_live._cfg(core.DATA,'bbc')['interval'],60)

    def test_transport(self):
        name='api_sportradar'
        q=dict(op='manage44',channel=name,action='disable')
        ch.control(q)
        conn=worker.DirectTLS('api.sportradar.com','127.0.0.1')
        with patch.object(http.client.HTTPConnection,'request') as send:
            with self.assertRaises(ValueError):conn.request('GET','/')
            send.assert_not_called()
            ch.control(dict(q,action='enable'))
            ch.control(dict(q,action='allowance',allowance=dict(minute=None,hour=None,day=1,month=None),gap=0,confirm=True))
            conn.request('GET','/')
            with self.assertRaises(ValueError):conn.request('GET','/')
            send.assert_called_once()
        with patch('time.time',return_value=ch.time.time()+86400):
            self.assertTrue(ch.due(name))

    def test_windows46(self):
        name='api_sportmonks'
        base=dict(op='manage44',action='allowance',channel=name,confirm=True,gap=0)
        cfg=dict.fromkeys(ch.windows(0))
        for k in cfg:
            ch.control(dict(base,allowance=dict(cfg,**{k:0})))
            self.assertFalse(ch.due(name))
        ch.control(dict(base,allowance=dict(cfg,month=1)))
        with patch('time.time',return_value=1767225601):
            self.assertTrue(ch.due(name))
        with patch('time.time',return_value=1767312001):
            self.assertFalse(ch.due(name))
        with patch('time.time',return_value=1770000000):
            self.assertTrue(ch.due(name))
        with self.assertRaises(ValueError):
            ch.control(dict(base,allowance=dict(cfg,minute=True)))

    def test_shadow(self):
        for i in range(3):
            ch.control(dict(op='manage44',channel='engine'+str(i),action='disable'))
        self.assertEqual(ch.selection(),list(ch.NAMES[3:]))
        with self.assertRaises(ValueError):
            ch.control(dict(op='manage44',channel='engine3',action='disable'))
        self.assertTrue(ch.paused('gating44'))
        self.assertEqual(len(ch.NAMES),5)

    def test_worker_restart(self):
        import subprocess,sys,threading
        from unittest.mock import Mock
        ch.control(dict(op='manage44',action='disable',channel='weather'))
        ch.control(dict(op='manage44',action='configure',channel='discovery',gap=90,cap=2))
        stop=threading.Event()
        held=Mock()
        def finish():
            stop.set()
            return dict(status='OK')
        with patch.object(worker,'offline',return_value=False):
            worker.periodic({},stop,1,[('weather',held),('discovery',finish)])
        held.assert_not_called()
        subprocess.run([sys.executable,'-B','-c',
            "import sys,core,channels44 as ch;from pathlib import Path;core.DATA=Path(sys.argv[1]);"
            "assert ch.paused('weather') and not ch.due('discovery');"
            "assert ch.settings()['limits']['discovery']==[90,2]",str(self.root)],check=True,timeout=30)


class Policies(unittest.TestCase):
    setUp=test_activation_sources.SourceSetupTests.setUp

    def test_lifecycle(self):
        for kind,name in [('news','north'),('weather','openmeteo'),('commentary','desk')]:
            source.save(self.root,kind,getattr(self,kind))
            def act(action):return source.manage44(self.root,kind,name,action)
            act('pause')
            self.assertFalse(source.status(self.root)[kind]['enabled'])
            act('resume')
            self.assertTrue(source.status(self.root)[kind]['enabled'])
            with self.assertRaises(ValueError):act('remove')
            act('disable')
            with self.assertRaises(ValueError):act('resume')
            act('remove')
            self.assertEqual(source.status(self.root)[kind]['items'],[])
        with self.assertRaises(ValueError):source.manage44(self.root,'news','../x','remove')
