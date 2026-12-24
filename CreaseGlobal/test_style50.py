"""Isolated UI, capability and review tests, no provider connections."""
import io,json,math,sqlite3,time,unittest
from unittest.mock import patch
import style50 as s,core,test_members44,test_desk40,test_view34,major_match,guest44

class Tests(unittest.TestCase):
    def test_appearance(self):
        t=test_members44.Cohort();self.addCleanup(t.doCleanups);t.setUp()
        t.instant()
        q=dict(op='appearance50')
        t.call(q,401,'/api')
        t.call(t.signup)
        t.call(q,403,'/api',HTTP_SEC_FETCH_SITE='cross-site')
        t.call(dict(op='branding50'),403,'/api/desk')
        t.call(dict(op='appearance50',value={'themeId':'invalid'}),400,'/api')
        for k in s.THEMES:
            v=dict(s.DEFAULT,themeId=k,timeZone='Asia/Kolkata')
            self.assertEqual(t.call(dict(q,value=v),path='/api')['saved'],v)
        t.call(dict(op='logout'),path='/api')
        t.call(t.login)
        self.assertEqual(t.call(q,path='/api')['saved'],v)
        t.call(dict(op='logout'),path='/api')
        t.call(dict(t.signup,email='another@example.invalid',name='Another Member'))
        self.assertIsNone(t.call(q,path='/api')['saved'])
        self.assertNotIn(b'Another Member',t.call(path='/'))
        self.assertNotIn(b'current',t.call(path='/guest/ui50/manifest.json'))
        with core.db() as c:self.assertIsNone(s.get(c,'owner'))
    def test_owner(self):
        t=test_desk40.Desk();self.addCleanup(t.doCleanups);t.setUp()
        v=dict(s.DEFAULT,themeId=s.THEMES[1],compactView=True)
        t.call(dict(op='appearance50',value=v))
        a=t.call(dict(op='branding50'))
        change=dict(op='publish50',current='synthetic test only',confirm=True,revision=0,value=dict(a['site'],themeId=s.THEMES[3],reviewer=False))
        t.call(change,400)
        with patch('accounts40.reauth',return_value=True):
            new=t.call(change)
            self.assertFalse(new['site']['reviewer'])
            self.assertEqual(t.call(dict(op='appearance50'))['saved'],v)
            t.call(change,400)
            result=t.call(dict(change,op='undo50',revision=1))
            self.assertEqual(result['site']['themeId'],'obsidian-gold')
            self.assertTrue(result['site']['reviewer'])
            self.assertEqual(len(result['history']),2)
        with core.db() as c:self.assertEqual(s.get(c,'owner'),v)
    def test_poster(self):
        import test_assistant41,base64,assistant41
        t=test_desk40.Desk();self.addCleanup(t.doCleanups);t.setUp()
        q=dict(op='poster50',confirm=True,current='synthetic test only',revision=0)
        req={'PATH_INFO':'/guest/ui50/poster.png'}
        image=test_assistant41.image()
        with patch('accounts40.reauth',return_value=True):
            t.call(dict(q,file=base64.b64encode(image).decode()))
            self.assertEqual(s.asset(req,lambda *a:None)[0],assistant41.png(image,'image'))
            t.call(dict(q,op='undo50',revision=1))
            self.assertEqual(s.asset(req,lambda *a:None)[0],b'')
    def test_media(self):
        t=test_members44.Cohort();self.addCleanup(t.doCleanups);t.setUp()
        with patch.dict(s.cache,{'desktop':b'123456789'}):
            self.assertEqual(t.call(path='/guest/ui50/desktop.mp4',HTTP_RANGE='bytes=1-4',status=206),b'2345')
            self.assertEqual(t.call(path='/guest/ui50/desktop.mp4',HTTP_RANGE='bytes=-2',status=206),b'89')
            t.call(path='/guest/ui50/desktop.mp4',HTTP_RANGE='bytes=23-35',status=416)
            t.call(path='/guest/ui50/owner.dpapi',status=404)
    def test_reviewer(self):
        g=test_view34.Guest();self.addCleanup(g.doCleanups);g.setUp()
        with core.db() as c:s.init(c)
        g.store()
        data=g.show()['match']
        f=data['forecast']
        self.assertEqual(f['insight50']['forecast'],f['id'])
        self.assertEqual(f['insight50']['count'],5)
        self.assertEqual(f['insight50']['weight'],0)
        with core.db() as c:
            self.assertEqual(s.get(c,'live')['inputs'],5)
            s.put(c,'site',dict(s.SITE,reviewer=False))
        second=g.show()['match']['forecast']
        self.assertEqual(second['wicket'],f['wicket'])
        self.assertIsNone(second.get('insight50'))
        g.clock.return_value+=95
        self.assertNotIn('forecast',g.show()['match'])
    def test_bad_evidence(self):
        self.assertIsNone(s.evidence({'review_status':'BLOCKED'}))
        self.assertIsNone(s.evidence(dict(review_status='WARNING',state={},proof=dict(engines=[]))))
        with sqlite3.connect(':memory:') as c:
            self.assertEqual(s.policy(c),s.SITE)
            s.init(c)
            with patch('ai_health.replay',side_effect=ValueError('private')):
                c.execute('create table audit(stamp,user,action,detail)')
                c.execute('create table news(number,match,category,subject,published)')
                v=s.diagnostic(c)['test']
            self.assertEqual(v['error'],'ValueError')
            self.assertNotIn('private',str(v))
    def test_reports(self):
        c=sqlite3.connect(':memory:');self.addCleanup(c.close)
        c.row_factory=sqlite3.Row
        s.init(c)
        c.execute('create table news(number,match,category,subject,published,received,url,claim)')
        url='https://example.org/sport'
        for n,at in enumerate([10,10,11,21]):
            c.execute('insert into news values(?,?,?,?,?,?,?,?)',(n,'live-major-111-1','pitch','oval',at,at,url,'dry'))
        self.assertEqual(s.reports(c,111,20),[])
        for n in range(4):s.put(c,'citation:'+str(n),dict(at=12,until=300000,fixture='111'))
        with patch('sports_news.read',return_value=dict(overflow=False,reports=[dict(link=url,subject='oval',claim='dry',status='Report',opinion=False)])):
            self.assertEqual(len(s.reports(c,111,20)),1)
            self.assertEqual(s.reports(c,111,172830),[])
            self.assertEqual(s.reports(c,112,20),[])
    def test_lifecycle(self):
        for status,want in [('pre_match','Upcoming'),('toss','Upcoming'),('in_play','Live'),('rain_interrupted','Live'),('innings_break','Live'),('suspended','Live'),('abandoned','Completed'),('no_result','Completed'),('drawn','Completed'),('tied','Completed')]:
            self.assertEqual(major_match._status(status,False),want)
        f=dict(provider_status='finished',status='Completed',teams=['A','B'],id=1,result='A won',changed=True)
        self.assertNotIn('result',guest44._card(f,True))
        self.assertTrue(guest44._card(f,True)['awaiting50'])
