"""Isolated authentication and persistence invariants. No browser, network, or installed data."""
import base64,json,os,secrets,sqlite3,tempfile,time,unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import core,owner_password as pw,shield41 as guard

class Shield(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.root=Path(tmp)
        self.enterContext(patch.object(core,'DATA',self.root))
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE='1'))
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('offline only')))
        core.init()
        self.local={'crease.ip':'127.0.0.1'}
        self.now=1800000005
        self.enterContext(patch.object(guard.time,'time',lambda:self.now))
        self.q=dict(op='shield41',action='status')
        self.current=secrets.token_urlsafe(24)
    def password(self):
        with core.db()as c:
            binding=pw.owner(c,self.root)
            doc=pw.read(self.root,binding)
        salt=secrets.token_hex(16)
        doc['password']=dict(salt=salt,digest=pw.derive(self.current,salt))
        pw.save(self.root,doc)
    def status(self):return guard.dispatch(self.local,self.q)
    def code(self,text):return self.local|dict(HTTP_X_CREASE_FACTOR=text)
    def test_private_pairing(self):
        local=self.local|{'crease.private':True,'REMOTE_ADDR':'127.0.0.1'}
        seed=secrets.token_bytes(20)
        kit=[guard.base64.b32encode(secrets.token_bytes(13)).decode()[:20] for _ in range(10)]
        q=dict(self.q,action='pair',factor=guard.issue_local(),seed=guard.base64.b32encode(seed).decode(),
               kit=kit,digits=guard.totp(seed,self.now//guard.PERIOD),current=self.current,confirm=True)
        for e in (local|{'crease.external':True},local|{'REMOTE_ADDR':'192.0.2.1'},self.local):
            self.assertRaises(guard.Denied,guard.dispatch,e,q)
        self.assertRaises(guard.Denied,guard.dispatch,local,dict(q,digits='-'))
        self.assertRaises(guard.Denied,guard.dispatch,local,dict(q,factor=''))
        r=guard.dispatch(local,q)
        self.assertEqual(r['method'],'Authenticator')
        self.assertTrue(r['mandatory'] and r['idleLock'])
        self.assertNotIn('seed',r)
        self.assertNotIn('kit',r)
        self.assertRaises(guard.Denied,guard.dispatch,local,q)
        self.assertRaises(guard.Denied,guard.factor,self.code(q['digits']))
        self.assertTrue(guard.factor(self.code(kit[0])))
        self.assertRaises(guard.Denied,guard.factor,self.code(kit[0]))
    def test_unlink_local_only(self):
        self.password()
        seed=secrets.token_bytes(20)
        codes=guard.enroll(self.current,seed,guard.totp(seed,self.now//guard.PERIOD))
        local=self.local|{'crease.private':True,'REMOTE_ADDR':'127.0.0.1'}
        q=dict(self.q,action='unlink',factor=codes[0],confirm=True,current=self.current)
        self.assertRaises(guard.Denied,guard.dispatch,local|{'crease.external':True},q)
        self.assertRaises(guard.Denied,guard.dispatch,local,dict(q,factor=''))
        self.assertEqual(guard.dispatch(local,q)['method'],'Windows')
        self.assertTrue(self.status()['mandatory'])
        self.assertRaises(guard.Denied,guard.factor,self.code(codes[1]))

    def test_unlink_with_explicit_private_password_login(self):
        self.password()
        seed=secrets.token_bytes(20)
        kit=guard.enroll(self.current,seed,guard.totp(seed,self.now//guard.PERIOD))
        local=self.local|{'crease.private':True,'REMOTE_ADDR':'127.0.0.1'}
        q=dict(self.q,action='unlink',factor=kit[0],current=self.current,confirm=True,localPassword=True)
        pending=guard.recover(self.current)
        for bad in [dict(q,confirm=False),dict(q,factor=''),dict(q,localPassword=1),
                    dict(q,localPassword='true'),dict(q,localPassword=None)]:
            self.assertRaises(guard.Denied,guard.dispatch,local,bad)
        others=[self.local,local|{'crease.external':True},local|{'REMOTE_ADDR':'192.0.2.7'},local|{'crease.ip':'192.0.2.7'}]
        for env in others:self.assertRaises(guard.Denied,guard.dispatch,env,q)
        self.assertTrue(self.status()['mandatory'])
        self.assertEqual(self.status()['remaining'],len(kit))
        guard.dispatch(local,q)
        state=self.status()
        self.assertEqual((state['method'],state['remaining'],state['mandatory'],state['idleLock']),('Windows',0,False,True))
        with guard.store()as (_,d):self.assertNotIn('seed',d)
        with guard.verification(local,password_login=True):pass
        for env in others:
            with self.assertRaises(guard.Denied),guard.verification(env,password_login=True):pass
        for old in (pending,kit[0],kit[1],''):
            self.assertRaises(guard.Denied,guard.factor,self.code(old))
        self.assertRaises(guard.Denied,guard.dispatch,local,q)
        self.assertTrue(guard.factor(self.code(guard.issue_local())))
        guard.enroll(self.current,seed,guard.totp(seed,self.now//guard.PERIOD))
        self.assertTrue(self.status()['mandatory'])

    def test_windows_confirmation(self):
        self.assertTrue(self.status()['mandatory'])
        self.assertEqual(self.status()['method'],'Windows')
        one=guard.issue_local()
        two=guard.issue_local()
        self.assertRaises(guard.Denied,guard.factor,self.local)
        self.assertRaises(guard.Denied,guard.factor,self.code(one)|{'crease.external':True})
        with self.assertRaises(ValueError):
            with guard.verification(self.code(one)):raise ValueError('primary rejected')
        self.assertTrue(guard.factor(self.code(one)))
        self.assertRaises(guard.Denied,guard.factor,self.code(one))
        self.now+=guard.TTL+1
        self.assertRaises(guard.Denied,guard.factor,self.code(two))
        self.assertNotIn('proof',json.dumps(self.status()))
    def test_atomic_second_factor(self):
        env=self.code(guard.issue_local())
        def consume():
            try:return guard.factor(env)
            except guard.Denied:return False
        with ThreadPoolExecutor(max_workers=2)as pool:
            results=[pool.submit(consume)for _ in range(2)]
            self.assertEqual(sorted(job.result()for job in results),[False,True])
    def test_authenticator_and_recovery(self):
        # RFC 6238 SHA-1 sample at 59 seconds, truncated to six digits.
        self.assertEqual(guard.totp(b'12345678901234567890',1),'287082')
        self.password()
        pending=guard.issue_local()
        seed=secrets.token_bytes(20)
        step=self.now//guard.PERIOD
        otp=guard.totp(seed,step)
        self.assertRaises(guard.Denied,guard.enroll,'',seed,otp)
        self.assertRaises(guard.Denied,guard.enroll,self.current,seed,'invalid')
        self.assertEqual(self.status()['method'],'Windows')
        kit=guard.enroll(self.current,seed,otp)
        self.assertEqual(len(set(kit)),10)
        self.assertRaises(guard.Denied,guard.factor,self.code(pending))
        self.assertRaises(guard.Denied,guard.issue_local)
        self.assertRaises(guard.Denied,guard.factor,self.code(otp))
        self.now+=guard.PERIOD
        fresh=guard.totp(seed,step+1)
        self.assertTrue(guard.factor(self.code(fresh)))
        self.assertRaises(guard.Denied,guard.factor,self.code(fresh))
        with self.assertRaises(ValueError):
            with guard.verification(self.code(kit[0])):raise ValueError('aborted change')
        self.assertEqual(self.status()['remaining'],10)
        self.assertTrue(guard.factor(self.code(kit[0])))
        self.assertRaises(guard.Denied,guard.factor,self.code(kit[0]))
        self.assertEqual(self.status()['remaining'],9)
        fallback=guard.recover(self.current)
        self.assertTrue(guard.factor(self.code(fallback)))
        self.assertRaises(guard.Denied,guard.factor,self.code(fallback))
        self.assertRaises(guard.Denied,guard.issue_local)
        self.assertEqual(self.status()['method'],'Authenticator')
        data=(self.root/guard.DB).read_bytes()+json.dumps(self.status()).encode()
        self.assertFalse(any(x in data for x in (self.current.encode(),seed,seed.hex().encode(),base64.b32encode(seed),
            kit[0].replace('-','').encode(),kit[1].encode())))
        changed=secrets.token_bytes(20);new=guard.totp(changed,self.now//guard.PERIOD)
        self.assertRaises(guard.Denied,guard.enroll,self.current,changed,new)
        guard.enroll(self.current,changed,new,kit[1])
        self.assertRaises(guard.Denied,guard.factor,self.code(kit[2]))
        self.assertEqual(self.status()['remaining'],10)
    def test_allowlist_and_console_recovery(self):
        self.password()
        q=dict(op='shield41',action='allowlist',confirm=True,current=self.current)
        for networks in ('192.0.2.0/24','0.0.0.0/0','invalid','127.0.0.1/24'):
            self.assertRaises(guard.Denied,guard.dispatch,self.local,dict(q,networks=networks))
        change=q|dict(networks='127.0.0.1, ::1\n192.0.2.0/24')
        self.assertRaises(guard.Denied,guard.dispatch,self.local,dict(change,confirm=False))
        self.assertRaises(guard.Denied,guard.dispatch,self.local|{'crease.external':True},change)
        guard.dispatch(self.local,change)
        self.assertTrue(guard.allowed({'crease.ip':'192.0.2.23'}))
        self.assertTrue(guard.allowed({'crease.ip':'::1'}))
        other={'crease.ip':'198.51.100.45'}
        self.assertFalse(guard.allowed(other))
        self.assertFalse(guard.allowed({'crease.ip':'bad'}))
        self.assertRaises(guard.Denied,guard.begin,other,'owner')
        self.assertRaises(guard.Denied,guard.dispatch,other,self.q)
        self.assertRaises(guard.Denied,guard.dispatch,self.local,dict(self.q,action='issue'))
        self.assertRaises(guard.Denied,guard.dispatch,self.local,dict(self.q,action='enroll'))
        self.assertRaises(guard.Denied,guard.unlock,'incorrect')
        self.assertFalse(guard.allowed(other))
        guard.unlock(self.current)
        self.assertTrue(guard.allowed(other))
        self.assertRaises(guard.Denied,guard.factor,other)
        self.assertTrue(self.status()['alerts'])
        guard.dispatch(self.local,dict(q,action='ack'))
        self.assertFalse(self.status()['alerts'])
    def test_persistent_throttle(self):
        label='tester@example.invalid'
        # Each call opens a fresh connection, including after success and after the wait.
        for _ in range(3):
            ticket=guard.begin(self.local,'customer',label)
            guard.finish(ticket,False)
            guard.finish(ticket,True)
        with self.assertRaises(guard.Denied)as ex:guard.begin(self.local,'customer',label.upper())
        self.assertEqual(ex.exception.status,'429 Too Many Requests')
        retry=ex.exception.body['retry_after']
        self.now+=retry
        t=guard.begin(self.local,'customer',label)
        guard.finish(t,False)
        with self.assertRaises(guard.Denied)as ex:guard.begin(self.local,'customer',label)
        self.assertGreater(ex.exception.body['retry_after'],retry)
        self.now+=ex.exception.body['retry_after']
        t=guard.begin(self.local,'customer',label)
        guard.finish(t,True)
        self.now+=1
        guard.finish(guard.begin(self.local,'customer',label),True)
        self.assertNotIn(label.encode(),(self.root/guard.DB).read_bytes())
        self.assertTrue(self.status()['alerts'])
    def test_network_detection_isolated(self):
        for n in range(4):
            self.now+=5
            guard.finish(guard.begin({'crease.ip':'192.0.2.'+str(n+1)},'owner'),False)
        with self.assertRaises(guard.Denied)as ex:guard.begin(self.local,'owner')
        self.assertGreaterEqual(ex.exception.body['retry_after'],180)
        guard.finish(guard.begin(self.local,'customer','test@example.invalid'),True)
        p={'crease.ip':'2001:db8::7'}
        for n in range(5):guard.finish(guard.begin(p,'customer',str(n)),False)
        self.assertRaises(guard.Denied,guard.begin,p,'customer','another')
        names=[event['event']for event in self.status()['events']]
        self.assertIn('Failed sign-ins across networks',names)
        self.assertIn('Multiple accounts attempted',names)
        self.now+=301
        guard.finish(guard.begin(self.local,'owner'),True)
        self.assertNotIn(p['crease.ip'].encode(),(self.root/guard.DB).read_bytes())
    def test_reset_limit_and_retention(self):
        for _ in range(6):
            ticket=guard.begin(self.local,'customer-reset','case')
            guard.finish(ticket,True)
        self.assertRaises(guard.Denied,guard.begin,self.local,'customer-reset','case')
        self.now+=601
        guard.finish(guard.begin(self.local,'customer-reset','case'),True)
        self.assertTrue(self.status()['alerts'])
        self.now+=100*86400
        self.assertFalse(self.status()['alerts'])
    def test_broken_profile_closed(self):
        self.status()
        with closing(sqlite3.connect(self.root/guard.DB))as c,c:c.execute("update state set seal=x'00'")
        self.assertFalse(guard.allowed(self.local))
        with self.assertRaises(Exception):guard.issue_local()
    def test_unapproved_factor_mutation_blocked(self):
        self.assertRaises(guard.Denied,guard.dispatch,self.local,dict(self.q,action='unlock'))
        self.assertRaises(guard.Denied,guard.dispatch,self.local,dict(self.q,action='recover'))
        self.assertRaises(guard.Denied,guard.dispatch,self.local,dict(self.q,action='ack',current='',confirm=True))
        self.assertRaises(guard.Denied,guard.begin,self.local,'unexpected')
