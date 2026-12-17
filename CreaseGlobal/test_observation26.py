"""Synthetic contracts only. No credentials, licensed records or remote requests."""
import copy,json,time,unittest,sqlite3
from contextlib import closing
import test_providers as t,providers as p,observation26 as o,archive26,calibration26 as cal
class Pair(t.unittest.TestCase):
    setUp=t.ProviderTests.setUp
    setup_creds=t.ProviderTests.setup_creds
    request=t.ProviderTests.request
    run_poll=t.ProviderTests.run_poll
    def enable(self):
        self.setup_creds()
        self.cfg['observations26']=dict(retention=True,model_research=True,written_basis='synthetic',
            delete_by=t.iso(self.now+250),registry={'Alpha':'abcdef12','Beta':'abcdef34'})
        self.sr['timeline'][2]['batting_params'].update(shot_type='drive',connect='outside_edge')
        self.sr['timeline'][2]['bowling_params'].update(pitch_x=3,pitch_y=6,delivery_type='slower')
        self.sr['sport_event_conditions']=dict(pitch_info=dict(grass_cover='light'))
    def test_changed_record_and_retention(self):
        self.enable()
        self.assertEqual(self.run_poll()['errors'],[])
        self.sr['timeline'][2]['batting_params']['connect']='play_miss'
        self.sm['data']['balls'][1]['updated_at']=t.iso(self.now+10)
        self.assertEqual(self.run_poll(self.now+25)['errors'],[])
        with closing(o.connect(self.data)) as db:
            self.assertEqual(db.execute('select count(*) from obs').fetchone()[0],4)
            def at(delta):return o.features(db,self.cfg,self.game['id'],1,self.now+delta,self.now+30)
            self.assertIsNone(at(-1))
            first,s=at(1)
            second,_=at(29)
            self.assertEqual(s,{'grass_cover':'light'})
            self.assertEqual([r['slot'] for r in first],[1,1,2])
            self.assertEqual(first[1]['contact'],'outside_edge')
            self.assertEqual(second[1]['contact'],'play_miss')
            self.assertEqual(o.window(first,'abcdef12','abcdef34')['edges'],1)
            self.assertEqual(o.window(second,'abcdef12','abcdef34')['misses'],1)
            self.assertEqual(second[1]['px'],3)
            o.cleanup(self.data,self.now+251)
            self.assertEqual(db.execute('select count(*) from obs').fetchone()[0],0)
            self.assertEqual(db.execute('select count(*) from surface').fetchone()[0],0)
    def test_research(self):
        self.enable()
        for i in range(4):
            a,b=copy.deepcopy(self.sr['timeline'][2]),copy.deepcopy(self.sm['data']['balls'][1])
            a.update(id=str(200+i),time=t.iso(self.now-4+i))
            b.update(id=200+i,updated_at=a['time'],ball=(3+i)/10)
            self.sr['timeline'].append(a)
            self.sm['data']['balls'].append(b)
        s=self.sr['sport_event_status']
        s.update(display_score='21/1',display_overs=1.0)
        s['period_scores'][0]['home_score']=21
        self.sm['data']['runs'][0].update(score=21,overs=1.0)
        # End of over makes the other striker unknown, so withhold.
        self.assertFalse(self.run_poll()['errors'])
        self.assertIn('reason',o.research_view(self.data,self.game['id'],self.now,self.now+1))
        case=self.sr['timeline'].pop()
        self.sm['data']['balls'].pop()
        s.update(display_score='17/1',display_overs=0.5)
        s['period_scores'][0]['home_score']=17
        self.sm['data']['runs'][0].update(score=17,overs=0.5)
        self.assertFalse(self.run_poll(self.now+25)['errors'])
        view=o.research_view(self.data,self.game['id'],self.now+26,self.now+27)
        self.assertEqual(view['attempts'],6)
        self.assertEqual(view['observations']['edges'],4)
        self.assertEqual(view['weight'],0)
    def test_no_grant(self):
        self.setup_creds()
        self.assertEqual(self.run_poll()['published'],1)
        self.assertFalse((self.data/'observations26.db').exists())
    def test_identity(self):
        self.enable()
        self.cfg['observations26']['registry']['Beta']='abcdef12'
        self.assertTrue(self.run_poll()['errors'])
    def test_reordered_wide(self):
        self.enable()
        a=self.sm['data']['balls']
        a[0],a[1]=a[1],a[0]
        self.assertEqual(self.run_poll()['published'],1)
        a[0]['updated_at']=t.iso(self.now+100)
        self.assertEqual(self.run_poll(self.now+25)['published'],0)
    def test_different_extra_type(self):
        self.enable()
        self.sr['timeline'][2]['batting_params']['runs_scored']=0
        self.sr['timeline'][2]['bowling_params'].update(extra_runs_type='leg_bye',extra_runs_conceded=4)
        self.game['sportmonks']['scores']['2']=['4 Byes',0,4,0,0,False]
        self.sm['data']['balls'][1]['score'].update(name='4 Byes',runs=0,bye=4)
        self.assertEqual(self.run_poll()['published'],0)
        self.sr['timeline'][2]['bowling_params']['extra_runs_type']='bye'
        self.assertEqual(self.run_poll(self.now+25)['published'],1)

class Guard(unittest.TestCase):
    def test_dates(self):
        self.assertRaises(ValueError,cal.fit,[dict(day='2026-08-01')])
        self.assertRaises(ValueError,cal.compare,[dict(day='2026-07-31')],{})
        self.assertAlmostEqual(sum(cal.adjust([.1,.9],1.1,-.05)),1)
        self.assertIsNone(archive26.asof(dict(run=1,retrieved=6),4,5))
        self.assertRaises(ValueError,archive26.sample,'.')
