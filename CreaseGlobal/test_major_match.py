"""Offline, synthetic Sportmonks v2 fixture, correction and freshness contracts."""
from copy import deepcopy
from datetime import datetime,timezone
import json
import unittest

import major_match as sm

NOW=1780000200


def iso(n):
    return datetime.fromtimestamp(n,timezone.utc).isoformat()


def fixture():
    game = dict(id=321, type='T20I', status='1st Innings',live=1,starting_at=iso(NOW-600),
                localteam_id=1,visitorteam_id=2,venue_id=3,league_id=4,updated_at=iso(NOW-1),
                localteam=dict(id=1,name='North',women=True),visitorteam=dict(id=2,name='South',women=True),
                venue=dict(id=3,name='Red Ground'),league=dict(id=4,name='Regional Cricket'),
                toss_won_team_id=2,elected='bowling',super_over=False,follow_on=False,
                localteam_dl_data={'overs':None},visitorteam_dl_data=None,rpc_overs=None,rpc_target=None)
    game['runs']=[dict(fixture_id=321,inning=1,score=6,wickets=0,overs=0.2,team_id=1)]
    game['lineup']=[dict(id=i,fullname=n,lineup=dict(team_id=t,fixture_id=321,captain=True,wicketkeeper=False))
                    for i,n,t in [(100,'A Player',1),(200,'Z Player',2)]]
    game['batting']=[dict(fixture_id=321,scoreboard='S1',team_id=1,player_id=100,score=5,ball=2,
                          four_x=1,six_x=0,active=True)]
    game['bowling']=[dict(fixture_id=321,scoreboard='S1',team_id=2,player_id=200,runs=6,
                          overs=0.2,wickets=0,active=True)]
    game['balls']=[]
    for n,(name,num,runs) in enumerate([('1 Wide',0.1,1),('FOUR',0.1,4),('1 Run',0.2,1)]):
        score=dict(id=n+1,name=name,runs=runs,four=runs==4,six=False,bye=0,leg_bye=0,noball=0,noball_runs=0,
                   is_wicket=False,ball=True)
        game['balls'].append(dict(id=445+n*3,fixture_id=321,team_id=1,scoreboard='S1',batsman_id=100,
            bowler_id=200,score_id=n+1,score=score,ball=num,updated_at=iso(NOW-25+10*n)))
    return game


