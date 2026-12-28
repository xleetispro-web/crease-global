"""Only throwaway accounts, mocked SMTP and locally signed payment fixtures. Network denied."""
import datetime as dt,hashlib,hmac,json,secrets,threading,time,unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
import accounts40 as a,beta23,core,owner_password as pw,public20,public35,server,test_beta23,tls_settings

class Accounts(unittest.TestCase):
    sign=test_beta23.TestBeta.sign
    send=test_beta23.TestBeta.send
    beta=test_beta23.TestBeta.beta
    ownerop=test_beta23.TestBeta.ownerop
    signin=test_beta23.TestBeta.signin
    def setUp(self):
        test_beta23.TestBeta.setUp(self)
        a.attempts.clear();pw.attempts.clear()
        self.otp=secrets.token_urlsafe(20)
        self.v=dict(merchant='acc_'+secrets.token_hex(10),webhook=secrets.token_hex(20))
    def private_user(self):
        self.beta(self.signup)
        self.ownerop('approve',id=1)
        self.ownerop('policy',capacity=5,auto=False,live=True,weather=False,experimental=False,confirm=True)
        return self.signin()
    def owner_password(self):
        self.send(dict(op='reset',code=pw.issue_local(self.root),password=self.otp,confirm=self.otp),path='/api/owner-password')
        self.owner=self.headers['Set-Cookie'].split(';')[0]
    def test_admin(self):
        u=self.private_user();self.owner_password()
        self.beta(dict(op='users40'),403,u)
        self.beta(dict(op='security40'),403,u)
        self.beta(dict(op='manage40',id=1,current=self.otp,confirm=True,action='grant'),403,u)
        self.beta(dict(op='sessions',end=True),400,self.owner)
        self.beta(dict(op='suspend',id=1),400,self.owner)
        self.assertTrue(self.ownerop('security40')['password'])
        self.assertEqual(self.ownerop('users40',search=self.email)['users'][0]['login_ip'],'127.0.0.0/24')
        self.assertEqual(self.ownerop('users40',state='Blocked')['total'],0)
        form=dict(op='manage40',id=1,action='reveal',current=self.otp,confirm=True)
        self.beta(dict(form,current='wrong'),400,self.owner)
        self.beta(dict(form,confirm=False),400,self.owner)
        out=self.beta(form,200,self.owner)
        self.assertEqual(out['user']['login_ip'],'127.0.0.1')
        self.assertFalse(any(k in json.dumps(out)for k in (self.otp,self.password,'verifier','salt','generation')))
        self.beta(dict(form,action='grant',until=(dt.date.today()+dt.timedelta(days=3)).isoformat()),200,self.owner)
        self.assertTrue(self.beta(dict(op='profile'),200,u)['premium'])
        self.assertEqual(self.ownerop('users40',state='Premium')['counts']['revenue'],0)
        self.beta(dict(form,action='cancel'),200,self.owner)
        self.assertFalse(self.beta(dict(op='profile'),200,u)['premium'])
        self.beta(dict(form,action='block'),200,self.owner)
        self.beta(dict(op='profile'),403,u)
        self.beta(self.login,400)
        self.beta(dict(form,action='restore'),200,self.owner)
        self.beta(dict(op='profile'),403,u)
        self.signin()
        audit=self.ownerop('users40')
        self.assertIn('Failed',[v['status'] for v in audit['users'][0]['logins']])
        self.assertIn('Viewed security addresses',[v['event'] for v in audit['audit']])
        self.beta(dict(form,action='suspend'),200,self.owner)
        self.beta(dict(form,action='erase'),200,self.owner)
        self.assertEqual(self.ownerop('users40')['total'],0)
    def test_unlock_concurrency(self):
        u=self.private_user()
        def unlock(n):
            try:
                with core.db()as c:return a.unlock(c,beta23.who(c,'b:1:2'),n)['remaining']
            except ValueError:return -1
        def post(f,status=200):
            return self.beta(dict(op='unlock40',fixture=f),status,u)
        self.beta(dict(op='unlock40',fixture=1),403)
        self.beta(dict(op='unlock40',fixture=1,allowed=True),400,u)
        with patch.object(public20,'unlockable',return_value=False):
            post(1,400)
            post(True,400)
        with patch.object(public20,'unlockable',return_value=True):
            self.assertEqual(post(1)['remaining'],2)
            self.assertEqual(post(1)['remaining'],2)
            with ThreadPoolExecutor(max_workers=5)as pool:
                result=list(pool.map(unlock,range(2,7)))
            self.assertEqual(sorted(result),[-1,-1,-1,0,1])
            post(9,400)
        self.send(dict(op='logout'),200,u,path='/api')
        post(1,403)
        u=self.signin()
        self.assertEqual(post(1)['remaining'],0)
        self.beta(dict(op='checkout40'),400,u)
        with core.db()as c:
            beta23.init(c)
            self.assertEqual(c.execute('select count(*) from unlocked40').fetchone()[0],3)
            c.execute('update account40 set granted=? where id=1',(time.time()+1,))
            self.assertTrue(a.unlock(c,beta23.who(c,'b:1:2'),19)['premium'])
            c.execute('update account40 set granted=0')
            self.assertFalse(a.access(c,beta23.who(c,'b:1:2'),19)['allowed'])
    def external(self):
        self.site={'capacity':8,'registration':True}
        self.enterContext(patch('hosting44.access',return_value=self.site))
        g=tls_settings.Gateway({'beta':{'host':'beta.example.invalid'}})
        self.enterContext(patch.object(server,'gateway',g))
        self.enterContext(patch('launch43.profile',return_value=dict(limit=8,mode='beta',contact='test@example.invalid')))
        self.enterContext(patch.object(public35,'settings',return_value={'seats':80}))
        self.ext=dict(HTTP_HOST=g.beta_host,HTTP_ORIGIN='https://'+g.beta_host,REMOTE_ADDR='127.0.0.1',
            HTTP_X_CREASE_GATEWAY=g._proof,HTTP_X_CREASE_PEER='192.0.2.188',HTTP_USER_AGENT='Chrome/110 Windows NT')
    def public(self,q,status=200,cookie=''):
        return self.send(q,status,cookie,path='/api/beta',**self.ext)
    def test_verified_mail(self):
        self.external()
        self.assertTrue(self.public({'op':'policy35'})['mail35'])
        self.public(self.signup,400)
        delivered=threading.Event();codes=[]
        def mail(*args):codes.append(args[-1]);delivered.set()
        with patch.object(public35,'deliver',mail):
            self.public(dict(op='mail35',email=self.email,purpose='signup'))
            self.assertTrue(delivered.wait(2))
            self.public(dict(self.signup,code=codes[0]))
            self.public(dict(self.signup,code=codes[0]),400)
        self.public(self.login)
        cookie=self.headers['Set-Cookie'].split(';')[0]
        self.assertTrue(self.public(dict(op='profile'),200,cookie)['verified'])
        self.public(dict(op='users40'),403,cookie)
        self.public(dict(op='checkout40'),403,cookie)
        with core.db()as c:
            r=a.users(c,{},server.gateway)['users'][0]
            self.assertEqual((r['state'],r['device'],r['login_ip']),('Approved','Desktop','192.0.2.0/24'))
            self.assertRaises(ValueError,beta23.manage,c,dict(op='recover',id=1))
    def webhook(self,body,key=None,status=200,bad=False):
        raw=json.dumps(body,separators=(',',':')).encode()
        sig=hmac.new(self.v['webhook'].encode(),raw,hashlib.sha256).hexdigest()
        return self.send(raw,status,path='/api/payments/notify',**(self.ext|dict(HTTP_X_CREASE_CLIENT='',
            HTTP_X_RAZORPAY_EVENT_ID=key or secrets.token_hex(12),HTTP_X_RAZORPAY_SIGNATURE='0'*64 if bad else sig)))
    def test_signed_only(self):
        self.private_user()
        with core.db()as c:c.execute('update account40 set verified=?',(time.time(),))
        self.external()
        self.public(self.login)
        u=self.headers['Set-Cookie'].split(';')[0]
        orig=dict(op='checkout40')
        self.public(orig,403,u)
        self.site['payments']=True
        self.public(orig|{'paid':True},400,u)
        self.public(orig,400,u)
        self.assertIsNone(a.config())
        self.enterContext(patch.object(a,'config',return_value=self.v))
        link=dict(id='plink_123456789',amount=19900,currency='INR',accept_partial=False,
            short_url='https://rzp.io/rzp/UnitTest',status='created',amount_paid=0)
        def response(v,ref,deadline):
            link.update(reference_id=ref,expire_by=deadline)
            return link
        with patch.object(a,'payment_link',side_effect=response)as endpoint:
            self.assertEqual(self.public(orig,200,u)['url'],link['short_url'])
            self.public(orig,200,u)
            endpoint.assert_called_once()
        def profile():return self.public(dict(op='profile'),200,u)
        self.assertFalse(profile()['premium'])
        now=int(time.time())
        pay=dict(id='pay_123456789',order_id='order_123456789',amount=19900,amount_refunded=0,
            status='captured',captured=True,currency='INR',created_at=now)
        link.update(amount_paid=19900,status='paid',order_id=pay['order_id'])
        body=dict(entity='event',account_id=self.v['merchant'],created_at=now,event='payment_link.paid',
            payload=dict(payment_link=dict(entity=link),payment=dict(entity=pay)))
        self.webhook(body,bad=True,status=400)
        self.webhook(dict(body,account_id='acc_9999999'),status=400)
        pay['amount']=1
        self.webhook(body,status=400)
        pay['amount']=19900
        self.assertFalse(profile()['premium'])
        self.webhook(body,'primary')
        first=profile()
        self.assertTrue(first['premium'])
        self.webhook(body,'primary')
        self.webhook(body)
        self.assertEqual(profile()['expires'],first['expires'])
        self.assertEqual(len(first['history']),1)
        self.public(dict(op='cancel40',current=self.password),200,u)
        self.assertTrue(profile()['cancelled'])
        self.assertTrue(profile()['premium'])
        refund=dict(id='rfnd_12345678',payment_id=pay['id'],currency='INR',amount=100,status='processed')
        notice=dict(body,event='refund.processed',payload=dict(refund=dict(entity=refund)))
        self.webhook(notice,'primary',400)
        self.webhook(notice)
        self.assertTrue(profile()['premium'])
        self.assertEqual(profile()['history'][0]['refund'],1)
        refund.update(id='rfnd_99999999',amount=19800)
        self.webhook(notice)
        self.webhook(body)
        self.assertFalse(profile()['premium'])
        with core.db()as c:self.assertEqual(a.counts(c)['revenue'],0)
    def test_month_and_redirect(self):
        d=dt.datetime(2028,1,31,19,41,tzinfo=dt.timezone.utc)
        self.assertEqual(a.following_month(d.timestamp()),d.replace(month=2,day=29).timestamp())
        for url in ('https://rzp.io.evil.invalid/i/abcd','javascript:alert(1)','https://rzp.io/rzp/ok?a=b'):
            self.assertRaises(ValueError,a.valid_url,url)


