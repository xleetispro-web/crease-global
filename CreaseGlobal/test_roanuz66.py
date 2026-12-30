"""Isolated Windows fixtures. No upstream requests or trial credentials."""
import json,sqlite3,time,unittest,os
from unittest.mock import patch
import roanuz66 as r,rz_collector66 as collector,rz_events66 as events,rz_socket66 as push
class Transport(unittest.TestCase):
    def test_https_dispatch(self):
        from unittest.mock import MagicMock
        import http.client
        link=MagicMock()
        reply=link.getresponse.return_value
        reply.status=200
        reply.read.return_value=b'{}'
        with patch.object(http.client,'HTTPSConnection',return_value=link) as connect:
            result=r.http(r.BASE,'/offline/',b'{}',{})
            self.assertEqual(result,(200,{},b'{}',2))
            self.assertEqual(connect.call_args.args,(r.BASE,))
            self.assertTrue(connect.call_args.kwargs['context'].check_hostname)
            link.request.assert_called_once_with('POST','/offline/',b'{}',{})
            link.close.assert_called_once()
            with self.assertRaises(ValueError):r.http('untrusted.invalid','/offline/')
            self.assertEqual(connect.call_count,1)

class Trial(unittest.TestCase):
    def setUp(self):
        self.c=c=sqlite3.connect(':memory:')
        self.addCleanup(c.close)
        self.enterContext(patch.object(r,'http',side_effect=AssertionError('offline')))
        r.init(c);self.t=t=time.time()
        self.assertEqual(r.status(c)['state'],'Waiting for credentials')
        self.q=dict(op='provider34',action='save',provider='roanuz',current='',confirm=True,project='offline-test',
            secret=os.urandom(24).hex(),settings=dict.fromkeys(r.FLAGS,False))
        self.q['settings'].update(end=t+7200,since='',keep='',reset='',allowance=None,included=True)
        with c:self.s=r.assign(c,self.q,'example.invalid',t)
    def test_activation67(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import rz_archive66 as archive
        c=self.c
        c.execute("delete from cg_ext_roanuz66")
        q={k:v for k,v in self.q.items() if k!='settings'}
        q.update(action='connect67',until='',retain='',confirmedUses=False)
        s=r.connect67(c,q,'example.invalid',self.t)
        self.assertFalse(any(s[k] for k in r.FLAGS))
        self.assertEqual(archive.trial_signal(c,self.t),0)
        with self.assertRaises(ValueError):
            r.connect67(c,dict(q,confirmedUses=True),'example.invalid',self.t)
        code='task:'+r.digest(['fixtures',[]])
        with patch.object(r,'fetch',return_value=({'data':{}},{})),patch.object(events,'calendar',return_value=[{}]):
            collector.perform(c,s,code,r.get(c,code),1,time.time())
        self.assertEqual(r.status(c)['state'],'Connection checked')
        self.assertFalse(list(r.listing(c,'fixture:')))
        r.connect67(c,q,'example.invalid',self.t)
        self.assertEqual(r.status(c)['state'],'Connection checked')
        end=int(self.t+7200)
        q.update(until=str(end),confirmedUses=True,secret='',project='')
        s=r.connect67(c,q,'example.invalid',self.t)
        self.assertTrue(all(s[k] for k in r.FLAGS))
        self.assertEqual(archive.trial_signal(c,self.t),end)
        self.assertEqual(archive.trial_signal(c,end+1),0)
        self.assertGreater(s['since'],0)
        self.assertIn('history',[r.get(c,row[0])['k'] for row in c.execute("select id from cg_ext_roanuz66 where id glob 'task:*'")])
        with TemporaryDirectory() as folder,patch.object(r.core,'DATA',Path(folder)):
            root=Path(folder)/'Exchange'
            (root/'.stfolder').mkdir(parents=True)
            cfg=dict(folder=str(root),transfer=True)
            rules=root/'.stignore'
            rules.write_bytes(b'!custom\n*\n')
            self.assertFalse(archive.enable_trial_channels(cfg,end))
            self.assertEqual(rules.read_bytes(),b'!custom\n*\n')
            original=b'!/disk38-Server.cg35\n!/disk38-Laptop.cg35\n*\n'
            rules.write_bytes(original)
            self.assertFalse(archive.enable_trial_channels(cfg,0))
            self.assertTrue(archive.enable_trial_channels(cfg,end))
            self.assertTrue(archive.enable_trial_channels(cfg,end))
            self.assertTrue(archive.route(cfg))
            self.assertEqual(rules.read_text().splitlines()[2:],['!/roan66.cg35','!/receipt66.cg35','*'])
            self.assertEqual((archive.wire.local()/'direct-before-roanuz67.txt').read_bytes(),original)

    def automatic68(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        directory=self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(r.core,'DATA',Path(directory)))
        with self.c:self.c.execute('delete from cg_ext_roanuz66')
        q={k:v for k,v in self.q.items() if k!='settings'}
        q['action']='connect68'
        return q
    def test_rolling_feed(self):
        import rz_archive66 as archive,rz_live66
        c,t=self.c,self.t
        q=self.automatic68()
        with patch('accounts40.reauth',side_effect=ValueError()):
            with self.assertRaises(ValueError):r.owner(c,q)
        self.assertFalse(r.scope(c))
        with patch('accounts40.reauth'),patch('hosting44.read',return_value=dict(policy=dict(online=True,primary='site.invalid'))):
            with self.assertRaises(ValueError):r.owner(c,dict(q,until=''))
            with self.assertRaises(ValueError):r.owner(c,dict(q,confirm=False))
            reply=r.owner(c,q)
        s=r.scope(c)
        self.assertEqual((s['end'],s['keep']),(0,0))
        self.assertTrue(all(s[k] for k in r.FLAGS))
        self.assertNotIn(q['secret'].encode(),r.enc(reply))
        self.assertEqual(reply['state'],'Connecting')
        self.assertIsNone(reply['cap'])
        self.assertTrue(collector.permitted(s,'history',t+10*86400))
        self.assertTrue(collector.permitted(s,'balls',t+10*86400))
        self.assertEqual(archive.trial_signal(c,t),int(t+259200))
        policy=dict(guests=True,online=True,maintenance=False,primary='site.invalid',until=t+86400)
        self.assertTrue(rz_live66.grant(c,policy,t))
        self.assertFalse(rz_live66.grant(c,dict(policy,primary='wrong.invalid'),t))
        with c:
            collector.bundle(c,s,'commentary',[{'id':'one'}],t)
            collector.bundle(c,s,'commentary',[{'id':'one'}],t+300)
            collector.bundle(c,s,'commentary',[{'id':'two'}],t+3600)
            self.assertEqual(sorted(e for k,v,b,e,n in r.listing(c,'batch:')),[t+259200,t+262800])
            collector.purge(c,t+259199)
            self.assertEqual(r.status(c)['pending'],2)
            collector.purge(c,t+259200)
            self.assertEqual(r.status(c)['pending'],1)
            self.assertEqual(r.status(c)['metrics']['expiredUnacknowledged'],1)
            collector.purge(c,t+262800)
            self.assertEqual(r.status(c)['pending'],0)
            collector.bundle(c,s,'commentary',[{'id':'new'}],t+345600)
            self.assertEqual(r.status(c)['pending'],1)
    def test_rolling_provider_bounds(self):
        c,t=self.c,self.t
        q=dict(self.q,action='connect68')
        del q['settings']
        r.put(c,'account',dict(left=0,reset=t+3600))
        s=r.connect68(c,q,'site.invalid',t)
        self.assertEqual(r.retention(s,t),self.s['end'])
        self.assertFalse(collector.permitted(s,'match',self.s['end']))
        self.assertEqual(collector.step(c),30)
        self.assertEqual(r.get(c,'account')['left'],0)
        with self.assertRaises(ValueError):r.connect68(c,q,'site.invalid',self.s['end']+1)
    def test_project_inactive(self):
        c,t=self.c,self.t
        q=self.automatic68()
        with c:s=r.connect68(c,q,'site.invalid',t)
        with patch.object(r,'http',return_value=(402,{},b'',0)) as probe:
            collector.step(c)
            self.assertTrue(r.scope(c)['blocked'])
            self.assertEqual(collector.step(c),30)
            self.assertEqual(probe.call_count,1)
    def test_private(self):
        self.assertNotIn(self.s['api'].encode(),self.c.execute("select v_body from cg_ext_roanuz66 where id='scope'").fetchone()[0])
        self.assertNotIn(self.s['project'].encode(),r.enc(r.status(self.c)))
        self.assertIsNone(r.status(self.c)['cap'])
        self.assertFalse(r.allowed(self.s,self.t+7300))
        self.q['settings'].update(forecast=True)
        with self.assertRaises(ValueError):r.assign(self.c,self.q,'example.invalid',self.t)
    def test_scope(self):
        import rz_live66
        policy=dict(primary='example.invalid',guests=True,online=True,maintenance=False,until=self.t+60)
        self.assertFalse(rz_live66.grant(self.c,policy,self.t))
        self.q['settings'].update(display=True)
        r.assign(self.c,self.q,'example.invalid',self.t)
        self.assertFalse(rz_live66.grant(self.c,dict(policy,primary='other.invalid'),self.t))
        self.assertTrue(rz_live66.grant(self.c,policy,self.t))
    def test_overs(self):
        b=dict(key='b1',innings='b_1',batting_team='b',entry_time=1000,ball_type='wide',
               batsman=dict(player_key='a',runs=0),non_striker_key='b',bowler=dict(player_key='c'),
               team_score=dict(ball_count=0,runs=1,extras=1,is_wicket=False),ball_play_status='played')
        z=dict(b,key='b2',entry_time=1001,ball_type='normal',team_score=dict(ball_count=1,runs=0,extras=0,is_wicket=False))
        p=events.page(dict(over=dict(index=dict(innings='b_1',over_number=1),balls=[z,b,b])))
        self.assertEqual([x['id'] for x in p['balls']],['b1','b2'])
        m=dict(periods=[dict(innings='b_1',legal=1,runs=1,wickets=0)])
        self.assertEqual(len(events.reconcile(m,[p])['b_1']),2)
        with self.assertRaises(ValueError):events.reconcile(m,[dict(p,over=2)])
        with self.assertRaises(ValueError):events.reconcile(m,[])
        with self.assertRaises(ValueError):events.event(dict(b,ball_play_status='decision_pending'),'b_1')
    def test_push(self):
        import gzip
        value=dict(match_key='offline')
        self.assertEqual(push.decode(gzip.compress(r.enc(value))),value)
        with self.assertRaises(ValueError):push.decode(b'[]')
        with self.assertRaises(ValueError):push.notice(self.c,self.s,set(),value)
    def sample_pull(self,mid='case1'):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        self.enterContext(patch.object(r.core,'DATA',Path(self.enterContext(TemporaryDirectory()))))
        balls={}
        for n in range(1,12):
            ref='e'+str(n)
            balls[ref]=dict(key=ref,innings='a_1',batting_team='a',overs=[(n-1)//6,(n-1)%6+1],entry_time=self.t-25+n,
                ball_type='normal',batsman=dict(player_key='A',runs=1),non_striker_key='B',bowler=dict(player_key='C'),
                team_score=dict(ball_count=1,runs=1,extras=0,is_wicket=False),ball_play_status='played',comment='example only')
        return dict(key=mid,format='test',gender='male',status='started',start_at=self.t-900,play_status='in_play',metric_group='MG100',
            teams={k:dict(key=k,name=k) for k in 'ab'},players={k:dict(player=dict(key=k,name=k)) for k in 'ABC'},
            play=dict(innings_order=['a_1'],live=dict(innings='a_1',last_ball_key='e11',striker_key='A',non_striker_key='B',bowler_key='C'),
                innings={'a_1':dict(score=dict(runs=11,balls=11),wickets=0)},related_balls=balls))
    def test_terminal_result_reuses_only_reconciled_delivery(self):
        c=self.c;s=dict(self.s,transfer=True,keep=self.t+8000,display=True,commentary=True)
        r.put(c,'scope',s)
        d=self.sample_pull('terminal');d['format']='t20'
        def ingest(delta):
            collector.accept(c,s,'match',['terminal'],d,self.t+delta)
        ingest(0)
        self.assertTrue(r.get(c,'complete:terminal'))
        r.put(c,'pending:terminal',{'rev':'prior'})
        d.update(status='completed',play_status='result')
        play=d['play'];play['live']['last_ball_key']='e12'
        play['innings']['a_1'].update(score=dict(runs=12,balls=12),is_completed=True)
        ingest(1)
        self.assertFalse(r.get(c,'complete:terminal'))
        self.assertFalse(r.get(c,'infer:terminal'))
        queue=[(v['args'],priority) for _,v,_,_,priority in r.listing(c,'task:') if v['k']=='balls']
        self.assertIn((['terminal','a_1_2'],1),queue)
        balls=play['related_balls']
        balls['e12']=dict(balls['e11'],key='e12',overs=[1,6],entry_time=self.t-1)
        real=balls.pop('e8')
        ingest(2)
        self.assertFalse(r.get(c,'complete:terminal'))
        balls['e8']=real
        ingest(3);ingest(4)
        self.assertTrue(r.get(c,'finished:terminal'))
        self.assertTrue(r.get(c,'infer:terminal'))
        self.assertEqual(r.get(c,'over:terminal:a_1_2')['balls'][-1]['id'],'e12')
        self.assertEqual(r.status(c)['metrics']['unique'],12)
        self.assertFalse([v for _,v,*_ in r.listing(c,'task:') if v['k']=='balls'])
    def test_match_and_socket_share_verified_prefix(self):
        import rz_live66
        c=self.c;s=dict(self.s,transfer=True,keep=self.t+8000,display=True,commentary=True)
        r.put(c,'scope',s)
        for mid in ('rest','socket'):
            data=self.sample_pull(mid)
            if mid=='socket':
                r.put(c,'live:'+mid,dict(mid=mid),self.t+300)
                for _ in range(2):push.notice(c,s,{mid},dict(data=data))
            else:
                for _ in range(2):collector.accept(c,s,'match',[mid],data,self.t)
            self.assertTrue(r.get(c,'complete:'+mid))
            self.assertFalse([v for _,v,*_ in r.listing(c,'task:') if v['args'][:1]==[mid]])
            self.assertEqual(len(list(r.listing(c,'over:'+mid+':'))),2)
            packet=rz_live66.detail(c,s,events.ident(mid),self.t+2)['match']
            self.assertEqual(packet['last52']['runs'],1)
            self.assertEqual(packet['currentRoles66'],dict(striker='A',non_striker='B',bowler='C'))
            self.assertNotIn('currentRoles66',rz_live66.detail(c,s,events.ident(mid),self.t+100)['match'])
            self.assertNotIn('forecast',packet)
            self.assertNotIn('last52',rz_live66.detail(c,s,events.ident(mid),self.t+100)['match'])
            self.assertNotIn('example only',str(packet))
        self.assertEqual(r.status(c)['metrics']['unique'],22)
    def test_sparse_and_corrected_match(self):
        c=self.c;s=dict(self.s,transfer=True,keep=self.t+8000,display=True,commentary=True)
        d=self.sample_pull();page=[v for v in d['play']['related_balls'].values() if v['overs'][0]==0]
        del d['play']['related_balls']['e2']
        collector.accept(c,s,'match',['case1'],d,self.t)
        self.assertFalse(r.get(c,'complete:case1'))
        self.assertFalse(r.get(c,'over:case1:a_1_2'))
        collector.over(c,s,'balls',['case1','FIRST-OVER'],dict(over=dict(index=dict(innings='a_1',over_number=1),balls=page),next_over_key='a_1_2'),self.t+2)
        self.assertTrue(r.get(c,'complete:case1'))
        self.assertFalse(r.get(c,'task:'+r.digest(['balls',['case1','a_1_2']])))
        d['play']['innings']['a_1']['score']['runs']=19
        collector.accept(c,s,'match',['case1'],d,self.t+3)
        self.assertFalse(r.get(c,'complete:case1'))
    def test_optional_card_isolated(self):
        d=self.sample_pull();d['weather']='Rain shower';d['venue']=dict(city='City',geolocation='12.33,77.1')
        d['players']['A']['score']={'1':dict(batting=dict(score=dict(runs=11,balls=11,innings_index='a_1')))}
        m=events.summary(d);card=events.support(d,m)
        self.assertEqual(card['players']['A']['1']['batting']['runs'],11)
        self.assertEqual(card['venue']['position'],[12.33,77.1])
        self.assertNotIn('example only',str(card))
        self.assertNotIn('weather',m)
        d['venue']['geolocation']='nan,77'
        self.assertNotIn('position',events.support(d,m)['venue'])
        collector.accept(self.c,self.s,'match',['case1'],d,self.t)
        self.assertFalse(list(r.listing(self.c,'batch:')))
        self.assertFalse(r.get(self.c,'card:case1'))
    def test_nonempty_month_consumed_once(self):
        c=self.c;t=self.t
        s=dict(self.s,transfer=True,since=t-90*86400,keep=t+8000)
        r.put(c,'scope',s)
        args=[r.day(t)[:7],'1'];code='task:'+r.digest(['history',args])
        collector.cards(c,s,'fixtures',args,dict(matches=[self.sample_pull()],next_page_key='2'),t)
        r.enqueue(c,'history',args,t,6)
        with patch.object(r,'fetch',side_effect=AssertionError('duplicate monthly read')) as mock:
            collector.perform(c,s,code,r.get(c,code),6,t+1)
            mock.assert_not_called()
        self.assertFalse(r.get(c,code))
        self.assertTrue(r.get(c,'task:'+r.digest(['history',[args[0],'2']])))
    def test_stumps_no_busy_poll(self):
        r.put(self.c,'summary:rest',dict(status='Live',phase='stumps',group='MG100',mid='rest'))
        self.assertEqual(collector.interval(self.c,'match',['rest'],self.t),300)
        r.put(self.c,'summary:rest',dict(status='Live',phase='in_play',group='MG100',mid='rest'))
        self.assertEqual(collector.interval(self.c,'match',['rest'],self.t),5)
    def test_bound_receipt_commits_before_next_flight(self):
        import rz_archive66 as a,rz_match69 as mx
        c=self.c;t=self.t
        s=dict(self.s,paused=False,transfer=True,keep=t+600)
        m=dict(ground='G',format='T20',gender='male',start=t)
        x=dict(scope=mx.cohort(m),until=t+540,ranks={})
        out=dict(ticket='t',hashes=['h'],until=t+400)
        ack=dict(report={'at':t},ticket='t',rows=1,context69={'mid':x,'other':dict(x,scope='wrong'),'bad':dict(x,until=None)})
        for k in ack['context69']:r.put(c,'summary:'+k,m,t+800)
        r.put(c,'flight',out);r.put(c,'batch:h',dict(keep=t+800),t+800);c.commit()
        with patch.object(a,'drop_expired'),patch.object(a,'route',return_value=True),patch.object(r,'scope',return_value=s),patch.object(a.wire,'receive',return_value=({'expires':t+500},ack)):
            for _ in range(2):self.assertEqual(a.server_tick(c,dict(role='Server',transfer=True),t),'No eligible batch waiting')
        self.assertIsNone(r.get(c,'flight'))
        self.assertEqual(r.get(c,'facts69:mid')['until'],t+400)
        self.assertIsNone(r.get(c,'facts69:other'))
        self.assertTrue(r.get(c,'ack:h'))
        self.assertIsNone(r.get(c,'batch:h'))
        self.assertEqual(c.execute("select v_count from cg_ext_roanuz66 where id='count:acked'").fetchone()[0],1)
    def test_conditional_read_requires_scorecard(self):
        c=self.c;t=self.t;mid='card70'
        s=dict(self.s,paused=False,display=True)
        job=dict(k='match',args=[mid],due=t,tries=0)
        r.put(c,'summary:'+mid,dict(revision='new',status='Completed'))
        r.put(c,'etag:job',dict(next=t+900,etag='v1'))
        with patch.object(r,'scope',return_value=s),patch.object(r,'fetch',return_value=(None,{})) as f:
            collector.perform(c,s,'job',job,3,t);f.assert_not_called()
            for old,expect in [('old',None),('new','v1')]:
                r.put(c,'card:'+mid,dict(revision=old,expires=t+600))
                r.put(c,'etag:job',dict(next=t-1,etag='v1'))
                collector.perform(c,s,'job',job,3,t)
                self.assertEqual(f.call_args.args[-1],expect)
    def test_stream_hint_is_shared(self):
        r.put(self.c,'fixture:69',{})
        stamp=r.get(self.c,'bump69')
        self.assertTrue(stamp)
    def test_regulation_and_chase_are_distinct(self):
        import rz_match69 as mx
        m=dict(format='T20',status='Live',phase='in_play',teams=['A','B'],periods=[{}],received=1)
        w=dict(win1=.54,win2=.45,tie=.01,team1='A',team2='B')
        p=dict(id='a',reference52='b',published=1,expires=90,win=w)
        self.assertEqual(mx.outlook(m,p,20)['prob'],[.54,.45,.01])
        self.assertIsNone(mx.outlook(m,p,76))
        self.assertIsNone(mx.outlook(dict(m,format='Test'),p,20))
        self.assertIsNone(mx.outlook(m,dict(p,win=dict(w,tie=0)),20))
        m['periods'].append({})
        self.assertIsNone(mx.outlook(m,p,20))
        self.assertEqual(mx.outlook(m,dict(p,win=dict(chaser='B',reach=.67)),20)['kind'],'reach')
    def test_revised_target_only_uses_confirmed_allocation(self):
        import rz_match69 as mx
        m=dict(format='T20',status='Live',current='b',periods=[{},dict(runs=124,legal=98,innings='b')],target={'runs':132},reduced=True,overs=[20,0])
        p={};mx.header(m,p)
        self.assertNotIn('allocation69',p)
        m['target']['balls']=102;mx.header(m,p)
        self.assertEqual(p['equation'],dict(required=8,remaining=4))
        self.assertTrue(p['allocation69']['revised'])
    def test_countdown(self):
        c=self.c
        self.q['settings']['end']=''
        with c:s=r.assign(c,self.q,None,self.t+600)
        self.assertEqual(s['end'],self.s['end'])
        with c:r.put(c,'account',dict(left=0))
        self.assertEqual(collector.step(c),30)
        self.assertEqual(r.get(c,'health')['reason'],'Allowance exhausted')
    def test_paths(self):
        with self.assertRaises(ValueError):r.endpoint('proj','match',['..'])
        self.assertTrue(r.endpoint('proj','balls',['match','FIRST-OVER']).endswith('/ball-by-ball/FIRST-OVER/'))
        self.assertEqual(r.retry('120',self.t),self.t+120)
if __name__=='__main__':unittest.main()
