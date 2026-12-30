"""Offline recovery tests against the real queue and encrypted state store."""
import unittest,time,json
from unittest.mock import patch
import test_roanuz66 as fixtures,roanuz66 as r,rz_collector66 as col,rz_live66 as live

class Recovery(unittest.TestCase):
    sample_pull=fixtures.Trial.sample_pull
    def setUp(self):
        fixtures.Trial.setUp(self)
        self.s=dict(self.s,display=True,rolling68=True)
        self.d=self.sample_pull('covered')
        self.d['format']='t20'
        c=self.c;t=self.t
        with c:
            r.put(c,'scope',self.s)
            r.put(c,'token',dict(token='offline',expires=t+1000,pin=self.s['pin']))
            r.put(c,'health',dict(state='Connected',lastSuccess=t))
            col.board(c,self.s,col.ev.summary(self.d),t-180)
            c.execute("delete from cg_ext_roanuz66 where id glob 'task:*'")
            for row in ('seed72','swept'):r.put(c,row,t)
            for key in ('match','history'):r.put(c,'cap:'+key,'Denied')
            r.enqueue(c,'match',['covered'],t-.1,1)
    def response(self,status,data=None):
        raw=json.dumps(dict(data=data or self.d,**({'error':{'code':'A-403-0','message':'do not retain'}} if status==403 else {}))).encode()
        return status,{},raw,len(raw)
    def test_old_flag_recovery(self):
        c=self.c
        self.assertIn('403',r.status(c)['reason'])
        self.assertFalse(live.overview72(c,self.s,self.t)['current'])
        with patch.object(r,'http',return_value=self.response(200)) as http:
            col.step(c)
            self.assertEqual(http.call_count,1)
            self.assertTrue(http.call_args.args[1].endswith('/match/covered/'))
            self.assertFalse(col.one_check73(c,self.s,time.time()))
        self.assertEqual(r.get(c,'cap:match'),'Data received')
        self.assertEqual(r.get(c,'cap:history'),'Denied')
        self.assertEqual(r.get(c,'cap:archiveMatch73'),'Denied')
        self.assertTrue(r.status(c)['historyHeld73'])
        self.assertEqual(r.status(c)['metrics']['traffic.live'],1)
        self.assertEqual(r.status(c)['metrics']['matchRecovered73'],1)
        self.assertTrue(r.get(c,'task:'+r.digest(['match',['covered']]))['due']>self.t)
        self.assertGreater(r.get(c,'summary:covered')['received'],self.t-1)
        self.assertTrue(col.denied73(c,'match',['unknown'],self.t))
    def test_403_stays_closed(self):
        with patch.object(r,'http',return_value=self.response(403)) as http:
            for _ in range(5):col.step(self.c)
            self.assertEqual(http.call_count,1)
        status=r.status(self.c)
        self.assertIn('A-403-0',status['reason'])
        self.assertNotIn('do not retain',str(status))
        self.assertEqual(r.get(self.c,'cap:match'),'Denied')
        self.assertEqual(r.get(self.c,'cap:history'),'Denied')
    def test_wrong_match(self):
        with patch.object(r,'http',return_value=self.response(200,dict(self.d,key='other'))) as http:
            col.step(self.c)
            self.assertFalse(col.one_check73(self.c,self.s,time.time()))
            self.assertEqual(http.call_count,1)
        self.assertEqual(r.get(self.c,'cap:match'),'Denied')
        self.assertFalse(r.get(self.c,'summary:other'))
    def test_quota_and_backoff(self):
        with patch.object(r,'http') as http:
            for a in [dict(left=0),dict(retry=self.t+300)]:
                r.put(self.c,'account',a)
                col.step(self.c)
            self.assertFalse(http.called)
            self.assertFalse(r.get(self.c,'matchCheck73'))
    def test_never_reopen_by_discovery_or_archive(self):
        c=self.c
        r.put(c,'past72:covered',True,self.t+300)
        with patch.object(r,'http') as http:
            col.step(c)
            self.assertFalse(http.called)
            self.assertFalse(r.get(c,'matchCheck73'))
        r.remove(c,'past72:covered')
        r.remove(c,'matchScan73')
        r.remove(c,'summary:covered')
        self.assertFalse(col.one_check73(c,self.s,self.t))
    def test_history_denial_not_live(self):
        c=self.c
        r.put(c,'cap:match','Data received')
        r.put(c,'past72:yesterday',True,self.t+3600)
        with patch.object(r,'http',return_value=self.response(403)):
            with self.assertRaises(r.Hold):r.request(c,self.s,'match',['yesterday'],'offline')
        self.assertTrue(col.denied73(c,'match',['yesterday'],self.t))
        self.assertFalse(col.denied73(c,'match',['covered'],self.t))
        self.assertEqual(r.get(c,'cap:match'),'Data received')
        self.assertEqual(r.status(c)['metrics']['traffic.history'],1)
    def test_unauthorized_and_backoff_no_second_get(self):
        with patch.object(r,'http',return_value=self.response(401)) as http:
            col.step(self.c)
            col.step(self.c)
            self.assertEqual(http.call_count,1)
            self.assertIn('401',r.status(self.c)['reason'])
    def test_archive_hold_blocks_stale_over_jobs(self):
        c=self.c
        r.put(c,'past72:old',True,self.t+1200)
        for k in ('balls','commentary','winning','match'):
            self.assertTrue(col.denied73(c,k,['old'],self.t))
        self.assertFalse(col.denied73(c,'balls',['covered'],self.t))
    def test_upcoming_verified_and_not_cached_304(self):
        c=self.c
        nxt=dict(self.d,status='not_started',start_at=self.t+7100,play=None)
        m=col.ev.summary(nxt)
        col.board(c,self.s,m,self.t-1000)
        code='task:'+r.digest(['match',['covered']])
        r.put(c,'etag:'+code,dict(etag='"old"',next=self.t-20))
        with patch.object(r,'http',return_value=self.response(200,nxt)) as http:
            col.step(c)
            self.assertEqual(http.call_count,1)
            self.assertNotIn('If-None-Match',http.call_args.args[3])
        self.assertEqual(r.get(c,'cap:match'),'Data received')
        self.assertEqual(r.get(c,'summary:covered')['status'],'Upcoming')
    def test_restart_after_spend(self):
        r.put(self.c,'matchCheck73',dict(at=self.t,result='Started'))
        self.c.commit()
        with patch.object(r,'http') as http:
            col.step(self.c)
            self.assertFalse(http.called)
    def test_rankings_negative_cache(self):
        args=['t20','male','bowler']
        with patch.object(r,'http',return_value=self.response(404)):
            with self.assertRaises(r.Hold):r.request(self.c,self.s,'rankings',args,'offline')
        self.assertTrue(col.denied73(self.c,'rankings',args,self.t))
        self.assertFalse(col.denied73(self.c,'rankings',['t20','female','bowler'],self.t))
        self.assertFalse(col.denied73(self.c,'rankings',args,self.t+90000))
