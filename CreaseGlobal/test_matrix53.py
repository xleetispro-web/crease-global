"""All fixtures here are synthetic and never produce a live result."""
import unittest,sys,types,json,datetime,sqlite3
from unittest.mock import patch
from collections import Counter,defaultdict
import matrix53 as m
import matrix53_archive as ar
import matrix53_research as r

class MockBook:
    group=('T20','male','Domestic')
    meta={'sourceSet':'5'*64}
    def before(self,*args):return []
    def contact(self,*args):return dict.fromkeys(m.STAGES,[30,12,29,0,0,30])
    def context(self,*args):
        priors=defaultdict(Counter)
        for x in m.STAGES:priors['league',x].update(legal=900,dots=200)
        return [dict(day='2024-10-02',available='2024-10-03',team1='A',team2='B',result='A',league='League',venue='G',season='2024')],priors

class Tests(unittest.TestCase):
    def setUp(self):
        self.f=dict(id=301,date='2026-12-24',format='T20',gender='male',scope='Domestic',competition='League',teams=['A','B'],vid='G')
        self.x={'A':['a'+str(i).zfill(7)for i in range(11)],'B':['b'+str(i).zfill(7)for i in range(11)]}
        self.key=m.identity(self.f,self.x)
        self.fixture=dict(self.f,xi_confirmed=True,toss='Decision',league='League',team_ids=[90,80],lineup=[])
        self.known={}
        for t,tid in zip(self.f['teams'],[90,80]):
            for j,k in enumerate(self.x[t]):
                pid=tid*100+j
                self.fixture['lineup'].append(dict(player=k,player_id=pid,team_id=tid,team=t,substitute=False))
                self.known[str(pid)]=(k,k,tid)
    def test_identity(self):
        self.assertRaises(ValueError,m.identity,self.f,dict(self.x,A=self.x['A'][:10]))
        self.assertRaises(ValueError,m.identity,self.f,dict(self.x,B=self.x['A']))
        self.assertRaises(ValueError,m.identity,self.f,dict(self.x,B=self.x['B'][:10]+['local:301:2']))
        self.assertEqual(self.key,m.identity(self.f,dict(self.x,A=self.x['A'][::-1])))
        self.assertNotEqual(self.key,m.identity(dict(self.f,id=302),self.x))
        self.assertNotEqual(self.key,m.identity(dict(self.f,vid='H'),self.x))
    def test_sides(self):
        self.assertEqual(m.lineups(dict(self.fixture,xi_confirmed=False),self.known),{})
        self.assertEqual(m.lineups(dict(self.fixture,toss=''),self.known),{})
        self.assertEqual(m.lineups(self.fixture,{k:(n,p,77)for k,(n,p,t)in self.known.items()}),{})
        self.assertEqual(m.lineups(self.fixture,self.known)['roster'],self.x)
    def test_rate(self):
        x=m.matchup([3,3,3,0,1,3],dict(dots=50,legal=500))
        self.assertEqual(x['edge'],'Insufficient evidence')
        self.assertLess(x['shrunkDot'],1)
        self.assertGreater(x['shrunkDot'],.1)
        self.assertEqual(m.matchup([101,85,0,4,2,100],dict(dots=300,legal=500))['edge'],'Batter edge')
    def test_packet(self):
        v=m.prepare(None,self.f,self.x,MockBook(),display=True)
        self.assertTrue(m.validate(v,self.key))
        self.assertEqual(len(v['contacts']),242)
        self.assertEqual(len(v['players']),22)
        self.assertEqual(m.public(m.missing('private')),None)
        frame={'matrixXi53':dict(roster=self.x,fixture=self.f,identity=self.key)}
        state=dict(pair=[self.x['A'][0],None,self.x['B'][1]],team='A',opponent='B',phase='early',reference={'group':'T20/male/Domestic'})
        with patch.dict(sys.modules,{'transfer53':types.SimpleNamespace(read_matrix=lambda key:v)}):
            result=m.live(self.f,state,frame,self.x['A'])
            self.assertEqual(result['edge'],'Bowler edge')
            self.assertEqual(result['weight'],0)
            data=m.public(result)
            self.assertNotIn('source',data)
            self.assertNotIn('a0000000',json.dumps(data))
            self.assertEqual(m.live(self.f,state,frame,self.x['B'])['status'],'Withheld')
            v['display']=False
            self.assertIsNone(m.public(m.live(self.f,state,frame,self.x['A'])))
        self.assertFalse(m.validate(dict(v,through=v['cutoff']),self.key))
        self.assertFalse(m.validate(dict(v,weight=1),self.key))
        self.assertFalse(m.validate(dict(v,contacts={}),self.key))
        self.assertFalse(m.validate(v,'0'*64))
    def test_time(self):
        self.assertEqual(m.months24('2024-02-29'),'2022-02-28')
        rows=[(when,when,'G','League','301','A',dict(balls=1,runs=2)) for when in ('2024-12-24','2024-12-23')]
        rows.append(('2026-12-20','2026-12-24','G','League','301','A',dict(balls=900,runs=1000)))
        info=m.profile(rows,self.f['date'],'G','League')
        self.assertEqual(info['month24']['balls'],1)
        self.assertEqual(info['career']['balls'],2)
        self.assertIsNone(info['career']['economy6'])
        self.assertEqual(r.split(dict(day='2026-06-30',available='2026-07-01')),'crossing')
    def test_timed_evidence(self):
        doc=dict(match=301,cohort=['T20','male','Domestic'],trainingAllowed=True,issued=10,received=11,
                 validFrom=12,validUntil=14,value=65,evidence='source',venue='G',kind='forecast')
        self.assertEqual(r.evidence(dict(humidity=doc),11,self.f,'a','b'),{})
        self.assertEqual(r.evidence(dict(humidity=doc),14,self.f,'a','b'),{})
        self.assertEqual(r.evidence(dict(humidity=doc),12,self.f,'a','b'),{'humidity':65})
        self.assertEqual(r.evidence(dict(rankBat=dict(doc,player='a')),12,self.f,'a','b'),{})
        self.assertEqual(r.evidence(dict(humidity=dict(doc,trainingAllowed=False)),12,self.f,'a','b'),{})
    def test_prior(self):
        db=sqlite3.connect(':memory:');self.addCleanup(db.close);db.row_factory=sqlite3.Row
        db.executescript(ar.SCHEMA)
        db.executemany('insert into meta values(?,?)',[('version',m.REV),('ready','1')])
        for k,sex,scope,available in (('1','male','Domestic','2024-02-01'),('2','male','Domestic','2026-12-24'),
             ('3','male','Domestic','2026-12-25'),('4','female','Domestic','2024-03-02'),('5','male','International','2024-05-10')):
            db.execute("insert into game (id,day,available,fmt,gender,scope,hold)values(?,'2024-01-01',?,'T20',?,?,'hold')",(k,available,sex,scope))
        b=m.Book(db,'T20','male','Domestic')
        self.assertEqual([x['id'] for x in b.context(self.f['date'],'301',None,'League')[0]],['1'])
        self.assertEqual(b.context(self.f['date'],'1',None,'League')[0],[])
    def test_no_promotion(self):
        result,models=r.evaluate(defaultdict(list))
        self.assertEqual(result['weight'],0)
        self.assertIn('hold',result)
        self.assertEqual(models,{})
if __name__=='__main__':unittest.main()
