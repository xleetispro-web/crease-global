"""Temporary accounts and mocked network responses only."""
import json,time,unittest
from unittest.mock import patch
import core,context19 as credit,news_weather as nw,worker,queue22,gemini_live as g
import test_context19 as legacy,test_news_weather as forms

def activate(**kw):
    return forms.request('geminiQueue',**(dict(confirm=True,active=True,rpd=0,tpm=0)|kw))

class Scoped(unittest.TestCase):
    sign=legacy.Credits.sign
    send=legacy.Credits.send
    setup_request=legacy.Credits.setup_request
    limits=legacy.Credits.limits
    def setUp(self):
        legacy.Credits.setUp(self)
        self.limits(1)
        with core.db() as c:
            c.execute('insert into usage values(?,?,?,?)',(worker.day(),'rss.local',0,time.time()))
    def test_separate_and_rolling(self):
        self.setup_request(self.probe,400)
        old=nw._config()
        self.setup_request(activate(rpd=1))
        self.assertEqual(old['until'],nw._config()['until'])
        a=self.setup_request(self.probe)['setup']['ai']
        self.assertTrue(a['verified'])
        self.assertEqual((a['audit']['shared'],a['used']),(1,1))
        self.assertNotIn(forms.SECRET,json.dumps(a))
        with core.db() as c:
            self.assertEqual(c.execute('select count(*) from usage').fetchone()[0],2)
            self.assertEqual(json.loads(c.execute('select checked from gemini_probe22').fetchone()[0])['claim'],'dry')
            with self.assertRaises(ValueError):credit.gate(c,nw._config(),time.time()+70)
        self.setup_request(activate(active=False))
        self.assertEqual(nw.report()['ai']['audit']['shared'],1)
        self.conn.request.assert_called_once()

    def test_stops_and_scope(self):
        self.setup_request(activate(tpm=True),400)
        self.setup_request(activate(tpm=100))
        self.setup_request(self.probe,400)
        self.setup_request(activate())
        self.limits(0)
        self.setup_request(self.probe,400)
        self.limits(1)
        with core.db() as c:
            now=time.time()
            with self.assertRaises(ValueError):credit.charge(c,nw._config(),'extract',now)
            c.rollback()
            c.execute('update live_controls set paused=1')
            with self.assertRaises(ValueError):credit.gate(c,nw._config(),now)
            c.rollback()
            self.assertTrue(queue22.plan(c,nw._config(),now,{'gemini':{'remaining':.999}})['reason'])
        self.dns.assert_not_called()

    def test_429_backoff(self):
        self.setup_request(activate())
        with core.db() as c:
            now=time.time()
            uid=c.execute("insert into nw_attempts(account,kind,started,code) values('a','probe',?,'quota')",(now,)).lastrowid
            credit.remember_http(c,uid,dict(http_detail=dict(status=429,reason='RPD',retry=90000)),now)
            self.assertGreaterEqual(credit.cooldown(c),now+90000)
        self.setup_request(self.probe,400)
        self.conn.request.assert_not_called()

class Inbox(unittest.TestCase):
    setUp=forms.Joint.setUp
    send=forms.Joint.send
    raw=forms.Joint.raw
    ingest=forms.Joint.ingest
    def test_real_queue_path_with_mocked_provider(self):
        nw.control(forms.save(secret='',free=False,prepaid=True),{})
        self.clock.return_value+=61
        nw.control(activate(),{})
        self.ingest('cricinfo','Mumbai vs Delhi at Harbour Oval. Dew was observed on the ground.')
        self.assertEqual(nw.run()['saved'],0)
        self.assertEqual(nw.report()['ai']['audit']['queue']['queued'],1)
        with patch('rss_live.snippets',return_value=[]):
            nw.run()
            self.assertEqual(nw.report()['ai']['audit']['queue']['queued'],0)
        def respond(cfg,key,s,authorize):
            authorize()
            return g._result('ok',[],100,70)
        with patch.object(credit,'transport',side_effect=respond) as request:
            nw.control(forms.request('geminiTest',confirm=True),{})
            self.clock.return_value+=61
            self.send(0)
            self.assertEqual(nw.run()['saved'],1)
            self.clock.return_value+=61
            self.assertEqual(nw.run()['saved'],0)
            self.assertEqual(request.call_count,2)
        with core.db() as c:
            self.assertEqual(c.execute('select count(*) from gemini_pending22').fetchone()[0],0)
            self.assertEqual(c.execute('select count(*) from nw_dispatch').fetchone()[0],1)
