// Run only against an authorized Crease guest site. Browser captures stay outside the repo.
const {chromium}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto'),path=require('node:path')
const [origin,fixture,player,label,mode='deployed']=process.argv.slice(2)
const root=new URL(origin).origin,dir=process.env.PR86
assert(/^\d+$/.test(fixture)&&/^[a-f0-9]{18}$/.test(player)&&/^[a-zA-Z0-9_-]+$/.test(label)&&dir)
const stage=mode.startsWith('stage'),short=mode.includes('short'),fault=mode.includes('fault')
const hash=x=>crypto.createHash('sha256').update(JSON.stringify(x)).digest('hex')
const themes=['obsidian-gold','emerald-gold','midnight-sapphire','pearl-platinum']
const output={mode,fixture,player,access:'guest',started:new Date().toISOString(),rows:[]}
const save=()=>fs.writeFileSync(path.join(dir,label+'.json'),JSON.stringify(output,null,2))
const pause=n=>new Promise(r=>setTimeout(r,n))
async function run(browser,width,i){
 const mobile=width<768,theme=themes[i%4],row={width,theme,errors:[],calls:[]}
 output.rows.push(row);save()
 const p=await browser.newPage({viewport:{width,height:mobile?860:960},timezoneId:'Asia/Kolkata',isMobile:mobile,hasTouch:mobile,reducedMotion:i%2===0?'reduce':'no-preference'})
 try{
 p.setDefaultTimeout(16000)
 await p.addInitScript(x=>localStorage.setItem('crease.guest.theme.v2',x),theme)
 if(stage)for(const f of ['view34.js','view34.css'])await p.route('**/'+f+'*',r=>r.fulfill({path:path.join(__dirname,'../CreaseGlobal',f),contentType:f.endsWith('js')?'application/javascript':'text/css'}))
 if(fault){
   let n=0
   await p.route('**/*?player82=*',async r=>{
     if(++n===1)return r.fulfill({status:404,body:''})
     if(n===2)return r.fulfill({status:200,json:{}})
     await pause(800);await r.continue()
   })
 }
 p.on('pageerror',z=>row.errors.push(z.message.slice(0,120)))
 const feed='/guest/feed/'+fixture
 p.on('response',async r=>{
   if(!r.url().includes(feed))return
   const call=r.url().includes('player82=')
   if(call)row.calls.push(r.status())
   try{const v=await r.json()
     if(call&&v.player82){row.edition=v.edition83;row.cut=v.player82.before;row.body=hash(v.player82);row.blocks=Object.keys(v.player82.blocks)}
     if(!call&&v.match)row.matchEdition=v.match.edition83
   }catch{}
 })
 await p.goto(root+'/guest/match/'+fixture,{waitUntil:'domcontentloaded',timeout:30000})
 const squads=p.locator('[data-view69="Squads"]')
 await squads.waitFor()
 const skip=p.getByRole('button',{name:/skip intro/i}).first();if(await skip.isVisible())await skip.click()
 await squads.click()
 const button=p.locator('.roster71[data-person69="'+player+'"]')
 await button.waitFor()
 const name=await button.locator('b').innerText()
 const field=p.locator('[data-search86]')
 await field.fill(name.split(' ')[0])
 row.hits=await p.locator('.roster71:visible').evaluateAll(a=>a.map(el=>el.dataset.person69).sort())
 assert(row.hits.includes(player))
 const t=Date.now()
 await button.click()
 if(fault){
   await p.locator('.status86 button').waitFor()
   await p.locator('[data-retry86]').click()
   await p.waitForFunction(()=>document.querySelector('.status86 button'))
   await p.evaluate(()=>window.dispatchEvent(new Event('online')))
 }
 await p.locator('.switch82').waitFor()
 row.openMs=Date.now()-t
 const panel=p.locator('.bio71')
 assert.equal(await panel.getAttribute('data-player86'),player)
 row.name=name
 await panel.evaluate(el=>el.scrollIntoView({block:'start',behavior:'instant'}))
 row.careerTop=Math.round((await p.locator('.switch82').boundingBox()).y)
 row.actualTheme=await p.evaluate(()=>document.documentElement.getAttribute('data-crease-theme'))
 assert.equal(row.actualTheme,theme)
 row.reduced=await p.evaluate(()=>matchMedia('(prefers-reduced-motion:reduce)').matches)
 row.insets=await panel.evaluate(el=>[...el.querySelectorAll('.switch82 button,select')].filter(x=>x.clientWidth<x.scrollWidth-1||x.getBoundingClientRect().height<43).length)
 row.overflow=await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth)
 if([320,390,768,1366,1440].includes(width))await p.screenshot({path:path.join(dir,label+'-'+width+'.png')})
 const keys=await panel.locator('[data-part82]').evaluateAll(a=>a.map(v=>v.dataset.part82))
 row.tabs=keys
 const values={}
 for(const key of keys){
   const tab=p.locator('[data-part82="'+key+'"]')
   await tab.click()
   const content=p.locator('[data-panel86="'+key+'"]');await content.waitFor()
   const view=()=>content.evaluate(e=>[e.innerText.replace(/\s+/g,' '),[...e.querySelectorAll('option')].map(o=>o.textContent)])
   const [first,options]=await view()
   const items=[first,options]
   for(const n of key==='Recent'?options.map((s,j)=>s.startsWith('Last')?j:0).filter(Boolean):options.length>1?[options.length-1]:[]){
     await p.locator('[data-filter82]').selectOption(String(n))
     items.push((await view())[0])
   }
   if(key!=='Match')values[key]=hash(items)
   if(key==='Years'&&options.length>1){
     const choice=await p.locator('[data-filter82]').inputValue()
     await p.setViewportSize({width:844,height:390})
     await p.evaluate(()=>document.dispatchEvent(new CustomEvent('appearance50')))
     assert.equal(await p.locator('[data-filter82]').inputValue(),choice)
     assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0)
     await p.setViewportSize({width,height:mobile?860:960})
   }
   assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0,key)
 }
 row.values=values
 row.reads=await p.evaluate(()=>performance.getEntriesByType('resource').filter(v=>v.name.includes('?player82=')).map(v=>Math.round(v.duration)))
 assert.equal(row.matchEdition,row.edition)
 assert.equal(row.overflow,0)
 assert.equal(row.insets,0,'control dimensions')
 assert(row.careerTop<500)
 assert.deepEqual(row.errors,[])
 await p.goBack();await panel.waitFor({state:'detached'})
 assert.equal(await field.inputValue(),name.split(' ')[0])
 const prior=row.calls.length
 await button.click();await p.locator('.switch82').waitFor();assert.equal(row.calls.length,prior)
 row.warm=true
 if(fault)assert.deepEqual(row.calls,[404,200,200])
 else assert.deepEqual(row.calls,[200])
 row.pass=true
 }finally{save();await p.close()}
}
;(async()=>{const b=await chromium.launch({channel:'chrome'})
 try{
 const widths=fault?[390]:short?[390,1366]:[390,1366,360,768,320,1024,375,430,1440]
 for(let i=0;i<widths.length;i+=2)await Promise.all(widths.slice(i,i+2).map((w,j)=>run(b,w,i+j)))
 const first=output.rows[0]
 for(const r of output.rows)for(const k of ['values','hits','cut','body','edition','tabs'])assert.deepEqual(r[k],first[k],k+' parity')
 output.status='PASS';save();console.log(label,output.status,output.rows.map(r=>r.width),first.edition,first.name,first.tabs.length)
 }finally{await b.close()}
})().catch(e=>{console.error(e.message.slice(0,390),e.stack.split('\n').filter(v=>v.includes('.cjs:')).slice(-4));process.exitCode=1})
