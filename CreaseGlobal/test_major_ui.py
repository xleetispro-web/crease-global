"""Owner-only Major browser and Telegram status tests. No provider or browser needed."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import shutil
import sqlite3
import subprocess
import sys
import unittest
import telegram_bot as bot

ROOT=Path(__file__).resolve().parent

class MajorOwnerUI(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'),'Requires Node for the owner ledger view')
    def test_mixed_horizon_units_and_sample_weighting(self):
        script=r"""
import fs from 'node:fs'
import assert from 'node:assert/strict'
const code=fs.readFileSync('major-ui.js','utf8')
const start=code.indexOf(' async function compare58('), end=code.indexOf(' async function inspect56(',start)
assert(start>0&&end>start)
const rows=[1,3].map(n=>({fixture:n,raw:n,unique:n,excluded:{},observed:{
 champion:{n,brier:.1*n,logLoss:.25,positive:0},engines:{}},timed:{champion:{n:0}},
 horizons:{innings:{n,ae:n},chase:{n,brier:.2,logLoss:.3},match:{n,brier:.4,logLoss:.5},
 'observed ball':{n,brier:.7,logLoss:1.25}}}))
const controls=Array.from({length:9},(_,i)=>({dataset:{tab58:String(i)}}))
const el={style:{},open:true,contains:()=>true,querySelector:()=>({}),querySelectorAll:()=>controls}
const fn=new Function('request','table','checkLedger58','button','note','horizon','home',
 code.slice(start,end)+';return compare58')
const compare=fn(q=>rows.find(r=>r.fixture===q.fixture),(c,r)=>JSON.stringify([c,r]),x=>x,()=>'',()=>'',x=>x,false)
await compare(el,rows)
for(const i of [4,7,8]){
 controls[i].onclick()
 const [cols,data]=JSON.parse(el.innerHTML)
 if(i===4){assert.deepEqual(cols,['#','innings']);assert.equal(data[1][1],'3.000 / 3')}
 if(i===7){assert.equal(data.length,4);assert.equal(data[0][3],'2.500000');assert.equal(data[1][4],'0.200000')}
 if(i===8){assert.equal(data[0][2],4);assert.equal(data[0][3],'0.250000')}
}
"""
        subprocess.run([shutil.which('node'),'--input-type=module','-'],input=script,cwd=ROOT,
                       encoding='utf-8',check=True,timeout=20)

    @unittest.skipUnless(shutil.which('node'),'Requires Node to run the private form fixture')
    def test_user_initiated_clipboard(self):
        script=r"""
