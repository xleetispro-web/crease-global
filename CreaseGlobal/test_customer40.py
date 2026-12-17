"""Read-only customer surface against isolated historical prefixes, no provider calls."""
import json
import shutil
import subprocess
import time
import unittest
from unittest.mock import patch

import core
import major_live
import public20
import test_major_schedule as sched


class MatchPresentation(unittest.TestCase):
    setUp = sched.Scheduler.setUp
    poll = sched.Scheduler.poll

    def match(self):
        key = sched.GAMES[0]
        self.poll([sched.recorded(key, 40, self.start)])
        return dict(action='matchCentre', page=1, fixture=key, filter='Live')

    def test_free_score_paid_outlook_and_second_check(self):
        q = self.match()
        with self.assertRaises(PermissionError):
            public20.beta(q, access=dict(unlocked=True))
        with self.assertRaises(ValueError):
            public20.beta(dict(q, access=dict(unlocked=True)), live=True)
        self.assertFalse(public20.unlockable(q['fixture'], False))
        self.assertTrue(public20.unlockable(q['fixture'], True))
        locked = public20.beta(q, live=True, weather=True, experimental=True)['major']
        self.assertTrue(locked['detail']['access']['eligible'])
        self.assertEqual(len(locked['detail']['commentary']), 12)
        self.assertEqual(len(locked['detail']['teams']), 2)
        self.assertGreater(locked['detail']['equation']['current_rate'], 0)
        for key in ['review', 'venue_record', 'valid_until', 'weather', 'proof', 'outlook', 'research', 'forecast_id']:
            self.assertNotIn('"'+key+'":', json.dumps(locked))
        paid = dict(expires=time.time()+8, premium=True, unlocked=True)
        out = public20.beta(q, live=True, weather=True, access=paid)
        detail = out['major']['detail']
        self.assertLessEqual(detail['valid_until'], paid['expires'])
        self.assertIn('review', detail)
        self.assertIn('weather', detail)
        public20.restrict(out, dict(paid, expires=time.time()-1))
        self.assertNotIn('review', detail)
        self.assertNotIn('weather', detail)
        self.assertFalse(detail['access']['unlocked'])
        self.assertEqual(self.fetch.call_count, 1)

    def test_delayed_changed_disabled_and_filter(self):
        q = self.match()
        data = public20.beta(dict(q, fixture=0, criteria={'format':'ODI'}), live=True)['major']
        self.assertEqual(data['rows'], [])
        data = public20.beta(dict(q, fixture=0, criteria={'format':'T20'}), live=True)['major']
        self.assertEqual(len(data['rows']), 1)
        with core.db() as c:
            raw = major_live.status(c, filter='Live', fixture=q['fixture'])
        with patch.object(major_live, 'status', return_value=raw):
            for changes in (dict(received=0), dict(changed=True), dict(stamp=None), dict(consistent=False)):
                with patch.dict(raw['detail'], changes):
                    self.assertFalse(public20.unlockable(q['fixture'], True))
                    self.assertNotIn('review', public20.beta(q, live=True, access=dict(unlocked=True))['major']['detail'])
            with patch.dict(raw, enabled=False):
                self.assertFalse(public20.unlockable(q['fixture'], True))
        self.assertEqual(self.fetch.call_count, 1)

    def test_player_history_is_date_bound_and_ambiguity_safe(self):
        row=dict(matches=9,last='2025-01-01',strike_rate=120.1,faced=140,secret='deny')
        h=dict(status='available',format='T20',gender='female',cutoff_exclusive='2026-07-01',
               source='Cricsheet',players=[dict(id='1234567a',all=row,years=[row],private='deny')])
        mapped=[dict(name='A',registry='1234567a')]
        f=dict(format='T20',gender='female',date='2026-07-01',pitch=dict(history=h),audit19=dict(mapped=mapped))
        records=[dict(batter='A',bowler='B')]
        got=public20.player_profiles(f,records)
        self.assertEqual(got[0]['overall']['strike_rate'],120.1)
        self.assertNotIn('deny',json.dumps(got))
        self.assertNotIn('1234567a',json.dumps(got))
        with patch.dict(row,last='2026-07-01'):
            self.assertFalse(public20.player_profiles(f,records))
        mapped.append(dict(name='B',registry='1234567a'))
        self.assertFalse(public20.player_profiles(f,records))

    @unittest.skipUnless(shutil.which('node'), 'Node checks')
    def test_render_and_refresh(self):
        q = self.match()
        trial = public20.beta(q, live=True, access=dict(unlocked=False, remaining=3))
        used = public20.beta(q, live=True, access=dict(unlocked=True, remaining=2))
        listing = public20.beta(dict(q, fixture=0), live=True)
        sample = public20.beta(dict(action='reviewCase', sample='late'))
        script = r"""
import fs from 'node:fs'
import assert from 'node:assert/strict'
import {shares40, betaForecast, recent40} from './forecast17.js'
const {trial,used,listing,sample}=JSON.parse(fs.readFileSync(0,'utf8'))
const src=fs.readFileSync('major-ui.js','utf8').replaceAll("'/forecast17.js'",JSON.stringify(new URL('./forecast17.js',import.meta.url).href))
const {openBeta,game40}=await import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'))
const esc=x=>String(x??'').replaceAll('<','&lt;')
const f=used.major.detail
const values=shares40(Object.values(f.review.rows.ball.value))
assert(Math.abs(values.reduce((x,y)=>x+y)-100)<1e-5)
for(const invalid of [[.4,.3],[.2,null],[-.1,1.1],[.6,.8]])assert.equal(shares40(invalid),null)
const safe=game40({esc},{...f,teams:['<svg onload=alert()>','Away'],league:'<script>',result:'<img onerror>'})
assert.doesNotMatch(safe,/<svg onload|<script>|<img onerror/)
const late=betaForecast({esc},sample.review)
assert.match(late,/Next 5 overs/)
assert.doesNotMatch(late,/Next 10 overs|Next 12 overs|Next 15 overs/)
const illegal=recent40({esc},{...f,commentary:[{slot:'1.4',legal:false,wide:true,runs:1,result:'Wide'}]})
assert.equal(illegal.match(/mx-blank/g).length,3)
assert.match(illegal,/Wd/)
let key=0,timers=new Map(),now=Date.now()
Date.now=()=>now
globalThis.setTimeout=(fn,ms)=>{timers.set(++key,{fn,ms});return key}
globalThis.clearTimeout=n=>timers.delete(n)
globalThis.document={addEventListener(){},removeEventListener(){},hidden:false}
globalThis.window={scrollTo(){},scrollY:0}
const body={innerHTML:'',querySelectorAll:()=>[]}
let click,unlocks=0,requests=0
const box={isConnected:true,contains:()=>true,querySelector:()=>body,addEventListener:(k,cb)=>{if(k==='click')click=cb}}
const root={firstElementChild:box,isConnected:true}
const ui={root,esc,login:()=>assert.fail('unexpected login'),section:'Home'}
globalThis.fetch=async(path,opts)=>{
  const q=JSON.parse(opts.body)
  requests++
  let d=null
  if(path==='/api/beta'){assert.equal(q.op,'unlock40');assert.equal(q.fixture,f.id);unlocks++;d={unlocked:true,remaining:2}}
  else {assert.equal(path,'/api/matches');d=q.action==='reviewCase'?sample:q.fixture?(unlocks?used:trial):listing}
  return {ok:true,status:200,json:async()=>structuredClone(d)}
}
const action=async dataset=>{
 await click({target:{closest:()=>({dataset,closest:()=>true})}})
 await new Promise(resolve=>setImmediate(resolve))
}
const gate=await openBeta(ui)
assert.equal(requests,0)
assert.match(body.innerHTML,/awaiting permission/)
await action({replay:'1'})
assert.match(body.innerHTML,/Historical replay/)
gate.dispose()
const page=await openBeta({...ui,live:true})
assert.match(body.innerHTML,/Match centre/)
assert.match(body.innerHTML,/CRR/)
await action({open:String(f.id),kind:'Live'})
assert.equal(unlocks,0)
assert.match(body.innerHTML,/Use 1 free match/)
assert.doesNotMatch(body.innerHTML,/Why this prediction/)
await action({unlock:String(f.id)})
assert.equal(unlocks,1)
const h=body.innerHTML
const order=['mx-scorecard','mx-deliveries','Sixth Sense AI','Next delivery','Innings projection','Match winner','Pitch & ground','Live commentary']
let position=-1
for(const item of order){assert(h.indexOf(item)>position,item);position=h.indexOf(item)}
assert.doesNotMatch(h,/undefined|NaN|\[object Object\]|<pre>|log loss|Training/)
assert.match(h,/Why this prediction/)
now+=120000
for(const job of [...timers.values()])if(job.ms!==12000)job.fn()
assert.doesNotMatch(body.innerHTML,/Why this prediction|Next delivery/)
assert.match(body.innerHTML,/Delayed/)
page.dispose()
"""
        proc = subprocess.run(['node', '--input-type=module', '-e', script], input=json.dumps(dict(
            trial=trial, used=used, listing=listing, sample=sample)), text=True, capture_output=True, timeout=20)
        self.assertEqual(proc.returncode, 0, proc.stderr[-1000:])
        self.assertEqual(self.fetch.call_count, 1)
