"""Historical index, leases, chronological snapshots and correction tests."""
import json,sqlite3,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
import history82 as h,career82 as b,roanuz66 as r,rz_archive66 as arc,rz_match69 as mx

def example():
    refs={'A':'12345678','Z':'abac1234','B':'34567890','Y':'12345679'}
    doc=dict(info=dict(registry=dict(people=refs),players={'Home':['A','Z'],'Away':['B','Y']},
        gender='female',teams=['Home','Away'],dates=['2025-12-29'],balls_per_over=6,overs=20))
    def ball(ex,bat=0):
        extra=sum(ex.values())
        return dict(batter='A',non_striker='Z',bowler='B',runs=dict(batter=bat,extras=extra,total=bat+extra),extras=ex)
    balls=[ball({'wides':2}),ball({'noballs':1},4),ball({'byes':1}),ball({})]
    balls[-1]['wickets']=[dict(player_out='A',kind='caught',fielders=[dict(name='Y')])]
    doc['innings']=[dict(team='Home',overs=[dict(deliveries=balls)]),dict(team='Home',super_over=True,overs=[dict(deliveries=[ball({},6)])])]
    game=dict(id='m',date='2025-12-29',end='2025-12-30',gender='female',format='T20',scope='Domestic',
        competition='Local',venue='Park',vid='0412abcd',team1='Home',team2='Away',result='Home',
        innings=json.dumps([['Home',8,1,2],['Home',6,0,1]]),attempts=5)
    prior=dict(sha='before',hold='',season='2025/26',source_rev=1,available='2025-12-31')
    return game,prior,doc

