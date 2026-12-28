"""Read-only website checks. Only local archive prefixes and synthetic provider clocks."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import core
import major_live
import public20
import review17
import test_major_schedule as scheduler


class Projection(unittest.TestCase):
    setUp=scheduler.Scheduler.setUp
    poll=scheduler.Scheduler.poll

    def get_game(self):
        key=scheduler.GAMES[0]
        raw=scheduler.recorded(key,40,self.start)
        self.poll([raw])
        with core.db() as c:
            admin=major_live.status(c,filter='Live',fixture=key)
        self.assertTrue(admin['detail']['research']['forecast']['review']['proof'])
        return key,admin

    def test_owner_and_action_allowlist(self):
        for role in (False, None, 'owner', 1):
            with self.assertRaises(PermissionError):
                public20.handle({'action':'matchCentre'},owner=role)
        for q in ({'action':'majorControl'}, {'action':'major'}, {'action':'reviewCase','sample':'other'},
                  {'action':'reviewCase','sample':'early','secret':'x'},
                  {'action':'matchCentre','page':1,'filter':'Live','fixture':0,'enabled':True}):
            with self.assertRaises(ValueError):
                public20.handle(q,owner=True)

    def test_same_forecast_shorter_projection_no_trace(self):
        key,admin=self.get_game()
        q=dict(action='matchCentre',page=1,filter='Live',fixture=key)
        site=public20.handle(q,owner=True)['major']
        self.assertEqual(self.fetch.call_count,1)
        self.assertEqual(site['counts']['Live'],1)
        raw=admin['detail']['research']['forecast']['review']
        doc=site['detail']['research']['forecast']['review']
        self.assertEqual(doc['forecast_id'],raw['forecast_id'][:16])
        self.assertEqual(doc['selection']['wicket'],raw['proof']['selected']['wicket'])
        self.assertEqual(doc['rows']['ball']['value'],raw['rows']['ball']['value'])
        self.assertEqual(len(doc['engines']),5)
        self.assertEqual(len(doc['summary']),4)
        self.assertEqual(len(doc['slots']),len(raw['slots']))
        self.assertLess(len(json.dumps(site)),len(json.dumps(admin))/2)
        self.assertIn('Matchup',dict(site['detail']['research']['intelligence']))
        self.assertIn('Match',dict(site['detail']['research']['intelligence']))
        self.assertIn('runs',dict(site['detail']['research']['intelligence'])['Match'])
        bad='CONFIDENTIAL-CANARY'
        def poison(x):
            if isinstance(x,dict):
                for v in list(x.values()):poison(v)
                x.update(secret=bad,keys=bad,diagnostic_log=bad)
            elif isinstance(x,list):
                for v in x:poison(v)
        poison(admin)
        raw['proof']['engines'][0]['inputs']={'token':bad}
        raw['language']['usage']={'input_tokens':bad}
        admin['detail']['research']['intelligence'].append(['Raw settings',bad])
        text=json.dumps(public20.project(admin))
        self.assertNotIn(bad,text)
        for k in ['usage','cost','token','budget','settings','seal','proof','inputs','mapped','players',
                  'examples','diagnostic_log','features','receipt','audit19','admin','binding','experiment',
                  'review_packet','vote','votes','witness','permissions','trial_end','records_used','metrics']:
            self.assertNotIn('"'+k+'":',text,k)

    def test_mismatch_and_expiry_remove_all_estimates(self):
        _,data=self.get_game()
        doc=data['detail']['research']['forecast']['review']
        def withheld():
            f=public20.project(data)['detail']
            self.assertEqual(f['research']['forecast'],{})
            self.assertNotIn('comparison',f)
            self.assertNotIn('forecasts',f['pitch'].get('model',{}))
        with patch.dict(doc['state'],id=doc['state']['id'][:16]+'x'):
            withheld()
        with patch.dict(doc,expires=0):
            withheld()
        with patch.dict(data['detail']['research'],independent=True):
            withheld()
        with patch.dict(data,last_error='private diagnostic'):
            withheld()
            self.assertNotIn('private diagnostic',json.dumps(public20.project(data)))

    @unittest.skipUnless(shutil.which('node'),'Requires Node for JS rendering')
    def test_authenticated_views_and_replay(self):
        key,admin=self.get_game()
        site=public20.project(admin)
        replay=review17.replay(None,'pitch')
        js=r"""
