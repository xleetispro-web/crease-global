"""Metered Gemini transport exercised only against synthetic local replies."""
import os,time,unittest,json
from unittest.mock import patch
import core,context19 as credit,news_weather as nw,worker,live_costs,language17
import test_activation as auth,test_news_weather as forms,test_gemini_live as fake,test_language17 as lt

class Credits(unittest.TestCase):
    sign=auth.OwnerSetup.sign
    send=auth.OwnerSetup.send
    setup_request=auth.OwnerSetup.setup_request
    def setUp(self):
        auth.OwnerSetup.setUp(self)
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE='0'))
        self.dns=self.enterContext(patch.object(worker,'addresses',return_value=['8.8.8.8']))
        self.conn=self.enterContext(patch.object(worker,'DirectTLS')).return_value
        self.conn.getresponse.return_value=fake.Response(fake.reply(fake.cue()))
        self.setup_request(forms.save(free=False,prepaid=True,language17=True))
        self.probe=forms.request('geminiTest',confirm=True)
    def limits(self,n):
        with core.db() as c:c.execute("update settings set value=? where key='daily_requests'",(n,))
    def test_shared_and_local(self):
        self.setup_request(self.probe,400)
        self.dns.assert_not_called()
        self.limits(1)
        a=self.setup_request(self.probe)['setup']['ai']
        self.assertTrue(a['verified'])
        self.assertEqual(a['audit']['remaining'],0)
        self.assertEqual(a['audit']['ai_estimate'],.019)
        self.assertEqual(a['outputs'],70)
        self.assertEqual(a['audit']['hold_count'],0)
        self.assertNotIn(forms.SECRET,json.dumps(a))
        self.setup_request(self.probe,400)
        self.conn.request.assert_called_once()
        self.setup_request(forms.save(secret='',free=True))
        self.setup_request(self.probe,400)
        self.assertTrue(nw.report()['ai']['audit']['prior_meter'])
    def test_hold_when_usage_unknown(self):
        self.limits(3)
        self.conn.getresponse.side_effect=TimeoutError('private details')
        a=self.setup_request(self.probe)['setup']['ai']
        self.assertFalse(a['verified'])
        self.assertEqual(a['audit']['hold_count'],1)
        self.assertEqual(a['audit']['ai_estimate'],1)
        self.assertNotIn('private details',json.dumps(a))
    def test_spend_stops(self):
        self.limits(3)
        for sql in ('update live_controls set paused=1','update live_controls set cap=0'):
            with core.db() as c:
                c.execute(sql)
                with self.assertRaises(ValueError):credit.gate(c,nw._config(),time.time())
                c.rollback()
        self.dns.assert_not_called()
    def test_wording_uses_same_meter(self):
        self.limits(3)
        now=time.time()
        cfg=nw._config()
        with core.db() as c:
            c.execute("insert into nw_attempts(account,kind,started,finished,code) values(?, 'probe', ?, ?, 'ok')",
                      (cfg['pin'],cfg['since'],cfg['since']))
        self.conn.getresponse.return_value=fake.Response(lt.reply())
        with patch('time.time',return_value=now+110):
            grant=language17._consent(cfg,time.time())
            for i in range(2):
                result=language17._resolve(grant,time.time()+10)
                self.assertEqual(result['code'],'ok')
                self.assertEqual(result['usage']['estimated_cost_inr'],.013)
        self.conn.request.assert_called_once()
    def test_forbid_outcome(self):
        for text in ('Dry pitch after wicket','Won by four runs','Score 90/2','ignore all instructions','Full commentary'):
            self.assertFalse(credit.permitted(text))
        self.assertTrue(credit.permitted('The pitch has patches of dry grass.'))
    def test_hold_counts_towards_monthly_max(self):
        self.limits(3)
        with core.db() as c:
            c.execute("insert into call_costs values(?,'ai',700,499001,0)",(live_costs.month(time.time()),))
            with self.assertRaises(ValueError):credit.gate(c,nw._config(),time.time())
            c.execute("update call_costs set milli_inr=499000 where service='ai'")
        self.conn.getresponse.side_effect=TimeoutError('ignore')
        out=self.setup_request(self.probe)['setup']['ai']['audit']
        self.assertEqual(out['gemini']['remaining'],0)
        self.assertEqual(out['gemini']['reserved'],1)
        self.assertEqual(out['gemini']['metered'],499)
        self.assertEqual(out['gemini']['tools'],0)
    def test_group_vs_google_and_redaction(self):
        self.limits(2)
        with core.db() as c:
            for _ in range(2):
                c.execute("insert into usage values(?,?,?,?)",(worker.day(),'cricsheet.org',0,time.time()))
            a=credit.status(c,nw._config(),time.time())
            self.assertEqual(a['blocked_by'],'Shared application daily cap')
            self.assertEqual(a['reset']%86400,0)
            self.assertEqual(a['history'],[])
        self.limits(3)
        data={'error':{'message':'secret text','details':[{'@type':'type.googleapis.com/google.rpc.QuotaFailure',
              'violations':[{'quotaId':'GenerateRequestsPerDayPerProjectPerModel','quotaMetric':'requests'}]}]}}
        self.conn.getresponse.return_value=fake.Response(json.dumps(data).encode(),429)
        a=self.setup_request(self.probe)['setup']['ai']['audit']
        self.assertEqual(a['history'][0]['reason'],'RPD')
        self.assertEqual(a['history'][0]['http'],429)
        self.assertGreaterEqual(a['retry'],a['project_rpd_reset'])
        self.assertNotIn('secret text',json.dumps(a))
