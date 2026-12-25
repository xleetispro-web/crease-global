"""No live providers, real users, outgoing mail or production profiles."""
import io,json,time,secrets,unittest
from unittest.mock import patch
import server,core,hosting44 as h,test_viewer_edge34,accounts40,beta23,members44

class Cohort(unittest.TestCase):
    def setUp(self):
        test_viewer_edge34.Viewer.setUp(self)
        self.g.host='127.0.0.1:9443';self.g.ready=lambda:True
        self.g.port=9443
        self.enterContext(patch.object(server,'gateway',self.g))
        self.enterContext(patch.dict(server.sessions,clear=True))
        self.enterContext(patch.dict(h.RATES,clear=True))
        beta23.attempts.clear()
        core.init()
        p=h.manage(self.g,self.q)['policy'];h.attach(self.g,p)
        self.host=p['primary']
        a=p['domains'][self.host]['viewer34']
        self.opts=dict(action='members44',host=self.host,confirm=True,reviewed=True,revision=0,
                    scope=a['digest'],enabled=True,registration=True)
        self.login=dict(op='login',email='member@example.invalid',password=secrets.token_urlsafe(26))
        self.signup=dict(self.login,op='signup',name='Test Member',code='')
        self.cookie=''
        self.enterContext(patch.object(h,'RUNNING',h.key(p)))
    def activate(self):
        with patch.object(accounts40,'configured',return_value=True):
            self.p=h.manage(self.g,self.opts)['policy']
        h.RUNNING=h.key(self.p)
        return self.p
    def call(self,q=None,status=200,path='/api/beta',**args):
        headers={}
        env=dict(HTTP_HOST=self.host,HTTP_ORIGIN='https://'+self.host,HTTP_X_CREASE_PEER='192.0.2.22',
                 REMOTE_ADDR='127.0.0.1',PATH_INFO=path,REQUEST_METHOD='POST' if q else 'GET',HTTP_COOKIE=self.cookie,
                 HTTP_X_CREASE_CLIENT='web',CONTENT_TYPE='application/json',HTTP_SEC_FETCH_SITE='same-origin')
        env.update(args)
        env['wsgi.input']=io.BytesIO(json.dumps(q).encode())
        def start(code,hdr):
            self.assertEqual(int(code[:3]),status,(path,(q or {}).get('op'),code))
            headers.update(hdr)
        raw=b''.join(server.app(env,start))
        if 'Set-Cookie' in headers:
            value=headers['Set-Cookie']
            if (q or {}).get('op') in ('login','signup'):
                for word in ('Secure','HttpOnly','SameSite=Strict'):self.assertIn(word,value)
            self.cookie=value.split(';')[0]
        return json.loads(raw) if raw and headers.get('Content-Type','').startswith('application/json') else raw
    def test_anonymous_index_before_and_after_opt_in(self):
        import portal40
        self.assertIn(b'Disallow: /',self.call(path='/robots.txt'))
        self.assertNotIn(b'<loc>',self.call(path='/sitemap.xml'))
        with core.db() as c:
            portal40.settings(c,dict(portal40.DEFAULT,index=True,canonical='https://'+self.host),self.host)
        self.assertIn(b'Allow: /$',self.call(path='/robots.txt'))
        data=self.call(path='/sitemap.xml')
        self.assertEqual(data.count(b'<loc>'),1)
        self.assertIn(('https://'+self.host+'/').encode(),data)
        self.assertNotIn(b'api/',data)
        self.call(status=403,path='/admin')
        self.call(status=403,path='/sitemap.xml/other')

    def test_flow(self):
        self.call(status=403,path='/account')
        self.activate()
        self.assertIn(b'customer41',self.call(path='/account'))
        self.assertIn(b'/account',self.call(path='/'))
        self.assertTrue(self.call(dict(op='policy35'))['registration'])
        self.call(dict(self.signup,password='short'),400)
        self.call(self.signup,403,HTTP_SEC_FETCH_SITE='cross-site')
        self.call(self.signup)
        self.call(self.login,400)
        with core.db() as c:
            self.assertFalse(accounts40.verified(c,1))
            beta23.manage(c,dict(op='approve',id=1),self.g)
            c.commit()
        self.call(self.login)
        self.assertTrue(self.cookie)
        self.assertEqual(self.call(dict(op='home'),path='/api')['tier'],'Free')
        self.assertFalse(self.call(dict(op='profile'))['checkout'])
        self.call(dict(op='unlock40',fixture=101),403)
        self.call(dict(action='matchCentre',fixture=101),403,'/api/matches')
        self.call(dict(action='replay44'),403,'/api/matches')
        with core.db() as c:
            c.execute('update account40 set granted=? where id=1',(time.time()+600,));c.commit()
        self.assertEqual(self.call(dict(op='home'),path='/api')['tier'],'Premium')
        self.call(dict(op='checkout40'),403)
        self.call(dict(op='hosting44'),403)
        for path in ('/admin','/api/desk','/api/owner-password','/api/payments/notify','/api/stream/1','/account/../admin'):
            self.call(status=403,path=path)
        self.call(dict(op='logout'),path='/api')
        self.call(dict(op='home'),401,'/api')
    def test_scope_and_proxy(self):
        with self.assertRaises(ValueError):h.manage(self.g,dict(self.opts,reviewed=False))
        p=self.activate()
        body=h.public_config(p,'x'*48)
        self.assertIn(b'/account',body)
        self.assertNotIn(b'/admin',body)
        self.assertNotIn(b'/api/payments',body)
        self.assertIn(b'header_up -Cookie',body)
        with self.assertRaises(ValueError):h.manage(self.g,self.opts)
        h.manage(self.g,dict(self.opts,enabled=False,revision=members44.grant(p)['at']))
        self.assertFalse(members44.valid(p))
        h.RUNNING=h.key(h.read()['policy'])
        self.call(status=403,path='/account')
        self.call(path='/')
    def test_field_coverage(self):
        import field_watch44 as w,radar19,test_radar19,intake31
        now=time.time()
        self.enterContext(patch.dict(w._LAST,clear=True))
        w.tick()
        w.primary([dict(venue={},balls=[dict(batsman_id=28,bowler_id=15,score={'runs':1}),{}])],'live',now)
        s=w.report('sportmonks')
        self.assertTrue(s['active'])
        self.assertIn('Partial',s['samples'][0]['state'])
        self.assertEqual(s['samples'][0]['counts']['Player pairs'],1)
        w.secondary(radar19.profile(test_radar19.payload(),'sr:sport_event:999',now+1),now)
        r=w.report('sportradar')
        self.assertEqual(r['samples'][0]['counts']['Pitch XY'],1)
        self.assertNotIn('Synthetic private',str(r))
        self.assertNotIn('outside_edge',str(r))
        f=dict(teams=['A','B'],team_ids=[1,2],toss='B · bat',xi_confirmed=True,
            lineup=[dict(team_id=1+i//11,player_id=i+1,substitute=False)for i in range(22)])
        self.assertEqual(intake31.context44(f)['toss'],2)
        self.assertEqual(len(intake31.context44(f)['xi']),22)
        self.assertNotIn('xi',intake31.context44(dict(f,xi_confirmed=False)))
        with patch.object(w.time,'time',return_value=now+3700):
            w.tick()
            self.assertEqual(w.report('sportradar')['samples'],[])

    def test_closed_registration(self):
        self.opts.update(registration=False)
        self.activate()
        self.assertFalse(self.call(dict(op='policy35'))['registration'])
        self.call(self.signup,403)
        self.call(dict(op='policy35'),403,HTTP_ORIGIN='https://wrong.example')

    def instant(self):
        self.opts.update(instant=True)
        policy=self.activate()
        self.assertTrue(self.call(dict(op='policy35'))['instant'])
        return policy
    def test_instant_signup_block_restore(self):
        self.instant()
        self.call(dict(self.signup,password="too short"),400)
        self.call(self.signup,403,HTTP_SEC_FETCH_SITE='cross-site')
        self.call(dict(self.signup,instant=True),400)
        self.assertTrue(self.call(self.signup)['signedIn'])
        first=self.cookie
        self.assertTrue(first)
        self.assertEqual(self.call(dict(op='home'),path='/api')['tier'],'Free')
        self.assertFalse(self.call(dict(op='profile'))['verified'])
        self.call(dict(op='users40'),403)
        self.call(dict(op='manage40',action='restore',id=1),403)
        self.call(dict(op='checkout40'),403)
        self.call(dict(op='logout'),path='/api')
        self.call(dict(self.signup,password=secrets.token_urlsafe(26)),400)
        self.call(dict(self.login,email=self.login['email'].upper()))
        saved=self.cookie
        self.assertNotEqual(saved,first)
        with core.db() as c:
            details=accounts40.users(c,dict(op='users40',search='Member'),self.g)
            self.assertEqual(details['total'],1)
            self.assertEqual(details['users'][0]['email'],self.login['email'])
            self.assertTrue(details['users'][0]['last'])
            self.assertFalse(any(v in json.dumps(details) for v in ['verifier','salt',self.login['password']]))
            beta23.manage(c,dict(op='block',id=1),self.g)
        self.call(dict(op='home'),401,'/api')
        self.call(dict(op='profile'),403)
        self.call(self.login,400)
        self.call(self.signup,400)
        with core.db() as c:beta23.manage(c,dict(op='restore',id=1),self.g)
        self.call(dict(op='home'),401,'/api')
        self.call(self.login)
        self.assertNotEqual(self.cookie,saved)

    def test_existing_registration_recovery(self):
        old=self.activate()
        self.call(self.signup)
        self.call(self.login,400)
        self.opts.update(revision=members44.grant(old)['at'])
        self.instant()
        self.call(dict(self.login,password=secrets.token_urlsafe(26)),400)
        with core.db() as c:self.assertEqual(c.execute('select state from beta_accounts').fetchone()[0],'Pending')
        self.call(self.login)
        self.assertFalse(self.call(dict(op='profile'))['verified'])
        self.assertEqual(self.call(dict(op='home'),path='/api')['tier'],'Free')
        with core.db() as c:self.assertEqual(c.execute('select count(*) from beta_accounts').fetchone()[0],1)

    def test_held_accounts_and_registration_limit(self):
        old=self.activate()
        self.call(self.signup)
        self.opts.update(revision=members44.grant(old)['at'])
        self.instant()
        with core.db() as c:c.execute('update beta_accounts set joined=10')
        self.call(self.login,400)
        with core.db() as c:c.execute('update beta_accounts set joined=?',(members44.grant(old)['at'],))
        for state in ('Blocked','Suspended','Declined','Delete requested'):
            with core.db() as c:c.execute('update beta_accounts set state=?',(state,))
            with core.db() as c:
                with self.assertRaises(ValueError):
                    beta23.member(c,self.login,None,env={'crease.external':True,'crease.members44':members44.grant(self.p)})
                self.assertEqual(c.execute('select state from beta_accounts').fetchone()[0],state)
        with core.db() as c:c.execute("update beta_accounts set state='Pending'")
        with patch.object(members44,'CAP',1):
            self.call(dict(self.signup,email='other@example.invalid'),400)

    def test_replay_stages(self):
        h.manage(self.g,dict(action='publishOpen40',confirm=True))
        self.instant()
        self.call(self.signup)
        for n in (False,1,6.0,20,'10'):
            self.call(dict(action='replay44',overs=n),403,'/api/matches')
        scores=[]
        for n in (3,6,10,15):
            x=self.call(dict(action='replay44',overs=n),200,'/api/matches')['sample']
            self.assertEqual(x['legal'],6*n)
            self.assertEqual(x['total'],167)
            self.assertEqual([w['overs'] for w in x['windows']],[1,2,3,5])
            self.assertTrue(0<=x['prob']<=1)
            scores.append(x)
        self.assertEqual(len({x['prefix'] for x in scores}),4)
        self.assertEqual(len({x['projection'] for x in scores}),4)
        self.assertEqual(scores[0]['runs']+scores[0]['windows'][2]['actual'],scores[1]['runs'])
        self.assertEqual(scores[3]['runs']+scores[3]['windows'][3]['actual'],167)
