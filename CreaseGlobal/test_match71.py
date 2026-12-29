"""Offline unit checks. No publisher accounts or provider network."""
import sqlite3,time,unittest
from unittest.mock import patch
import match71 as m,roanuz66 as r,rz_match69 as mx

class Demo(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:');r.init(self.c)
        self.addCleanup(self.c.close)
        self.now=t=time.time()
        self.match=dict(status='Upcoming',mid='test',ids=['indw','rsaw'],teams=['India Women','South Africa Women'],
            format='T20',gender='female',ground=m.VENUE,people={'a':dict(name='A'),'b':dict(name='B')},
            squad=[['a'],['b']],periods=[],xi=[],tour=m.SERIES,start=1798560000)
    def test_names(self):
        x=self.match
        self.assertEqual(m.outcome_inputs(x,dict(team=x['teams'][1]))['team'],'South Africa')
        self.assertEqual(m.restore(x,dict(chaser='India')),dict(chaser='India Women'))
        for v in (dict(gender='male'),dict(ids=x['ids'][::-1]),dict(teams=['India A','South Africa Women'])):
            self.assertFalse(m.canonical(dict(x,**v)))
    def test_news_scope(self):
        self.assertTrue(m.news(self.match,1798556500))
        self.assertFalse(m.news(self.match,1793000000))
        self.assertFalse(m.news(dict(self.match,tour='other'),1798556500))
    def test_restore_squad(self):
        v=self.match;c=self.c;t=self.now
        m.remember(c,v,t,t+650)
        x=dict(v,squad=[[],[]],people={'a':dict(name='A')})
        self.assertEqual(m.roster(c,x,t)['squad'],v['squad'])
        self.assertEqual(m.roster(c,x,t+651)['squad'],x['squad'])
        self.assertEqual(m.roster(c,dict(x,ids=['x','y']),t)['squad'],x['squad'])
    def test_profile_lease(self):
        v=self.match;t=self.now
        ctx=dict(profile=dict(until=t-1,forms={'a':{'10':dict(n=4)}}),icc={'a':[dict(rank=1,role='bowler',fmt='T20I',at=t-2,until=t-1)]})
        a=mx.public_card(v,{},ctx,t)['players'][0]
        self.assertIsNone(a['form71']);self.assertFalse(a['icc71'])
    def test_account(self):
        c=self.c;t=self.now;x=dict(self.match,current='a',status='Live',periods=[dict(done=False)])
        balls=[dict(entry=t-1,wicket=False)]
        def issue(p):m.account(c,x,dict(a=balls),t,{},'rev',p,None)
        with patch.object(r,'bound',return_value=t+300):
            issue(dict(wicket=.2));issue(dict(wicket=.8))
            balls.append(dict(entry=t+4,wicket=True))
            issue(None)
            v=r.get(c,'coverage71:test')
            self.assertEqual((v['n'],v['issued'],v['descriptive'],v['unverified']),(1,1,.64,1))
            balls[1]['entry']=t
            issue(None)
            self.assertEqual(r.get(c,'coverage71:test')['n'],0)
            balls[0]['wicket']=True
            issue(None)
            self.assertEqual(r.get(c,'coverage71:test')['withdrawn'],1)
    def test_redaction(self):
        x={};t=self.now
        r.put(self.c,'receipt',dict(training='Waiting',at=t,path='not-public',fits71=[
            dict(added=5,expires=t+4,group='T20/female',secret='not-public')]),t+50)
        m.performance(self.c,self.match,x,t)
        self.assertEqual(x['lab71']['fits'][0]['added'],5)
        self.assertNotIn('not-public',str(x))
