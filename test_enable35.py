import time,math,sqlite3,secrets,unittest,tempfile,threading
from contextlib import closing
from unittest.mock import patch
from pathlib import Path
import core,beta23,public35,sources35,training35,evolution35,features29,trial31
class Enable(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        prev=core.DATA;self.addCleanup(setattr,core,'DATA',prev)
        core.DATA=Path(temp.name)
        self.c=c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row;self.addCleanup(c.close)
        beta23.init(c);beta23.init(c);c.commit()
        self.e='local@example.invalid';self.v={'seats':4}
    def issue(self,op):
        captured=[];arrived=threading.Event()
        def deliver(*a):captured.append(a[-1]);arrived.set()
        with patch.object(public35,'deliver',deliver):
            public35.mail(self.c,self.v,self.e,op)
            self.assertTrue(arrived.wait(2))
        self.assertNotEqual(self.c.execute('select proof from beta_codes').fetchone()[0],captured[0])
        return captured[0]
    def test_one_use_and_revocation(self):
        def post(**q):return beta23.member(self.c,q,None,self.v)
        pw=secrets.token_hex(20)
        opts=dict(op='signup',name='Test Case',email=self.e,password=pw,code='')
        self.assertRaises(ValueError,post,**opts)
        opts['code']=self.issue('signup')
        self.assertRaises(ValueError,post,**dict(opts,password='abc'))
        post(**opts);self.assertRaises(ValueError,post,**opts)
        login=dict(op='login',email=self.e,password=pw)
        session=post(**login)[1];self.assertTrue(beta23.who(self.c,session))
        reset=dict(op='reset',email=self.e,password=secrets.token_hex(17),code=self.issue('reset'))
        post(**reset)
        self.assertIsNone(beta23.who(self.c,session))
        self.assertRaises(ValueError,post,**login);self.assertRaises(ValueError,post,**reset)
        self.assertEqual(self.c.execute('select state from beta_accounts').fetchone()[0],'Approved')
    def test_expiry(self):
        code=self.issue('signup')
        self.c.execute('update beta_codes set expires=0')
        self.assertRaises(ValueError,beta23.take,self.c,self.e,'mail-signup',code)
        self.assertTrue(public35.allow(self.c,'mail',self.e,'127.0.0.1'))
        self.assertFalse(public35.allow(self.c,'mail',self.e,'127.0.0.2'))
        self.assertIsNone(public35.settings(type('G',(),dict(secure=False,beta_host=None))))
    def test_throttle(self):
        c=self.c
        c.execute('create table field31(route,kind,at)')
        now=time.time();end=now+86400
        d=sources35.next_day(c,now,30,end)
        self.assertTrue(d)
        c.execute('insert into field31 values(?,?,?)',(trial31.key('schedules/'+d+'/schedule.json'),'schedule',now))
        self.assertIsNone(sources35.next_day(c,now,30,end))
        c.execute('update field31 set at=0')
        self.assertNotEqual(sources35.next_day(c,now,30,end),d)
        self.assertIsNone(sources35.next_day(c,now,1,end))
    def test_prefix(self):
        p=evolution35.Prefix()
        for j in range(29):p.add(dict(runs=0,legal=True,wicket=int(j==10)))
        self.assertEqual(len(p.recent),18);self.assertEqual(p.stand,18)
        self.assertEqual(len(p.features(None)),16)
        self.assertEqual(evolution35.change([(5,5,0)]*20,'bat')[0],0)
        self.assertGreater(evolution35.change([(10,5,0)]*10+[(0,5,0)]*10,'bat')[0],3.5)
    def test_server(self):
        (core.DATA/'server35.flag').write_text('inference-only')
        self.assertEqual(training35.run(),'Held')
        self.assertEqual(evolution35.run(),'Server')
        self.assertFalse((core.DATA/'evolution35.db').exists())
    def test_isolation(self):
        from unittest.mock import Mock
        c=self.c
        source=Mock();source.execute.return_value=[('p',1,'2025-06-01',20,10,1,2,1,6,1,1),('p',2,'2026-01-01',1,5,0,0,0,0,0,0)]
        with closing(training35.connect())as db,db:training35.learn(db,source,'T20/male','abc','2026-01-01',{1,2})
        self.assertFalse(training35.person('p','T20','2026-01-01'))
        self.assertTrue(training35.person('p','T20','2026-01-02'))

    def test_independent_context(self):
        import context35 as ctx,datetime,archive29 as ar,hashlib,json
        path=core.DATA/'independent.jsonl'
        day='2026-01-10';event=datetime.datetime(2026,1,10,9,tzinfo=datetime.timezone.utc).timestamp()
        row=dict(url='https://owner.invalid/test',game='55',venue='Ground',inning=1,attempt=4,
            date=day,batter='a',bowler='b',observed=event-32,available=event-15,target_time=event,issued_proof='unit',
            event_id='1',published=event-26,valid=event-10,weather=dict(temperature=24,humidity=70,dew_point=20),
            prior_attempt=3,commentary='Yorker. Extra bounce.',reviewed=True,annotations=['length/yorker','pitch/extra'])
        path.write_text(json.dumps(row),encoding='utf8')
        scope=dict(games={'55':'sha'},source='owner-original',basis='test only',hosts=['owner.invalid'],rights_checked=True,retention=True,
            training=True,extraction=True,audit_clock=True,clock_basis='test only',start=1,expires=time.time()+100,
            forecast_archive=True,commentary=True,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        obs=[1,4,'powerplay','a','b',[0.]*40,[.02]*6,1]
        raw=ar.pack(['Ground','C',[obs]])
        with closing(evolution35.storage())as c,c:
            c.execute('insert into samples values(?,?,?,?,?,?,?,?,?,?)',('k','55','T20/male',day,day,'sha',time.time(),1,ar.digest(raw),raw))
            result=ctx.read_source(c,scope,path)
            self.assertEqual(result['correct'],2)
            self.assertEqual(result['groups']['T20/male']['used'],0)
            self.assertRaises(ValueError,ctx.read_source,c,dict(scope,training=False),path)
            self.assertRaises(ValueError,ctx.read_source,c,dict(scope,expires=1),path)
        for change in (dict(venue='Wrong'),dict(available=event),dict(batter='different'),dict(reviewed=False)):
            self.assertRaises(ValueError,ctx.eligible,dict(row,**change),scope,day,'Ground',obs)

    def test_owner_report_json(self):
        import json,archive29 as ar
        with closing(ar.connect(core.DATA))as db,db:
            db.execute("insert into audited(game,excluded,attempts)values('01','',100)")
        payload=json.loads(json.dumps(sources35.report(),allow_nan=False))
        self.assertEqual(payload['archive'],[['',1,100]])
