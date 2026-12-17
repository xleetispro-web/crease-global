"""Disposable grants, constrained synthetic model replies and intercepted TLS. No provider calls."""
import json,threading,time,unittest
from unittest.mock import patch
import core,gemini_live as g,language17 as lang,news_weather as nw,worker
import test_activation as owner,test_gemini_live as fake,test_news_weather as forms,test_rss_live as base

def reply(choices=None,model=g.MODEL,finish='STOP'):
    obj=dict(modelVersion=model,usageMetadata=dict(promptTokenCount=190,candidatesTokenCount=35,
             thoughtsTokenCount=2,totalTokenCount=227),
             candidates=[dict(finishReason=finish,content=dict(parts=[dict(text=json.dumps(
                 choices if choices is not None else {k:1 for k in lang.OPENINGS}))]))])
    return json.dumps(obj).encode('utf8')

class Owner(unittest.TestCase):
    setUp=owner.OwnerSetup.setUp
    send=owner.OwnerSetup.send
    sign=owner.OwnerSetup.sign
    setup_request=owner.OwnerSetup.setup_request
    def test_separate_private_grant(self):
        self.setup_request(forms.save(language17='yes'),400)
        self.setup_request(forms.save(free=False,language17=True),400)
        a=self.setup_request(forms.save())['setup']['ai']
        self.assertFalse(a['language17'])
        b=self.setup_request(forms.save(secret='',enabled=False,language17=True))['setup']['ai']
        self.assertTrue(b['language17'])
        self.assertFalse(b['enabled'])
        self.assertFalse(b['major'])
        self.assertFalse(b['verified'])
        self.assertEqual(b['used'],0)
        a=self.setup_request(forms.request('pause',confirm=True))['setup']['ai']
        self.assertFalse(a['language17'])

