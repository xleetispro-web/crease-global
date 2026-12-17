import unittest,sqlite3,time,json,math,subprocess,shutil
from unittest.mock import patch
import core,major_context as mc,major_match as mm,major_live as ml
import pitch18 as p,pitch_model as pm,review17 as rv,test_major_schedule as sch,situation as lab

class Integration(unittest.TestCase):
    def test_real_code_15_only(self):
        s=dict(id=15,name='1 No Ball + 4 Byes',runs=1,noball=1,noball_runs=1,bye=4,leg_bye=0,four=False,six=False,is_wicket=False)
        def score(**kw):return mm._score(dict(score=dict(s,**kw),score_id=15))
        self.assertEqual(score(),dict(bat=0,runs=5,extras=5,noball=1,wicket=False,legal=False))
        for kw in [dict(bye=3),dict(name='1 Bye'),dict(runs=2),dict(is_wicket=True),dict(four=True)]:
            with self.assertRaises(ValueError):score(**kw)
    def test_stadium_binding(self):
        f=dict(venue_id=12,city='Manuka,  Canberra, Australian Capital Territory',venue='Manuka Oval',country_id=98)
        self.assertEqual(mc.site(f)['lat'],-35.318111)
        self.assertIsNone(mc.site(dict(f,city='Canberra')))
        self.assertIsNone(mc.site(dict(f,country_id=146)))
    def test_queue(self):
        c=sqlite3.connect(':memory:');self.addCleanup(c.close)
        c.execute('create table major_fixtures(id,start,status,summary,detail)')
        now=time.time()
        with c:
            for k in range(30):
                c.execute('insert into major_fixtures values(?,?,?,?,null)',(k,now+6000,'Upcoming',json.dumps(dict(id=k,status='Upcoming'))))
        self.assertEqual(p.scan(c,now)[0]['checked'],24)
        self.assertEqual(p.scan(c,now)[0]['checked'],6)
        self.assertEqual(p.scan(c,now)[0]['checked'],0)
        self.assertEqual(c.execute('select sum(revisions) from pitch_scan').fetchone()[0],30)
    @unittest.skipUnless(p.profiles.DB.is_file(),'Separate index required')
    def test_replay(self):
        doc=rv.replay(None,'pitch');z=doc['pitch']['model']
        self.assertEqual(z['status'],'Experimental')
        self.assertEqual(z['weight'],0)
        self.assertNotIn('wicket',z['forecasts'])
        self.assertEqual(set(z['forecasts']),set(pm.ACTIONS)|{'current_total'})
        self.assertLess(z['ground']['last'],'2026-01-01')
        self.assertEqual(z['ground']['matches'],63)
        for k,v in z['forecasts'].items():
            self.assertAlmostEqual(v['before'],doc['rows'][k]['value'])
            self.assertAlmostEqual(v['after']-v['before'],sum(z['forecasts']['current' if k=='current_total' else k]['contributions'].values()))
        x=z['paths']
        self.assertGreater(x['transitions'],1000)
        self.assertAlmostEqual(x['before']['next_delivery']['wicket'],x['after']['next_delivery']['wicket'])
        self.assertNotEqual(x['before']['checkpoints'],x['after']['checkpoints'])
        self.assertEqual(rv.replay(None,'early')['pitch']['model']['status'],'Withheld')
    @unittest.skipUnless(shutil.which('node') and p.profiles.DB.is_file(),'Requires Node and separate profiles')
    def test_ui(self):
        doc=rv.replay(None,'pitch')
        script="""
import fs from 'node:fs'
import assert from 'node:assert/strict'
import {pitchPanel} from './forecast17.js'
const p=JSON.parse(fs.readFileSync(0,'utf-8'))
const esc=s=>String(s).replaceAll('<','&lt;')
const ui={esc,note:esc,chip:esc,table:(a,b)=>esc(JSON.stringify([a,b]))}
const html=pitchPanel(ui,p)
for(const x of ['Pitch Intelligence','Innings','Chelmsford','Next 5 overs','Reviewer 6','Experimental','173.71','Run scenarios'])assert(html.includes(x),x)
assert(!pitchPanel(ui,{...p,expires:1}).includes('173.71'))
"""
        r=subprocess.run(['node','--input-type=module','-e',script],input=json.dumps(doc['pitch']),text=True,capture_output=True)
        self.assertEqual(r.returncode,0,r.stderr[-350:])

class MockFeed(unittest.TestCase):
    setUp=sch.Scheduler.setUp
    poll=sch.Scheduler.poll
    def test_first_eligible_prefix_reaches_sealed_shadow(self):
        self.enterContext(patch('worker.offline',return_value=False))
        game=sch.GAMES[0];f=sch.recorded(game,40,self.start)
        f['venue']=dict(id=12,name='Manuka Oval',city='Manuka,  Canberra, Australian Capital Territory',country_id=98)
        self.poll([f])
        with core.db() as c:
            row=lab._last(c,game);self.assertTrue(row[10])
            data=lab.valid(row)
            self.assertEqual(data['pitch']['status'],'Experimental',data['pitch'].get('reason'))
            self.assertEqual(data['pitch']['vid'],'241ce892')
            self.assertEqual(data['pitch']['weight'],0)
            self.assertLess(len(row[7]),64000)
            self.assertFalse(data['pitch']['context']['used'])
            view=ml.status(c,fixture=game)['detail']['pitch']
            self.assertNotIn('error',view)
            self.assertTrue(view['observed'])
        self.assertEqual(p.tick()['failed'],0)
        with core.db() as c:self.assertEqual(lab._last(c,game)[0],row[0])