import fs from 'node:fs'
import assert from 'node:assert/strict'
const {openSetup}=await import('data:text/javascript;base64,'+fs.readFileSync('activation.js').toString('base64'))
const sample='Sample_0123456789_Anonymous'
let clipboard=' \t'+sample+'\r\n',reads=0,calls=0,task,prevented=0,fail=false
Object.defineProperty(globalThis,'navigator',{value:{clipboard:{readText:async()=>{reads++;if(fail)throw Error();return clipboard}}}})
const events={},stamp={textContent:''}
const field={value:'',matches:()=>true,isConnected:true,setCustomValidity:v=>field.error=v,focus(){}}
const form=field.form={elements:{secret:field},dataset:{config:'key',key:'sportmonks'},querySelector:()=>stamp}
const box={addEventListener(type,fn){events[type]=fn},querySelector:sel=>sel.includes('sportmonks')?field:null}
const status={keys:{sportmonks:'Missing'},events:[],daily:0,used:0}
globalThis.fetch=async(url,opts)=>{
 assert.equal(url,'/api/activation')
 calls++
 const payload=JSON.parse(opts.body)
 if(payload.action==='saveKey'){
  assert.equal(payload.kind,'sportmonks')
  assert(payload.secret===sample)
  if(fail)throw Error('Network failed')
  status.keys.sportmonks='Saved'
 }
 return {ok:true,status:200,json:async()=>({status})}
}
const mount=await openSetup({esc:String,note:String,chip:String,panel:(_,b)=>b,title:String,guard:fn=>task=fn()})
mount({firstElementChild:box})
assert.match(box.innerHTML,/type="password"/)
assert.match(box.innerHTML,/Paste token/)
assert.equal(reads,0)
let start=box.innerHTML
const event={isTrusted:true,target:{closest:()=>({form,dataset:{},hasAttribute:()=>true})},preventDefault(){prevented++}}
await events.click({...event,isTrusted:false})
assert.equal(reads,0)
await events.click(event)
assert.equal(reads,1)
assert.equal(field.value,sample)
assert(!stamp.textContent.includes(sample))
assert(stamp.textContent.includes('Format OK'))
assert.equal(start,box.innerHTML)
fail=true
await events.click(event)
assert.equal(field.value,sample)
assert.match(stamp.textContent,/Ctrl\+V/)
const paste=v=>events.paste({target:field,clipboardData:{getData:()=>v},preventDefault(){prevented++}})
paste('https://wrong.test')
assert(field.error)
paste('x'.repeat(513))
assert(field.error)
paste('\u200b'+sample+'\u0000')
assert(!field.error)
assert.equal(field.value,sample)
assert.equal(reads,2)
assert.equal(calls,1)
assert.equal(start,box.innerHTML)
const submit=async()=>{events.submit({target:form,preventDefault(){}});await task}
await assert.rejects(submit,/Network failed/)
assert.equal(field.value,sample)
fail=false
await submit()
assert.equal(field.value,'')
assert.equal(calls,3)
assert(!box.innerHTML.includes(sample))
"""
        run=subprocess.run([shutil.which('node'),'--input-type=module','-'],input=script,cwd=ROOT,
                           capture_output=True,timeout=15,text=True,encoding='utf8',errors='replace')
        self.assertEqual(run.returncode,0,run.stderr[-800:])

    def test_telegram_operational_status_only(self):
        with patch.dict(sys.modules,major_live=SimpleNamespace(telegram_status=lambda c:'Cache available')):
            user=bot.Session()
            self.assertIn('/major',bot.HELP)
            self.assertEqual(user.reply(None,'/major'),'Cache available')
            self.assertIn('private',user.reply(None,'/major 100'))
            self.assertIsNone(user.key)
        def unavailable(c):
            raise sqlite3.OperationalError('private stack')
        with patch.dict(sys.modules,major_live=SimpleNamespace(telegram_status=unavailable)):
            text=user.reply(None,'/major')
            self.assertIn('unavailable',text)
            self.assertNotIn('private stack',text)

    def test_owner_only_lazy_screen(self):
        js=(ROOT/'app.js').read_text(encoding='utf8')
        self.assertIn("state.owner?btn('Sportmonks Major'",js)
        route=js.split("if(name==='Major'){",1)[1].split("if(name===",1)[0]
        self.assertLess(route.index('if(!state?.owner)'),route.index("import('/major-ui.js')"))
        screen=(ROOT/'major-ui.js').read_text(encoding='utf8')
        self.assertIn('href="https://open-meteo.com/" rel="noopener noreferrer"',screen)
        screen=screen.replace('href="https://open-meteo.com/"','',1)
        for field in ('sessionStorage','localStorage','api_token=','https://','data-key='):
            self.assertNotIn(field,screen)

    @unittest.skipUnless(shutil.which('node'),'Node is optional for isolated browser-component tests')
    def test_render_and_protect_forecasts(self):
        # The runtime exercises the real page module, with minimal DOM fixtures and
        # synthetic responses. Status reads may never invoke an external API.
        script=r"""
