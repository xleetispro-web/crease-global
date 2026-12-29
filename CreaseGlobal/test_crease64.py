"""Offline role and publication invariants. No provider calls or outcome credit."""
import json
import unittest
from unittest.mock import patch
import crease64, gateway52, insight61, major_match, match60, player54
from test_major_match import NOW,fixture

class Next(unittest.TestCase):
    def setUp(self):
        d=fixture()
        d['balls'][-1].update(batsman_one_on_creeze_id=100,batsman_two_on_creeze_id=101)
        d['lineup'].append(dict(id=101,fullname='B Player',lineup=dict(team_id=1,fixture_id=321)))
        f=major_match.normalize(d,NOW)
        for p in f['lineup']:p['substitute']=False
        self.f=f
    def card(self,f):
        return gateway52.decorate({},f).get('crease64')
    def test_odd(self):
        f=self.f
        v=self.card(f)
        self.assertEqual((v['striker'],v['non_striker'],v['bowler']),('B Player','A Player','Z Player'))
        self.assertNotIn('player_id',json.dumps(v))
        self.assertEqual(v['attempt'],3)
        self.assertEqual(v['legal'],2)
        self.assertEqual(v,self.card(f))
    def next(self,n,r=0,**flags):
        f=self.f
        ball=dict(f['events'][-1],runs=r,bat=r,**flags)
        a=[dict(f['events'][-1],bat=0,runs=0)]*(n-int(ball['legal']))+[ball]
        return dict(f,events=a,legal=n,periods=[dict(f['periods'][0],runs=r,wickets=int(ball['wicket']),overs=n//6+n%6/10)])
    def test_end_and_change(self):
        for runs,striker in ((1,'A Player'),(0,'B Player')):
            v=self.card(self.next(6,runs))
            self.assertIsNone(v['bowler'])
            self.assertEqual(v['striker'],striker)
        f=self.next(7)
        f['events'][-1]['bowler']='New bowler'
        f['last_roles'][-1]=201
        self.assertEqual(self.card(f)['bowler'],'New bowler')
    def test_extras(self):
        for extra,runs,who in (({'wide':1},1,'A Player'),({'wide':2},2,'B Player'),({'noball':1},2,'B Player')):
            v=self.card(self.next(4,runs,legal=False,**extra))
            self.assertEqual(v['striker'],who)
            self.assertEqual(v['legal'],4)
        self.assertIsNone(self.card(self.next(4,2,legal=False,noball=2))['striker'])
    def test_wicket(self):
        for name in ('A Player','B Player'):
            v=self.card(self.next(5,0,wicket=True,player_out=name))
            self.assertIsNone(v['striker'])
            self.assertIsNone(v['non_striker'])
        self.assertEqual(self.card(self.next(6,1))['striker'],'A Player')
    def test_withdraw(self):
        for k in ('revised','gaps','changed','super_over','rpc_target'):
            self.assertIsNone(self.card(dict(self.f,**{k:True})))
        self.assertIsNone(self.card(dict(self.f,consistent=False)))
        self.assertIsNone(self.card(dict(self.f,status='Completed')))
        self.assertIsNone(self.card(dict(self.f,periods=[dict(self.f['periods'][0],runs=55)])))
        self.f['lineup'][-1]['substitute']=True
        self.assertIsNone(self.card(self.f))
    def test_context_change(self):
        f=self.next(65)
        v=self.card(f)
        self.assertEqual(v['remaining'],55)
        card=dict(f,crease64=v,revision52='v',forecast={'id':'first'})
        original=insight61.bind(card,'play')
        self.assertEqual(original,insight61.bind(dict(card,received=NOW+1),'play'))
        for change in [dict(innings=2),dict(revision52='new'),dict(periods=[]),dict(forecast={'id':'second'}),
                        dict(equation={'target':123}),dict(crease64=dict(v,striker='Other')),dict(crease64=dict(v,bowler='Next'))]:
            self.assertNotEqual(original,insight61.bind(dict(card,**change),'play'))
        self.assertEqual(self.card(dict(f,format='Test'))['remaining'],None)
    def test_display_link_safety(self):
        row=dict(player='Thomas Other',team='A',player_id=200,substitute=False)
        f=dict(teams=['A','B'],lineup=[row],format='T20',gender='female',league='Example')
        g=['2026-01-02','2026-01-02','T20','female','Domestic','Example','','','','','2026-01-03']
        tags={'thomas other':{'a'}}
        rows=[('1','A','B',[]),('2','A','B',[])]
        def links():return crease64.aliases(None,f,{},f['teams'],'2026-02-02')
        with patch.object(crease64,'roster_index',return_value=tags),patch.object(player54,'directory',return_value=({},dict.fromkeys(['1','2'],g),{'a':'T Other','b':'T Other'})),patch.object(player54,'read_person',return_value=rows):
            self.assertEqual(links(),{'200':'a'})
            tags['thomas other'].add('b')
            self.assertFalse(links())
            tags['thomas other'].remove('b')
            for key in (2,3,5,10):
                old=g[key];g[key]='2099-01-01'
                self.assertFalse(links())
                g[key]=old
            self.assertFalse(crease64.aliases(None,f,{},f['teams'],'2026-02-02',{'200'}))
            rows.pop()
            self.assertFalse(links())
    def test_other_revision_drops_comparison(self):
        f=self.f
        v=self.card(f)
        d=crease64.project(dict(crease64=v,revision52='other'),{}, {('B Player','Z Player'):{'label':'Balanced'}})
        self.assertNotIn('duel64',d)
        self.assertNotIn('forecast',d)

class Serving(unittest.TestCase):
    def test_licensed_projection_without_supplier_archive(self):
        import test_view34,core,members44,accounts40,forecast34,connections62,hosting44
        base=test_view34.Guest()
        self.addCleanup(base.doCleanups)
        base.setUp()
        base.store()
        # Exactly one numerical publication. No provider call on either projection.
        p=dict(base.p,history=False,primary='example.invalid',domains={'example.invalid':{}})
        q=dict(action='matchCentre',fixture=111)
        with core.db() as c,patch.object(connections62,'ticket',return_value={'connection62':{'kind':'liveModel'}}),patch.object(hosting44,'read',return_value={'policy':p}),patch.object(connections62,'effective',side_effect=lambda x,*a,**kw:x):
            with patch.object(accounts40,'access',side_effect=lambda *a:{'allowed':False}):
                held=members44.answer(c,{},q,p)['match']
                self.assertTrue(held['locked'])
                self.assertNotIn('forecast',held)
            with patch.object(accounts40,'access',side_effect=lambda *a:{'allowed':True}):
                good=members44.answer(c,{},q,p)['match']
                self.assertEqual(good['forecast']['reference52'],good['revision52'])
                self.assertEqual(good['forecast']['id'],members44.answer(c,{},q,p)['match']['forecast']['id'])
                self.assertIsNone(members44.answer(c,{},q,dict(p,forecasts=False)))
