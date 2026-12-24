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
            if (q or {}).get('op')=='login':
                for word in ('Secure','HttpOnly','SameSite=Strict'):self.assertIn(word,value)
            self.cookie=value.split(';')[0]
        return json.loads(raw) if raw and headers.get('Content-Type','').startswith('application/json') else raw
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