class TestHistory(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.c=h.open_index(Path(tmp.name)/'example.sqlite',True);self.addCleanup(self.c.close)
        self.game,self.prev,self.doc=example()
        h.add_game(self.c,self.game,self.prev,self.doc,time.time())
    def test_illegals_and_super_over(self):
        a,b,c,d=list(h.attempts('m',1,self.doc['innings'][0]))
        self.assertEqual([a[1],b[1],c[1],d[1]],[0,0,0,1])
        self.assertEqual([a[0][2],b[0][2],c[0][2],d[0][2]],[1,2,3,4])
        self.assertEqual(tuple(self.c.execute("select r,b,outs,four,six from line where alias='A'").fetchone()),(4,3,1,1,0))
        self.assertEqual(tuple(self.c.execute("select legal,cost,w from line where alias='B'").fetchone()),(2,7,1))
        self.assertEqual(self.c.execute("select catch from line where alias='Y'").fetchone()[0],1)
        self.assertEqual(self.c.execute('select sum(tiebreak)from period').fetchone()[0],1)
    def test_versions_and_cut(self):
        self.assertEqual(h.add_game(self.c,self.game,self.prev,self.doc,3),0)
        self.assertFalse(b.history(self.c,'12345678','2025-12-31','female'))
        self.assertFalse(b.history(self.c,'12345678','2026-01-01','male'))
        card=b.describe(self.c,'12345678','female','T20','Domestic','2026-01-01','0412abcd','Local')
        self.assertEqual(card['blocks']['Years'][0][0],'2025')
        self.assertIn('2025/26',card['blocks']['Seasons'][0][0])
        self.assertEqual(card['records'][0],4)
        self.doc['innings'][0]['overs'][0]['deliveries'][1]['runs'].update(batter=3,total=4)
        self.game['innings']=self.game['innings'].replace('8','7')
        h.add_game(self.c,self.game,dict(self.prev,sha='after'),self.doc,4)
        self.assertEqual(tuple(self.c.execute("select count(*),sum(r)from line").fetchone()),(4,3))
        self.assertEqual(self.c.execute("select prior from changes").fetchone()[0],'before')
        self.c.execute("insert into review values('m','hold','conflict',5)")
        self.assertFalse(b.history(self.c,'12345678','2026-01-01','female'))
    def test_calendar_and_ids(self):
        self.assertEqual(h.ago('2024-02-29',1),'2023-02-28')
        f=self.c.execute('select * from fixture').fetchone()
        ids=h.identities(f)
        self.assertNotEqual(ids['teams'][0],ids['teams'][1])
        self.assertEqual(ids['venue'],'cs:0412abcd')
        self.assertEqual(ids['competition'],h.identities(dict(f,season='2026/27'))['competition'])
        self.assertNotEqual(ids['season'],h.identities(dict(f,season='2026/27'))['season'])
    def test_role_conflict(self):
        self.doc['innings'][0]['overs'][0]['deliveries'][0]['batter']='B'
        self.assertIn('unresolved role',h.lineups(self.doc,self.game,self.prev)[-1])
    def test_declaration_and_reduction(self):
        self.doc['innings'][0].update(declared=True,target={'overs':14,'runs':78})
        _,periods,_,why=h.lineups(self.doc,dict(self.game,format='Test'),self.prev)
        self.assertFalse(why);self.assertEqual(periods[0][8:13],(1,0,0,1,78))

class TestLinks(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:');r.init(self.c);self.addCleanup(self.c.close)
        self.t=time.time();self.end=self.t+100
        self.m=dict(mid='m',received=self.t,start=self.t,format='T20',gender='female',ids=['a','b'],
          status='Live',people={'a':{'name':'A'},'b':{'name':'A'}},squad=[['a'],['b']],xi=[])
    def test_no_name_merge_and_retract(self):
        c,m,t=self.c,self.m,self.t
        self.assertEqual(b.eligible(c,m,t),{})
        arc.record82(c,dict(m,start=t-86400*2),{'a':'12345678'},'cs1',self.end)
        self.assertEqual(list(b.eligible(c,m,t)),['12345678'])
        arc.record82(c,dict(m,mid='other',start=t-86400),{'a':'21234567'},'cs2',self.end)
        self.assertEqual(b.eligible(c,m,t),{})
        arc.retract82(c,'other',t)
        self.assertEqual(list(b.eligible(c,m,t)),['12345678'])
        arc.record82(c,dict(m,mid='again',start=t-86400),{'b':'12345678'},'cs3',self.end)
        self.assertEqual(b.eligible(c,m,t),{})
        self.assertEqual(b.eligible(c,m,self.end+5),{})
    def test_lease_and_corrected_cohort(self):
        c,m,t=self.c,self.m,self.t;pid=r.digest(['rz','a'])[:18]
        f=dict(scope=mx.cohort(m),library82={pid:dict(before='2020-05-04',until=self.end+50)})
        b.receive(c,'m',f,self.end,t)
        self.assertNotIn('library82',f)
        r.put(c,'fixture:8',m,self.end)
        s=dict(forecast=True,transfer=True,rolling68=True)
        self.assertTrue(b.profile(c,s,'8',pid,t))
        self.assertFalse(b.profile(c,s,'8',pid,self.end+1))
        self.assertFalse(b.profile(c,dict(s,forecast=False),'8',pid,t))
        self.assertFalse(b.profile(c,dict(s,transfer=False),'8',pid,t))
        r.put(c,'fixture:8',dict(m,ground='different'),self.end)
        self.assertFalse(b.profile(c,s,'8',pid,t))
        b.receive(c,'m',dict(f,library82={}),self.end,t)
        self.assertFalse(r.get(c,'bio82:m:'+pid))
    def test_public_guard(self):
        import rz_live66,guest44
        from contextlib import nullcontext
        with patch.object(guest44,'_reader',return_value=nullcontext(self.c)),patch.object(rz_live66,'grant',return_value={'forecast':True}),patch.object(guest44,'roanuz_public71',return_value=False),patch.object(b,'profile') as lookup:
            self.assertIsNone(guest44.read({},'8'*15,'player82='+'a'*18,self.t))
            lookup.assert_not_called()
