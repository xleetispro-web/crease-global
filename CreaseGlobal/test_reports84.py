"""Isolated provider contracts, fixture-level access, correction and no fan-out."""
import sqlite3,time,unittest
from unittest.mock import patch
import player84 as p,roanuz66 as r,rz_match69 as mx,rz_events66 as ev,rz_collector66 as col

class Report(unittest.TestCase):
    def setUp(self):
        c=self.c=sqlite3.connect(':memory:');self.addCleanup(c.close);r.init(c)
        t=self.t=time.time()
        self.s=dict(namespace='a',display=True,transfer=True,forecast=True,included=True,
                    end=0,rolling68=True,project='test',pin='only',saved=t)
        self.m=dict(id='800000000000000',mid='m',tour='domestic',gender='female',teams=['East','West'],
             ids=['one','two'],people={'x':dict(name='Player'), 'y':dict(name='Player')},
             start=t-1000,league='Local',format='ODI',received=t,periods=[],status='Live',squad=[['x'],['y']],xi=[])
        self.doc=dict(player=dict(key='x',gender='female',nationality=dict(name='India'),legal_name='private',date_of_birth='private'),
             stats=dict(batting=dict(matches=2,runs=0,balls=1,average=-2,strike_rate='bad'),fielding=dict(catches=2)))
        self.fetch=self.enterContext(patch.object(r,'fetch',return_value=({'data':self.doc},{})))
        r.put(c,'scope',self.s)
        with c:
            for kind in ['tournament totals','tournament details','team roster']:r.put(c,'cap:'+kind,'Denied')
        self.save()
    def save(self):
        with self.c:r.put(self.c,'fixture:'+self.m['id'],self.m,self.t+3600)
    def get(self,pid='x'):
        return p.report(self.c,self.s,self.m['id'],p.token(pid),self.t+1)
    def test_typed(self):
        self.assertEqual(r.endpoint('a','player stats',['x','y']),'/v5/cricket/a/tournament/x/player/y/stats/')
        for args in [[],['p'],['x','../y'],['x/y','z']]:
            with self.assertRaises(ValueError):r.endpoint('p','player stats',args)
    def test_shared(self):
        self.assertEqual(self.get()['detail84'],'match')
        self.assertTrue(p.idle(self.c,self.s,self.t))
        self.fetch.assert_called_once_with(self.c,self.s,'player stats',['domestic','x'],None)
        with self.c:r.put(self.c,'pauseArchive82',True)
        self.assertFalse(p.idle(self.c,self.s,self.t+5))
        for _ in range(30):
            z=self.get()['summary84'];self.assertEqual(z['tournament']['stats']['batting'],dict(matches=2,runs=0,balls=1))
            self.assertIsNone(z['officialDebut'])
            self.assertNotIn('private',str(z))
        self.assertNotIn('tournament',self.get('y')['summary84'])
        self.assertIsNone(self.get('z'))
        self.fetch.assert_called_once()
        self.assertEqual(p.telemetry(self.c)['counters']['playerStats84'],1)
        self.m['tour']='alternate';self.save()
        self.assertNotIn('tournament',self.get()['summary84'])
    def test_gates(self):
        for k in ('display','forecast','included','transfer'):
            self.s[k]=False;self.assertIsNone(self.get());self.assertFalse(p.idle(self.c,self.s,self.t));self.s[k]=True
        for k,v in [('account',{'left':0}),('account',{'retry':self.t+10}),('cap:player stats','Denied'),('pauseArchive82',True)]:
            r.put(self.c,k,v);self.assertFalse(p.idle(self.c,self.s,self.t));r.remove(self.c,k)
        self.m['received']=self.t-4*86400;self.save()
        self.assertIsNone(self.get())
        self.fetch.assert_not_called()
    def test_mismatched(self):
        for d in [dict(player=dict(key='y')),dict(player=dict(key='x',gender='male')),
                  dict(player=dict(key='x'),tournament=dict(key='different'))]:
            with self.assertRaises(ValueError):p.project(d,'domestic','x','female',self.t)
    def test_no_storage(self):
        self.fetch.return_value=({'data':self.doc},{'cache-control':'no-store'})
        self.assertTrue(p.idle(self.c,self.s,self.t))
        self.assertNotIn('tournament',self.get()['summary84'])
    def test_scoped_denial(self):
        self.fetch.side_effect=r.Hold('HTTP 404')
        self.assertTrue(p.idle(self.c,self.s,self.t))
        self.assertEqual(p.telemetry(self.c)['result'],'HTTP 404')
        self.assertIsNotNone(self.get())
        self.assertFalse(p.idle(self.c,self.s,self.t+.1))
        self.assertFalse(r.get(self.c,'cap:match'))
    def test_bio_and_sub(self):
        self.m['people']['sub']=dict(name='Reserve')
        self.m['periods']=[dict(innings='a_1',team='East')]
        self.save()
        card=ev.support(dict(players={'sub':dict(player=dict(key='sub',nationality=dict(name='NZ')),
            score={'1':dict(bowling=dict(score=dict(innings_index='a_1',runs=22,wickets=2)))})}),self.m)
        with self.c:r.put(self.c,'card:m',dict(value=card,revision=mx.identity(self.m),expires=self.t+100))
        people=mx.public_card(self.m,card,{},self.t)['players']
        self.assertIn(p.token('sub'),[a['id'] for a in people])
        z=self.get('sub')['summary84']
        self.assertEqual((z['bio']['country'],z['team'],z['score'][0]['values']['wickets']),('NZ','West',2))
        self.m['periods']=[];self.save()
        self.assertIsNone(self.get('sub'))
    def test_prior_appearance(self):
        a=dict(self.m,id='800000000000001',mid='prev',xi=[['x'],['y']],status='Completed',start=self.t-10000)
        with self.c:r.put(self.c,'fixture:'+a['id'],a,self.t+100)
        p.discover(self.c,self.s,self.t)
        self.assertEqual(len(self.get()['summary84']['recent']),1)
        with self.c:r.put(self.c,'fixture:'+a['id'],dict(a,xi=[]),self.t+100)
        self.assertEqual(len(self.get()['summary84']['recent']),0)
    def test_owner_change(self):
        def change(*args):
            r.put(self.c,'scope',dict(self.s,paused=True))
            return {'data':self.doc},{}
        self.fetch.side_effect=change
        p.idle(self.c,self.s,self.t)
        self.assertFalse(list(r.listing(self.c,'tournament84:')))
    def test_dual_roster(self):
        self.m['squad'][1].append('x');self.save()
        self.assertIsNone(self.get()['summary84']['team'])
        rows=[v for v in mx.public_card(self.m,{},{},self.t)['players'] if v['id']==p.token('x')]
        self.assertEqual([v['side'] for v in rows],[-1])
        self.m['xi']=[[],['x']];self.save()
        self.assertEqual(self.get()['summary84']['team'],'West')
    def test_partial_team_runs_and_corrections(self):
        from copy import deepcopy
        card=dict(players={'x':{'1':{'batting':dict(innings='a_1',runs=32,balls=20)}}})
        for label,team,fmt in [('m1','one','ODI'),('m2','two','ODI'),('m3','one','T20')]:
            prev=dict(deepcopy(self.m),mid=label,periods=[dict(innings='a_1')],status='Completed',ids=[team,'other'],format=fmt)
            p.accumulate(self.c,self.s,prev,card,self.t,self.t+50)
        row=self.get()['summary84']['team84']
        self.assertEqual((row['matches'],row['runs'],row['balls']),(1,32,20))
        p.invalidate(self.c,'m1')
        self.assertNotIn('team84',self.get()['summary84'])
    def test_bulk(self):
        with self.c:
            for name in ['tournament totals','tournament details','team roster']:r.remove(self.c,'cap:'+name)
        def api(c,s,lane,args,etag):
            tour=dict(key='domestic',formats=['oneday'])
            leaderboard=[dict(player_key='x',team_key='one',value=113),dict(player_key='x',team_key='two',value=11)]
            other=dict(team=dict(key=args[-1]),tournament=tour,tournament_team=dict(players={'x':self.doc['player']}),player=dict(batting=dict(most_runs=leaderboard)))
            return dict(data=other),{}
        self.fetch.side_effect=api
        p.discover(self.c,self.s,self.t)
        for i in range(4):self.assertTrue(p.bulk(self.c,self.s,self.t))
        item=self.get()['summary84']
        self.assertEqual(item['teamTournamentRuns'],113)
        self.assertEqual(item['bio']['country'],'India')
        self.m['format']='T20';self.save()
        self.assertNotIn('teamTournamentRuns',self.get()['summary84'])
    def test_exact_references(self):
        stats=dict(batting=dict(runs=37))
        for obj in (dict(player='x',stats=stats),dict(player_key='x',stats=stats),
                    dict(player=dict(player_key='x'),stats=stats),dict(stats=dict(stats,player_key='x'))):
            self.assertEqual(p.project(obj,'domestic','x','female',self.t)['stats']['batting']['runs'],37)
        for body in [dict(stats=stats),dict(stats=stats,player=dict(name='Player')),
                     dict(player=dict(key='x'),player_key='other'),dict(player_key='x',stats=dict(stats,player_key='y')),
                     dict(player='x',tournament='another'),dict(player='x',stats=dict(stats,tournament_key='another')),
                     dict(player_key='x',player=dict(gender='male')),dict(player='x',stats=[]),
                     dict(player_key='x',stats=dict(batting=dict(player='other',runs=11))),
                     dict(player_key='x',stats=dict(batting=dict(gender='male',runs=11))),
                     dict(stats=dict(batting=dict(player_key='x',runs=11))),
                     dict(player='x',stats=dict(batting=dict(runs='37')))]:
            with self.assertRaises(r.PlayerPayload):p.project(body,'domestic','x','female',self.t)
    def test_wire_reason_is_safe(self):
        import json
        with self.c:r.put(self.c,'scope',self.s)
        for raw,reason in [(b'<bad>private-project','Invalid player JSON'),
                           (b'{"error":"private-project","data":{}}','Provider error envelope'),
                           (b'{"data":null}','Empty player data'),
                           (b'{"data":[]}','Unexpected data type'),
                           (b'{"data":{"errors":["private-project"]}}','Player error envelope')]:
            with patch.object(r,'http',return_value=(200,{},raw,len(raw))):
                with self.assertRaises(r.PlayerPayload) as e:
                    r.request(self.c,self.s,'player stats',['domestic','x'],'dummy')
                self.assertEqual(str(e.exception),reason)
        raw=json.dumps(dict(data=self.doc)).encode()
        with patch.object(r,'http',return_value=(200,{},raw,len(raw))):
            doc,h=r.request(self.c,self.s,'player stats',['domestic','x'],'dummy')
            self.assertEqual(p.project(doc['data'],'domestic','x','female',self.t)['stats']['batting']['runs'],0)
        self.assertNotIn('private-project',str(p.telemetry(self.c)))
    def test_team_queue_independent_of_player_cooldown(self):
        c,s,t=self.c,self.s,self.t
        self.fetch.return_value=({'data':{'player':dict(name='private-placeholder'),'stats':self.doc['stats']}},{})
        self.assertTrue(p.idle(c,s,t))
        self.assertEqual(p.telemetry(c)['result'],'Missing player identity')
        self.assertEqual(p.telemetry(c)['problems'],{'Missing player identity':1})
        self.assertNotIn('private-placeholder',str(p.telemetry(c)))
        self.assertNotIn('tournament',self.get()['summary84'])
        with c:
            r.remove(c,'cap:tournament details')
            p.add_bulk(c,s,self.m,t+300,t)
        self.fetch.return_value=({'data':{'tournament':{'key':'domestic','formats':['oneday']}}},{})
        self.assertTrue(p.idle(c,s,t+3))
        self.assertEqual(self.fetch.call_args.args[2],'tournament details')
        self.assertFalse(p.idle(c,s,t+5))
        self.assertEqual(self.fetch.call_count,2)
        self.assertEqual(p.telemetry(c)['bulk']['tournament details']['result'],'Parsed')
        self.fetch.return_value=({'data':dict(player_key='y',stats=dict(batting=dict(runs=11)))},{})
        self.assertTrue(p.idle(c,s,t+62))
        self.assertEqual(self.get('y')['summary84']['tournament']['stats']['batting']['runs'],11)
        self.assertNotIn('tournament',self.get()['summary84'])
        self.assertFalse(r.get(c,'playerFaultStreak84'))
    def test_fault_backoff(self):
        self.m['people'].update({name:dict(name=name) for name in 'zwq'})
        self.m['squad'][0].extend('zwq')
        self.save()
        self.fetch.return_value=({'data':{'stats':{'batting':{'runs':0}}}}, {})
        with patch.object(p.time,'time',return_value=self.t) as tick:
            for delay in (0,61,122):
                tick.return_value=self.t+delay
                self.assertTrue(p.idle(self.c,self.s,self.t+delay))
            tick.return_value=self.t+200
            self.assertFalse(p.idle(self.c,self.s,self.t+200))
            self.assertEqual(self.fetch.call_count,3)
            self.assertAlmostEqual(p.telemetry(self.c)['retry'],self.t+422)
    def test_no_identifiers_in_receipts(self):
        data={'player':{'key':'sensitive-ref','name':'private-customer','gender':'female'},
              'tournament_key':'otherref','otherref':True,'stats':{'batting':{'runs':99999}}}
        flags=p.signals(data,'otherref','sensitive-ref')
        self.assertTrue(flags['playerConfirmed'] and flags['tournamentConfirmed'])
        self.assertEqual(flags['stats'],{'batting':'object'})
        for private in ('sensitive-ref','otherref','private-customer','female','99999'):
            self.assertNotIn(private,str(flags))
        data['stats']['batting']['player_key']='other'
        with self.assertRaises(r.PlayerPayload):p.project(data,'otherref','sensitive-ref','female',self.t)
    def test_expiry_diagnostic(self):
        self.fetch.return_value=({'data':self.doc,'cache':{'expires':'unexpected'}},{})
        p.idle(self.c,self.s,self.t)
        self.assertEqual(p.telemetry(self.c)['result'],'Invalid player expiry')
        self.assertNotIn('tournament',self.get()['summary84'])
    def test_collector(self):
        with patch.object(col,'recover72'),patch.object(col,'one_check73',return_value=False),patch.object(col,'pressure',return_value=False),patch('rz_push72.apply_one',return_value=False),patch('rz_push72.maintain'):
            r.put(self.c,'swept',self.t)
            self.assertEqual(col.step(self.c),.32)
        self.assertIn('tournament',self.get()['summary84'])
