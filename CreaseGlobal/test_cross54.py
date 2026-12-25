"""Offline, synthetic edge cases. Never counts as real independent settlement."""
from datetime import datetime,timezone,timedelta
import sys,types,unittest
from unittest.mock import patch
import cross54, observed54, player54

class Counterpart(unittest.TestCase):
    def setUp(self):
        self.grants={'x':dict(kind='ICC',display=True,retain=True,reference='local synthetic',
                             until='2026-12-30T00:00Z',**{'from':'2025-01-01T00:00Z'})}
        self.r=dict(source='x',receipt='a'*64,type='ICC',scope='International',gender='female',
                    player='p',category='Bowling',rank=7,rating=600,format='T20',confirmed=True,
                    published='2026-02-15T01:00Z',seen='2026-02-15T01:10Z')
        self.asof=datetime(2026,3,1,tzinfo=timezone.utc)
    def status(self,*rows,fmt='T20',scope='Domestic'):
        return observed54.icc_context(rows,self.grants,'p',[fmt,'female',scope],self.asof,self.asof)
    def test_counterpart(self):
        for domestic,fmt,label in [('T20','T20','T20I'),('List A','ODI','ODI'),('First-class','Test','Test')]:
            row=dict(self.r,format=fmt)
            view=self.status(row,fmt=domestic)
            self.assertEqual(view['label'],f'ICC {label} ranking')
            self.assertTrue(view['counterpart'])
            self.assertEqual(view['categories'][1]['rank'],7)
            self.assertEqual(view['status'],'Ranked')
            self.assertEqual(view['weight'],0)
        for other in ('Hundred','T10'):
            self.assertEqual(self.status(self.r,fmt=other)['status'],'Not eligible')
        self.assertEqual(self.status(self.r,fmt='ODI')['status'],'Unavailable')
        self.assertEqual(self.status(dict(self.r,gender='male'))['status'],'Unavailable')
        self.assertFalse(self.status(self.r,scope='International')['counterpart'])
        self.assertEqual(self.status(dict(self.r,scope='Domestic'))['status'],'Unavailable')
    def test_history_conflict_and_expiry(self):
        self.assertEqual(self.status(self.r,dict(self.r,rank=6))['status'],'Conflicting')
        old=dict(self.r,published='2026-01-01T00:00Z',seen='2026-01-02T00:00Z',rank=10)
        self.assertEqual(self.status(old)['status'],'Stale')
        self.assertEqual(self.status(old,self.r)['categories'][1]['change'],3)
        self.assertEqual(self.status(dict(self.r,unranked=True,rank=None,rating=None))['status'],'Unranked')
        self.assertEqual(self.status(dict(self.r,eligible=False,rank=None,rating=None))['status'],'Not eligible')
        self.assertEqual(self.status(dict(self.r,rank=0))['status'],'Unavailable')
        self.assertEqual(self.status(dict(self.r,seen=self.asof.isoformat()))['status'],'Unavailable')
        self.grants['x']['until']=self.asof.isoformat()
        self.assertEqual(self.status(self.r)['status'],'Unavailable')

def game(t='2026-01-01',fmt='T20',gender='male',scope='Domestic',league='IPL',v='A'):
    return [t,t,fmt,gender,scope,league,'2026',v,'Ground','L',t,'IN']

def sample(g,peer='Bb',runs=8,n=6,key='opening'):
    return g,'X','Y',[[1,{}, {}, {peer+'|'+key:[n,runs,n,n,0,0,0,0,0]}]]