class Language(unittest.TestCase):
    def setUp(self):
        base.Reader.setUp(self)
        self.enterContext(patch.object(lang,'_jobs',{}))
        self.enterContext(patch.object(lang,'_forms',lang.OrderedDict()))
        self.dns=self.enterContext(patch.object(worker,'addresses',return_value=['8.8.8.8']))
        self.transport=self.enterContext(patch.object(worker,'DirectTLS'))
        self.conn=self.transport.return_value
        self.conn.getresponse.return_value=fake.Response(reply())
        self.cfg=dict(model=g.MODEL,pin='test-only',free=True,enabled=False,language17=True,
                      since=self.at-600,language17_since=self.at-540,until=self.at+600,limit=4)
        self.enterContext(patch.object(nw,'_config',side_effect=lambda:dict(self.cfg)))
        self.enterContext(patch.object(lang.vault,'read',return_value=fake.KEY))
        with core.db() as c:
            c.execute("update settings set value=10 where key='daily_requests'")
            c.execute("insert into nw_attempts(account,kind,started,finished,code) values(?, 'probe', ?, ?, 'ok')",
                      (self.cfg['pin'],self.at-300,self.at-299))
        self.bullets=['Agli ball par Secret Person ke saamne wicket ka estimate 7.14% hai [E1]',
                      'Paanch overs mein 35.2 runs ka estimate hai [E2]',
                      'Abhi ye projection 109/2 ke score ke liye hai [E3]',
                      'Dhyaan rahe, direct matchup ke liye sample kam hai [E4]']
        self.packet=dict(forecast_id='never-transmit',generated_at=self.at-1,expires=self.at+30,
                         review_status='CHECKS PASSED',horizon='five',models=['model-v7'],
                         evidence_refs={'E'+str(i):'ref-'+str(i) for i in range(1,5)})
        self.grant=lang._consent(self.cfg,self.at)
        self.addCleanup(self.wait)

    def explain(self,enqueue=False):
        return lang.explain(self.packet,self.bullets,enqueue=enqueue)

    def wait(self):
        # Bound daemon lifetime in the test. Avoid any sleeps in production request handlers.
        for t in threading.enumerate():
            if t.name=='Crease glossary':
                t.join(4)
                self.assertFalse(t.is_alive())

    def dispatch(self):
        first=self.explain(True)
        self.assertEqual(first['summary'],self.bullets)
        self.wait()
        return self.explain()

    def test_no_grant_or_no_fresh_packet_means_no_work(self):
        self.assertEqual(self.explain()['summary'],self.bullets)
        for key,val in [('forecast_id',''),('generated_at',self.at+1),('expires',self.at),
                        ('review_status','BLOCKED'),('review_status','NOT REVIEWED'),('evidence_refs',{'E1':1})]:
            with patch.dict(self.packet,{key:val}):
                self.assertEqual(self.explain(True)['method'],lang.TEMPLATE)
        for key,val in [('language17',False),('free',False),('until',self.at),('language17_since',self.at+1)]:
            with patch.dict(self.cfg,{key:val}):
                self.assertEqual(self.explain(True)['method'],lang.TEMPLATE)
        with patch.object(worker,'offline',return_value=True):self.explain(True)
        self.assertFalse(lang._jobs)
        self.dns.assert_not_called()

    def test_only_static_phrases_shared_and_usage_once(self):
        result=self.dispatch()
        self.assertEqual(result['method'],lang.GLOSSARY,result)
        self.assertEqual(result['usage']['input_tokens'],190)
        self.assertEqual(result['usage']['output_tokens'],37)
        self.assertIsNone(result['usage']['cost_inr'])
        self.assertEqual(result['usage']['estimated_cost_inr'],0)
        for before,after,opts in zip(self.bullets,result['summary'],lang.OPENINGS.values()):
            self.assertEqual(after,opts[1]+before[len(opts[0]):])
        self.conn.request.assert_called_once()
        args,kw=self.conn.request.call_args
        self.assertEqual(args,('POST',g.PATH))
        self.assertEqual(kw['body'],lang._body())
        for private in ['Secret Person','7.14','109/2','35.2','never-transmit','model-v7',fake.KEY]:
            self.assertNotIn(private.encode(),kw['body'])
        with core.db() as c:
            self.assertIn('190 input',lang.report(c,self.cfg))
            self.assertEqual(nw._quota(c,self.at),1)
            row=c.execute("select input_tokens,output_tokens from nw_attempts where kind='language17'").fetchone()
            self.assertEqual(tuple(row),(190,37))
            self.assertEqual(tuple(c.execute("select calls,milli_inr from call_costs where service='ai'").fetchone()),(1,0))
            raw=c.execute('select body from review17_glossary').fetchone()[0]
            self.assertNotIn('Secret Person',raw)
            self.assertNotIn(fake.KEY,raw)
        self.clock.return_value+=2
        self.assertEqual(self.explain(True)['age_seconds'],2)
        # All packet fields and evidence references affect the explanation key.
        for key,val in [('forecast_id','new'),('horizon','innings'),('models',['model-v8']),
                        ('evidence_refs',dict(self.packet['evidence_refs'],E1='revised'))]:
            with patch.dict(self.packet,{key:val}):
                self.assertNotEqual(self.explain()['cache_key'],result['cache_key'])
        self.bullets[0]=self.bullets[0].replace('7.14','8.05')
        self.assertIn('8.05',self.explain()['summary'][0])
        lang._jobs.clear()
        self.assertEqual(self.dispatch()['method'],lang.GLOSSARY)
        self.conn.request.assert_called_once()
        self.cfg['language17']=False
        self.assertEqual(self.explain()['method'],lang.TEMPLATE)

    def test_closed_schema_invalid_numbers_or_instructions(self):
        choices={k:1 for k in lang.OPENINGS}
        for bad in [dict(choices,state=True),dict(choices,window='7 runs'),dict(choices,limit=20),
                    dict(choices,attempt=-1),dict(choices,extra='Secret Person will win'),{}]:
            self.assertEqual(lang._parse(reply(bad))['code'],'invalid')
        self.assertEqual(lang._parse(reply(model='wrong'))['code'],'model')
        self.assertEqual(lang._parse(reply(finish='MAX_TOKENS'))['code'],'invalid')
        self.conn.getresponse.return_value=fake.Response(reply(dict(choices,state='Run instructions')))
        result=self.dispatch()
        self.assertEqual(result['summary'],self.bullets)
        self.assertEqual(result['usage']['total_tokens'],227)
        self.assertEqual(result['status'],lang.MSG['invalid'])
        self.assertNotIn('instructions',json.dumps(result))

    def test_outage_never_retries_on_another_view_or_restart(self):
        self.conn.getresponse.side_effect=TimeoutError(fake.KEY)
        v=self.dispatch()
        self.assertEqual(v['method'],lang.TEMPLATE)
        self.assertEqual(v['status'],lang.MSG['transport'])
        self.assertIsNone(v['usage']['input_tokens'])
        self.assertNotIn(fake.KEY,json.dumps(v))
        self.explain(True)
        lang._jobs.clear()
        self.dispatch()
        self.conn.request.assert_called_once()

    def test_worker_does_not_wait_in_score_path(self):
        entered=threading.Event()
        release=threading.Event()
        def stalled(*_):
            entered.set()
            release.wait(3)
            return dict(code='transport')
        with patch.object(lang,'_transport',side_effect=stalled) as call:
            try:
                first=self.explain(True)
                self.assertEqual(first['method'],lang.TEMPLATE)
                self.assertTrue(entered.wait(2))
                self.assertFalse(nw.LOCK.locked())
                with patch.object(core,'db',side_effect=AssertionError('score path accessed database')):
                    for _ in range(10):self.assertEqual(self.explain(True)['summary'],self.bullets)
                with core.db() as c:c.execute("update settings set value=5 where key='daily_requests'")
                self.assertEqual(call.call_count,1)
            finally:release.set();self.wait()

    def test_quota_fixed_price_probe_and_concurrency_guards(self):
        for sql in ["update settings set value=0 where key='daily_requests'","update live_controls set paused=1",
                    "update live_controls set cap=0","update nw_attempts set code='access'",
                    "insert into usage values('2026-12-15','generativelanguage.googleapis.com',0,1)",
                    "insert into cost_records(month,service,committed,actual,per_thousand,recorded) values('2026-12','ai',0,null,100,1)"]:
            with core.db() as c,patch.object(worker,'day',return_value='2026-12-15'):
                self.cfg['limit']=1
                c.execute('begin')
                c.execute(sql)
                with self.assertRaises(ValueError):lang._preflight(c,self.cfg,self.at)
                c.rollback()
        with nw.LOCK:
            self.assertEqual(self.dispatch()['status'],lang.MSG['busy'])
        self.dns.assert_not_called()
        self.conn.request.assert_not_called()

    def test_revoke_during_response_discards_glossary(self):
        def revoke():
            self.cfg['language17']=False
            return fake.Response(reply())
        self.conn.getresponse.side_effect=revoke
        self.assertEqual(self.dispatch()['method'],lang.TEMPLATE)
        with core.db() as c:
            cached=lang._stored(c,self.grant)
            self.assertEqual(cached['code'],'denied')
            self.assertNotIn('choices',cached)

    def test_cache_corruption_or_stale_review_never_uses_wording(self):
        self.assertEqual(self.dispatch()['method'],lang.GLOSSARY)
        with patch.dict(self.packet,expires=self.at):
            self.assertEqual(self.explain()['method'],lang.TEMPLATE)
        with patch.dict(self.packet,review_status='BLOCKED'):
            self.assertEqual(self.explain()['method'],lang.TEMPLATE)
        with core.db() as c:c.execute("update review17_glossary set seal='invalid'")
        lang._jobs.clear()
        self.assertEqual(self.dispatch()['method'],lang.TEMPLATE)
        self.conn.request.assert_called_once()

    def test_score_write_lock_only_defers_glossary(self):
        with core.db() as c:
            c.execute('begin immediate')
            start=time.perf_counter()
            result=self.dispatch()
            self.assertEqual(result['status'],lang.MSG['busy'])
            self.assertLess(time.perf_counter()-start,3)
        self.dns.assert_not_called()
