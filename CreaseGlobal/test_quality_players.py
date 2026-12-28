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
    def test_diagnostic_checks_every_role_not_just_the_last(self):
        f=dict(self.f,events=self.f['events']+[dict(batter='P2',bowler='P12')],role_ids54=[[1,12],[2,12]])
        verified={'1':['P1','aaaaaaa1',5],'12':['P12','aaaaaa12',7]}
        self.assertIn('1/2 linked pairs, 1 partial',q.prefix_evidence(f,{},verified))
        self.assertIn('2/2 linked pairs',q.prefix_evidence(f,{'P2':'aaaaaaa2'},verified))
        self.assertIn('1 conflicts',q.prefix_evidence(f,{'P1':'bbbbbbb1'},verified))
        self.assertNotIn('batter_id',f['events'][0])
        f['role_ids54'][0][0]=2
        self.assertIn('1 conflicts',q.prefix_evidence(f,{},verified))
        f['xi_confirmed']=False
        self.assertIn('Confirmed XI',q.prefix_evidence(f,{},verified))
        self.assertIn('missing',q.prefix_evidence(self.f,{},verified))
    def test_exact_id_typography_without_name_only_replacement(self):
        f=dict(self.f,events=[dict(batter='p 1',bowler='P-12')],role_ids54=[[1,12]])
        v={'1':['P1','aaaaaaa1',5],'12':['P12','aaaaaa12',7]}
        self.assertEqual(q.active(f,v),dict(batter_id='aaaaaaa1',bowler_id='aaaaaa12'))
        self.assertIn('1/1 linked',q.prefix_evidence(f,{},v))
        for pid,label in [(None,'missing provider IDs'),(True,'missing provider IDs'),(40,'outside confirmed XI'),(2,'side or spelling')]:
            trial=dict(f,role_ids54=[[pid,12]],last_roles=[pid,2,12])
            self.assertEqual(q.active(trial,v),{})
            self.assertIn(label,q.prefix_evidence(trial,{},v))
        self.assertFalse(q.active(dict(f,events=[dict(batter='P',bowler='P12')]),v))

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
    def test_established_transfer_exact_id_and_new_side(self):
        a,b,c=[self.prior(d) for d in (1,2,3)]
        for rec in (a,b):rec['rows'][0][1]=q.side('male',15,'Prior','P1')
        f=dict(self.f,date='2026-01-04')
        h={'a':a,'b':b,'c':c}
        self.assertEqual(q.lookup(f,history=h)['1'][1],'abcd1234')
        self.assertFalse(q.lookup(self.f,history=h))
        c['rows'][0][-1]=1
        self.assertFalse(q.lookup(f,history=h))
        c['rows'][0][-1]=6
        c['rows'][0][2]='bbbb2222'
        self.assertFalse(q.lookup(f,history=h))
    def test_service_roles_and_attempt_proof(self):
        import coord19 as c
        f=dict(self.f,role_ids54=[[1,12]],league='Domestic',title='A vs B',innings=1,format='T20',venue='G',target=None)
        q.save([self.prior(d,i,'%08x'%i) for d in (1,2) for i in (1,2,12)],self.root)
        with patch.object(q.core,'DATA',self.root),patch.object(q.core,'ROOT',self.root):
            details,reason=q.trace_roster(f)
            out=c.service_roles(f,details)
            self.assertEqual(out['currentIds']['non_striker_id'],'00000002')
            self.assertEqual(out['teams'][0],dict(name='A',provider=5,players=list(range(1,12))))
            self.assertEqual(details[11]['teamId'],7)
            self.assertEqual(out['cohort'],'T20 / male / Domestic')
            self.assertIn('Missing',details[0]['sample'])
            self.assertIn('1/1 linked',out['prefix'])
            self.assertFalse(q.active(dict(f,role_ids54=[[2,12]]),q.roster(f)))
            self.assertNotIn('batter_id',f['events'][0])
    def test_reviewed_partner_rotates_without_prior_history(self):
        import engine_rules as rules
        names={'P1':'00000001','P2':'00000002','P12':'0000000c','P13':'0000000d'}
        last=dict(self.f['events'][0],runs=1,legal=True,wicket=False,batter_id=None,non_striker_id=None)
        f=dict(self.f,events=[last],role_ids54=[[1,12]])
        def issue(f):
            roles,how=q.freeze_roles('key',{},f['events'],{},people=names,fixture=f)
            self.assertTrue(how['reviewed'])
            return q.linked({},f['events'],roles)[-1]
        actual=issue(f)
        self.assertEqual(actual['non_striker'],'P2')
        self.assertEqual(rules.next_pair(actual,1,rules.rules('T20')),('00000002','00000001','0000000c'))
        self.assertEqual(rules.next_pair(actual,6,rules.rules('T20')),('00000001','00000002',None))
        self.assertIsNone(last['non_striker_id'])
        changed=dict(f,events=[dict(last,bowler='P13',runs=0)],role_ids54=[[1,13]],last_roles=[1,2,13])
        self.assertEqual(rules.next_pair(issue(changed),7,rules.rules('T20')),('00000001','00000002','0000000d'))
        for bad in (dict(f,xi_confirmed=False),dict(f,role_ids54=[[2,12]]),dict(f,last_roles=[1,13,12]),
                    dict(f,last_roles=[1,True,12]),dict(f,last_roles=[1,1,12]),dict(f,events=[dict(last,wicket=True)]),
                    dict(f,lineup=[dict(x,substitute=x['player_id']==2) for x in f['lineup']])):
            self.assertIsNone(issue(bad).get('non_striker_id'))
        self.assertFalse(q.reviewed_partner(changed,f['events'],names))
        self.assertFalse(q.reviewed_partner(f,f['events'],{'P2':'invalid'}))
    def test_reviewed_partner_cannot_overwrite_collision_or_prefix(self):
        names={'P2':'00000002'}
        f=dict(self.f,events=[dict(self.f['events'][0],non_striker_id='00000003')])
        ids,how=q.freeze_roles('key',{},f['events'],{},people=names,fixture=f)
        self.assertFalse(how['reviewed'])
        self.assertEqual(ids,{'non_striker_id':'00000003'})
        ids,how=q.freeze_roles('key',{},self.f['events'],dict(bowler_id='00000002'),people=names,fixture=self.f)
        self.assertEqual(ids,dict(non_striker='P2',non_striker_id='00000002'))
        self.assertEqual(how['reason'],'Canonical role collision')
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
    def test_per_id_reasons_preserve_same_cutoff(self):
        with patch.object(q.core,'DATA',self.root):
            checks,why=q.trace_roster(self.f)
            self.assertFalse(why)
            self.assertEqual(checks[0]['reason'],'No completed links on this device')
            q.save([self.prior(1),self.prior(3)],self.root)
            self.assertEqual(q.trace_roster(self.f)[0][0]['dates'],1)
            q.save([self.prior(2)],self.root)
            checks,why=q.trace_roster(self.f)
            self.assertEqual(checks[0]['registry'],'abcd1234')
            self.assertEqual(checks[0]['attempts'],12)
            self.assertEqual(sum(bool(c['registry']) for c in checks),1)
            self.assertFalse(q.trace_roster(dict(self.f,xi_confirmed=False))[0])
            self.assertFalse(q.trace_roster(dict(self.f,gender='female'))[0][0]['registry'])
            self.f['lineup'][0]['player']='P01'
            self.assertEqual(q.trace_roster(self.f)[0][0]['reason'],'Different team or name ticket')
    def test_empty_partial_conflicting_and_unverified(self):
        from copy import deepcopy
        fa,fb='12345678','abcdef12'
        fallback=dict(batter_id=fa,bowler_id=fb)
        for existing in ({},dict(batter_id=None,bowler_id=None),dict(batter_id=fa),dict(bowler_id=fb),fallback):
            x=[dict(seq=1),dict(seq=2,**existing)];before=deepcopy(x)
            y=q.linked({},x,fallback)
            self.assertEqual(y[-1],dict(seq=2,**fallback))
            self.assertEqual(before,x);self.assertIs(y[0],x[0])
            if existing==fallback:self.assertIs(y,x)
        for no in (None,{},dict(batter_id=None),dict(batter_id='P1'),dict(batter_id='ab123456',bowler_id=fb),
                   dict(bowler_id=fa),dict(bowler_id=fb,verified=False),dict(bowler_id=fb,non_striker_id=fb)):
            x=[dict(batter_id=fa,bowler_id=None)]
            self.assertIs(q.linked({},x,no),x)

    def test_real_reviewed_lookup_and_prior_bundle(self):
        links={'batter_id':'00000001','bowler_id':'0000000c'}
        m={'name':'Match','gender':'female','format':'T20','date':'2026-01-03'}
        with patch.object(q.core,'DATA',self.root):
            for p,expected in [({},links),({'P1':'00000001'},links),
                 ({'P1':'00000009'},{'batter_id':'00000009'}),({'P3':'00000001'}, {})]:
                doc={'key':dict(m,people=p,verified=True)}
                (self.root/'rosters.json').write_text(json.dumps(doc))
                ids,how=q.freeze_roles('key',m,self.f['events'],links)
                self.assertEqual(ids,expected)
                for invalid in [dict(format='Test'),dict(gender='male')]:
                    self.assertFalse(q.world.reviewed_people('key',m|invalid))
        self.assertNotIn('batter_id',self.f['events'][-1])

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
