"""Offline scheduler acceptance. No profile, credentials, trial access or internet required.
Real archived IPL scoring prefixes re-encoded with artificial IDs and shifted receipt clocks.
Every number here measures execution, never predictive quality or live timing.
"""
import ctypes, json, os, tempfile, time, unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
import core, major_live as live, major_cache as cache, major_http as http, major_schedule as jobs, world

GAMES=(1473454,1473455,1473457)
WICKETS=(41,64,46)

def iso(t):return datetime.fromtimestamp(t,timezone.utc).isoformat()

def recorded(game,count,start,inning=1):
    obj=world.raw(str(game))
    info=obj['info']
    names=info['teams']
    sides={t:game*10+i+1 for i,t in enumerate(names)}
    players={name:game*100+i+1 for i,name in enumerate(sorted(info['registry']['people']))}
    d=dict(id=game,type='T20',status=('1st Innings','2nd Innings')[inning-1],live=1,
        starting_at=iso(start),localteam=dict(id=sides[names[0]],name=names[0],women=False),
        visitorteam=dict(id=sides[names[1]],name=names[1],women=False),
        venue=dict(id=game,name=info['venue']),league=dict(id=10,name=info['event']['name']),
        season_id=101,super_over=False,follow_on=False,lineup=[],balls=[],runs=[])
    for team,roster in info['players'].items():
        d['lineup'].extend(dict(id=players[p],fullname=p,lineup=dict(fixture_id=game,team_id=sides[team])) for p in roster)
    for n,inn in enumerate(obj['innings'][:inning],1):
        runs=lost=legal=0
        team=sides[inn['team']]
        attempts=[b for o in inn['overs'] for b in o['deliveries']]
        for i,b in enumerate(attempts[:count] if n==inning else attempts,1):
            x=b.get('extras',{})
            assert not x.get('penalty')
            nb=x.get('noballs',0)
            wicket=bool(b.get('wickets'))
            wide=x.get('wides',0)
            bat=b['runs']['batter']
            value=dict(id=i,runs=bat,wide=wide,noball=bool(nb),noball_runs=nb,bye=x.get('byes',0),leg_bye=x.get('legbyes',0),
                       is_wicket=wicket,name='1 no ball + '+str(bat)+' runs' if nb else str(wide)+' Wide' if wide else 'Wicket' if wicket else str(bat)+' Run')
            d['balls'].append(dict(id=1000*n+i,team_id=team,fixture_id=game,scoreboard='S'+str(n),score=value,score_id=i,
                batsman_id=players[b['batter']],bowler_id=players[b['bowler']],
                batsman_one_on_creeze_id=players[b['batter']],batsman_two_on_creeze_id=players[b['non_striker']],
                updated_at=iso(start+1400+(n-1)*150+i),ball=str(legal//6)+'.'+str(1+legal%6)))
            runs+=b['runs']['total']
            legal+=int(not (wide or nb))
            lost+=int(wicket)
        d['runs'].append(dict(fixture_id=game,inning=n,score=runs,wickets=lost,
                              overs=str(legal//6)+'.'+str(legal%6),team_id=team))
    return d

def memory():
    if os.name!='nt':return None
    class Stats(ctypes.Structure):
        _fields_=[('size',ctypes.c_uint32),('faults',ctypes.c_uint32)]+[
            (k,ctypes.c_size_t) for k in ('peak','current','a','b','c','d','e','f')]
    s=Stats()
    s.size=ctypes.sizeof(s)
    proc=ctypes.c_void_p(-1)
    if not ctypes.windll.psapi.GetProcessMemoryInfo(proc,ctypes.byref(s),s.size):raise ctypes.WinError()
    return round(s.peak/1048576,2)

class Scheduler(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(core,'DATA',Path(tmp)))
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE='1'))
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('offline only')))
        self.enterContext(patch.object(live,'enabled',return_value=True))
        self.enterContext(patch.object(http,'pin',return_value='offline-test'))
        self.enterContext(patch.object(http,'STOP',time.time()+86400))
        self.fetch=self.enterContext(patch.object(http,'fetch'))
        core.init()
        with core.db() as c:
            c.execute("insert into major_ctl values(1,'offline-test',?,1,null,'',0,0,0,null,'Major scoped')",(time.time()+86400,))
        self.start=int(time.time())-1471
    def poll(self,items,pages=1):
        self.fetch.return_value=items,dict(ms=0,pages=pages)
        with core.db() as c:c.execute("update major_ctl set next_live=0")
        self.assertTrue(live.tick())
    def read(self,k):
        with core.db() as c:
            return json.loads(c.execute('select detail from major_fixtures where id=?',(k,)).fetchone()[0])
    def test_recorded_multi(self):
        metrics=[]
        requests=0
        db=core.DATA/'crease.db'
        start_size=db.stat().st_size
        for offset in range(-1,4):
            # Each update clock is shared only within its fixture. Identical delivery IDs
            # intentionally recur across the three different matches.
            items=[recorded(k,n+offset,self.start) for k,n in zip(GAMES,WICKETS)]
            cpu=time.process_time()
            wall=time.perf_counter()
            self.poll(items)
            metrics.append([round(1000*(time.perf_counter()-wall),1),round(1000*(time.process_time()-cpu),1)])
            requests+=1
            with core.db() as c:
                if offset==-1:
                    self.assertEqual(live.status(c,fixture=GAMES[0])['detail']['id'],GAMES[0])
                counts=cache.overview(c,time.time())
                self.assertEqual((counts['live'],counts['updating']),(3,3))
                self.assertEqual(c.execute('select count(*) from live_receipts').fetchone()[0],0)
                for item in items:
                    r=self.read(item['id'])
                    self.assertTrue(r['eligible'],r['diagnostics'])
                    self.assertEqual(r['periods'][0]['runs'],item['runs'][0]['score'])
                    self.assertEqual(r['events'][-1]['wicket'],offset==0)
                    self.assertEqual(r['last_roles'][0],item['balls'][-1]['batsman_id'])
                self.assertEqual(c.execute('select count(*) from major_audit').fetchone()[0],3*requests)
        with core.db() as c:
            delays=[round(r[0],2) for r in c.execute('select (issued-received)*1000 from sm_publication join sm_shadow using(seq)')]
            per_fixture=dict(c.execute("select fixture,count(*) from sm_shadow join sm_publication using(seq) group by fixture"))
            shadows=dict(c.execute("select fixture,count(*) from situation_log join situation_issue using(id) group by fixture"))
            self.assertEqual(shadows,per_fixture)
            self.assertEqual(sum(shadows.values()),15)
            counts['shadows']=shadows
            counts['shadow_lag_ms']=[round(1000*(a-b),2) for a,b in c.execute('select t.issued,m.received from situation_log s join situation_issue t using(id) join sm_shadow m on m.seq=s.base')]
            self.assertEqual(set(per_fixture),set(GAMES),counts)
            self.assertEqual(requests,self.fetch.call_count)
            print(json.dumps(dict(wall_cpu_ms=metrics,peak_process_mib=memory(),db_growth=db.stat().st_size-start_size,
                       issued_lag_ms=delays,issues=per_fixture,requests=requests,counts=counts)))
    def test_isolation_and_rollover(self):
        a,b,d=[recorded(k,40,self.start) for k in GAMES]
        self.poll([a,b,d])
        a['balls'].append(dict(a['balls'][-1]))
        b['balls'][2],b['balls'][3]=b['balls'][3],b['balls'][2]
        d['balls'][0]['score']['runs']+=1
        d['runs'][0]['score']+=1
        self.poll([a,b,d])
        self.assertEqual(self.read(GAMES[0])['duplicates'],1)
        self.assertFalse(self.read(GAMES[1])['eligible'])
        self.assertTrue(self.read(GAMES[2])['changed'])
        self.assertFalse(self.read(GAMES[0])['changed'])
        # Accelerate only the fixture's receipt coordinates for the transition test.
        chase=recorded(GAMES[0],6,int(time.time())-1560,2)
        self.poll([chase,b,d])
        self.assertEqual(self.read(GAMES[0])['target'],chase['runs'][0]['score']+1)
        self.assertIsNone(self.read(GAMES[2])['target'])
        with core.db() as c:
            self.assertEqual(c.execute("select count(*) from sm_publication join sm_shadow using(seq) where fixture=? and inning=1",(GAMES[0],)).fetchone()[0],1)
    def test_pages_reschedule_and_results(self):
        a,b=[recorded(k,36,self.start) for k in GAMES[:2]]
        self.poll([a],2)
        with core.db() as c:
            self.assertEqual(c.execute("select page from major_pages where kind='live'").fetchone()[0],2)
            live.setup(c)
        self.poll([b],2)
        self.assertEqual(self.fetch.call_args.args[2],2)
        with core.db() as c:
            self.assertEqual(cache.overview(c,time.time())['updating'],2)
            upcoming=recorded(GAMES[2],0,self.start)
            upcoming.update(runs=[],balls=[],lineup=[],live=False,status='NS',starting_at=iso(time.time()+600))
            cache.store(c,upcoming,time.time())
            self.assertTrue(jobs.prepare_one(c,time.time()))
            self.assertTrue(cache.brief(c,GAMES[2])['provisional'])
            upcoming['starting_at']=iso(time.time()+86401)
            cache.store(c,upcoming,time.time())
            self.assertFalse(cache.brief(c,GAMES[2]))
        x=recorded(GAMES[2],38,self.start)
        self.poll([x])
        self.assertEqual(self.read(GAMES[2])['status'],'Live')
        self.poll([dict(x,status='Rain',live=False)])
        self.assertFalse(self.read(GAMES[2])['eligible'])
        self.assertEqual(self.read(GAMES[2])['status'],'Live')
        x.update(status='Aban.',live=False)
        self.poll([x])
        self.poll([dict(x,note='Corrected result')])
        with core.db() as c:
            self.assertEqual(c.execute('select count(*) from major_results where fixture=?',(GAMES[2],)).fetchone()[0],2)
            self.assertEqual(c.execute('select count(*) from sm_publication join sm_shadow using(seq) where fixture=?',(GAMES[2],)).fetchone()[0],1)
            self.assertEqual(self.read(GAMES[2])['status'],'Completed')
    def test_failure_backoff_cooldown_fairness(self):
        items=[recorded(k,40,self.start) for k in GAMES]
        items[0]['venue_id']=-1
        self.poll(items)
        with core.db() as c:
            now=time.time()
            h=cache.overview(c,now)
            self.assertEqual((h['live'],h['updating'],h['deferred']),(3,2,1))
            jobs.defer(c,GAMES[2],now,'Missing detail')
            cfg=live._ctl(c)
            cfg['next_schedule']=now+100
            self.assertEqual(live.due(c,cfg,now),('detail',GAMES[2]))
            c.execute("insert into major_calls(started,finished,http,retry,reason) values(?,?,429,?,'Rate limited')",(now,now,now+80))
            self.assertEqual(live.due(c,cfg,now),('',None))
            self.assertEqual(cache.overview(c,now)['deferred'],3)
            self.assertEqual(live.due(c,cfg,now+81),('live',None))
            c.execute('delete from major_calls')
        with jobs.exclusive() as held:
            self.assertTrue(held)
            self.assertIsNone(live.tick())
        self.poll([recorded(k,41,self.start) for k in GAMES])
        with core.db() as c:self.assertEqual(cache.overview(c,time.time())['updating'],3)

    def test_conflict_thin_feed_and_downtime(self):
        a,b,d=[recorded(k,40,self.start) for k in GAMES]
        thin=dict(b,balls=[])
        self.poll([a,dict(a,status='2nd innings'),thin,d])
        with core.db() as c:
            h=cache.overview(c,time.time())
            self.assertEqual((h['live'],h['eligible'],h['deferred']),(3,1,2))
            self.assertEqual([r[0] for r in c.execute('select fixture from sm_shadow')],[GAMES[2]])
            cache.store(c,dict(b,status='Finished',live=False),time.time())
            cache.store(c,b,time.time(),True)
            self.assertEqual(c.execute('select status from major_fixtures where id=?',(GAMES[1],)).fetchone()[0],'Completed')
            self.assertEqual(c.execute('select count(*) from sm_shadow where fixture=?',(GAMES[1],)).fetchone()[0],0)

if __name__=='__main__':unittest.main()
