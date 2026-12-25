"""Run offline with the verified Cricsheet snapshot in a disposable profile."""
import unittest,datetime,os
import forecast34,guest44,open_match43,tour47,world,health47

class Experience(unittest.TestCase):
    def test_replay_access_and_real_prefixes(self):
        import test_members44,hosting44 as h
        self.assertEqual(os.environ.get('CREASE_OFFLINE'),'1')
        t=test_members44.Cohort()
        self.addCleanup(t.doCleanups)
        t.setUp()
        h.manage(t.g,dict(action='publishOpen40',confirm=True))
        t.instant()
        q=dict(action='tour47',game=tour47.GAMES[0],balls=33)
        path='/api/matches'
        t.call(q,401,path)
        t.call(t.signup)
        for bad in [dict(q,balls=19),dict(q,game='../../'),dict(q,balls=True),dict(q,score=99)]:
            t.call(bad,403,path)
        seen=set()
        for game in tour47.GAMES:
            m=world.replay(game,1)
            events=m['balls']
            for n in tour47.POINTS:
                payload=dict(q,game=game,balls=n)
                r=t.call(payload,200,path)
                self.assertEqual(r['kind'],'historical')
                self.assertEqual(r['match']['venue'],world.raw(game)['info']['venue'])
                a=r['match']['forecast']
                self.assertEqual(a['legal'],n)
                self.assertEqual(a['id'],a['pulse']['id'])
                self.assertNotIn(a['basis']['snapshot'],seen)
                seen.add(a['basis']['snapshot'])
                stop=[i+1 for i,d in enumerate(events) if d['legal']][n-1]
                self.assertEqual(a['basis']['score'],sum(d['runs'] for d in events[:stop]))
                self.assertEqual(a['attempt'],stop+1)
                self.assertEqual(r['actual']['runs'],events[stop]['runs'])
                self.assertAlmostEqual(sum(a['runs'].values()),1.)
                self.assertTrue(0<a['wicket']<1)
                if 'over' in a:
                    self.assertEqual(r['match']['lastOver']['banked'],a['over']['banked'])
                    self.assertAlmostEqual(a['over']['total'],a['over']['banked']+a['over']['runs'])
                else:self.assertTrue(a['reasons']['over'])
                for key,w in a['windows'].items():
                    self.assertLessEqual(w['balls'],a['remaining'])
                    if key!='next':self.assertAlmostEqual(w['score'],w['runs']+a['basis']['score'])
                if g:=r['match'].get('ground'):
                    self.assertEqual(g['division'],m['gender'])
                    self.assertLess(g['latest'],m['date'])
        repeat=t.call(q,200,path)
        self.assertEqual(repeat,t.call(q,200,path))
        self.assertIn(repeat['match']['forecast']['basis']['snapshot'],seen)
    def test_illegal_balls_and_correction(self):
        events=[dict(legal=True,runs=1)]*6+[dict(legal=False,wide=1,runs=1)]
        self.assertEqual(forecast34.current_attempts(events,6,6)['banked'],1)
        events.extend([dict(legal=False,noball=1,runs=5),dict(legal=True,runs=0,wicket=True)])
        x=forecast34.current_attempts(events,7,6)
        self.assertEqual((len(x['attempts']),x['banked'],x['legal']),(3,6,1))
        events[-2].update(runs=3)
        self.assertEqual(forecast34.current_attempts(events,7,6)['banked'],4)
        self.assertIsNone(forecast34.current_attempts(events,8,6))
    def test_year_and_public_filters(self):
        day,ts=open_match43.stamp('1 January 2027','00:15','bbl')
        self.assertEqual(day,'2027-01-01')
        self.assertEqual(datetime.datetime.fromtimestamp(ts,datetime.timezone.utc).date().isoformat(),'2026-12-31')
        a=dict(teams=['Sydney','Perth'],format='T20',league='BBL',gender='male',start=ts,status='Upcoming',scheduleOnly=True,id='w1')
        cards={'w1':a,'w2':dict(a,gender='female',league='WBBL',id='w2')}
        q='league=BBL&division=male&team=perth'
        for when,wanted in [(ts-5,[a]),(ts,[])]:
            self.assertEqual(guest44._select(cards,q,False,when)['sections']['Upcoming']['items'],wanted)
        self.assertRaises(ValueError,guest44._select,cards,q+'&division=female',False,ts)
    def test_bounded_sampling(self):
        if os.name!='nt':self.skipTest('Windows counters')
        x=health47.report()
        self.assertGreater(x['rss'],0)
        for _ in range(50):health47.sample()
        # Compare all retained points to the same window. 'points' only covers the last two minutes.
        self.assertLessEqual(len(health47.samples),x['retained']+1)
        self.assertLessEqual(health47.report()['points'],x['points']+1)
        self.assertLessEqual(x['points'],x['retained'])
