import unittest,time,copy,json,subprocess,shutil,sqlite3
import major_match as mm,test_major_match as sample,major_history as mh,situation_state as ss
import coord19,review17 as rv,quality_players as qp

class Coordinator(unittest.TestCase):
    def test_frozen_support_is_for_next_pair_only(self):
        support={'bat00000002':112,'bowlNone':0,'00000002:None':0}
        inputs=dict(players=['00000002','00000001',None],support=support)
        saved=dict(execution=dict(engines=[{},dict(inputs=inputs),{},{},{}]),roles=dict(batter_id='00000001'))
        frozen=coord19.issued_support(saved)
        self.assertEqual((frozen['striker'],frozen['bowler'],frozen['attempts']['bat']),('00000002',None,112))
        inputs['players'][0]='00000001'
        self.assertIsNone(coord19.issued_support(saved))
        self.assertIsNone(coord19.issued_support({}))
    def test_corroborated_bbl_no_ball_code(self):
        d=sample.fixture()
        d['league_id']=d['league']['id']=5
        d['league']['name']='Big Bash League'
        d['balls'][0].update(score_id=33)
        d['balls'][0]['score'].update(id=33,name='2 No Balls',runs=2,noball=1,noball_runs=2)
        d['runs'][0]['score']=d['bowling'][0]['runs']=7
        d['scoreboards']=[dict(fixture_id=d['id'],team_id=1,type='extra',scoreboard='S1',noball_runs=2)]
        row=mm.normalize(d,sample.NOW)
        self.assertTrue(row['eligible'],row['diagnostics'])
        self.assertEqual((row['legal'],row['extras'],len(row['events'])),(2,2,3))
        event=row['events'][0]
        self.assertEqual((event['legal'],event['bat'],event['noball'],event['runs']),(False,0,2,2))
        self.assertIsNone(row['event_time'])
        for change in (
            lambda v:v.pop('scoreboards'),
            lambda v:v['scoreboards'][0].update(noball_runs=1),
            lambda v:v['scoreboards'][0].update(team_id=2),
            lambda v:v['balls'][0]['score'].update(runs=3),
            lambda v:v['balls'][0]['score'].update(name='2 Runs'),
            lambda v:v['batting'][0].update(score=6),
            lambda v:v['league'].update(name='Other competition'),
            lambda v:v['balls'][1].update(batsman_id=201),
        ):
            bad=copy.deepcopy(d)
            change(bad)
            self.assertFalse(mm.normalize(bad,sample.NOW)['eligible'])
        d['balls']=d['balls'][:1]
        d['runs'][0].update(score=2,overs=0)
        d['batting'][0].update(score=0,ball=1,four_x=0)
        self.assertFalse(mm.normalize(d,sample.NOW)['eligible'])

    def test_reconcile_only_complete_numbers(self):
        d=sample.fixture()
        original=mm.normalize(d,sample.NOW)
        d['balls'][1:]=reversed(d['balls'][1:])
        d['balls'][0]['updated_at']=sample.iso(sample.NOW-11)
        fixed=mm.normalize(d,sample.NOW,original)
        self.assertTrue(fixed['eligible'])
        self.assertEqual(fixed['events'],original['events'])
        self.assertTrue(fixed['reordered'])
        self.assertEqual(fixed['interior_edits'],1)
        self.assertIsNone(fixed['event_time'])
        self.assertFalse(fixed['changed'])
        self.assertEqual(fixed['revision'],0)
        self.assertEqual(fixed['delivery_ids'],original['delivery_ids'])
        self.assertEqual([r[0]for r in qp.raw_attempts(d)],original['delivery_ids'])
        d['balls'][0]['updated_at']=sample.iso(sample.NOW-1)
        self.assertFalse(mm.normalize(d,sample.NOW)['eligible'])
        d['balls'][1]['ball']=0.3
        self.assertIn('Delivery gap',mm.normalize(d,sample.NOW)['diagnostics'])
    def test_multi_extra_ambiguity(self):
        d=sample.fixture()
        d['balls'].append(dict(d['balls'][0],id=80))
        self.assertIn('Ambiguous order within repeated delivery',mm.normalize(d,sample.NOW)['diagnostics'])
    def test_pinned_canonical_teams(self):
        f=dict(league_id=261,teams=['South Africa W','India W'],team_ids=[73,78],gender='female')
        self.assertEqual(mh.exact_labels(f,1),{})
        self.assertEqual(mh.exact_labels(f,2)['teams'],['South Africa','India'])
        self.assertEqual(mh.exact_labels(dict(f,team_ids=[74,77])),{})
    def test_multiday_unsupported_is_explicit(self):
        f=dict(format='Test',batting_team='S',teams=['S','N'],follow_on=True,periods=[
           dict(innings=1,team='N',runs=400,wickets=8,overs='100'),dict(innings=2,team='S',runs=180,wickets=10,overs='50'),
           dict(innings=3,team='S',runs=60,wickets=0,overs='10')],innings=3)
        s=ss.capture(f)
        self.assertEqual(s['lead'],-160)
        self.assertIsNone(s['time_left']);self.assertIsNone(s['remaining'])
    def test_review_association(self):
        p=rv.replay(None,'pitch')
        x=p['behaviour']
        self.assertEqual(x['state_id'],p['state']['id'])
        self.assertEqual(x['forecast_id'],p['forecast_id'])
        self.assertEqual(x['status'],'Experimental')
        self.assertEqual(x['forecasts']['baseline'],p['rows']['ball']['value'])
        self.assertEqual(x['weight'],0)
        self.assertFalse(x['used_news'])
        self.assertFalse(x['used_grid'])
        self.assertEqual(len(p['proof']['engines']),5)
        self.assertAlmostEqual(sum(z['weight'] for z in p['proof']['engines']),1)
        self.assertEqual(x.pop('receipt'),qp.digest(x))
        late=rv.replay(None,'late')
        self.assertEqual(late['state']['remaining'],49)
        self.assertNotIn('12',late['rows'])
        self.assertIn('12',late['checkpoints'])
    @unittest.skipUnless(shutil.which('node'),'requires Node')
    def test_render(self):
        prog="""
import {playerPanel,auditPanel} from './forecast17.js'
import fs from 'node:fs'
import assert from 'node:assert/strict'
const x=JSON.parse(fs.readFileSync(0,'utf8'))
const esc=s=>String(s).replaceAll('<','&lt;')
const ui={esc,note:esc,chip:esc,table:(a,b)=>esc(JSON.stringify([a,b]))}
const q=playerPanel(ui,x)
assert(q.includes('Player behaviour')&&q.includes('Production weight 0')&&q.includes('Combined'))
const t=Date.now()/1000
const data={enabled:true,status:'Connected'}
const f={status:'Live',eligible:true,consistent:true,received:t,stamp:t,research:{expires:t+10,forecast:{checked:true,review:{forecast_id:x.forecast_id}}},
situation:{expires:t+10,state:{id:x.state_id},result:{behaviour:x,evidence:x.evidence}}}
assert(auditPanel(ui,data,f).includes('Combined'))
f.situation.state.id='stale'
assert(!auditPanel(ui,data,f).includes('Combined'))
"""
        q=subprocess.run(['node','--input-type=module','-e',prog],input=json.dumps(rv.replay(None,'pitch')['behaviour']),capture_output=True,text=True)
        self.assertEqual(q.returncode,0,q.stderr[-300:])
