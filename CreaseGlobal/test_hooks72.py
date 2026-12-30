"""Local protocol tests. No real key, external network, customer accounts or billing."""
import gzip,io,os,time,json,sqlite3,unittest
from unittest.mock import patch
import test_roanuz66 as testdata,roanuz66 as r,rz_collector66 as col,rz_push72 as wh,rz_socket66 as so
class Hooks(unittest.TestCase):
    sample_pull=testdata.Trial.sample_pull
    def setUp(self):
        testdata.Trial.setUp(self)
        self.s=dict(self.s,push=True,forecast=True,display=True,host='viewer.example.org')
        r.put(self.c,'scope',self.s)
        r.put(self.c,'webhookBinding72',self.s['pin'])
        self.d=self.sample_pull('abc');self.d['format']='t20'
        col.watch(self.c,self.s,col.ev.summary(self.d),self.t)
        self.subscribe()
    def subscribe(self):
        with patch.object(r,'fetch',return_value=({'good':True,'data':{'success':True}},{})) as req:
            wh.subscription(self.c,self.s,'subscribe','abc',self.t)
            wh.subscription(self.c,self.s,'subscribe','abc',self.t)
            self.assertEqual(req.call_count,1)
        self.c.commit()
    def send(self,data=None,raw=None,**overrides):
        self.c.commit()
        if raw is None:raw=gzip.compress(r.enc(data or {'data':self.d}))
        env=dict(PATH_INFO=wh.PATH,HTTP_RS_API_KEY=self.s['api'],REQUEST_METHOD='POST',CONTENT_LENGTH=str(len(raw)),HTTP_HOST=self.s['host'],HTTP_CONTENT_ENCODING='gzip')
        env.update({'crease.tls':True,'crease.external':True,'crease.plan':'viewer','wsgi.input':io.BytesIO(raw)})
        env.update(overrides)
        return wh.admit(self.c,env,self.t)
    def test_denials(self):
        for opts in ({'HTTP_RS_API_KEY':'x'},{'HTTP_HOST':'other.example.org'},{'crease.tls':False},{'crease.private':True},{'crease.plan':'admin'},{'QUERY_STRING':'test=1'},{'REQUEST_METHOD':'GET'},{'HTTP_ORIGIN':'http://visitor.invalid'}):
            self.assertEqual(self.send(**opts),403)
        self.assertEqual(self.send(CONTENT_LENGTH=str(wh.WIRE+1)),413)
        self.assertEqual(self.send(dict(data=dict(self.d,key='unknown'))),403)
        self.assertEqual(self.send(dict(ts=self.t-1600,data=self.d)),409)
        for data in (b'{"ts":1,"ts":2}',gzip.compress(b'0'*(wh.BODY+8)),gzip.compress(b'{}')+b'bad'):
            with self.assertRaises(ValueError):self.send(raw=data)
        self.assertFalse(list(r.listing(self.c,'webjob:')))
    def test_queued_then_applied(self):
        r.enqueue(self.c,'match',['abc'],self.t-20,0)
        for _ in range(2):self.assertEqual(self.send(),200)
        self.assertFalse(r.get(self.c,'summary:abc'))
        self.assertFalse(self.c.in_transaction)
        self.assertEqual(len(list(r.listing(self.c,'webjob:'))),1)
        self.assertTrue(wh.apply_one(self.c,self.s,self.t+1))
        self.assertTrue(r.get(self.c,'complete:abc'))
        self.assertTrue(r.get(self.c,'infer:abc'))
        self.assertFalse(wh.apply_one(self.c,self.s,self.t+2))
        m=r.status(self.c)['metrics']
        self.assertEqual((m['duePollsReplaced'],m['hookDuplicates'],m['unique']),(1,1,11))
        with self.assertRaises(so.Rejoin):so.notice(self.c,self.s,{'abc'},dict(data=self.d))
    def test_fallback_on_missing_and_correction(self):
        self.send();wh.apply_one(self.c,self.s,self.t+1)
        for kind in ('match-related-update','match-detail-update'):
            event=dict(sport='cricket',data_kind=kind,data=dict(matchkey='abc',ball={'batting_order':1,'over':1,'is_delete':True},match_push_kind='Ball',ts=self.t,push_reason='Update'))
            self.assertEqual(self.send(event),200)
            wh.apply_one(self.c,self.s,self.t+2)
        self.assertEqual(sorted(q['k'] for _,q,*_ in r.listing(self.c,'task:') if q['k'] in ('balls','match')),['balls','match'])
        self.assertEqual(r.status(self.c)['metrics']['unique'],11)
    def test_unsubscribe_and_denial(self):
        self.send();wh.apply_one(self.c,self.s,self.t+1)
        self.d.update(status='completed',play_status='result')
        self.send();wh.apply_one(self.c,self.s,self.t+2)
        wh.maintain(self.c,self.s,self.t+4)
        q=[v for _,v,*_ in r.listing(self.c,'task:') if v['k']=='unsubscribe']
        self.assertEqual(len(q),1)
        with patch.object(r,'fetch',return_value=({'data':True},{})) as send:
            for _ in range(2):wh.subscription(self.c,self.s,'unsubscribe','abc',self.t+4)
            self.assertEqual(send.call_count,1)
        self.assertEqual(self.send(),403)
    def test_owner_opt_in_and_pause(self):
        self.send()
        r.remove(self.c,'webhookBinding72')
        self.assertEqual(self.send(),403)
        wh.apply_one(self.c,self.s,self.t+3)
        self.assertFalse(r.get(self.c,'summary:abc'))
        r.put(self.c,'webhookBinding72',self.s['pin'])
        r.put(self.c,'scope',dict(self.s,paused=True))
        self.assertEqual(self.send(),403)
    def test_subscription_wire(self):
        r.remove(self.c,'websub:abc')
        r.put(self.c,'token',dict(token='offline',pin=self.s['pin'],expires=self.t+500))
        with patch.object(r,'http',return_value=(200,{},b'{"data":{"success":true}}',25)) as http:
            wh.subscription(self.c,self.s,'subscribe','abc',self.t+1)
        self.assertTrue(http.call_args.args[1].endswith('/match/abc/subscribe/'))
        self.assertEqual(json.loads(http.call_args.args[2]),{'method':'web_hook'})
        self.assertTrue(wh.owns(self.c,'abc',self.t+5))
        self.assertEqual(r.status(self.c)['metrics']['traffic.live'],1)
    def test_separate_retention(self):
        s=dict(self.s,rolling68=True,end=self.t+50,keep=self.t+182)
        self.assertEqual(r.retention(s,self.t),self.t+182)
        self.assertFalse(r.active_term(s,self.t+100))
        self.assertEqual(r.retention(dict(s,keep=self.t+864000),self.t),self.t+r.WINDOW68)
    def test_protected_before_summary(self):
        import rz_archive66 as a
        q=dict(schema=66,kind='issue71',source='Roanuz',mid='newGame',value={'wicket':.06},project='x',original=None,observed=self.t,keep=self.t+300,rolling68=True)
        v={r.digest(['x','issue71',q['mid'],q['value'],None]):q}
        r.put(self.c,'recent:newGame',{'v':1})
        a.archive(self.c,dict(items=v,ticket=r.digest(v)),self.t)
        self.assertTrue(r.get(self.c,'prospective71:newGame'))
        self.assertFalse(r.get(self.c,'recent:newGame'))

    def test_chase_shadow_and_sensitive_first(self):
        import match_forecast as mf,match71
        meta=dict(teams=['North','South'],team='North',scope='International',date='2026-12-29',gender='female',format='T20',venue='Park',origin='Live')
        bb=[dict(legal=True,wicket=i in (5,16,30),bat=1+(i<11),extras=0,runs=1+(i<11)) for i in range(44)]
        with patch.object(mf,'logits',return_value={'score':.2,'full':-1.4}):
            out=mf.forecast(meta,bb)
            self.assertEqual(out.get('sensitivity72'),'split')
            self.assertAlmostEqual(out['win1'],mf.probabilities(-1.4,out['tie'])[0])
        held=dict(status='Withheld',reason='Large model disagreement')
        mm=dict(meta,team='South',target=180,number=2)
        cur=dict(legal=44,runs=55)
        vote=match71.shadow72(mm,bb,cur,held)
        self.assertEqual(vote['weight'],0)
        self.assertGreater(vote['spread'],.25)
        self.assertNotIn('value',held)
        for kwargs in (dict(scope='Domestic'),dict(gender='male'),dict(format='ODI')):
            self.assertIsNone(match71.shadow72(dict(mm,**kwargs),bb,cur,held))
        self.assertIsNone(match71.shadow72(mm,bb,cur,dict(held,reason='Independent check failed')))
    def test_recover_missing_never_move_retry(self):
        m=col.ev.summary(self.d)
        r.put(self.c,'fixture:'+m['id'],dict(m,received=self.t-300),self.t+500)
        col.recover72(self.c,self.s,self.t)
        k='task:'+r.digest(['match',['abc']])
        self.assertEqual(r.get(self.c,k)['due'],self.t)
        r.enqueue(self.c,'match',['abc'],self.t+450,2,True)
        col.recover72(self.c,self.s,self.t+310)
        self.assertEqual(r.get(self.c,k)['due'],self.t+450)
        import rz_live66
        view=rz_live66.overview72(self.c,self.s,self.t)
        self.assertEqual((view['stale'],view['current']),(1,False))
    def test_no_repeat_training(self):
        import rz_train66
        with patch.object(rz_train66,'recent_fit',return_value='') as run:
            rz_train66.cycle(self.c);rz_train66.cycle(self.c)
            self.assertEqual(run.call_count,1)
            r.put(self.c,'prospective71:abc',True,self.t+400)
            rz_train66.cycle(self.c);self.assertEqual(run.call_count,2)
    def test_paired_counts_expire(self):
        import sense72
        g='T20/female'
        m=dict(group=g,protocol=sense72.f.REV,through='2025-01-01',built=self.t-20,version='a'*64,counts={'*':[500,5],'powerplay':[500,5]},pair=[0,1],rate=.04)
        s=dict(self.s,transfer=True)
        sense72.accept(self.c,s,{g:m},self.t,self.t+1000)
        self.assertNotIn(g,sense72.needed(self.c,s,self.t))
        self.assertIn(g,sense72.needed(self.c,s,self.t+1001))
        with self.assertRaises(ValueError):sense72.validate(dict(m,counts={'*':[0,2]}),g,self.t)
        self.assertIn('held',sense72.estimate(self.c,s,dict(format='T20',gender='female'),[],self.t+1001))
