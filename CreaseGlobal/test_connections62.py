"""Isolated connection, capability projection, ticket expiry and format checks."""
import json,time,unittest
from unittest.mock import patch
import activation,core,connections62 as cx,insight61 as insight,hosting44 as host
import major_http,major_live,channels44,test_viewer_edge34,test_insight61

class Projection(unittest.TestCase):
    def setUp(self):
        test_viewer_edge34.Viewer.setUp(self)
        core.init()
        self.p=host.manage(self.g,self.q)['policy'];host.attach(self.g,self.p)
        self.now=int(time.time())
        self.db=self.enterContext(core.db())
        self.enterContext(patch.object(major_http,'pin',return_value='local'))
        self.enterContext(patch.object(major_http,'deadline',return_value=self.now+1000))
        self.enterContext(patch.object(channels44,'paused',return_value=False))
        self.cfg=dict(enabled=1,pin='local',until=self.now+500,last_ok=self.now)
        self.enterContext(patch.object(major_live,'_ctl',return_value=self.cfg))
    def setscope(self,k,**kwargs):
        from datetime import datetime
        import live_costs
        d=cx.describe(self.db)
        q=dict(host=d['host'],scope=d['scope'],customer=d['customer'],kind=k,attest=True,
               reference='offline reference',end=datetime.fromtimestamp(self.now+300,live_costs.IST).strftime('%Y-%m-%dT%H:%M'))
        cx.apply(self.g,q,self.db,**kwargs)
        return host.read()['policy']
    def test_free_site_uses_current_term(self):
        d=cx.describe(self.db)
        x=dict(host=d['host'],scope=d['scope'],customer=d['customer'],kind='live',attest=True)
        for bad in (dict(x,attest=False),dict(x,attest=1),dict(x,kind='complete'),dict(x,kind='liveModel'),dict(x,host='wrong')):
            with self.assertRaises(activation.Problem):cx.apply(self.g,bad,self.db)
        self.assertFalse(cx.describe(self.db)['supported']['scores'])
        cx.apply(self.g,x,self.db)
        d=cx.describe(self.db)
        self.assertEqual(d['supported'],cx.fields('live'))
        self.assertEqual(d['end'],min(d['reviewEnd'],self.cfg['until']))
        self.assertFalse(cx.effective(host.read()['policy'],self.db,d['end'])['scores'])
        self.assertFalse(cx.describe(self.db)['supported']['forecasts'])
        self.cfg['pin']='replaced'
        self.assertFalse(cx.describe(self.db)['supported']['scores'])
        self.cfg['pin']='local'
        cx.apply(self.g,dict(x,scope=d['scope'],kind='private'),self.db)
        self.assertFalse(cx.describe(self.db)['supported']['scores'])

    def test_separate_forecast_attestation(self):
        d=cx.describe(self.db)
        x=dict(host=d['host'],scope=d['scope'],customer=d['customer'],kind='liveModel',attest=True,derived64=True)
        for bad in (dict(x,attest=False),dict(x,derived64=False),dict(x,derived64=1),dict(x,kind='complete')):
            with self.assertRaises(activation.Problem):cx.apply(self.g,bad,self.db)
        cx.apply(self.g,x,self.db)
        d=cx.describe(self.db)
        self.assertEqual(d['supported'],cx.fields('liveModel'))
        self.assertFalse(d['supported']['history'])
        self.assertFalse(cx.effective(host.read()['policy'],self.db,d['end'])['forecasts'])

    def test_access(self):
        db=self.db
        self.assertFalse(cx.effective(self.p,db)['fixtures'])
        with patch.object(activation,'major_check20') as probe:
            self.assertIn('Connected',cx.validate('sportmonks',dict(remaining=2)))
            probe.assert_not_called()
        p=self.setscope('live')
        def check(want,now=None):
            got=cx.effective(host.read()['policy'],db,now)
            self.assertEqual({k:got[k] for k in cx.FIELDS},cx.fields(want))
        check('live')
        check('private',self.now+320)
        self.cfg['pin']='different'
        check('private')
        self.cfg['pin']='local'
        db.execute("insert into major_calls(resource,http,finished) values('livescores',401,?)",(time.time(),))
        check('private')
        with self.assertRaises(activation.Problem):self.setscope('complete')
        self.assertTrue(p['fixtures'])
        self.setscope('private')
        check('private')
    def test_valid_probe_before_first_collection(self):
        self.cfg.update(last_ok=None)
        with patch.object(activation,'major_check20',return_value=dict(http=403,count=None)):
            with self.assertRaises(activation.Problem):cx.validate('sportmonks',{})
        with patch.object(activation,'major_check20',return_value=dict(http=200,count=0,deliveries=0)) as probe,patch.object(major_live,'enabled',return_value=True):
            self.assertIn('Connected',cx.validate('sportmonks',{}))
            probe.assert_called_once()
            p=self.setscope('complete',probed=True)
        self.assertFalse(cx.effective(p,self.db)['scores'])
        self.cfg['last_ok']=self.now
        self.assertTrue(cx.effective(host.read()['policy'],self.db)['forecasts'])
        with patch.object(channels44,'paused',return_value=True):
            self.assertFalse(cx.effective(p,self.db)['scores'])
    def test_formats(self):
        for game,phase in [('T20','finish'),('ODI','middle'),('Test',None)]:
            f=dict(test_insight61.sample(self.now),format=game,gender='female',periods=[dict(overs='18.2')])
            self.assertEqual(insight.phase_inputs(f),phase)
            f['brief60']['cohort']=game+' / female / International'
            job=insight.packet(f,self.now)
            raw=json.loads(job['body'])['contents'][0]['parts'][0]['text']
            self.assertEqual(json.loads(raw)['context']['format'],game)
            self.assertNotIn('never exported',raw)
            with self.assertRaises(ValueError):insight.packet(dict(f,gender='male'),self.now)
