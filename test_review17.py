"""Execute the installed review route with historical and deliberately damaged inputs."""
import unittest,time,copy
from unittest.mock import patch
import review17 as rv,world,test_sessions04

class Reviews(unittest.TestCase):
    def test_replay_seal_and_stable_numeric_result(self):
        a=rv.replay(None,'early')
        b=rv.replay(None,'early')
        self.assertEqual(a['calculation_sha256'],b['calculation_sha256'])
        self.assertEqual(a.pop('seal'),rv.digest(a))
        self.assertFalse(a['independent'])
        self.assertEqual(a['published'],None)
        self.assertEqual(a['state']['legal'],7)
        self.assertEqual(len(a['proof']['engines']),5)
        self.assertAlmostEqual(sum(r['weight'] for r in a['proof']['engines']),1)
        self.assertTrue({'current','current_total','ball','next','innings','2','3','5','6','10','12','15'}<=a['rows'].keys())
        self.assertEqual(len(a['slots']),11)
        for i,line in enumerate(a['summary'],1):
            self.assertTrue(line.endswith('[E%d]'%i))
            self.assertIn('E%d'%i,a['evidence_refs'])
        self.assertEqual(a['outlook']['possible'],[])
        self.assertEqual(a['experiment']['hold'],'Prior to research cutoff')
        self.assertLessEqual(len(' '.join(a['summary']).split()),85)
        self.assertIn('simulation',a['checkpoints']['6'])
        self.assertEqual(a['checkpoints']['20']['value'],a['rows']['innings']['value'])

    def test_late_observed_and_unavailable(self):
        d=rv.replay(None,'late')
        self.assertEqual(d['state']['remaining'],49)
        for k in ['10','12','15']:self.assertNotIn(k,d['rows'])
        self.assertEqual(d['checkpoints']['10'],dict(kind='actual',value=63))
        self.assertEqual(d['checkpoints']['12']['anchor'],'current')
        self.assertIn('5',d['rows'])
        self.assertFalse(d['proof']['selected']['wicket']<=0)

    def test_broken_arithmetic_and_missing_engine(self):
        m=world.replay('1535465',1); m['indexed']=True
        balls=m.pop('balls')[:10];trace={}
        (p,e),probe=rv.run(m,balls,False,trace)
        for action in ('missing','weight','arithmetic','joint','state'):
            x=copy.deepcopy(p); y=copy.deepcopy(e)
            if action=='missing':x['engines']=x['engines'][:-1]
            if action=='weight':x['engines'][0]['weight']+=.03
            if action=='arithmetic':y['horizons']['5']['value']+=.01
            if action=='joint':x['probs']['wicket']+=.02
            if action=='state':x['clock']['legal']+=1
            with self.subTest(action=action),self.assertRaises(ValueError):rv.build(m,balls,x,y,trace,probe)
        with self.assertRaises(ValueError):rv.build(m,balls,p,e,trace,probe,live=True)

    def test_untrusted_and_stale_packet(self):
        x=rv.replay(None,'early');x.pop('seal');x.pop('replay')
        x.update(expires=time.time()+30,scope='Live single-source research')
        x['seal']=rv.digest(x)
        key=x['state']['id'];fid=x['state']['fixture'];now=time.time()
        s=dict(review_packet=rv.packed(x),state_id=key,forecast=dict(review_id=x['forecast_id'],
            review_status=x['review_status'],wicket=x['proof']['selected']['wicket']))
        with patch('language17.explain',return_value={}) as talk:
            self.assertEqual(rv.deliver(s,now,now,fid,key)['published'],now)
            self.assertEqual(rv.deliver(s,now,now+91,fid,key)['review_status'],'BLOCKED')
            self.assertEqual(rv.deliver(s,now,now,fid,key+'1')['review_status'],'BLOCKED')
            self.assertEqual(rv.deliver(s,now,now,'unknown',key)['review_status'],'BLOCKED')
            x['summary'][0]='unsupported';s['review_packet']=rv.packed(x)
            self.assertEqual(rv.deliver(s,now,now,fid,key)['review_status'],'BLOCKED')
            talk.assert_called_once()

    def test_chase_stopping_rule(self):
        p=dict(clock={'score':220},expanded=dict(horizons={'innings':dict(value=245,status='Enabled'),
                'chase':dict(value=.51,status='Enabled'),'current':dict(value=3,status='Enabled')}))
        e=dict(horizons={'5':dict(value=27.3,status='Enabled')})
        trace=dict(mix={'innings':True,'5':True,'current':True,'chase':True})
        rv.guard_chase({'target':242},p,e,{'banked':4},trace)
        self.assertEqual(e['horizons']['5']['status'],'Withheld')
        self.assertEqual(p['expanded']['horizons']['innings']['status'],'Withheld')
        self.assertEqual(trace['mix'],{'current':True,'chase':True})

    def test_home_is_lightweight_and_private(self):
        t=test_sessions04.Sessions('test_cookie_lifetime_web_and_logout')
        self.addCleanup(t.doCleanups);t.setUp()
        t.call({'op':'home'},status=401,web=True)
        with patch('core.action',side_effect=AssertionError('Do not prefetch a replay')):
            d=t.call({'op':'home'},t.owner,web=True)
            self.assertEqual(set(d),{'owner','panel','account','tier'})
            self.assertEqual(d['panel'],'Home')
            self.assertIn('HttpOnly',t.headers['Set-Cookie'])
            self.assertFalse(t.call({'op':'home'},t.viewer,web=True)['owner'])
