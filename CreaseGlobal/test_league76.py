"""Bounded regression tests for identity, evidence cutoffs, forecast separation and stale inputs."""
import unittest, sqlite3, json, math
import league76 as l, match71 as cx, rz_match69 as mx, match_forecast as mf

class Patterns(unittest.TestCase):
    def setUp(self):
        self.m=dict(teams=['Northern Brave','Central Stags'],gender='male',format='T20',
            venue='Seddon Park',league='Super Smash 2026-27',ground='c__stadium__seddon_park__0a9a3',
            target={'runs':225},periods=[{},{}])
    def test_lookup(self):
        row=dict(self.m,team='Central Stags',competition=self.m['league'])
        out=cx.outcome_inputs(self.m,row)
        self.assertEqual((out['competition'],out['team'],out['scope'],out['venue']),
            ('Super Smash','Central Districts','Domestic','Seddon Park, Hamilton'))
        self.assertEqual(cx.restore(self.m,dict(team1='Northern Districts',team2=out['team'])),
            dict(team1='Northern Brave',team2='Central Stags'))
        self.assertEqual(row['venue'],'Seddon Park')
    def test_distinct(self):
        women=dict(self.m,gender='female',league='Womens Super Smash, 2026-27',teams=['Northern Brave Women','Central Hinds Women'])
        self.assertEqual(l.league(women),"Women's Super Smash")
        self.assertEqual(l.names(women)['Central Hinds Women'],'Central Districts')
        self.assertEqual(l.league(dict(women,gender='male')),'')
        self.assertFalse(l.names(dict(self.m,teams=['Northern Brave','Northern Districts'])))
        self.assertFalse(l.names(dict(self.m,league='Similar Super Smash')))
        self.assertFalse(l.names(dict(self.m,format='ODI')))
    def test_coverage(self):
        rows=[('2026-01-01','2026-01-01',s,n,v,'Seddon Park, Hamilton',224,1,i)
           for i,(s,n,v) in enumerate([('Domestic','Super Smash','a1d67071'),('Domestic','Other','a1d67071'),
                   ('International','Super Smash','a1d67071'),('Domestic','Super Smash','other')])]
        rows.extend([('2026-01-01',end,'Domestic','Super Smash','a1d67071','Seddon Park',888,0,10)
                     for end in ('2026-01-02','2026-01-03')])
        p=l.summarize(rows,self.m,'2026-01-02')
        self.assertEqual([p[k][0] for k in ('league','ground','home')],[2,2,1])
        self.assertEqual(l.public(p,self.m)['band'],[220,229,2,2,1,1])
        self.assertNotIn('research',l.public(p,self.m))
        for changes in [dict(reduced=True),dict(periods=[{}]),dict(target=dict(runs=225,dl_applied=True))]:
            self.assertNotIn('band',l.public(p,dict(self.m,**changes)))
    def test_regulation_only(self):
        c=sqlite3.connect(':memory:');self.addCleanup(c.close);c.row_factory=sqlite3.Row
        c.execute('create table games(id,date,end,scope,competition,vid,venue,innings,result,team1,team2,format,gender,reason)')
        for i,(score,balls,winner,reason) in enumerate([(170,120,'B',''),(164,120,'B',''),(170,115,'B',''),(170,120,'A',''),(170,120,'B','D/L')]):
            c.execute('insert into games values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (i,'2020-02-01','2020-02-01','Domestic','Super Smash','a','ground',
                 json.dumps([['A',164,5,balls,False],['B',score,1,110,False]]),winner,'A','B','T20','male',reason))
        self.assertFalse(list(l.rows(c,'T20','male','2020-02-01')))
        self.assertEqual(len(list(l.rows(c,'T20','male','2020-02-02'))),1)
    def test_shadow_cannot_publish_or_override(self):
        p=dict(before='2026-01-02',research=dict(league=.15,venue=-.3,fit=1000))
        self.assertIsNone(l.shadow(p,{}))
        self.assertIsNone(l.shadow(p,dict(win=dict(win1=.5))))
        x=dict(win=dict(chaser='A',reach=.5));s=l.shadow(p,x)
        self.assertEqual(s['weight'],0);self.assertEqual(x['win']['reach'],.5)
        self.assertLess(s['both'],.5);self.assertGreater(s['leagueOnly'],.5)
        self.assertEqual(l.features([50,150,22],[7,210,7],[1,300,1]),(0,0,0,0))
    def test_no_fake_history(self):
        self.assertIsNone(l.summarize([],self.m,'2026-01-02'))
        self.assertIsNone(l.fit([((1,2),1)]*300,range(2)))
        self.assertFalse(l.site(dict(self.m,ground='unknown'))[0])
    def test_fit_numerics(self):
        x=[((1.,1.),1),((1.,2.),0),((1.,2.),1)]*100
        w=l.fit(x,range(2))
        self.assertTrue(all(map(math.isfinite,w)))
        self.assertLess(w[1],0)
