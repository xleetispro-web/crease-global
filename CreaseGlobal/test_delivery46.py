"""Only disposable profiles, scoped public projections and synthetic fixtures."""
import unittest,time,json,sqlite3
from contextlib import closing
from unittest.mock import patch
import test_members44,hosting44 as hosting,accounts40,members44,identity46
import guest44,open_match43,open_results40,watch46

class SameSite(unittest.TestCase):
    def setUp(self):
        t=self.t=test_members44.Cohort()
        t.setUp();self.addCleanup(t.doCleanups)
        t.opts.update(instant=True)
        hosting.manage(t.g,dict(action='publishOpen40',confirm=True))
        p=t.activate();self.previous=members44.grant(p)
        self.enterContext(patch.object(accounts40,'configured',return_value=True))
        self.q=dict(action='scope43',host=t.host,scope=self.previous['scope'],fixtures=True,scores=True,
            history=False,forecasts=False,reference='isolated synthetic scope',rights=True,confirm=True,until=p['until'],
            keepCustomers=True,accessRevision=self.previous['at'])
    def test_reconfirmed(self):
        p=hosting.manage(self.t.g,self.q)['policy']
        self.assertTrue(open_results40.permit(p))
        current=members44.grant(p)
        self.assertEqual('instant',current['mode'])
        self.assertNotEqual(current['scope'],self.previous['scope'])
        self.assertTrue(current['registration'])
        self.assertEqual(current['at'],self.previous['at'])
        self.assertFalse(p['forecasts'])
        self.assertTrue(p['scores'])
        hosting.RUNNING=hosting.key(p)
        self.assertTrue(self.t.call(dict(op='policy35'))['instant'])
    def test_limited_http_slots_rebind_only_with_approval(self):
        for k in (0,True,33,500,'10'):
            with self.assertRaises(ValueError):hosting.manage(self.t.g,dict(self.q,requestSlots=k))
        p=hosting.manage(self.t.g,dict(self.q,requestSlots=4))['policy']
        self.assertEqual(p['capacity'],4)
        self.assertEqual(members44.grant(p)['at'],self.previous['at'])
        self.assertTrue(open_results40.permit(p))
        with self.assertRaises(ValueError):hosting.manage(self.t.g,self.q)

    def test_fails_closed(self):
        for v in (dict(rights=False),dict(accessRevision=0),dict(keepCustomers=1),dict(host='unknown.invalid')):
            with self.assertRaises(ValueError):hosting.manage(self.t.g,dict(self.q,**v))
        self.assertEqual(members44.grant(hosting.read()['policy']),self.previous)
    def test_unconfirmed_closes(self):
        p=hosting.manage(self.t.g,dict(self.q,keepCustomers=False))['policy']
        self.assertFalse(members44.grant(p))

class Calendar(unittest.TestCase):
    def test_not_clock_live(self):
        start=open_match43.stamp('24 December 2026','19:15','bbl')[1]
        key='w16c99b2144d7'
        with patch.object(open_match43,'snapshot',side_effect=lambda t:(open_results40.diary(t),{})),patch.object(open_results40,'files',side_effect=OSError):
            f=open_results40.read(key,'',start+30)['match']
            self.assertEqual(f['status'],'Scheduled')
            self.assertFalse('periods' in f or 'forecast' in f)
            self.assertEqual(open_results40.read(key,'',start-1)['match']['status'],'Upcoming')
            self.assertIsNone(open_results40.read(key,'',start+18000))
            self.assertEqual(len(open_results40.read(None,'team=Renegades',start)['scheduled']),1)
            self.assertFalse(open_results40.read(None,'team=Unknown',start)['scheduled'])
            self.assertEqual(open_results40.read(None,'',start)['sections']['Live']['count'],0)
    def test_provider_link(self):
        cal=dict(teams=['Alpha','Beta'],format='T20',gender='male',start=1234,scheduleOnly=True)
        p=dict(scores=True,fixtures=True,sources34=['sportmonks'])
        f=dict(cal,id=12,status='Live',teams=['Beta','Alpha'],scheduleOnly=False)
        with closing(sqlite3.connect(':memory:'))as c:
            c.execute('create table major_fixtures(id,summary,status,start default 1234)')
            with patch.object(guest44,'_reader',return_value=c),patch.object(guest44,'_source',return_value=dict(enabled=True)),patch.object(guest44,'read',return_value=dict(match=f)):
                c.execute("insert into major_fixtures(id,summary,status) values(12,?,'Live')",(json.dumps(f),))
                c.commit()
                self.assertFalse(guest44.scheduled_match46(dict(p,scores=False),cal,1234))
                self.assertFalse(guest44.scheduled_match46(p,dict(cal,gender='female'),1234))
                self.assertEqual(guest44.scheduled_match46(p,cal,1234)['match'],f)
                f.update(status='Upcoming',toss='Alpha · bowling')
                c.execute("update major_fixtures set status='Upcoming',summary=?",(json.dumps(f),))
                c.commit()
                self.assertEqual(guest44.scheduled_match46(p,cal,1200)['match']['toss'],f['toss'])
                for q in (dict(p,scores=False),dict(p,fixtures=False),dict(p,sources34=[])):
                    self.assertIsNone(guest44.scheduled_match46(q,cal,1200))
                for q in (dict(cal,start=1233),dict(cal,dateOnly=True),dict(cal,format='ODI')):
                    self.assertIsNone(guest44.scheduled_match46(p,q,1200))
                f['id']=11
                self.assertIsNone(guest44.scheduled_match46(p,cal,1200))
                f['id']=12
                c.execute("insert into major_fixtures(id,summary,status) values(15,?,'Live')",(json.dumps(dict(f,id=15,status='Live')),))
                c.commit()
                self.assertFalse(guest44.scheduled_match46(p,cal,1234))
    def test_monitor_rejects_private_endpoint(self):
        with self.assertRaises(ValueError):watch46.inspect(dict(host='localhost',address='127.0.0.1'))
    def test_dual_not_global(self):
        x=dict(info=dict(teams=['A','B'],players={'A':['P','X'],'B':['P','Y']},registry=dict(people={'P':'123','Y':'456','X':'789'})),
            innings=[dict(team='A',overs=[dict(deliveries=[dict(batter='P',non_striker='X',bowler='P')])])])
        result=identity46.dual(x,'123')
        self.assertIn('P',x['info']['registry']['people'])
        self.assertEqual(result['info']['registry']['people']['X'],'789')
        self.assertEqual(len(set(result['info']['registry']['people'].values())),4)