class MajorMatch(unittest.TestCase):
    def test_nested_participants_are_not_discarded(self):
        import quality_players as qp
        value=fixture()
        expected=qp.raw_attempts(value)
        last=value['balls'][-1]
        for role in ('batsman','bowler'):
            last[role]={'id':last.pop(role+'_id')}
        last.update(batsman_one_on_creeze_id=100,batsman_two_on_creeze_id=101)
        parsed=sm.normalize(value,NOW)
        self.assertEqual(parsed['last_roles'],[100,101,200])
        self.assertEqual(parsed['role_ids54'][-1],[100,200])
        self.assertEqual(len(parsed['role_ids54']),len(parsed['events']))
        old=dict(parsed,role_ids54=[[99,200]]+parsed['role_ids54'][1:])
        sm._revision(parsed,old)
        self.assertTrue(parsed['changed'])
        self.assertEqual(qp.raw_attempts(value),expected)
        last['bowler_id']=202
        with self.assertRaises(ValueError):qp.raw_attempts(value)
        self.assertFalse(sm.normalize(value,NOW)['consistent'])

    def setUp(self):
        self.d=fixture()
    def snapshot(self,previous=None):
        row=sm.normalize(self.d,NOW,previous)
        self.assertFalse(row['independent'])
        self.assertFalse(row['verified'])
        self.assertEqual(row,json.loads(json.dumps(row,allow_nan=False)))
        return row
    def test_live(self):
        row=self.snapshot()
        self.assertTrue(sm.eligible(row,NOW))
        self.assertEqual(sm.metadata(row),dict(name='North vs South',team='North',competition='Regional Cricket',
                            venue='Red Ground',date=iso(NOW-600)[:10],format='T20',gender='female',target=None))
        self.assertEqual(row['score'],'North 6/0 (0.2)')
        self.assertEqual(row['batting'][0]['fours'],1)
        self.assertEqual(row['bowling'][0]['overs'],0.2)
        self.assertEqual(row['scorer_bowler'],'Z Player')
        self.assertEqual(row['scorer_batter'],'A Player')
        self.assertEqual(row['toss'],'South · bowling')
        self.assertEqual(row['lineup'][1]['team'],'South')
        self.assertTrue(row['lineup'][0]['captain'])
        self.assertEqual(row['extras'],1)
        self.assertEqual(row['events'][0],dict(seq=1,batter='A Player',bowler='Z Player',runs=1,bat=0,
                                              extras=1,wide=1,legal=False,wicket=False))
        self.assertEqual(row['legal'],2)
        self.assertEqual(row['stamp'],NOW-5)
        self.assertEqual(row['updated'],NOW-1)
        self.assertEqual(row['event_times'],[None]*3)
        self.assertIsNone(row['event_time'])
        self.assertIsNone(row['delay_seconds'])
        self.assertFalse(sm.eligible(row,NOW+86))
    def test_duplicate(self):
        first=self.snapshot()
        self.d['balls'].append(deepcopy(self.d['balls'][-1]))
        row=self.snapshot(first)
        self.assertEqual(row['events'],first['events'])
        self.assertEqual((row['duplicates'],row['new_deliveries'],row['revision']),(1,0,0))
        self.d['balls'][-1]['score']['runs']=3
        row=self.snapshot()
        self.assertFalse(row['eligible'])
        self.assertIn('Conflicting duplicate delivery',row['diagnostics'])
    def test_correction(self):
        first=self.snapshot()
        self.d['balls'][-1]['score'].update(name='2 Runs',runs=2)
        self.d['runs'][0]['score']=7
        self.d['batting'][0]['score']=6
        self.d['bowling'][0]['runs']=7
        row=self.snapshot(first)
        self.assertFalse(row['eligible'])
        self.assertEqual((row['revision'],row['corrections']),(1,1))
        self.assertEqual(row['score'],'North 7/0 (0.2)')
        self.assertEqual(first['events'][-1]['bat'],1)
        self.assertTrue(self.snapshot(row)['eligible'])
        self.d['balls'][-1]['id']+=100
        self.assertEqual(self.snapshot(row)['revision'],2)
    def test_rollback(self):
        first=self.snapshot()
        self.d['runs'][0].update(score=5,overs=0.1)
        self.d['balls'].pop()
        row=self.snapshot(first)
        self.assertFalse(row['eligible'])
        self.assertTrue(row['changed'])
    def test_gap_or_bad_total(self):
        for mutate in ('gap','short','wicket','runs','team','foreign fixture'):
            with self.subTest(mutate=mutate):
                self.d=fixture()
                if mutate=='gap':self.d['balls'][-1]['ball']=0.3
                if mutate=='short':self.d['balls'].pop()
                if mutate=='wicket':self.d['runs'][0]['wickets']=1
                if mutate=='runs':self.d['runs'][0]['score']=5
                if mutate=='team':self.d['balls'][-1]['team_id']=2
                if mutate=='foreign fixture':self.d['balls'][0]['fixture_id']=322
                row=self.snapshot()
                self.assertFalse(row['consistent'])
                self.assertFalse(row['eligible'])
                self.assertEqual(row['events'],[])
                if mutate in ('gap','short'):self.assertEqual(row['gaps'],1)
    def test_multiple_deliveries_between_polls(self):
        first=self.snapshot()
        for i in range(2):
            self.d['balls'].append(dict(self.d['balls'][-1],id=500+i,ball=(3+i)/10,updated_at=iso(NOW-3+i)))
        self.d['runs'][0].update(overs=0.4,score=8)
        self.d['batting'][0].update(score=7,ball=4)
        row=self.snapshot(first)
        self.assertEqual((row['new_deliveries'],row['missed_updates'],row['gaps'],row['revision']),(2,1,0,0))
        self.assertTrue(row['eligible'])
    def test_review_bowling_irregularities(self):
        self.d['lineup'].append(dict(id=201,fullname='Extra Bowler',lineup=dict(team_id=2)))
        self.d['balls'][-1]['bowler_id']=201
        self.assertIn('Review mid-over replacement',self.snapshot()['diagnostics'])
        self.d['balls'][-1]['bowler_id']=200
        for i,number in enumerate((0.3,0.4,0.5,0.6,1.1)):
            self.d['balls'].append(dict(self.d['balls'][-1],id=600+i,ball=number,updated_at=iso(NOW-4+i)))
        self.d['runs'][0].update(overs=1.1,score=11)
        self.d['batting'][0].update(score=10,ball=7)
        row=self.snapshot()
        self.assertFalse(row['eligible'])
        self.assertIn('Bowler repeated in consecutive overs',row['diagnostics'])
        self.d['balls'][-1]['bowler_id']=201
        self.assertTrue(self.snapshot()['eligible'])
    def test_time_regression_and_staleness(self):
        for clock in (iso(NOW+4),iso(NOW-200),iso(NOW-20),None,'invalid'):
            self.d['balls'][-1]['updated_at']=clock
            self.assertFalse(self.snapshot()['eligible'])
        for i,b in enumerate(self.d['balls']):
            b.update(updated_at=iso(NOW-200+i),created_at=iso(NOW-250+i))
        row=self.snapshot()
        self.assertIsNone(row['delay_seconds'])
        self.assertFalse(row['eligible'])
        self.assertIn('Stale last delivery',row['diagnostics'])
    def test_clock_not_ball_id_or_update(self):
        self.d['balls'].reverse()
        row=self.snapshot()
        self.assertTrue(row['eligible'])
        self.assertEqual(row['delivery_ids'],[445,448,451])
        self.assertIsNone(row['event_time'])
        self.assertFalse(sm.eligible(row,NOW-10))
    def test_match_status(self):
        for status,expected in [('NS','Upcoming'),('Finished','Completed'),('Cancelled','Other'),
                                ('Rain','Live'),('Innings Break','Live'),('Postponed','Other'),
                                ('Stump Day 2','Live'),('Dinner','Live'),('Int.','Live'),
                                ('Cancl.','Other'),('Postp.','Other'),('Aban.','Completed')]:
            self.d['status']=status
            self.d['live']=False
            row=self.snapshot()
            self.assertEqual(row['status'],expected)
            self.assertFalse(row['eligible'])
        self.assertEqual(row['result'],'Abandoned')
        self.assertFalse(row['consistent'])
    def test_card_only_correction(self):
        first=self.snapshot()
        self.d['bowling'][0]['runs']=3
        row=self.snapshot(first)
        self.assertFalse(row['eligible'])
        self.assertTrue(row['changed'])
        self.d['batting'][0]['score']=30
        row=self.snapshot()
        self.assertFalse(row['eligible'])
        self.assertIn('Batter total disagrees with deliveries',row['diagnostics'])
    def test_no_formal_division_or_duplicate_id(self):
        del self.d['visitorteam']['women']
        self.assertEqual(self.snapshot()['gender'],'Unknown')
        self.assertFalse(self.snapshot()['eligible'])
        self.d['visitorteam']['id']=1
        with self.assertRaises(ValueError):self.snapshot()
    def test_v2_division_when_teams_omit_women_flag(self):
        for role in ('localteam','visitorteam'):
            self.d[role].pop('women')
        self.d['league']['name']='One Day International Women'
        self.assertEqual(self.snapshot()['gender'],'female')
        self.assertEqual(self.snapshot()['gender_evidence'],'competition')
        self.d['league']['name']='Twenty20 International'
        self.assertEqual(self.snapshot()['gender'],'Unknown')
        for n,player in enumerate(self.d['lineup'][:],1):
            player.update(gender='m')
            for j in range(10):
                self.d['lineup'].append(dict(id=300+n*10+j,fullname=f'Player {n} {j}',gender='m',
                                             lineup=dict(team_id=n,fixture_id=321)))
        row=self.snapshot()
        self.assertEqual((row['gender'],row['gender_evidence']),('male','lineup'))
        self.assertTrue(row['eligible'])
        self.d['lineup'][4]['gender']='f'
        self.assertEqual(self.snapshot()['gender_evidence'],'conflict')
        self.assertFalse(self.snapshot()['eligible'])
    def test_xi_evidence_and_substitutes(self):
        self.assertFalse(self.snapshot()['xi_confirmed'])
        for n,player in enumerate(self.d['lineup'][:],1):
            player['lineup'].update(substitution=False)
            for j in range(11):
                self.d['lineup'].append(dict(id=300+n*12+j,fullname=f'Player {n} {j}',gender='f',
                                             lineup=dict(team_id=n,substitution=(j==10))))
        row=self.snapshot()
        self.assertEqual(len(row['lineup']),24)
        self.assertTrue(row['xi_confirmed'])
        self.assertEqual(sum(p['substitute'] for p in row['lineup']),2)
        self.d['lineup'][-1]['lineup']['substitution']=None
        self.assertFalse(self.snapshot()['xi_confirmed'])
        self.d['lineup'][-1]['lineup']['substitution']=False
        self.assertFalse(self.snapshot()['xi_confirmed'])
    def test_current_player_flags(self):
        self.d['batting'][0]['active']=False
        self.assertFalse(self.snapshot()['scorer_batter'])
        self.d['status']='Innings Break'
        self.assertFalse(self.snapshot()['scorer_bowler'])
        self.d['status']='1st Innings'
        self.d['bowling'][0]['team_id']=1
        self.assertFalse(self.snapshot()['eligible'])
    def test_validation_gates(self):
        for k,v in [('localteam_dl_data',{'score':50}),('rpc_target',9),('super_over',True),
                    ('super_over',None),('type','Test'),('type','T10'),('status','2nd Innings'),
                    ('live',False),('starting_at',iso(NOW+5)),('type','Unknown'),('note','Reduced overs')]:
            with self.subTest(k=k):
                self.d=fixture()
                self.d[k]=v
                self.assertFalse(self.snapshot()['eligible'])
    def test_chase(self):
        self.d['runs'][0]['inning']='S2'
        self.d['runs'].insert(0,dict(innings=1,inning='S1',fixture_id=321,team_id=2,overs=20,score=152,wickets=6))
        self.d['status']='2nd Innings'
        for b in self.d['balls']:b['scoreboard']='S2'
        for b in self.d['batting']+self.d['bowling']:b['scoreboard']='S2'
        row=self.snapshot()
        self.assertTrue(row['eligible'])
        self.assertEqual(row['target'],153)
        self.d['runs'][0]['overs']=12.5
        self.assertFalse(self.snapshot()['eligible'])
        self.d['runs'][0].update(wickets=10,score=5)
        row=self.snapshot()
        self.assertFalse(row['eligible'])
        self.assertTrue(row['consistent'])
        self.assertIn('Innings complete',row['diagnostics'])
    def test_unknowns_and_no_raw_fields(self):
        self.d.update(note='https://bad.example/key',token='sensitive',weather_report=['payload'])
        self.d['balls'][0]['batsman_id']=201
        row=self.snapshot()
        self.assertFalse(row['eligible'])
        self.assertEqual(row['events'],[])
        for s in ('bad.example','sensitive','payload'):
            self.assertNotIn(s,json.dumps(row))
    def test_no_ball_and_byes(self):
        self.d['balls'][0]['score'].update(name='1 No Ball',noball=1,noball_runs=1)
        event=self.snapshot()['events'][0]
        self.assertEqual((event['noball'],event['bat'],event['runs'],event['legal']),(1,0,1,False))
        self.d['balls'][-1]['score'].update(name='1 Leg Bye',leg_bye=1,runs=0)
        event=self.snapshot()['events'][-1]
        self.assertEqual((event['bat'],event['extras'],event['legal']),(0,1,True))
        self.d['balls'][-1]['score'].update(bye=2)
        self.assertFalse(self.snapshot()['eligible'])
    def test_incomplete_entities(self):
        for field in ('venue','league','localteam','visitorteam'):
            self.d=fixture()
            self.d[field]=None
            self.assertFalse(self.snapshot()['eligible'])
        for bad in (False,0,'3',-1,10**16):
            self.d=fixture()
            self.d['id']=bad
            with self.assertRaises(ValueError):self.snapshot()
    def test_incomplete_lineup_or_cards(self):
        del self.d['lineup']
        self.assertFalse(self.snapshot()['eligible'])
        self.d['batting'][0]['batsman']=dict(id=100,fullname='A Player')
        self.d['bowling'][0]['bowler']=dict(id=200,fullname='Z Player')
        self.assertTrue(self.snapshot()['eligible'])
        self.d['batting'][0]['batsman']['id']=999
        self.assertFalse(self.snapshot()['eligible'])
    def test_shadow_publication_only(self):
        import sqlite3
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        import core
        import major_research as research
        now=datetime.fromisoformat('2026-12-16T01:00:00+00:00').timestamp()
        self.d['starting_at']=iso(now-600)
        for i,item in enumerate(self.d['balls']):
            item['updated_at']=iso(now-25+i*10)
        for team in ('localteam','visitorteam'):
            self.d[team]['women']=False
        with tempfile.TemporaryDirectory() as path,patch.object(core,'DATA',Path(path)), \
             patch('socket.getaddrinfo',side_effect=AssertionError('offline only')), \
             patch('time.time',return_value=now) as clock:
            c=sqlite3.connect(':memory:')
            self.addCleanup(c.close)
            c.row_factory=sqlite3.Row
            row=sm.normalize(self.d,now)
            self.assertTrue(row['eligible'])
            self.assertFalse(research.observe(c,row,now)['forecast'])
            c.commit()
            clock.return_value=now+.2
            self.assertTrue(research.publish(c,row['id']))
            c.commit()
            out=research.latest(c,row['id'],now+.3)
            self.assertEqual(out['status'],'Single-source research')
            self.assertEqual(len(out['forecast']['engines']),5)
            self.assertEqual(out['metrics']['credit'],0)
            self.assertFalse(out['independent'])
            self.assertEqual(c.execute("select count(*) from sqlite_master where name in ('matches','live_issues','predictions')").fetchone()[0],0)


if __name__ == '__main__':
    unittest.main()
