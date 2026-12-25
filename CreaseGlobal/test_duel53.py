"""No upstream calls, writes to live data, or simulated production outcomes."""
import json,sqlite3,unittest
from unittest.mock import patch
import circuit53 as c, duel53 as d, matrix53 as m, matrix53_archive as ar
import pulse_profiles38 as pf,archive29,world

class Separate(unittest.TestCase):
    def setUp(self):
        self.db=db=sqlite3.connect(':memory:');self.addCleanup(db.close)
        db.row_factory=sqlite3.Row;db.executescript(ar.SCHEMA)
        db.executemany("insert into meta values(?,?)",[('ready','1'),('version',m.REV),('sourceSet','a'*64)])
        self.a='01234567';self.b='b1234567'
        self.f=dict(id=900,date='2026-02-15',teams=['A','B'],format='T20',gender='male',vid='City-a',competition='BBL',scope='Domestic')
        for i,(scope,league,runs) in enumerate((('Domestic','IPL',5),('Domestic','BBL',12),
             ('International','tour',9),('Domestic','IPL',21),('Domestic','BBL',13),
             ('Domestic','IPL',20),('Domestic','IPL',30),('Domestic','IPL',6))):
            day='2023-04-01' if i==7 else '2025-04-01'
            db.execute("""insert into game (id,day,available,fmt,gender,scope,league,venue,hold) values(?,?,?,?,?,?,?,?,?)""",
             (str(i),day,day if i!=3 else '2026-02-15','ODI' if i==4 else 'T20','female' if i==5 else 'male',
             scope,league,'City-a' if i!=1 else 'City-b','duplicate' if i==6 else ''))
            db.execute("insert into person values(?,?,?,?,?)",(self.a,str(i),'A','One',archive29.pack(dict(balls=9,runs=runs))))
            db.execute("insert into pair values(?,?,?,?,?,?,?,?,?,?)",(self.a,self.b,str(i),'early',10,runs,1,1,0,9))
    def build(self,scope):
        f=dict(self.f,scope=scope);p=c.build(self.db,f,[self.a,self.b])
        return c.project(p,self.a,self.b,f)
    def test_scoped_career_and_last_24(self):
        got=self.build('Domestic');self.assertEqual(got['division'],'Domestic')
        rows={r['league']:r for r in got['duels']}
        self.assertEqual(set(rows),{'BBL','IPL'})
        self.assertEqual(rows['IPL']['recent']['runs'],5)
        self.assertEqual(rows['IPL']['total']['runs'],11)
        self.assertIsNone(rows['BBL']['ground'])
        self.assertEqual(rows['IPL']['ground']['runs'],11)
        self.assertNotIn(self.a,json.dumps(got))
        self.assertNotIn('International',json.dumps(got))
        self.assertEqual(self.build('International')['duels'][0]['total']['runs'],9)
        self.assertEqual(self.build('International')['duels'][0]['league'],'T20I')
    def test_chase_is_bounded_and_not_a_witness(self):
        import tour47,open_results40 as ar
        with patch.object(ar,'permit',return_value=True):
            for bad in (False,3,'2',-1):
                self.assertIsNone(tour47.replay({},dict(action='tour47',game=tour47.GAMES[0],balls=33,innings=bad)))
        for key in tour47.GAMES:
            response=tour47.sample(*ar.files(),key,64,2)
            self.assertEqual(response['kind'],'historical')
            f=response['match'];a=f['forecast'];s=a['pulse']['chase53']
            self.assertEqual(s['need'],f['equation']['required'])
            self.assertEqual(s['left'],56)
            self.assertEqual(s['lost'],f['periods'][1]['wickets'])
            self.assertEqual(a['innings'],2)
            self.assertEqual(a['pulse']['division'],world.game(key)['scope'])
            self.assertEqual(a['pulse']['id'],a['id'])
            self.assertNotIn('witness',f)

    def test_no_guess(self):
        p=c.build(self.db,self.f,[self.a,self.b])
        for mismatch in [dict(vid=None),dict(date='2026-02-14'),dict(scope='International'),dict(gender='female'),dict(id=88)]:
            self.assertIsNone(c.project(p,self.a,self.b,dict(self.f,**mismatch)))
        for uid in ('unaudited','local:100:2','Player','11'):
            self.assertRaises(ValueError,c.build,self.db,self.f,[self.a,uid])
        self.assertRaises(ValueError,c.build,self.db,dict(self.f,scope=None),[self.a])
    def test_phase_window_and_illegals(self):
        b=m.Book(self.db,'T20','male','Domestic')
        self.assertEqual(b.contact(self.a,self.b,self.f['date'],'7',since='2024-02-15')['early'][:2],[20,17])
        self.assertEqual(m.months24('2024-02-29'),'2022-02-28')
        v=dict(attempts=9,legal=7,dots=3,boundaries=2,dismissals=1,runs=11)
        self.assertIsNone(d.rates(v)['strikeRate'])
        self.assertEqual(d.rates(dict(v,balls=8))['strikeRate'],137.5)
        self.assertEqual(d.rates(v)['dotRate'],round(3/7,5))
    def test_cache_uses_scope(self):
        keys=[]
        for scope in ('Domestic','International'):
            x=dict(self.f,_profile_scope=scope)
            keys.append(pf.subject(x,self.a,'person'))
            self.assertEqual(pf.prior(x,[dict(id='a',scope=s,available='2026-01-01',end='2026-01-01',fmt='T20',gender='male') for s in ('Domestic','International')])[0]['scope'],scope)
        self.assertNotEqual(keys[0],keys[1])
    def test_replay_cannot_fall_back_to_live_or_serve_stale_sidecar(self):
        self.assertIsNone(d.replay(dict(match_id=902),[{}],{}))
        with patch('open_results40.stamp',side_effect=ValueError('no approved archive')):
            self.assertIsNone(c.replay('1545498',self.a,self.b))
    def test_conflicting_baseline_is_not_used(self):
        import pulse38
        f=dict(self.f,scope='Domestic')
        with patch.object(pulse38,'reference',return_value=dict(group='T20/male/International')):
            self.assertIsNone(pulse38.population(f))
        with patch.object(pulse38,'reference',return_value=dict(par=154)):
            self.assertEqual(pulse38.population(f)['group'],'T20/male/Domestic')

    def test_window_fetch_cache(self):
        d._eligible.cache_clear()
        k=pf.subject(self.f,(self.a,self.b),'pair')
        with patch.object(pf,'fetch',return_value=[]) as f:
            d._eligible(k,'Domestic');d._eligible(k,'Domestic');d._eligible(k,'International')
            self.assertEqual(f.call_count,2)
        d._eligible.cache_clear()


