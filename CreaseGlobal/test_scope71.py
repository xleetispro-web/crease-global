"""Offline isolation and regression tests for two independent viewer grants."""
import contextlib,sqlite3,time,unittest
from unittest.mock import patch
import accounts40,forecast34,guest44 as g,hosting44,members44,roanuz66 as r

class Projection(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:')
        self.addCleanup(self.c.close)
        r.init(self.c)
        t=self.t=time.time()
        host='viewer.example.invalid'
        self.scope=dict(end=t+3600,host=host,display=True,forecast=True,included=True)
        r.put(self.c,'scope',self.scope)
        self.legacy=dict(kind='public65',host=host,until=t-20)
        self.p=dict(primary=host,online=True,guests=True,maintenance=False,until=t+7200,
            domains={host:dict(viewer34=dict(connection62=self.legacy))},fixtures=False,scores=False,forecasts=False)
        self.card=dict(id='812345678987654',source66='Roanuz',forecast=dict(expires=t+60),freshUntil=t+72,
            outlook69=dict(team='Test team',reach=.3))
        ctx=patch.object(g,'_reader',side_effect=lambda:contextlib.nullcontext(self.c))
        ctx.start();self.addCleanup(ctx.stop)
    def project(self):
        return g.filter_forecasts71(self.p,dict(match=self.card),self.t)['match']
    def test_expiry_is_not_global(self):
        self.assertIn('forecast',self.project())
        other=dict(self.card,id='71001',source66='Sportmonks')
        out=dict(sections={'Live':dict(items=[self.card,other])})
        x,y=g.filter_forecasts71(self.p,out,self.t)['sections']['Live']['items']
        self.assertIn('outlook69',x)
        self.assertNotIn('outlook69',y)
        self.assertNotIn('forecast',y)
        self.assertIn('forecast',other)
        self.assertFalse(self.p['forecasts'])
    def test_revocation_and_no_cross_grant(self):
        self.legacy.update(until=self.t+500)
        self.p.update(fixtures=True,scores=True,forecasts=True)
        for ch in (dict(forecast=False),dict(display=False),dict(included=False),dict(paused=True),
                   dict(blocked=True),dict(host='other.invalid'),dict(keep=self.t-1),dict(end=self.t)):
            with self.subTest(ch=ch):
                r.put(self.c,'scope',dict(self.scope,**ch))
                self.assertNotIn('forecast',self.project())
                self.assertNotIn('outlook69',self.project())
                self.assertIn('forecast',self.card)
        r.put(self.c,'scope',self.scope)
        self.card['id']='1234'
        self.assertNotIn('forecast',self.project())
    def test_owner_and_host_controls(self):
        for k,v in [('online',False),('guests',False),('maintenance',True),('until',self.t)]:
            p=dict(self.p);p[k]=v
            self.assertFalse(g.roanuz_public71(self.c,p,self.t))
        self.legacy.update(kind='liveModel')
        self.assertNotIn('forecast',self.project())
        self.assertTrue(g.roanuz_public71(self.c,self.p,self.t,member=True))
        self.legacy.update(kind='public65',host='other.invalid')
        self.assertNotIn('forecast',self.project())
    def test_member_with_expired_other_source(self):
        q=dict(action='matchCentre',fixture=int(self.card['id']))
        with patch.object(hosting44,'read',return_value=dict(policy=self.p)),patch.object(g,'read',return_value=dict(match=self.card)),patch.object(accounts40,'access',return_value=dict(allowed=False)):
            y=members44.answer(self.c,{},q,self.p)
            self.assertTrue(y['access']['public65'])
            self.assertIn('forecast',y['match'])
            self.legacy.update(kind='liveModel')
            y=members44.answer(self.c,{},q,self.p)
            self.assertNotIn('forecast',y['match'])
            self.assertNotIn('outlook69',y['match'])
            self.assertNotIn('public65',y['access'])
    def test_chase_explanation(self):
        s=dict(id='check',innings=2,batting='B',score=4,wickets=0,legal=1,remaining=119,current=4,unit=6,target=180,teams=['A','B'],format='T20')
        q=dict(state=s,rows={},generated_at=1,published=1,expires=66,joint={'wicket':.03})
        for msg in ('Large model disagreement','Private diagnostic'):
            q['rows']['chase']=dict(status='Withheld',reason=msg)
            out=forecast34.targets(q,1)
            self.assertNotIn('win',out)
            self.assertEqual('disagree' in out['reasons']['win'],msg=='Large model disagreement')
            self.assertNotIn('Private',out['reasons']['win'])
        q['rows']['chase']=dict(status='Enabled',value=.6)
        self.assertEqual(forecast34.targets(q,1)['win'],dict(chaser='B',reach=.6))
