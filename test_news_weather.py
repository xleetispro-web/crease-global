"""Disposable owner sessions and synthetic publisher/Gemini responses only."""
import os,json,unittest,time
from unittest.mock import patch
import activation,news_weather as nw,gemini_live as g,core,news_intel,condition_ledger,worker,rss_live,conditions
import test_activation as account,test_condition_ledger as ledger,test_rss_live as seeds
SECRET='AQ.'+'Sample_key_'*4

def request(op,**kw):return dict(action='newsWeather',op=op,args=kw)
def save(**kw):return request('gemini',**(dict(secret=SECRET,free=True,consent=True,enabled=True,limit=5)|kw))
def synthetic(*args,**kw):
    assert kw['free_only']
    kw['authorize']()
    return g._result('ok')

class Protection(unittest.TestCase):
    setUp=account.OwnerSetup.setUp
    send=account.OwnerSetup.send
    sign=account.OwnerSetup.sign
    setup_request=account.OwnerSetup.setup_request
    def test_secrets_and_offline(self):
        self.setup_request(save(free=False),400)
        self.setup_request(save(consent=False),400)
        self.setup_request(save(limit=0),400)
        self.setup_request(save(limit=True),400)
        self.setup_request(save(secret='https://bad.test'),400)
        self.setup_request(dict(action='saveKey',kind='gemini',secret=SECRET),400)
        self.assertEqual(self.setup_request(request('status'))['setup']['ai']['key'],'Missing')
        r=self.setup_request(save())
        self.assertNotIn(SECRET,json.dumps(r))
        self.assertEqual(r['setup']['ai']['key'],'Saved')
        for path in self.root.rglob('*'):
            if path.is_file():self.assertNotIn(SECRET.encode(),path.read_bytes())
        self.setup_request(request('rss',id='cricinfo',interval=60,enabled=True,ai=True,ai_ref=SECRET),400)
        self.setup_request(request('geminiTest',confirm=True),400)
        self.setup_request(request('weatherTest',confirm=True,noncommercial=True,venue='Wankhede Stadium, Mumbai'),400)
        self.setup_request(request('geminiRemove',confirm=True))
        self.assertFalse((self.root/'providers'/'gemini.dpapi').exists())

    def test_quota_counts_revocation_and_rotation(self):
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE='0'))
        self.setup_request(save(limit=1))
        def rejected(*args,**kw):
            kw['authorize']()
            return g._result('quota')
        with patch.object(g,'probe',side_effect=rejected) as mock:
            a=self.setup_request(request('geminiTest',confirm=True))['setup']
            self.assertEqual((a['daily'],a['used'],a['ai']['code'],a['ai']['verified']),(0,1,'quota',False))
            self.setup_request(request('geminiTest',confirm=True),400)
            self.assertEqual(mock.call_count,1)
        self.setup_request(save(secret=SECRET+'b',limit=1))
        self.setup_request(request('geminiTest',confirm=True),400)
        with core.db() as c:self.assertEqual(worker.setting(c),0)
        self.assertFalse(worker.enabled())
    def test_owner_limits_are_atomic(self):
        a=dict(daily=12,cap=6100,alert=75,confirm=True,higher=False,month=self.setup_request(request('status'))['setup']['budget']['month'])
        r=self.setup_request(request('limits',**a))['setup']
        self.assertEqual((r['daily'],r['budget']['cap'],r['budget']['alert']),(12,6100,75))
        self.setup_request(request('limits',**(a|dict(cap=13000,daily=100))),400)
        self.assertEqual(self.setup_request(request('status'))['setup']['daily'],12)
    def test_probe_not_a_background_allowance(self):
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE='0'))
        with self.assertRaises(ValueError),worker.free_probe('gnews.io'):worker.reserve('gnews.io')
        with worker.free_probe(g.HOST):
            with self.assertRaises(ValueError):worker.reserve(worker.WEATHER)
            worker.reserve(g.HOST)
            with self.assertRaises(ValueError):worker.reserve(g.HOST)
        with self.assertRaises(ValueError):worker.reserve(g.HOST)
        with core.db() as c:c.execute('update live_controls set cap=0')
        with self.assertRaises(ValueError),worker.free_probe(g.HOST):worker.reserve(g.HOST)

