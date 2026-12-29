"""Guest projections and the zero-credit public path. No live requests."""
import time,unittest
from unittest.mock import patch
import accounts40,activation,beta23,connections62 as cx,core,guest44,hosting44 as h
import test_view34,test_connections62,test_members44

class Audience(unittest.TestCase):
    def test_distinct_authority(self):
        case=test_connections62.Projection()
        self.addCleanup(case.doCleanups)
        case.setUp()
        d=cx.describe(case.db)
        q=dict(host=d['host'],scope=d['scope'],customer=d['customer'],kind='public65',attest=True)
        for changes in ({},{'derived64':True},{'everyone65':1},{'everyone65':False},
                        {'reference':'test','end':'2030-01-01T10:00'},{'everyone65':True,'attest':False}):
            with self.assertRaises(activation.Problem):
                cx.apply(case.g,dict(q,**changes),case.db)
        cx.apply(case.g,dict(q,everyone65=True),case.db)
        p=h.read()['policy']
        live=cx.effective(p,case.db)
        self.assertTrue(cx.public_forecasts(live))
        self.assertFalse(live['history'])
        self.assertFalse(cx.public_forecasts(cx.effective(p,case.db,d['reviewEnd']+2)))
        case.cfg['pin']='other'
        self.assertFalse(cx.public_forecasts(cx.effective(p,case.db)))

    def test_shared_projection_isolated_from_members(self):
        b=test_view34.Guest()
        self.addCleanup(b.doCleanups)
        b.setUp();b.store()
        p=dict(b.p,primary='example.invalid',history=False,domains={'example.invalid':{}})
        grant=dict(kind='liveModel',host=p['primary'],until=time.time()+80)
        with patch.object(cx,'ticket',return_value={'connection62':grant}),patch.object(cx,'effective',side_effect=lambda p,*a,**kw:p):
            self.assertTrue(b.show(**p)['match']['locked'])
            grant['kind']='public65'
            first=b.show(**p)['match']
            self.assertEqual(first['revision52'],first['forecast']['reference52'])
            for _ in range(20):
                m=b.show(**p)['match']
                self.assertEqual(first['forecast']['id'],m['forecast']['id'])
                self.assertNotIn('locked',m)
                self.assertNotIn('access',m)
            grant['kind']='liveModel'
            self.assertNotIn('forecast',b.show(**p)['match'])
            grant.update(kind='public65',until=time.time()-2)
            self.assertNotIn('forecast',b.show(**p)['match'])

    def test_account_unlock_never_depends_on_private_invites(self):
        b=test_members44.Cohort()
        self.addCleanup(b.doCleanups)
        b.setUp()
        h.manage(b.g,dict(action='close',confirm=True))
        p=h.manage(b.g,dict(b.q,fixtures=True,scores=True,forecasts=True,rights=True,reference='isolated test'))['policy']
        h.attach(b.g,p)
        b.opts['scope']=p['domains'][b.host]['viewer34']['digest']
        b.instant()
        self.assertTrue(b.call(b.signup)['signedIn'])
        def get():return b.call(dict(action='matchCentre',fixture=111),path='/api/matches')
        unlock={'op':'unlock40','fixture':111}
        grant=dict(kind='liveModel',host=b.host,until=time.time()+120)
        card=dict(id='111',status='Live',freshUntil=time.time()+50,revision52='abc',forecast=dict(reference52='abc',expires=time.time()+50))
        with core.db() as c:self.assertFalse(beta23.policy(c)['live'])
        with patch.object(cx,'ticket',return_value={'connection62':grant}),patch.object(cx,'effective',side_effect=lambda p,*a,**kw:p),patch.object(guest44,'read',return_value={'match':card}):
            self.assertTrue(get()['match']['locked'])
            card['forecast']['reference52']='changed'
            b.call(unlock,400)
            self.assertEqual(get()['access']['remaining'],3)
            card['forecast']['reference52']='abc'
            grant['kind']='public65'
            self.assertTrue(get()['access']['public65'])
            self.assertIn('forecast',get()['match'])
            b.call(unlock)
            self.assertEqual(get()['access']['remaining'],3)
            grant['kind']='liveModel'
            b.call(dict(unlock,everyone65=True),400)
            b.call(unlock);b.call(unlock)
            self.assertEqual(get()['access']['remaining'],2)
            self.assertIn('forecast',get()['match'])
            b.call({'op':'users40'},403)
            b.call(status=403,path='/admin')