import fs from 'node:fs'
import assert from 'node:assert/strict'
const module=await import('data:text/javascript;base64,'+fs.readFileSync('major-ui.js').toString('base64'))
const now=Date.now()/1000
let clock=now
Date.now=()=>clock*1000
const sample={
 id:41,title:'Ben & <script>alert(1)</script>',score:'65/1',league:'Example',format:'ODI',status:'Live',
 received:now,updated:now-1,stamp:now-22,eligible:true,consistent:true,delay_seconds:3,events:[{batter:'B1',bowler:'B2'}],
 diagnostics:[],periods:[],research:{status:'Single-source research',independent:false,credit:0,
 position:32,issued:now-4,expires:now+45,forecast:{checked:true,independent:false,wicket:.10,engines:[{name:'Engine A',wicket:.15}],
 ensemble_wicket:.12,disagreement:.05,ball:{'1':.4},horizons:{current:{unit:'runs',value:9,low:6,high:13,source:'Example'}}},
 intelligence:[['Venue','Available']],metrics:{forecasts:3,scored:1,errors:{current:1.5},engines:{e:{n:1,brier:.15}}}}
}
const response={enabled:true,trial_end:'2026-12-30',counts:{Live:1},last_ok:now,
 status:'Checked',rows:[sample],total:2,page:1,pages:2,coverage:[{name:'<img onerror="x">',count:2}],missing:['Example A'],
 study:{target:75,shadow:1,verified:0}}
let auth=true,resume=false,confirmations=[],calls=[],task
const box={isConnected:true,addEventListener(type,fn){this.handler=fn},querySelectorAll:()=>[],contains:()=>false}
globalThis.document={hidden:false,querySelector:()=>null}
globalThis.window={scrollTo(){}}
globalThis.confirm=s=>{confirmations.push(s);return resume}
globalThis.setTimeout=()=>1
globalThis.fetch=async(path,opts)=>{
 assert.equal(path,'/api/activation')
 assert.equal(opts.method,'POST')
 assert.equal(opts.cache,'no-store')
 assert.equal(opts.credentials,'same-origin')
 assert.equal(opts.headers['X-Crease-Client'],'web')
 const q=JSON.parse(opts.body)
 calls.push(q)
 if(q.action==='majorControl')response.enabled=q.enabled
 const result={...response,detail:q.fixture?sample:null}
 return {ok:auth,status:auth?200:401,json:async()=>({major:result})}
}
const esc=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
let revoked=false
const ui={esc,note:esc,chip:esc,stat:(a,b)=>esc(a)+' '+esc(b),title:(a,b)=>esc(a)+b,panel:(a,b)=>esc(a)+b,
 table:(a,b)=>esc(JSON.stringify([a,b])),empty:esc,pct:v=>v==null?'—':(v*100).toFixed(1)+'%',num:v=>v==null?'—':String(v),
 icon:()=>'',guard:fn=>task=fn(),login:()=>{revoked=true;box.isConnected=false}}