class Joint(unittest.TestCase):
    send=ledger.LiveResearch.send
    raw=seeds.Reader.raw
    def setUp(self):
        ledger.LiveResearch.setUp(self)
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE='0'))
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('No external calls')))
        self.clock.return_value=self.t+1
        self.at=self.t+1
        with core.db() as c:c.execute('update settings set value=12 where key="daily_requests"')
        self.get=self.enterContext(patch.object(worker,'checked_get'))
        self.probe=self.enterContext(patch.object(g,'probe',side_effect=synthetic))
        nw.control(save(),{})
        nw.control(request('geminiTest',confirm=True),{})
    def ingest(self,feed,title):
        rss_live.configure(dict(id=feed,enabled=True,interval=60,ai=True,ai_ref='Synthetic training grant'))
        url='https://'+rss_live.SOURCES[feed]['host']+rss_live.SOURCES[feed]['path']+'111123.html'
        self.get.return_value=self.raw(feed,titles=[title],age=0,url=url)
        self.assertEqual(rss_live.probe(feed)['state'],'Connected')
        self.assertTrue(rss_live.snippets())
    def verdict(self,text,claim):
        self.clock.return_value+=61
        self.send(0)
        def answer(key,title,meta,**kw):
            self.assertEqual(text,title)
            self.assertTrue(kw['public_permitted'])
            kw['authorize']()
            return g._result('ok',[claim])
        with patch.object(g,'extract',side_effect=answer) as fake:
            self.assertEqual(nw.run()['saved'],1)
            self.assertEqual(nw.run()['saved'],0)
            self.assertEqual(fake.call_count,1)
        v=nw.report()['queue'][0]
        return dict(digest=v['digest'],index=v['index'],accept=True,confirm=True)
    def test_review_on_unchanged_commitment(self):
        with core.db() as c:
            before=c.execute("select result from predictions where id=? and pos=0",(self.key,)).fetchone()[0]
        text='Mumbai vs Delhi at Harbour Oval. Dew was observed on the ground.'
        self.ingest('cricinfo',text)
        cue=dict(category='Weather',claim='dew',subject='Harbour Oval',side='ground',attribution='',
                 kind='report',certainty='stated',polarity='affirmative',evidence='dew')
        q=self.verdict(text,cue)
        with core.db() as c:self.assertEqual(c.execute("select count(*) from ground_observations").fetchone()[0],0)
        nw.review(q)
        self.assertFalse(nw.report()['queue'])
        with core.db() as c:
            _,m,_=core.current(c,self.key)
            now=self.clock.return_value
            state=condition_ledger.state(c,self.key,m,now)
            self.assertIs(state['values']['ground_dew'],True)
            self.assertIsNone(state['values'].get('wet_ball'))
            self.assertFalse(state['intel']['facts'])
            self.assertEqual(c.execute('select count(*) from news_research').fetchone()[0],1)
            self.assertEqual(c.execute("select result from predictions where id=? and pos=0",(self.key,)).fetchone()[0],before)
            self.assertIsNone(conditions.snapshot(c,self.key,m,now-1)['values'].get('ground_dew'))
            self.assertFalse(news_intel.snapshot(c,self.key,m,now-1)['reports'])
            self.assertTrue(news_intel.snapshot(c,self.key,m,now)['reports'])
            self.assertGreaterEqual(len(condition_ledger._last(c,self.key,0,8)),2)
        rss_live.configure(dict(id='cricinfo',enabled=False,interval=60,ai=False))
        with core.db() as c:self.assertFalse(news_intel.snapshot(c,self.key,m,now)['reports'])
    def test_failed_response_never_resends_same_headline(self):
        self.ingest('cricinfo','Mumbai vs Delhi at Harbour Oval. Dew was observed on the ground.')
        self.clock.return_value+=61
        def failed(*args,**kw):
            kw['authorize']()
            return g._result('transport')
        with patch.object(g,'extract',side_effect=failed) as fake:
            self.assertEqual(nw.run()['saved'],0)
            self.assertEqual(nw.run()['saved'],0)
            self.assertEqual(fake.call_count,1)
            self.assertFalse(nw.report()['queue'])
    def test_no_ambiguous_news_or_late_submission(self):
        text='Mumbai vs Delhi at Harbour Oval. Dew is expected tomorrow.'
        self.assertFalse(nw._eligible(dict(category='Weather',claim='dew',kind='forecast',certainty='uncertain',polarity='affirmative')))
        self.assertFalse(nw._eligible(dict(category='Weather',claim='dew',kind='report',certainty='stated',polarity='negative')))
        self.assertFalse(nw._eligible(dict(category='Expert',claim='unknown',kind='opinion',certainty='uncertain',polarity='affirmative',attribution='Speaker')))
        self.assertFalse(rss_live._matches(self.meta,dict(title=text,published=self.at)))
        self.assertNotEqual(nw._fingerprint(dict(meta=self.meta,title=text,key=self.key)),
                            nw._fingerprint(dict(meta=self.meta,title=text.replace('expected','not expected'),key=self.key)))
        self.clock.return_value+=100
        self.assertFalse(nw.report()['matches'])
        self.assertEqual(nw.run()['saved'],0)
