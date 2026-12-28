"""Private clock replay. Never calls an upstream service."""
import sqlite3,unittest
from unittest.mock import patch
import major_live as live,efficiency53 as e,major_http as net
from datetime import datetime,timezone

T=datetime(2026,12,25,tzinfo=timezone.utc).timestamp()

def empty(c,t):
    c.execute("insert into major_calls(kind,resource,n,http,started,finished) values('sync','livescores',0,200,?,?)",(t,t))
    c.execute('update major_poll set success=?,n=0',(t,))

def prepare():
    c=sqlite3.connect(':memory:')
    c.row_factory=sqlite3.Row
    live.setup(c)
    c.execute("insert into major_ctl(k,enabled,next_live,next_schedule,next_leagues) values(1,1,?,?,?)",(T+3600,T+600,T+1200))
    c.execute("insert into major_fixtures(id,start,status,received,summary)values(1,?,'Upcoming',?,'{}')",(T+111900,T))
    c.execute("update major_windows set due=? where first<>-1",(T+86400,))
    e.calendar_complete(c,T,T,True)
    for i in (-2,-1,0):empty(c,T+i*1800)
    c.commit()
    return c

class Calendar(unittest.TestCase):
    def setUp(self):
        self.c=prepare()
        self.addCleanup(self.c.close)
    def test_valid_and_expired(self):
        c=self.c
        self.assertEqual(e.empty_floor(c,T,600,1100,False),3600)
        self.assertEqual(e.empty_floor(c,T,600,0,False),600)
        self.assertEqual(e.empty_floor(c,T,45,300,True),45)
        self.assertEqual(e.empty_floor(c,T,4300,1,False),4300)
        self.assertIsNone(e.idle_window(c,T+10800))
        c.execute("update major_calls set http=429 where id=3")
        self.assertEqual(e.empty_floor(c,T,600,1100,False),600)
    def test_incomplete_or_unresolved(self):
        c=self.c
        for sql in ["update major_fixtures set status='Live'","update major_fixtures set start=start-198300",
          "update major_fixtures set start=null","update major_poll set warning='rejected'",
          "update major_poll set aux_error='network'","update major_calls set n=1",
          "insert into major_pages values('schedule',2,0,'[]',0)"]:
            c.execute(sql)
            self.assertIsNone(e.idle_window(c,T),sql)
            c.rollback()
        e.calendar_complete(c,T,T,False)
        self.assertEqual(e.empty_floor(c,T,600,1000,False),1800)
    def test_reschedule(self):
        c=self.c
        for start,want in [(1800,1500),(301,47),(0,47),(-180,47)]:
            c.execute('update major_fixtures set start=?',(T+start,))
            live._end(c,'schedule',47,90,0,T,False,'schedule',1,T,None)
            self.assertEqual(live._ctl(c)['next_live'],T+want)
        c.execute('update major_ctl set next_live=?',(T+10,))
        e.recheck(c,T,47)
        self.assertEqual(live._ctl(c)['next_live'],T+10)
    def test_skip_redundant_window_but_still_discover(self):
        c=self.c
        with patch('collector34.snapshot',return_value=dict(remaining=900,reset=T+600,detail={})),patch.object(net,'available',return_value=(1500,T+900)):
            self.assertEqual(live.due(c,live._ctl(c),T),('',None))
            c.execute('update major_fixtures set start=?',(T+700,))
            self.assertEqual(live.due(c,live._ctl(c),T),('window',(-1,1)))
            c.execute('update major_ctl set next_live=?',(T,))
            self.assertEqual(live.due(c,live._ctl(c),T),('live',None))
    def test_between_checks_cannot_refresh_score(self):
        c=self.c
        c.execute('update major_ctl set last_live=?',(T,))
        status=lambda:live._feed(c,live._ctl(c),T+420,'Stale',True)
        self.assertTrue(status()['between_checks'])
        self.assertTrue(status()['stale'])
        self.assertFalse(status()['quiet'])
        c.execute('update major_fixtures set start=?',(T+520,))
        self.assertFalse(status()['between_checks'])
        c.execute('update major_ctl set last_error="Failure"')
        self.assertFalse(status()['between_checks'])
    def test_bulk_include(self):
        with patch.object(net,'fetch',return_value=([],{'pages':1,'ms':1})) as fetch:
            live._page(self.c,{'pin':'test'},'live',None)
            self.assertEqual(fetch.call_count,1)
            self.assertEqual(fetch.call_args.args[:2],('livescores',net.FULL))
            self.assertTrue({'runs','balls.score','batting','bowling','lineup','venue'}<=set(net.FULL.split(',')))

    def test_quota_for_whole_sweep_and_fresh_continuation(self):
        c=self.c
        c.execute("update cg_ext_collection35 set v_pages=3")
        cfg=dict(live._ctl(c),next_live=T)
        meter=dict(remaining=2,reset=T+500)
        with patch('collector34.snapshot',return_value=meter):
            self.assertEqual(live.due(c,cfg,T),('',None))
            meter['remaining']=4
            c.execute("insert into major_calls(resource,finished,remaining,reset) values('livescores',?,2,?)",(T,T+400))
            self.assertEqual(live.due(c,cfg,T),('',None))
            c.execute("insert into major_pages values('live',2,?,'null',0)",(T,))
            meter['remaining']=2
            self.assertEqual(live.due(c,cfg,T+1),('live',None))
            self.assertEqual(live.due(c,cfg,T+live.mm.TTL),('',None))
            meter['remaining']=3
            self.assertEqual(live.due(c,cfg,T+400),('live',None))

    def test_bulk_yield_legacy_and_unmeasured(self):
        c=self.c
        def bulk():return e.report_yield(c,T,{})['bulkYield']
        self.assertIsNone(bulk()['additionalPerCall'])
        e._write(c,dict(id=1,at=T,lane='Bulk discovery',status='OK',processed=True,new=40,bytes=200))
        e._write(c,dict(id=2,at=T,lane='Live sweep',status='OK',processed=True,new=2,additionalAttempts=2,bytes=220))
        e._write(c,dict(id=3,at=T,lane='Toss or XI',status='OK',processed=True,new=10,bytes=80))
        result=bulk()
        self.assertEqual([result[x] for x in ('calls','bytes','new','unclassifiedAttempts','additionalAttempts')],
                         [2,420,42,40,2])
        self.assertIsNone(result['additionalPerCall'])
        e._write(c,dict(id=1,at=T,lane='Bulk discovery',status='OK',processed=True,new=40,initialAttempts=40))
        self.assertEqual(bulk()['additionalPerCall'],1)
        e._write(c,dict(id=4,at=T,lane='Live sweep',status='Request rejected'))
        self.assertIsNone(bulk()['additionalPerCall'])

    def test_no_auxiliary_job_steals_a_live_slot(self):
        c=self.c
        cfg=dict(live._ctl(c),next_schedule=T)
        meter=dict(remaining=200,reset=T+900,detail=dict(gap=10))
        with patch('collector34.snapshot',return_value=meter):
            self.assertEqual(live.due(c,dict(cfg,next_live=T+8),T),('',None))
            self.assertEqual(live.due(c,cfg,T),('schedule',(-14,28)))
            c.execute("insert into major_pages values('live',2,?,'null',0)",(T,))
            self.assertEqual(live.due(c,cfg,T),('',None))
            self.assertEqual(live.due(c,cfg,T+live.mm.TTL),('schedule',(-14,28)))

    def test_toss_queue_and_repair_respect_resource_limits(self):
        c=self.c
        cfg=live._ctl(c)
        c.execute("update major_fixtures set start=?",(T+900,))
        c.execute("insert into major_watch(id,due) values(1,?)",(T-2,))
        c.execute("insert into major_calls(resource,started,finished) values('fixtures',?,?)",(T-1,T))
        with patch('collector34.snapshot',return_value=dict(remaining=200,reset=T+900)):
            self.assertEqual(live.due(c,cfg,T),('',None))
            self.assertEqual(live.due(c,cfg,T+60),('detail',1))
            c.execute("update major_fixtures set status='Live'")
            c.execute("update major_watch set reason='Delivery gap'")
            c.execute("update major_calls set remaining=0,reset=? where resource='fixtures'",(T+300,))
            self.assertEqual(live.due(c,cfg,T+61),('',None))
            self.assertEqual(live.due(c,dict(cfg,next_live=T),T+62),('live',None))
            self.assertEqual(live.due(c,cfg,T+300),('detail',1))