import fs from 'node:fs'
import assert from 'node:assert/strict'
import * as forecasts from './forecast17.js'
const {site,admin,full,normal}=JSON.parse(fs.readFileSync(0,'utf8'))
const source=fs.readFileSync('major-ui.js','utf8').replace("'/forecast17.js'",JSON.stringify(new URL('./forecast17.js',import.meta.url).href))
const {openMajor}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'))
let calls=[],job,handler,clock=Date.now()
Date.now=()=>clock
globalThis.window={scrollTo(){}}
globalThis.document={createElement(){},querySelector(){return null},hidden:false}
globalThis.setTimeout=()=>1
globalThis.fetch=async(path,opts)=>{
  const req=JSON.parse(opts.body)
  calls.push([path,req.action])
  return {ok:true,status:200,json:async()=>req.action==='reviewCase'?{review:path==='/api/matches'?normal:full}:{major:site}}
}
const esc=v=>String(v??'').replaceAll('<','&lt;')
const ui={esc,icon:()=>'',guard:fn=>job=fn(),empty:esc,note:esc,chip:esc,table:(a,b)=>esc(JSON.stringify([a,b])),
  title:(a,b)=>esc(a)+(b||''),stat:(a,b)=>esc(a)+esc(b),panel:(a,b)=>esc(a)+b,
  pct:v=>v==null?'—':(v*100).toFixed(1)+'%',num:v=>v==null?'—':String(v)}
const box={isConnected:true,querySelectorAll:()=>[],contains:()=>false,
 addEventListener(k,f){if(k==='click')handler=f}}
const mount=await openMajor({...ui,home:true})
mount({firstElementChild:box})
function clean(h){
  assert.doesNotMatch(h,/Admin|data-key|Feed settings|Pause Major|API setup|<pre>|Raw settings|Records used|evidenceForm|Historical inputs|Undefined|undefined|NaN|\[object Object\]/i)
}
clean(box.innerHTML)
for(const t of ['Live','Upcoming','Results','Search and filters'])assert(box.innerHTML.includes(t),t)
async function click(dataset){handler({target:{closest:()=>({dataset})}});await job}
await click({fixture:String(site.detail.id)})
clean(box.innerHTML)
for(const t of ['Next delivery','This over','Next over','Next 5 overs','Rolling additions','Checkpoints','Cumulative checkpoints','Final team score','Five wicket engines','AI Review','Agli ball','Pitch Intelligence','Matchup','Boundary','By legal position'])assert(box.innerHTML.includes(t),t)
assert(calls.every(([p,a])=>p==='/api/matches'&&a==='matchCentre'))
const count=calls.length
await click({major:'pause'})
assert.equal(calls.length,count)
const f=admin.detail
const audit=forecasts.matchReview({...ui,admin:true},admin,f,f.research)
assert.match(audit,/Records used/)
assert.match(audit,/Owner diagnostics/)
assert.match(audit,/Calculation receipt/)
assert(audit.includes(f.research.forecast.review.forecast_id))
assert(audit.includes(String(f.research.forecast.review.proof.model.platt[1])))
assert.doesNotMatch(box.innerHTML,/Calculation receipt|changePoints|modelHash|blendWeight/)
const renderHold=r=>forecasts.matchReview({...ui,admin:true},admin,f,{...f.research,reason:'Internally checked.',...r})
const expired=renderHold({expires:clock/1000-1})
assert.match(expired,/Forecast no longer current/)
assert.doesNotMatch(expired,/Internally checked|Agli ball/)
assert.match(renderHold({forecast:{...f.research.forecast,review:null}}),/Waiting for a current review/)
assert.match(renderHold({credit:1}),/verification status is inconsistent/)
clock+=120000
await click({major:'refresh'})
assert(!box.innerHTML.includes('Agli ball'))
assert(!box.innerHTML.includes('Player behaviour · next delivery'))
const body={}
const root={firstElementChild:{addEventListener(){},querySelectorAll:()=>[],querySelector:()=>body}}
await forecasts.replays(root,ui)
clean(body.innerHTML)
assert.match(body.innerHTML,/Combined/)
// Compare to the actual projected evidence, independent of the frozen model revision.
assert.match(body.innerHTML,/With venue/)
assert.match(body.innerHTML,/Production weight 0/)
for(const v of Object.values(normal.pitch.model.forecasts.innings)) {
 assert(Number.isFinite(v));assert(body.innerHTML.includes(v.toFixed(2)))
}
for(const k of ['0','1','2','3','4','6','other']){
 const v=normal.behaviour.forecasts.combined[k]
 assert(Number.isFinite(v));assert(body.innerHTML.includes((v*100).toFixed(2)+'%'))
}
assert(!body.innerHTML.includes('Owner diagnostics'))
assert(!/NaN|Infinity/.test(body.innerHTML))
assert.equal(calls.at(-1)[0],'/api/matches')
await forecasts.replays(root,{...ui,admin:true})
assert.match(body.innerHTML,/Owner diagnostics/)
assert.match(body.innerHTML,/Records used/)
assert.equal(calls.at(-1)[0],'/api/activation')
"""
        r=subprocess.run(['node','--input-type=module','-e',js],input=json.dumps(dict(site=site,admin=admin,full=replay,
                         normal=public20.review(replay))),text=True,capture_output=True,cwd=Path(__file__).parent,timeout=20)
        self.assertEqual(r.returncode,0,r.stderr[-700:])
