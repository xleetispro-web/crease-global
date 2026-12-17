import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import quality_players as q,major_research as research,major_match as mm
class Evidence(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.f=dict(id=9,gender='male',xi_confirmed=True,team_ids=[5,7],teams=['A','B'],batting_team='A',
            date='2026-01-03',lineup=[dict(team='A' if i<=11 else 'B',player_id=i,player='P'+str(i),substitute=False) for i in range(1,23)],
            events=[dict(batter='P1',bowler='P12')],last_roles=[1,2,12])
    def prior(self,d,pid=1,person='abcd1234',n=6):
        team=5 if pid<=11 else 7
        return dict(fixture=d*100+pid,rows=[[q.key('male',pid),q.side('male',team,'A' if team==5 else 'B','P'+str(pid)),person,str(d),'2026-01-0'+str(d),n]])
    def test_two_prior_dates(self):
        q.save([self.prior(1),self.prior(3)],self.root)
        self.assertFalse(q.lookup(self.f,self.root))
        q.save([self.prior(2)],self.root)
        self.assertEqual(len(q.lookup(self.f,self.root)),1)
        self.f['lineup'][0]['player']='P01'
        self.assertFalse(q.lookup(self.f,self.root))
    def test_revisions_duplicates_and_corruption(self):
        a,b=self.prior(1),self.prior(2)
        q.save([a,b],self.root)
        self.assertFalse(q.save([b],self.root))
        q.save([self.prior(2,person='bbbb2222')],self.root)
        self.assertFalse(q.lookup(self.f,self.root))
        (self.root/q.FILENAME).write_text('{}')
        with patch.object(q.core,'DATA',self.root):self.assertFalse(q.roster(self.f))
    def test_reverse_collision(self):
        q.save([self.prior(1),self.prior(2),self.prior(2,2)],self.root)
        self.assertFalse(q.lookup(self.f,self.root))
    def test_authoritative_roles(self):
        q.save([self.prior(d,i,'%08x'%i) for d in (1,2) for i in (1,2,12)],self.root)
        people=q.lookup(self.f,self.root)
        r=q.active(self.f,people)
        self.assertEqual((r['batter_id'],r['non_striker_id'],r['bowler_id']),('00000001','00000002','0000000c'))
        x=[dict(bowler_id='12345678')]
        self.assertIs(q.linked({},x,r),x)
        self.assertFalse(q.active(dict(self.f,last_roles=[2,1,12]),people))
        self.assertFalse(q.active(dict(self.f,batting_team='B'),people))
        self.assertNotIn('non_striker_id',q.active(dict(self.f,last_roles=[1,13,12]),people))
        self.assertFalse(q.active(dict(self.f,xi_confirmed=False),people))
    def test_scoring(self):
        for n,word in [(4,'Four'),(6,'Six')]:
            s=dict(id=8,name='1 No Ball + '+word,runs=n+1,four=n==4,six=n==6,bye=0,leg_bye=0,noball=1,noball_runs=1,is_wicket=False,ball=False)
            v=mm._score(dict(score_id=8,score=s))
            self.assertEqual((v['bat'],v['runs'],v['legal']),(n,n+1,False))
            with self.assertRaises(ValueError):mm._score(dict(score_id=8,score=dict(s,runs=n)))
            with self.assertRaises(ValueError):mm._score(dict(score_id=8,score=dict(s,six=False,four=False)))
    def test_view(self):
        v=dict(horizons={'current':{}},withheld={'innings':'review'},ball={})
        research._explain_windows(v,dict(clock={'legal':116},limit=120,unit=6,target=148))
        self.assertEqual(v['withheld']['innings'],'review')
        self.assertNotIn('current',v['withheld'])
        self.assertIn('Insufficient',v['withheld']['6'])
        self.assertIn('chase',v['withheld'])