class Cross(unittest.TestCase):
    def test_directed_splits(self):
        items=[sample(game()),sample(game('2024-07-01',league='BBL',v='B')),
               sample(game('2023-02-21',scope='International',league='Other')),
               sample(game(gender='female')),sample(game(fmt='Test')),sample(game(fmt='Hundred')),
               sample(game(),peer='Ob'),sample(game(),peer='Bc')]
        v=cross54.build(items,[],'a','b',['T20','male','Domestic'],'2026-07-01','2025-07-01','2024-07-01',current='bbl')
        self.assertEqual([v[k]['attempts'] for k in ['overall','domestic','international','older','year12',
                                                    'year24','currentLeague']], [18,12,6,6,6,12,6])
        self.assertEqual((v['overall']['games'],v['overall']['grounds']),(3,2))
        self.assertEqual(v['edge']['label'],'Limited evidence')
        self.assertEqual(v['selected24']['games'],2)
        self.assertEqual(len(v['leagues']),3)
    def test_exact_league_aliases(self):
        self.assertTrue(cross54.league_matches('Big Bash League','BBL','T20','male','Domestic'))
        self.assertTrue(cross54.league_matches("Women's Premier League",'WPL','T20','female','Domestic'))
        for fmt,gender,scope in [('T20','female','Domestic'),('T20','male','International'),('ODI','male','Domestic')]:
            self.assertFalse(cross54.league_matches('Big Bash League','BBL',fmt,gender,scope))
        self.assertFalse(cross54.league_matches('Big Bash League','Big Bash','T20','male','Domestic'))
    def test_illegals_and_other_style(self):
        data=[game(),1,'middle',[4,6,3,2,1,1,1,3,4]]
        v=cross54.stats([data])
        self.assertEqual((v['dotRate'],v['boundaryRate'],v['sr']),(50,33.33,200))
        self.assertIsNone(cross54.stats([])['dotRate'])
        evidence=dict(style='pace',seen='2026-05-01')
        cases=[sample(game()),sample(game(),peer='Bc'),sample(game(),peer='Bd')]
        obj=cross54.other_style(cases,'b',None,{'b':['pace'],'c':['pace'],'d':['spin']},evidence)
        self.assertEqual((obj['attempts'],obj['bowlers']),(6,1))
        self.assertIsNone(cross54.other_style(cases,'b','middle',{'c':['pace']},evidence))
    def test_indicators_require_stable_comparison(self):
        bat=[sample(game(),'Bc',runs=10) for i in range(24)]
        bowl=[sample(game(),'Od',runs=10) for i in range(24)]
        for run,label in [(19,'Batter edge'),(4,'Bowler edge'),(10,'Balanced')]:
            direct=[sample(game(),runs=run+(i%2),n=6) for i in range(18)]
            if label=='Balanced':
                direct=[sample(game(),runs=run+(i%2),n=6) for i in range(120)]
                direct[0]=sample(game(),runs=run+1,n=6)
                direct[1:]=[sample(game(),runs=run,n=6) for i in range(119)]
            matches=list(cross54.events(direct,'B','b'))
            self.assertEqual(cross54.assess(matches,bat,bowl,'a','b',None)['label'],label)
            self.assertEqual(cross54.assess(matches,bat,[],'a','b',None)['label'],'Limited evidence')
            self.assertEqual(cross54.assess(matches[:2],bat,bowl,'a','b',None)['label'],'Limited evidence')
    def test_player_cannot_be_own_opponent(self):
        with patch.object(player54.open_results40,'permit',return_value=True),patch.object(player54,'revision',side_effect=AssertionError):
            self.assertIsNone(player54.answer(dict(action='profile54',player='a'*18,other='a'*18),{}))
    def test_rotation_innings_correction_withdrawal(self):
        import matrix53 as m, test_matrix53 as base
        fixture=base.Tests();fixture.setUp()
        f=fixture.f;roster=fixture.x
        packet=m.prepare(None,f,roster,base.MockBook(),display=True)
        frame={'matrixXi53':dict(roster=roster,fixture=f,identity=fixture.key)}
        def one(pair,flip=False):
            team,other=('B','A') if flip else ('A','B')
            state=dict(pair=pair,team=team,opponent=other,phase='early',reference={'group':'T20/male/Domestic'})
            return m.public(m.live(f,state,frame,roster[team]))
        a,z=roster['A'][:2];b,c=roster['B'][:2]
        with patch.dict(sys.modules,{'transfer53':types.SimpleNamespace(read_matrix=lambda key:packet)}):
            one0=one([a,z,b])['people54']
            self.assertEqual(one0['batter'],one([z,a,b])['people54']['partner'])
            self.assertNotEqual(one0['bowler'],one([a,z,c])['people54']['bowler'])
            self.assertEqual(one0['bowler'],one([b,c,a],True)['people54']['batter'])
            self.assertIsNone(one([None,z,b]))
            self.assertIsNone(one([a,z,None]))
            self.assertIsNone(one(['unknown',z,b]))
            self.assertEqual(one0,one([a,z,b])['people54'])
            packet['display']=False
            self.assertIsNone(one([a,z,b]))
