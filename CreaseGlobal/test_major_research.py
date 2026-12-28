"""Isolated, synthetic prospective evidence; never uses the installed profile or any API."""
import copy
import datetime as dt
import json
import math
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import core
import major_research as r


DAY = '2026-12-16'
START = dt.datetime.fromisoformat(DAY+'T08:00:00+00:00').timestamp()


def fixture(pos=8, *, now=START+300, **kwargs):
    events = [dict(seq=j+1,bat=1,runs=1,legal=True,wicket=False,extras=0,
                   batter='Batter A',bowler='Bowler Z' if j//6%2 else 'Bowler Y') for j in range(pos)]
    return dict(id=111,source='Sportmonks',status='Live',received=now,stamp=now-1,
                eligible=True,consistent=True,gender='male',title='India vs England',league='International',
                teams=['India','England'],team_ids=[12,14],venue='Wankhede Stadium, Mumbai',
                venue_id=4,league_id=77,format='T20',start=START,date=DAY,innings=1,
                batting_team='India',events=events,delivery_ids=list(range(1,pos+1)),target=None,
                event_times=[now-2-10*(pos-i-1) for i in range(pos)],revision=0,gaps=0,diagnostics=[])|kwargs


class Research(unittest.TestCase):
    def test_new_links_make_a_new_segment_without_reissuing_or_rewriting(self):
        import quality_players as people,coord19
        self.write(fixture(8))
        earlier=r._row(self.c,111)
        saved=r._valid(earlier)
        self.assertTrue(saved['mappingSegment54'])
        with patch.object(people,'roster',return_value={'22':['Batter A','deafbeef',12]}),patch.object(people,'active',return_value={'batter_id':'deafbeef'}):
            self.write(fixture(8,now=START+301))
            self.assertEqual(r._row(self.c,111)[0],earlier[0])
            self.write(fixture(9,now=START+320))
        new=r._row(self.c,111)
        value=r._valid(new)
        self.assertEqual(value['roles'],{'batter_id':'deafbeef'})
        self.assertNotEqual(value['mappingSegment54'],saved['mappingSegment54'])
        self.assertEqual(coord19.issue_trace(new,value)['mappingSegment'],value['segments42']['mapping'])
        self.assertEqual(self.c.execute('select body from sm_shadow where seq=?',(earlier[0],)).fetchone()[0],earlier[8])
        self.assertEqual(self.c.execute('select count(*) from sm_publication').fetchone()[0],2)

    def setUp(self):
        self.c = sqlite3.connect(':memory:')
        self.c.row_factory = sqlite3.Row
        self.addCleanup(self.c.close)
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(core,'DATA',Path(temp)))
        self.enterContext(patch('socket.getaddrinfo',side_effect=AssertionError('Network forbidden')))
        self.clock = self.enterContext(patch('major_research.time.time',return_value=START+300))

    def write(self,f,commit=True):
        self.clock.return_value = f['received']
        answer = r.observe(self.c,f,self.clock.return_value)
        if not commit:
            return answer
        self.c.commit()
        self.clock.return_value += .1
        r.publish(self.c,f['id'])
        self.c.commit()
        return r.latest(self.c,f['id'],self.clock.return_value)

    def test_owner_issue_history_survives_worker_reopen_without_replay(self):
        import coord19
        self.write(fixture(10,event_times=[]))
        self.write(fixture(11,now=START+320,event_times=[]))
        with sqlite3.connect(':memory:') as replica:
            self.c.backup(replica)
            replica.row_factory=sqlite3.Row
            with patch.object(r,'_predict',side_effect=AssertionError('No replay')):
                self.assertFalse(r.publish(replica,111))
                f=fixture(11,status='Completed')
                info=coord19.screen(replica,f,START+500,True)
                self.assertEqual(info['inningsLedger'][0]['published'],2)
                self.assertEqual(info['inningsLedger'][0]['unpublished'],0)
                self.assertEqual(len(info['history']),2)
                current=coord19.screen(replica,dict(f,status='Live'),START+500,True)
                self.assertEqual(current['history'],info['history'])
                self.assertIn('issuedIds',current['history'][0]['trace'])
                self.assertFalse(coord19.screen(replica,dict(f,status='Live'),START+500,False)['history'])
                trace=info['history'][0]['trace']
                self.assertEqual(trace['targetAttempt'],12)
                self.assertEqual(len(trace['engineVotes']),5)
                self.assertLess(trace['published'],trace['expires'])
                self.assertIsNone(trace['event'])
                self.assertFalse(trace['independent'])
                self.assertTrue(trace['forecast'])
                self.assertNotIn('inningsLedger',coord19.screen(replica,f,START+500,False))
                self.assertEqual(coord19.issue_totals(replica,999),[])
                import audit56
                ledger=audit56.read(replica,111)
                self.assertEqual(ledger['observed']['champion']['n'],1,ledger['excluded'])
                self.assertEqual(ledger['scopes'],[('T20','male')])
                self.assertIsNone(ledger['timed']['champion']['brier'])
                self.assertEqual(ledger['entries'][0]['id'],info['history'][1]['trace']['forecast'])
                self.assertEqual(ledger['entries'][0]['wicket'],0)
                json.dumps(ledger,allow_nan=False)
                saved=r._valid(r._row(replica,111))
                saved['receipt54']['attempt']=13
                with self.assertRaises(ValueError):coord19.issue_trace(r._row(replica,111),saved)
        replica.close()

    def test_change_needs_prior_comparable_publication(self):
        f=fixture()
        self.write(f)
        def show(f):
            return r.detail(self.c,f['id'],f,self.clock.return_value)['forecast']
        self.assertFalse(show(f).get('movement'))
        g=fixture(10,now=START+326)
        self.write(g)
        movement=show(g)['movement']
        self.assertEqual([movement[k] for k in ('attempts','score','legal','lost')],[2,2,2,0])
        self.assertIn('wicket_pp',movement)
        self.assertIn('innings',movement)
        self.assertFalse(r.detail(self.c,g['id'],g,START+430)['forecast'])
        h=fixture(11,now=START+350,revision=1)
        self.write(h)
        self.assertFalse(show(h).get('movement'))

    def test_reviewed_forecasts_post_commit_only(self):
        f = fixture(6)
        pre = self.write(f,False)
        self.assertEqual(pre['forecast'],{})
        self.assertFalse(r.publish(self.c,111))
        self.c.commit()
        self.assertEqual(r.latest(self.c,111,self.clock.return_value)['forecast'],{})
        self.clock.return_value += .2
        self.assertTrue(r.publish(self.c,111))
        self.c.commit()
        view = r.latest(self.c,111,self.clock.return_value)
        self.assertEqual(view['status'],r.VALID)
        self.assertEqual(view['metrics']['forecasts'],1)
        self.assertFalse(view['independent'])
        self.assertEqual(view['credit'],0)
        p = view['forecast']
        self.assertEqual(len(p['engines']),5)
        self.assertTrue(p['checked'])
        self.assertAlmostEqual(sum(p['ball'].values()),1.)
        for k in ('current','current_total','next','2','3','5','6','10','12','innings'):
            self.assertIn(k,p['horizons'])
            self.assertEqual(len(p['horizons'][k]['candidates']),5)
        self.assertAlmostEqual(p['horizons']['checkpoint_6']['value'],6+p['horizons']['5']['value'])
        self.assertIsNone(p['horizons']['12']['low'])
        self.assertFalse(r.publish(self.c,111))
        self.assertFalse(r.latest(self.c,111,view['expires'])['forecast'])
        self.assertEqual(self.c.execute("select count(*) from sqlite_master where name in ('matches','predictions','outcomes','live_issues','live_receipts')").fetchone()[0],0)
        json.dumps(view,allow_nan=False)

    def test_published_scores_and_clocks(self):
        first = self.write(fixture(11))
        q = first['forecast']['wicket']
        next_ = fixture(12,now=START+310)
        next_['events'][-1].update(bat=0,runs=0,wicket=True)
        second = self.write(next_)
        m = second['metrics']
        self.assertEqual((m['scored'],m['forecasts']),(1,2))
        self.assertAlmostEqual(m['brier'],(q-1)**2)
        self.assertAlmostEqual(m['log_loss'],-math.log(q))
        import audit56
        ledger=audit56.read(self.c,111)
        self.assertAlmostEqual(ledger['timed']['champion']['brier'],m['brier'])
        self.assertAlmostEqual(ledger['timed']['champion']['logLoss'],m['log_loss'])
        self.assertEqual(ledger['timed']['champion']['positive'],1)
        self.assertIsNone(ledger['observed']['champion']['brier'])
        self.assertAlmostEqual(m['latency_seconds'],2.)
        self.assertEqual(m['calibration'][0]['rate'],1)
        self.assertEqual(m['ball']['n'],1)
        self.assertEqual(len(m['ball_engines']),5)
        self.assertEqual(m['engines']['ensemble']['n'],1)
        expected = first['forecast']['horizons']
        self.assertAlmostEqual(m['errors']['current'],expected['current']['value'])
        self.assertAlmostEqual(m['errors']['current_total'],abs(expected['current_total']['value']-5))
        self.assertEqual(m['credit'],0)
        self.assertIsNone(m['news_ablation'])
        self.assertIsNone(m['weather_ablation'])

    def test_timing_gaps_and_no_replay(self):
        initial = self.write(fixture())
        repeated = self.write(fixture(now=START+305))
        self.assertEqual(initial['issued'],repeated['issued'])
        self.assertEqual(initial['expires'],repeated['expires'])
        r2 = self.write(fixture(9,now=START+310,event_times=[None]*9))
        self.assertEqual((r2['metrics']['unclocked'],r2['metrics']['scored']),(1,0))
        late = fixture(10,now=START+320)
        late['event_times'][-1] = r2['issued']
        self.assertEqual(self.write(late)['metrics']['late'],1)
        gap = self.write(fixture(13,now=START+350))
        self.assertEqual(gap['metrics']['scored'],0)
        self.assertEqual(gap['metrics']['missed'],2)
        with self.assertRaises(sqlite3.IntegrityError):
            self.c.execute('update sm_shadow set received=0')
        with self.assertRaises(sqlite3.IntegrityError):
            self.c.execute('delete from sm_publication')

    def test_stale_unknown_incomplete_and_excluded(self):
        variants = [dict(gender='Unknown'), dict(eligible=False), dict(consistent=False),
                        dict(status='Completed'), dict(status='Upcoming'), dict(format='Test'),
                        dict(method='DLS'), dict(format='T10'), dict(format='First-class'),
                        dict(diagnostics=['Gap']),dict(venue='Unknown'), dict(stamp=START+10),
                        dict(start=START+350),dict(target=10),dict(date='2024-01-01'),
                        dict(delivery_ids=[1]*8),dict(start=None),dict(source='Another'),
                        dict(event_times=[None]*7+[START+301]),dict(event_times=[None]*7+[START+100])]
        for ident,variant in enumerate(variants,200):
            self.assertFalse(self.write(fixture(id=ident,**variant))['forecast'],str(variant))
        f = fixture()
        f['events'][0]['runs'] += 1
        self.assertFalse(self.write(f)['forecast'])
        self.assertFalse(r.latest(self.c,111,START+300)['forecast'])
        self.assertEqual(self.c.execute("select count(*) from sm_shadow").fetchone()[0],0)

    def test_correction_new_episode(self):
        self.write(fixture())
        self.assertEqual(self.write(fixture(9,now=START+310))['metrics']['scored'],1)
        f = fixture(9,now=START+315,revision=1,consistent=False)
        f['events'][1].update(bat=4,runs=4)
        self.assertFalse(self.write(f)['forecast'])
        f.update(consistent=True,received=START+320)
        self.assertEqual(self.write(f)['metrics']['scored'],0)
        self.assertEqual(self.c.execute('select count(distinct episode) from sm_shadow').fetchone()[0],2)
        self.assertEqual(self.c.execute('select count(*) from sm_publication').fetchone()[0],3)

    def test_known_successor_never_retroforecast(self):
        self.write(fixture(9,eligible=False))
        rollback = self.write(fixture(8,now=START+310),False)
        self.c.commit()
        self.assertFalse(rollback['forecast'])
        self.assertIn('later',rollback['reason'])
        self.write(fixture(9,now=START+315,status='Completed'))
        self.assertFalse(self.write(fixture(9,now=START+320))['forecast'])
        self.assertEqual(self.c.execute("select count(*) from sm_shadow").fetchone()[0],0)

    def test_catch_up_no_backdated_settlement(self):
        self.write(fixture(),False)
        self.c.commit()
        self.clock.return_value=START+312
        self.assertTrue(r.publish(self.c,111))
        self.c.commit()
        f=fixture(9,now=START+315)
        f['event_times'][-1]=START+311
        result=self.write(f)
        self.assertEqual((result['metrics']['late'],result['metrics']['scored']),(1,0))

    def test_terminal_metrics_and_cross_innings(self):
        # 19.5 overs, then the final ball of the first innings.
        one = self.write(fixture(119,now=START+1500))
        self.assertIn('innings',one['forecast']['horizons'])
        end = self.write(fixture(120,now=START+1510,eligible=False))
        self.assertEqual(end['status'],'Closed')
        self.assertIn('innings',end['metrics']['errors'])
        self.assertFalse(end['forecast'])
        b = dict(innings=2,batting_team='England',target=121)
        self.write(fixture(119,now=START+3000,**b))
        finish = self.write(fixture(120,now=START+3010,eligible=False,status='Completed',**b))
        self.assertEqual(finish['metrics']['scored'],2)
        if 'match' in one['forecast']['horizons']:
            self.assertEqual(finish['metrics']['match']['n'],1)

    def test_detail_is_lazy_and_prefix_bound(self):
        f=fixture()
        with patch.object(r,'_history',side_effect=AssertionError('lazy')):
            self.write(f)
        info=r.detail(self.c,111,f,self.clock.return_value)
        self.assertEqual(len(info['intelligence']),18)
        self.assertTrue(info['forecast'])
        self.assertIn('Sportmonks only',dict(info['intelligence'])['Source checks'])
        g=copy.deepcopy(f)
        g['events'][0].update(runs=2,bat=2)
        self.assertFalse(r.detail(self.c,111,g,self.clock.return_value)['forecast'])
        self.assertFalse(r.detail(self.c,222,g,self.clock.return_value)['forecast'])

    def test_chase_gates_and_selected_method(self):
        f=fixture(11,gender='female')
        p=self.write(f)['forecast']
        self.assertEqual(p['method'],'boost')
        self.assertIsNone(p['ensemble_wicket'])
        self.assertNotIn('current',p['horizons'])
        self.assertNotIn('current_total',p['horizons'])
        g=fixture(10,innings=2,target=12,batting_team='England',now=START+330)
        p=self.write(g)['forecast']
        self.assertEqual(p['ball'],{})
        self.assertEqual(p['horizons'],{})

if __name__=='__main__':
    unittest.main()
