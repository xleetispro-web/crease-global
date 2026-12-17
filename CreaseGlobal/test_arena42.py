"""Owner Arena rendering and action checks using synthetic snapshots, with outbound networking blocked."""
from pathlib import Path
import shutil
import subprocess
import unittest

HERE = Path(__file__).resolve().parent
NODE = shutil.which("node")
CHROME = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")

FIXTURE = r"""
import assert from 'node:assert/strict'
import {renderArena,filterArena,changeRequest} from './arena42.js'
const workers=Array.from({length:18},(_,k)=>({
  i:k+1,label:'Worker '+(k+1),status:'Ready',mission:'Observe <b>now</b>',score:null,points:0,
  engines:k===3?['Bayesian']:['Context'],partners:[1,2],effect:[300,-.00001,.0002]
}))
const d={
 workers,verified:0,target:75,master:{stage:'Testing'},
 controls:{optimization:true,paused:false,emergency:false,deployment:false},
 jobs:[{id:23,at:200000,league:'Cup',format:'ODI',engine:['Bayesian'],workers:[4,7],objective:'Study'},
       {id:24,at:100000,league:'Trophy',format:'T20',engine:'Context',workers:[1],objective:'Other'}],
 suggestions:[{id:17,problem:'Assess recent change',proposal:'Try <i>this</i>',availableActions:['run','later'],job:23}],
 latency:[{stage:'Internal inference',n:100,p50:.005,p95:.01,p99:.013},{stage:'Provider feed delay',n:0,p50:500}],
 engines:[{name:'Bayesian',previous:.3,brier:.4,loss:.56,n:45}]
}
"""

@unittest.skipUnless(NODE, 'Node is required to execute the frontend')
class TestArena42(unittest.TestCase):
    def run_module(self, case):
        result = subprocess.run([NODE,'--input-type=module'],input=FIXTURE+case,cwd=HERE,
                                capture_output=True,encoding='utf-8',timeout=45)
        self.assertEqual(result.returncode,0,result.stderr[-1600:])

    def test_scoping_and_evidence(self):
        self.run_module(r"""
const page=renderArena(d)
assert.equal(page.match(/class="a42worker"/g).length,18)
assert.equal(page.match(/aria-label="Unranked"/g).length,18)
assert.equal(page.includes('<b>now</b>'),false)
assert.ok(page.includes('Insufficient evidence for a ranking'))
assert.deepEqual(filterArena(d,{format:'ODI',days:'1',engine:'bayesian',league:'Cup'},201000).workers.map(w=>w.i),[4,7])
assert.equal(filterArena(d,{days:'1'},201000).jobs.length,1)
assert.equal(filterArena(d,{days:'1'},99000).jobs.length,0)
const mixed={...d,jobs:[{...d.jobs[0],engine:'All six'},{...d.jobs[0],slice:true}]}
assert.equal(filterArena(mixed,{engine:'Bayesian'}).jobs.length,2)
assert.ok(renderArena(mixed,{tab:'jobs'}).includes('1 assignment · 1 league slice'))
workers[3].score=0;workers[4].score=75;workers[5].score=75
const ranked=renderArena(d)
assert.equal(ranked.match(/aria-label="Rank 1"/g).length,2)
assert.equal(ranked.match(/aria-label="Rank 3"/g).length,1)
const m=renderArena(d,{tab:'performance'})
assert.ok(m.includes('0.005 ms')&&m.includes('+0.10000000')&&!m.includes('500 ms'))
assert.equal(renderArena(d,{tab:'advisor'}).includes('<i>this</i>'),false)
assert.equal(changeRequest(d,'suggest','reject',0),null)
assert.equal(changeRequest(d,'suggest','approve',99),null)
assert.equal(changeRequest(d,'control','constructor'),null)
assert.equal(changeRequest(d,'control','rewards'),null)
assert.deepEqual(changeRequest(d,'control','optimization').query,{op:'control',name:'optimization',value:false,lang:'en'})
assert.deepEqual(changeRequest(d,'suggest','run',0,'hi').query,{op:'suggest',action:'run',id:17,lang:'hi'})
""")

    @unittest.skipUnless(CHROME.exists() and (HERE.parent/'qa23/package').exists(), 'Local browser QA tools unavailable')
    def test_browser(self):
        self.run_module(r"""
import {createRequire} from 'node:module'
const {chromium}=createRequire(import.meta.url)('../qa23/package')
const b=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',args:['--disable-background-networking']})
try{
 const c=await b.newContext({serviceWorkers:'block'})
 await c.route('**/*',route=>{
  const path=new URL(route.request().url()).pathname
  if(path==='/')return route.fulfill({contentType:'text/html',body:'<!doctype html><html data-mode="light"><head><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="/style.css"><link rel="stylesheet" href="/arena42.css"></head><body class="ownerSite"><main id="test" class="shell"></main></body></html>'})
  if(['/arena42.js','/style.css','/arena42.css'].includes(path))return route.fulfill({path:process.cwd()+path})
  return route.abort()
 })
 const p=await c.newPage()
 const errors=[]
 p.on('pageerror',err=>errors.push(err.message))
 p.setDefaultTimeout(3000)
 await p.goto('https://arena.invalid/')
 await p.evaluate(async d=>{
   window.calls=[]
   const {mount}=await import('/arena42.js')
   window.h=await mount(document.querySelector('#test'),async q=>{window.calls.push({...q});return d})
 },d)
 assert.equal(await p.locator('details.a42worker').count(),18)
 for(const width of [1360,375]){
  await p.setViewportSize({width,height:850})
  for(const view of ['workers','jobs','performance','controls','advisor']){
   await p.click('button[data-a42=view][data-value='+view+']')
   if(view==='workers')await p.click('[data-fold=worker-3]>summary')
   if(view==='advisor'){
    await p.selectOption('[data-select42=lang]',width===375?'hi':'hinglish')
    await p.click('[data-fold=advice-17]>summary')
   }
   assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),view+' overflow at '+width)
  }
 }
 const call=()=>p.evaluate(()=>window.calls.at(-1))
 assert.deepEqual(await call(),{op:'status',lang:'hi'})
 await p.click('[data-a42=suggest][data-value=run]')
 await p.click('dialog button[type=submit]')
 assert.equal((await call()).op,'status')
 await p.fill('dialog input[type=password]','fixture-only')
 await p.check('dialog input[type=checkbox]')
 await p.click('dialog button[type=submit]')
 assert.deepEqual(await call(),{op:'suggest',action:'run',id:17,lang:'hi',confirm:true,current:'fixture-only'})
 assert.equal(await p.locator('dialog').count(),0)
 await p.click('[data-a42=view][data-value=controls]')
 await p.click('[data-a42=control][data-value=optimization]')
 await p.keyboard.press('Escape')
 await p.waitForSelector('dialog',{state:'detached'})
 assert.equal((await call()).op,'suggest')
 await p.evaluate(()=>window.h.dispose())
 assert.deepEqual(errors,[])
}finally{await b.close()}
""")
