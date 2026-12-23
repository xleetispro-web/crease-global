"""Private lab only. Recorded cards with shifted times, never live accuracy evidence."""
from contextlib import closing
import time,unittest,json
import core,channels44 as ch,pipeline47 as pipe,major_context
import test_major_schedule as offline

class Repair(unittest.TestCase):
    setUp=offline.Scheduler.setUp
    poll=offline.Scheduler.poll
    read=offline.Scheduler.read
    def control(self,action,**kw):
        ch.control(dict(op='manage44',channel='major',action=action,confirm=True,**kw))
    def test_fence(self):
        for a in ('pauseCapture','stopCapture'):
            self.control(a)
            for name in pipe.WORK:self.assertFalse(ch.due(name))
        self.control('collect')
        self.assertTrue(ch.due('major'))
        self.control('pauseCalls')
        self.assertFalse(ch.due('api_sportmonks'))
        self.assertFalse(ch.due('api_sportmonks',preview=True))
        self.control('resumeCalls')
        self.assertTrue(ch.due('api_sportmonks',preview=True))
        with closing(ch.ledger()) as db:self.assertIsNone(db.execute("select runs from meter where name='api_sportmonks'").fetchone())
        self.control('scheduleCapture',start=22,end=2)
        self.assertTrue(pipe.running(ch.settings(),0))
        self.assertFalse(pipe.running(ch.settings(),7200))
        with self.assertRaises(ValueError):self.control('scheduleCapture',start=0,end=24)
    def test_identity(self):
        f=dict(venue_id=98,venue='Newlands',country_id=146,country='South Africa',city='Cape Town')
        self.assertEqual(major_context.site(f)['venue'],'Newlands, Cape Town')
        self.assertIsNone(major_context.site(dict(f,city='Other')))
        mark=dict(decision='Eligible',sources=['one','two'])
        self.assertFalse(pipe.pair(dict(sources=dict(one='A',two=' a ')),mark))
        self.assertFalse(pipe.pair(dict(sources=dict(one='A')),mark))
        self.assertTrue(pipe.pair(dict(sources=dict(one='A',two='B')),mark))
    def test_committed_checkpoint_and_correction(self):
        key=offline.GAMES[0]
        for n in (38,39,39,41):
            card=offline.recorded(key,n,self.start)
            self.poll([card])
        fid=card['id']
        f=self.read(fid)
        with closing(ch.ledger()) as d:
            obs=d.execute('select generated,issued,seen,event,recorded from observed47').fetchall()
            self.assertEqual(len(obs),2)
            for g,i,s,e,r in obs:
                self.assertTrue(g<=i<s<=r)
                self.assertIsNone(e)
            self.assertEqual(d.execute('select pos from capture47').fetchone()[0],41)
        with core.db() as c:
            pipe.record(c,dict(f,revision=f['revision']+1),time.time())
            self.assertEqual(pipe.status(c,time.time())['disputed'],2)
            c.execute("update major_fixtures set status='Completed',detail=null")
            now=time.time()
            for k in range(4):
                c.execute('update major_watch set due=null')
                self.assertEqual(pipe.repair(c,now+k*8000),int(k<3))
            self.assertEqual(c.execute('select count(*) from live_issues').fetchone()[0],0)
