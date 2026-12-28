"""Synthetic test cases. These fixtures do not count as live validation."""
import unittest, json
from unittest.mock import patch
from datetime import datetime,timezone
import match60 as m
import major_match as mm
from test_major_match import fixture,NOW

class Experience(unittest.TestCase):
    def test_null_and_alternate(self):
        f=fixture()
        for row in f['lineup']:
            pid=row['id'];row.update(id=None,position={'name':'Batter'})
            row['lineup']['player_id']=pid
        f['balls'][-1].update(batsman_one_on_crease_id=100,batsman_two_on_crease_id=101,
                              batsman={'id':None,'fullname':'A Player'})
        out=mm.normalize(f,NOW)
        self.assertEqual(out['last_roles'],[100,101,200])
        listing=m.roster(out)
        self.assertEqual([r['player'] for r in listing['players']],['A Player','Z Player'])
        self.assertEqual(listing['players'][0]['role'],'Batter')
        self.assertFalse(listing['confirmed'])
        self.assertNotIn('player_id',json.dumps(listing))
        f['balls'][-1]['batsman_two_on_creeze_id']=110
        self.assertIsNone(mm.normalize(f,NOW)['last_roles'][1])
        with self.assertRaises(ValueError):mm._entity({'batsman_id':100,'player_id':101},'batsman','player_id')
    def test_unmapped_name_is_display_only(self):
        f=fixture()
        f['lineup'].append(dict(fullname='Current reserve',lineup=dict(team_id=1,fixture_id=321)))
        row=mm.normalize(f,NOW)
        self.assertNotIn('Current reserve',[r['player'] for r in row['lineup']])
        self.assertIn('Current reserve',[r['player'] for r in m.roster(row)['players']])
        self.assertFalse(m.roster(row)['confirmed'])
    def test_confirmed_and_substitute(self):
        f=fixture()
        f['lineup']=[dict(id=100*t+i,fullname=(('A' if t==1 else 'Z')+' Player') if not i else 'Test '+str(t)+'p'+str(i),
                          lineup=dict(team_id=t,fixture_id=321,substitution=i==11,wicketkeeper=i==1,captain=i==2))
                     for t in (1,2) for i in range(12)]
        v=mm.normalize(f,NOW)
        roster=m.roster(v)
        self.assertTrue(roster['confirmed'])
        self.assertEqual(sum(1 for x in roster['players'] if x['substitute']),2)
        self.assertFalse(m.roster(dict(v,lineup=v['lineup'][1:]))['confirmed'])
        self.assertTrue(roster['players'][1]['keeper'])
        import quality_players
        v['lineup'][0]['team_id']=2
        with self.assertRaises(ValueError):quality_players.lineup(v)
    def test_revision_bound(self):
        f=dict(id='z60',start=NOW+1,teams=['A','B'],toss='',lineup=[],venue='A',status='Upcoming')
        with patch.object(m,'prepare',return_value={'teams':[]}) as run:
            self.addCleanup(m.CACHE.pop,'z60',None)
            self.assertTrue(m.update(f,NOW))
            for i in range(500):self.assertIn('brief60',m.attach(f,m.stamp(f),NOW+1))
            self.assertFalse(m.update(f,NOW+1))
            self.assertEqual(run.call_count,1)
            self.assertNotIn('brief60',m.attach(f,m.stamp(f),NOW+3601))
            for change in [dict(start=NOW+8),dict(venue='B'),dict(toss='B'),dict(teams=['A','C']),
                           dict(lineup=[{'player_id':3}]),dict(xi_confirmed=True),dict(status='Live')]:
                self.assertNotIn('brief60',m.attach(f,m.stamp(f|change),NOW+2))
            self.assertTrue(m.update(f|dict(toss='B'),NOW+3))
            self.assertNotIn('brief60',m.attach(f,m.stamp(f),NOW+4))
    def test_rights_and_categories(self):
        t=datetime(2026,1,3,tzinfo=timezone.utc)
        grants={'t':dict(kind='ICC',display=True,retain=True,reference='test',until='2026-03-01T00:00Z',**{'from':'2025-01-01T00:00Z'})}
        r=dict(type='ICC',player='A',gender='female',category='Batting',rank=2,format='T20I',source='t',
               published='2026-01-01T00:00Z',seen='2026-01-02T00:00Z',scope='International',confirmed=True,receipt='1'*64)
        extra=dict(authorized=dict(players={'A':[r]},sources=grants))
        table=lambda now,sex='female':m.rankings(extra,'A',sex,now,now)
        groups=table(t)
        self.assertEqual([g['status'] for g in groups],['Ranked','Unavailable','Unavailable'])
        self.assertEqual(len(groups[0]['categories']),3)
        self.assertEqual(table(t,'male')[0]['status'],'Unavailable')
        self.assertEqual(table(t.replace(month=2))[0]['status'],'Stale')
        self.assertEqual(table(t.replace(month=4))[0]['status'],'Unavailable')
    def test_prepared_by_channel(self):
        import hosting44,open_match43
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as tmp,patch.object(m.core,'DATA',Path(tmp)),patch.object(m.archive,'permit',return_value=True),patch.object(hosting44,'read',return_value={'policy':{}}),patch.object(m.time,'time',return_value=NOW),patch.object(m,'prepare',return_value=dict(teams=[])) as build:
            f=dict(id='x60',start=NOW+172800,status='Upcoming')
            self.addCleanup(m.CACHE.pop,'x60',None)
            with patch.object(open_match43,'snapshot',return_value=({'x60':f,'late':dict(f,id='late',start=f['start']+1)},{})):
                self.assertIsNone(m.tick())
                (Path(tmp)/'server35.flag').touch()
                self.assertEqual(m.tick()['prepared'],1)
                self.assertEqual(m.tick()['prepared'],0)
                self.assertEqual(build.call_count,1)