class ConcurrentLog(unittest.TestCase):
    def test_traffic_log_survives_reopen(self):
        import audience40 as log,tempfile
        from pathlib import Path
        from contextlib import closing
        with tempfile.TemporaryDirectory() as tmp,patch.object(core,'DATA',Path(tmp)):
            with core.db() as c:log.init(c)
            for i in range(2):
                with log.request_journal():
                    log._write_hit((i,'192.0.2.4','/api/matches',200,i,'QA','QA','Mobile',0))
                    with closing(log.connect()) as db:
                        self.assertEqual(db.execute('pragma journal_mode').fetchone()[0],'wal')
                        self.assertEqual(db.execute('select count(*) from requests').fetchone()[0],i+1)
            with closing(log.connect()) as db:
                self.assertEqual(db.execute('pragma integrity_check').fetchone()[0],'ok')
                self.assertEqual([x[0] for x in db.execute('select account from requests order by at')],[0,1])
        with patch.object(log,'connect',side_effect=OSError('busy')):
            with log.request_journal():pass

    def test_waitress_request_commits_and_isolation(self):
        import audience40 as log,core,tempfile,threading,concurrent.futures
        from pathlib import Path
        from unittest.mock import patch
        from contextlib import closing
        with tempfile.TemporaryDirectory() as tmp,patch.object(core,'DATA',Path(tmp)):
            with core.db() as c:log.init(c)
            before=log.FAILED
            barrier=threading.Barrier(6)
            def send(i):
                barrier.wait(timeout=6)
                env={'PATH_INFO':'/api/matches','crease.ip':'192.0.2.4','crease.client':log.client('QA'),'crease.account':i}
                log.record(env,200)
                with closing(log.connect()) as db:
                    return db.execute("select count(*) from requests where account=? and status=200",(i,)).fetchone()[0]
            with log.request_journal(),concurrent.futures.ThreadPoolExecutor(6,thread_name_prefix='waitress') as ex:
                self.assertEqual(list(ex.map(send,range(60))),[1]*60)
            self.assertNotIn(Path(tmp),log._batches)
            self.assertEqual(before,log.FAILED)
            with closing(log.connect()) as db:
                self.assertEqual(db.execute("select count(*) from requests").fetchone()[0],60)