class UpcomingSeparation(unittest.TestCase):
    def test_matchup_cohort_before_form_limit(self):
        import history39
        db=sqlite3.connect(':memory:');self.addCleanup(db.close);db.row_factory=sqlite3.Row
        db.executescript("""
            create table games(id,scope,format,gender,date,end,venue,vid,competition,team1,team2,reason);
            create table stats(id,pid,b,r,outs,attempts,conceded,wkts,legal);
        """)
        for i in range(55):
            scope='Domestic' if i<2 else 'International'
            db.execute("insert into games values(?,?, 'T20','male','2025-01-01','2025-01-01','Court','g1','League','A','B',?)",
                       (str(i),scope,'held' if i==0 else ''))
            db.execute('insert into stats values(?,?,?,?,0,4,4,1,4)',(str(i),'aaa',1,i))
        fixture=dict(scope='Domestic',format='T20',gender='male',date='2026-01-01',vid='g1')
        roster={'1':('Test','aaa','A')}
        form=history39.compact(db,fixture,roster,'g1')['aaa']
        self.assertEqual(form['bat']['sameGround']['runs'],1)
        self.assertEqual(form['bowl']['appearances'],1)
        self.assertEqual(world.form(db,fixture,'aaa','bat')[0]['r'],1)
        self.assertEqual(world.form(db,dict(fixture,scope='International'),'aaa','bat')[0]['n'],5)
        self.assertEqual(world.scoped53(db,fixture,"team1=? and reason=''",('A',),1)[0]['id'],'1')
        self.assertEqual(history39.compact(db,dict(fixture,scope=None),roster,'g1'),{})
    def test_old_unsplit_brief_never_served_and_rebuilt_once(self):
        import major_schedule as sched
        db=sqlite3.connect(':memory:');self.addCleanup(db.close)
        db.executescript("""create table major_watch(id,prepare,brief,experiment);
          create table major_fixtures(id,start,status,summary,detail);""")
        game=dict(id=1,gender='male',format='T20',scope='Domestic',start=1798228800,teams=['A','B'])
        db.execute("insert into major_watch values (1,null,?,null)",(json.dumps(dict(form39={'mixed':1})),))
        db.execute("insert into major_fixtures values(1,?,'Upcoming',?,null)",(game['start'],json.dumps(game)))
        self.assertEqual(sched.brief(db,1),{})
        with patch('quality_venues.summary',return_value={'n':1}),patch('quality_players.roster',return_value={}),patch('history39.prior_sides',return_value={}),patch('world.scoped53',return_value=[]):
            self.assertTrue(sched.prepare_one(db,game['start']-600))
            self.assertEqual(sched.brief(db,1)['division'],'Domestic')
            self.assertFalse(sched.prepare_one(db,game['start']-599))
            self.assertNotIn('form39',sched.brief(db,1))