async function click(dataset){
 box.handler({target:{closest:()=>({dataset})}})
 await task
}
const mount=await module.openMajor(ui)
mount({firstElementChild:box})
assert.deepEqual(calls,[{action:'major',page:1,filter:'All',fixture:0}])
assert.match(box.innerHTML,/2026-12-30/)
assert.match(box.innerHTML,/€29/)
assert.match(box.innerHTML,/Single source/)
assert.match(box.innerHTML,/0 \/ 75/)
assert(!box.innerHTML.includes('<script>')&&!box.innerHTML.includes('<img'))
await click({majorFilter:'Completed'})
assert.equal(calls.at(-1).filter,'Completed')
await click({majorPage:'2'})
assert.equal(calls.at(-1).page,2)
await click({fixture:'41'})
assert.equal(calls.at(-1).fixture,41)
assert.match(box.innerHTML,/Research forecast/)
sample.research.forecast.movement={issued:now-60,attempts:1,legal:1,score:1,lost:0,wicket_pp:0.125,innings:-1.8}
await click({major:'refresh'})
assert.match(box.innerHTML,/Since the previous forecast/)
assert.match(box.innerHTML,/-1.80 runs/)
assert.match(box.innerHTML,/\+0.13 percentage points/)
assert.match(box.innerHTML,/Engine A/)
assert.match(box.innerHTML,/Performance by engine and outcome/)
assert.match(box.innerHTML,/Run forecast errors/)
assert.match(box.innerHTML,/65\/1/)
assert.match(box.innerHTML,/Event to receipt Unavailable/)
assert(!box.innerHTML.includes('<script>'))
sample.event_time=now-3
await click({major:'refresh'})
assert.match(box.innerHTML,/Event to receipt 3 s/)
for(const field of ['independent','credit','issued']){
 const prior=sample.research[field]
 sample.research[field]=field==='issued'?now+4:1
 await click({major:'refresh'})
 assert(!box.innerHTML.includes('Engine A'))
 sample.research[field]=prior
}
sample.eligible=false
await click({major:'refresh'})
assert.match(box.innerHTML,/Forecast withheld/)
assert(!box.innerHTML.includes('Since the previous forecast'))
const originalMetrics=sample.research.metrics
sample.published=69
sample.publication_sequences=2
sample.consistent=false
sample.research.metrics={observations:0,forecasts:0,scored:0,unclocked:0}
await click({major:'refresh'})
assert.match(box.innerHTML,/Forecast counts unavailable/)
assert.match(box.innerHTML,/Whole match · 69 private publications retained across 2 sequences/)
assert(!box.innerHTML.includes('0 published'))
assert(!box.innerHTML.includes('Recorded forecasts · latest sequence'))
sample.consistent=true
sample.research.metrics={...originalMetrics,forecasts:57,scored:0,unclocked:47,missed:9,late:0}
await click({major:'refresh'})
assert.match(box.innerHTML,/57 published · 0 timed outcomes · 47 without event time · 9 missed attempts · 0 late/)
assert(!box.innerHTML.includes('Engine A'))
sample.research.metrics={...originalMetrics,forecasts:7,scored:0,unclocked:3}
await click({major:'refresh'})
assert.match(box.innerHTML,/7 published · 0 timed outcomes · 3 without event time/)
assert.match(box.innerHTML,/69 private publications retained across 2 sequences/)
delete sample.published
delete sample.publication_sequences
sample.research.metrics=originalMetrics
sample.eligible=true
sample.research.forecast.checked=false
await click({major:'refresh'})
assert(!box.innerHTML.includes('Engine A'))
sample.research.forecast.checked=true
sample.stamp=now-100
await click({major:'refresh'})
assert(!box.innerHTML.includes('Engine A'))
assert.match(box.innerHTML,/Last delivery update.*100 s old/)
sample.stamp=now-22
clock+=46
await click({major:'refresh'})
assert.match(box.innerHTML,/estimate has expired/)
clock+=91
await click({major:'refresh'})
assert.match(box.innerHTML,/Stale/)
assert(!box.innerHTML.includes('Engine A'))
await click({fixture:'0'})
let before=calls.length
await click({major:'pause'})
assert.equal(calls.length,before)
resume=true
await click({major:'pause'})
assert.deepEqual(calls.at(-1),{action:'majorControl',enabled:false,confirm:true})
assert.match(box.innerHTML,/Resume Major/)
await click({major:'resume'})
assert.match(confirmations.at(-1),/30 December 2026/)
assert.deepEqual(calls.at(-1),{action:'majorControl',enabled:true,confirm:true})
auth=false
await click({major:'refresh'})
assert(revoked)
"""
        proc=subprocess.run([shutil.which('node'),'--input-type=module','-'],input=script,cwd=ROOT,
                            capture_output=True,timeout=15,text=True,encoding='utf8',errors='replace')
        self.assertEqual(proc.returncode,0,proc.stderr[-1100:])

if __name__=='__main__':
    unittest.main()
