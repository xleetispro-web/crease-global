"""Isolated offline Play acceptance checks. No professional DB, session or provider."""
import unittest,tempfile,time,sqlite3,contextlib,concurrent.futures,json
from pathlib import Path
import playdb as db
import playrules as law
from playrules import Problem,uid
FLAGS={k:not k.endswith('voice_enabled') for k in db.FLAGS}
NOW=1800000000
def setup(path):
    db.dispatch(path,'','',dict(op='settings',flags=FLAGS,reason='Offline test only'),True,True,NOW)
def fixture(**kw):
    return dict(dict(key=uid(),visibility='public',consent=True,ground='North Oval',city='Pune',start=NOW,
      zone='Asia/Kolkata',format='tennis',rules=dict(size=4,overs=20),teams=[dict(name='Pune Comets',players=['Sahil','Om','Jay','Akshay']),
      dict(name='Nashik Royals',players=['Arjun','Krish','Dev','Shiv'])]),**kw)
class Play(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'play.db';setup(self.path)
        self.now=NOW
        self.ids=[self.do('enrol',a,consent=True,adult=a!='minor')['user'] for a in ('a','b','c','minor')]
    def do(self,op,user='a',sid=None,**q):
        return db.dispatch(self.path,user,sid or user,dict(op=op,**q),user=='owner',user=='owner',self.now)
    def game(self,**kw):
        self.i=self.do('fixture',**fixture(**kw))['id']
        self.rev=0
        self.a,self.b=self.do('record',id=self.i)['match']['squads']
        self.epoch=self.do('acquire',id=self.i)['epoch']
    def action(self,t,d=None,review=False,**kw):
        q=dict(id=self.i,rev=self.rev,key=uid(),epoch=self.epoch,type=t,data=d or {},reason='Official correction')
        if review:q['previewHash']=self.do('preview',**q)['previewHash']
        self.last=q
        v=self.do('commit',**q);self.rev=v['rev']
        return v['state']
    def start(self):
        self.game()
        return self.action('start',dict(toss=0,decision='bat',striker=self.a[0],partner=self.a[1],bowler=self.b[0]))
    def test_stream_revision_and_denial(self):
        import asyncio,playroute,stream43
        from types import SimpleNamespace
        from unittest.mock import patch
        self.game(visibility='private',ground='West Green')
        private=self.i
        self.start()
        async def run():
            g=SimpleNamespace(secure=True,beta_host='test.invalid',accepts=lambda e:True)
            h=stream43.Hub(SimpleNamespace(gateway=g))
            h.website_access=lambda env=None:True
            h.closed=False;h.limit=16
            srv=await asyncio.start_server(h.accept,'127.0.0.1',0)
            async def subscribe(i,origin='test.invalid',expected=200):
                r,w=await asyncio.open_connection('127.0.0.1',srv.sockets[0].getsockname()[1])
                sockets.append(w)
                w.write(('GET /play/change/'+i+' HTTP/1.1\r\nHost: test.invalid\r\nAccept: text/event-stream\r\nOrigin: https://'+origin+'\r\nX-Crease-Peer: 192.0.2.12\r\n\r\n').encode())
                self.assertIn(str(expected).encode(),await asyncio.wait_for(r.readline(),2))
                return r
            sockets=[]
            try:
                await subscribe(private,expected=403)
                await subscribe(self.i,'other.invalid',403)
                streams=[await subscribe(self.i) for _ in range(3)]
                for r in streams:await asyncio.wait_for(r.readuntil(b'data: 1\n\n'),2)
                self.action('ball',dict(runs=2))
                for r in streams:await asyncio.wait_for(r.readuntil(b'data: 2\n\n'),2)
                self.do('settings','owner',flags=dict(play_enabled=False),reason='Stop rollout')
                for r in streams:self.assertEqual(await asyncio.wait_for(r.read(),2),b'')
            finally:
                for w in sockets:w.close()
                srv.close();await srv.wait_closed()
                h.closed=True;h.pool.shutdown();h.http.close()
        with patch.object(playroute,'path',return_value=self.path):
            asyncio.run(run())
    def test_nav_not_authority(self):
        import playdb,tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'play.db'
            self.assertFalse(playdb.show_link(path))
            setup(path)
            self.assertTrue(playdb.show_link(path))
            playdb.dispatch(path,'','',dict(op='settings',flags={'play_enabled':False},reason='Pause rollout'),True,True)
            self.assertFalse(playdb.show_link(path))
            with self.assertRaises(playdb.Problem):playdb.dispatch(path,'','',dict(op='home'))
    def test_privacy_and_flags(self):
        self.game(visibility='private')
        self.assertFalse(self.do('search','')['items'])
        for user in ('','b','minor'):
            with self.assertRaises(Problem):self.do('record',user,id=self.i)
        for user in ('','minor'):
            with self.assertRaises(Problem):self.do('fixture',user,**fixture(overlap=True))
        with self.assertRaises(Problem):self.do('settings','b',flags=FLAGS,reason='not owner')
        self.do('settings','owner',flags={'play_enabled':False},reason='shutdown')
        with self.assertRaises(Problem):self.do('acquire',id=self.i)
    def test_atomic_invite(self):
        self.game(visibility='private')
        token=self.invite()
        with self.assertRaises(Problem):self.do('redeem','c',token=token)
        def redeem(n):
            try:return self.do('redeem','b',token=token)['id']
            except Problem:return ''
        with concurrent.futures.ThreadPoolExecutor(2) as pool:self.assertEqual(sorted(pool.map(redeem,[1,2])),['',self.i])
        self.assertNotIn(token,str(self.do('record',id=self.i)))
        self.assertNotIn(token,str(self.do('home','owner')))
        self.assertEqual(self.do('record','b',id=self.i)['role'],'scorer')
        self.revoke()
        with self.assertRaises(Problem):self.do('record','b',id=self.i)
        token=self.invite();self.now+=86401
        with self.assertRaises(Problem):self.do('redeem','b',token=token)
    def invite(self):return db.dispatch(self.path,'a','a',dict(op='invite',id=self.i,role='scorer',user=self.ids[1]),now=self.now)['invite'].split('#')[1]
    def revoke(self):return db.dispatch(self.path,'a','a',dict(op='invite',id=self.i,revoke=True,user=self.ids[1]),now=self.now)
    def test_session_fence(self):
        self.start()
        with self.assertRaises(Problem):self.do('acquire',sid='second',id=self.i)
        self.now+=46
        self.do('acquire',sid='second',id=self.i)
        with self.assertRaises(Problem):self.action('ball',{'runs':4})
        self.assertEqual(self.do('record',id=self.i)['rev'],1)
    def test_replay_15th_over(self):
        self.start()
        for n in range(85):
            data=dict(runs=2 if n==26 else 0)
            if not n%6:data['bowler']=self.b[n//6%2]
            self.action('ball',data)
        self.assertEqual(self.do('commit',**self.last)['duplicate'],86)
        x=self.do('record',id=self.i)['events'][27]
        self.assertEqual((x['over'],x['slot']),(5,3))
        state=self.action('edit',dict(id=x['id'],value=dict(runs=6)),True)['innings'][0]
        self.assertEqual((state['runs'],state['graph'][-1][1],state['bowl'][self.b[0]]['runs'],state['bat'][self.a[0]]['runs']),(6,6,6,6))
        for t,n in [('undo',2),('redo',6)]:
            self.assertEqual(self.action(t,review=True)['innings'][0]['runs'],n)
        for value in [dict(runs=1),dict(wicket='bowled')]:
            with self.assertRaises(Problem):self.action('edit',dict(id=x['id'],value=value),True)
        self.assertEqual(self.do('history',id=self.i)['revision'],89)
    def test_custom_legal_and_wicket(self):
        self.start()
        for d in [dict(extra='wide',plus=2),dict(extra='noball',runs=4)]:self.action('ball',d)
        with self.assertRaises(Problem):self.action('ball',dict(wicket='caught',fielder=self.b[0]))
        s=self.action('ball',dict(extra='noball',by='legbye',plus=1,wicket='run out',out=self.a[1],fielder=self.b[2]))['innings'][0]
        self.assertEqual((s['runs'],s['wickets'],s['legal'],s['free'],s['striker']),(10,1,0,True,None))
        self.action('replace',dict(striker=self.a[2]))
        self.action('ball',dict(extra='bye',plus=3))
        s=self.action('ball',dict(extra='legbye',plus=1))['innings'][0]
        self.assertEqual((s['runs'],s['legal'],s['bowl'][self.b[0]]['runs']),(14,2,9))
        self.action('retire',dict(player=self.a[2],how='retired hurt'),True)
        self.assertTrue(self.do('history',id=self.i)['consistent'])
    def test_replace_over_and_reflow(self):
        self.start()
        for _ in range(6):self.action('ball')
        x=self.do('record',id=self.i)['events'][1]
        with self.assertRaises(Problem):self.action('over',dict(id=x['id'],rows=[{}]),True)
        self.action('over',dict(id=x['id'],rows=[dict(extra='wide')]+[dict(runs=2)]*6),True)
        x=self.do('record',id=self.i)['events'][1]
        self.action('void',dict(id=x['id']),True)
        x=self.do('record',id=self.i)['events'][1]
        s=self.action('insert',dict(id=x['id'],where='before',value=dict(extra='wide')),True)
        self.assertEqual(s['innings'][0]['runs'],13)
        self.assertTrue(self.do('history',id=self.i)['consistent'])
    def test_chase_and_restore(self):
        self.start();self.action('ball',dict(runs=4));self.action('end',review=True)
        self.action('start',dict(striker=self.b[0],partner=self.b[1],bowler=self.a[0]))
        self.assertEqual(self.action('ball',dict(runs=6))['winner'],1)
        event=self.do('record',id=self.i)['events'][1]
        s=self.action('edit',dict(id=event['id'],value=dict(runs=6)),True)
        self.assertEqual(s['innings'][1]['target'],7)
        self.assertEqual(self.action('end',review=True)['result'],'Tie')
        with self.assertRaises(Problem):self.do('export','',id=self.i)
        for op in ('verify','reopen','verify'):
            x=self.do(op,id=self.i,key=uid(),rev=self.rev,reason='Score confirmed')
            self.rev=x['rev']
            rows=self.do('record',id=self.a[0])['native']
            self.assertEqual(len(rows),int(op=='verify'))
            if rows:self.assertEqual(rows[0]['rev'],self.rev)
        self.assertEqual(self.do('export','',id=self.i)['rev'],self.rev)
        with self.assertRaises(Problem):self.action('ball')
        recover=self.path.with_name('restored.db')
        self.assertEqual(db.backup(self.path,recover),self.rev)
        self.path=recover
        self.assertTrue(self.do('history',id=self.i)['consistent'])
    def test_captain_and_external(self):
        p=self.do('profile',name='Jay',role='bowler',public=True,consent=True)['id']
        team=self.do('team',name='Warriors',player=p,public=True)['id']
        row=dict(team=team,player=p,source='club',game='final-1',runs=3,balls=4,wickets=1)
        with self.assertRaises(Problem):self.do('import','b',id=p,proof='Club register',consent=True,rows=[row])
        with self.assertRaises(Problem):self.do('import',id=p,proof='',rows=[row])
        refs=[self.do('import',id=x,proof='Club register',consent=True,rows=[row])['ref'] for x in [p,team]]
        self.assertFalse(self.do('record','',id=p)['external'])
        with self.assertRaises(Problem):self.do('decide','b',ref=refs[0],status='approved')
        self.do('decide','owner',ref=refs[0],status='approved',reason='Checked scorebook')
        with self.assertRaises(Problem):self.do('decide','owner',ref=refs[1],status='approved',reason='Duplicated scorebook')
        self.assertEqual(len(self.do('export',id=team)['external']),1)
        with self.assertRaises(Problem):self.do('export','b',id=team)
        self.do('decide','owner',ref=refs[0],withdraw=True,reason='Withdrawn')
        self.assertFalse(self.do('record',id=team)['external'])
    def test_dm(self):
        with self.assertRaises(Problem):self.do('dm',id=self.ids[3])
        ref=self.do('dm',id=self.ids[1])['ref']
        with self.assertRaises(Problem):self.do('send',id=ref,body='Hi')
        self.do('decide','b',ref=ref,status='approved')
        self.do('send',id=ref,body='Practice at six')
        self.assertEqual(self.do('messages','b',id=ref)['unread'],1)
        for who in ['c','owner','minor','']:
            with self.assertRaises(Problem):self.do('messages',who,id=ref)
        self.do('block','b',id=self.ids[0])
        with self.assertRaises(Problem):self.do('messages',id=ref)
    def test_weather_and_pair(self):
        import rz_live66,match_weather49
        for league,venue in [('Big Bash League 2026-2027','Sydney Showground'),('Vijay Hazare Trophy, 2026-27','Dr PVG Raju Sports Complex'),('Vijay Hazare Trophy, 2026-27','Dr. Y.S.Rajashekar Reddy Cricket Stadium')]:
            import test_weather49 as wx
            site=match_weather49.location(dict(mid='abc',ground='new',venue=venue,league=league))
            self.assertIn(site,match_weather49.GROUNDS)
            card=match_weather49.project(wx.frame(wx.TS,site),dict(status='Live',start=wx.TS,format='T20'),site,wx.TS)
            self.assertGreater(len(card['hours']),0)
        self.assertFalse(match_weather49.location(dict(mid='abc',ground='new',venue='Sydney Showground',league='Different Cup')))
        b=dict(batter='a',bowler='z',runs=0,bat=0,legal=True)
        self.assertEqual(rz_live66.pair_line(dict(striker='a',bowler='z'),[b,dict(b,bat=4,runs=4,boundary=True),dict(b,batter='b')]),
            dict(attempts=2,legal=2,dots=1,boundaries=1,runs=4))

    def test_custom_overs_and_last_stand(self):
        self.game(rules=dict(size=2,overs=2,balls=3,last=True))
        self.action('start',dict(toss=1,decision='field',striker=self.a[0],partner=self.a[1],bowler=self.b[0]))
        s=self.action('ball',dict(wicket='bowled'))['innings'][0]
        self.assertEqual((s['striker'],s['partner']),(self.a[1],None))
        self.action('ball',dict(runs=1))
        self.action('ball')
        with self.assertRaises(Problem):self.action('ball',dict(bowler=self.b[0]))
        v=self.action('ball',dict(bowler=self.b[1],wicket='caught',fielder=self.b[0]))
        self.assertEqual(v['innings'][0]['reason'],'All out')
    def test_unlisted_not_a_capability_and_rate(self):
        self.game(visibility='unlisted')
        for user in ('b',''):
            with self.assertRaises(Problem):self.do('record',user,id=self.i)
        token=self.invite()
        self.revoke()
        for _ in range(10):
            with self.assertRaises(Problem):self.do('redeem','b',token=token)
        with self.assertRaises(Problem) as err:self.do('redeem','b',token=token)
        self.assertEqual(err.exception.code,429)
    def test_roster_chat_and_transfer(self):
        team=self.do('team',name='Phoenix',public=True)['id']
        for a in ('b','c'):
            player=self.do('profile',a,name='Player '+a,role='batter',public=True,consent=True)['id']
            link=self.do('join',a,id=team,player=player)
            self.do('decide',ref=link['ref'],status='approved')
        r=db.dispatch(self.path,'a','a',dict(op='transfer',user=self.ids[1],id=team),now=self.now)
        self.do('decide','b',ref=r['ref'],status='approved')
        self.assertEqual(self.do('record',id=team)['role'],'member')
        self.assertEqual(self.do('record','b',id=team)['role'],'captain')
        self.do('send',id=team,body='Toss in ten')
        self.assertEqual(self.do('messages','c',id=team)['unread'],1)
        self.do('leave','c',id=team)
        with self.assertRaises(Problem):self.do('messages','c',id=team)
    def test_adjust_super_and_pause(self):
        self.game(rules=dict(size=4,overs=2,tie='super'))
        for n in range(4):
            a,b=(self.a,self.b) if n in (0,3) else (self.b,self.a)
            self.action('start',dict(toss=0,decision='bat',striker=a[0],partner=a[1],bowler=b[0]))
            if not n:
                self.action('pause')
                with self.assertRaises(Problem):self.action('ball')
                self.action('resume')
            self.action('ball',dict(runs=2))
            s=self.action('end',review=True)
        self.assertEqual(s['result'],'Tie')
    def test_authorized_target(self):
        self.start()
        self.action('ball',dict(runs=6))
        self.action('end',review=True)
        self.action('start',dict(striker=self.b[0],partner=self.b[1],bowler=self.a[0]))
        with self.assertRaises(Problem):self.action('adjust',dict(target=4,limit=6,source=''),True)
        self.action('adjust',dict(target=4,limit=6,source='Umpire sheet'),True)
        self.assertEqual(self.action('ball',dict(runs=4))['winner'],1)
    def test_tournament_reopen(self):
        teams=[self.do('team',name=n,public=True)['id'] for n in ['North','South']]
        spec=fixture()
        for t,k in zip(spec['teams'],teams):t['id']=k
        self.game(teams=spec['teams'])
        cup=self.do('tournament',teams=teams,matches=[self.i],name='City Cup',public=True)['id']
        self.action('start',dict(toss=0,decision='bat',striker=self.a[0],partner=self.a[1],bowler=self.b[0]))
        self.action('ball',dict(runs=1))
        self.action('end',review=True)
        self.action('start',dict(striker=self.b[0],partner=self.b[1],bowler=self.a[0]))
        self.action('ball',dict(runs=2))
        for op in ('verify','reopen'):
            v=self.do(op,id=self.i,key=uid(),rev=self.rev,reason='Umpire review');self.rev=v['rev']
            r=self.do('record','',id=cup)['points']
            self.assertEqual(r[0]['points'],2 if op=='verify' else 0)
            if op=='verify':self.assertEqual(r[0]['nrr'],6)
    def test_public_reader_invalidation(self):
        import playroute
        reader=playroute.PublicReads()
        self.start()
        try:
            q=dict(op='record',id=self.i)
            data=reader.query(self.path,q)
            self.assertFalse(data['role'] or data['mine'] or 'roles' in data or 'invites' in data)
            data['rev']=888
            self.assertEqual(reader.query(self.path,q)['rev'],1)
            self.action('ball',dict(runs=2))
            self.assertEqual(reader.query(self.path,q)['rev'],2)
            with self.assertRaises(Problem):reader.query(self.path,dict(op='messages',id=self.i))
            with contextlib.closing(db.connect(self.path)) as c:
                c.execute('update objects set public=0 where id=?',(self.i,))
                with self.assertRaises(Problem):reader.query(self.path,q)
                c.execute('update objects set public=1 where id=?',(self.i,))
            self.assertEqual(reader.query(self.path,q)['rev'],2)
            self.do('settings','owner',flags=dict(play_enabled=False),reason='Stop rollout')
            with self.assertRaises(Problem):reader.query(self.path,q)
        finally:reader.close()
    def test_handler_limits(self):
        import playroute,io
        from unittest.mock import patch
        from types import SimpleNamespace
        server=SimpleNamespace(ORIGIN='https://localhost',page_access=lambda e:401)
        env={'PATH_INFO':'/api/play/v1','crease.private':False,'crease.external':False,'REQUEST_METHOD':'POST',
             'HTTP_ORIGIN':'https://other.invalid','HTTP_X_CREASE_CLIENT':'web','CONTENT_TYPE':'application/json','wsgi.input':io.BytesIO(b'{}')}
        def call(**e):return playroute.handle(server,dict(env,**e),lambda status,*args:status[:3])
        self.assertEqual(call(),'403')
        self.assertEqual(call(HTTP_ORIGIN=server.ORIGIN,CONTENT_LENGTH='100000'),'413')
        self.assertEqual(call(PATH_INFO='/play/owner',REQUEST_METHOD='GET'),'404')
        self.assertEqual(call(**{'crease.private':True}),'403')
        self.assertEqual(call(REQUEST_METHOD='GET',QUERY_STRING='op=redeem'),'422')
        with patch.object(playroute,'path',return_value=self.path):
            self.assertEqual(playroute.revision('CR-M-00000000'),None)
            self.game()
            self.assertEqual(playroute.revision(self.i),0)

class BrowserBoundary(unittest.TestCase):
    def setUp(self):
        import test_members44
        self.client=test_members44.Cohort()
        self.addCleanup(self.client.doCleanups)
        self.client.setUp()
        self.client.instant()
    def test_cookie_and_separation(self):
        import core,playroute
        x=self.client
        x.call(path='/play',status=404)
        self.assertFalse(playroute.path().exists())
        setup(playroute.path())
        x.call(path='/play/owner',status=403)
        x.call(path='/admin',status=403)
        self.assertIn(b'play/app.js',x.call(path='/play'))
        self.assertIn(b'api/play/v1',x.call(path='/play/app.js'))
        def call(op,status=200,**q):
            d=dict(op=op,**q)
            return x.call(d,path='/api/play/v1',status=status,CONTENT_LENGTH=str(len(json.dumps(d).encode())))
        call('enrol',401,consent=True)
        self.assertTrue(x.call(x.signup)['signedIn'])
        call('enrol',401,consent=True)
        with core.db() as c:
            c.execute('update account40 set verified=?',(time.time(),))
        call('enrol',consent=True,adult=True)
        i=call('fixture',**fixture(start=int(time.time())))['id']
        self.assertTrue(i.startswith('CR-M-'))
        call('settings',403,flags=FLAGS,reason='Forbidden')
        with core.db() as c:c.execute('update beta_accounts set generation=generation+1')
        call('acquire',401,id=i)
