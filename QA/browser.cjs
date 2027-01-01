// Run only against QA/preview.py. All changes to time and state stay inside the Playwright context.
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const out=path.resolve(process.env.QA_OUTPUT||'../results'),origin='http://127.0.0.1:'+(Number(process.env.QA_PORT)||18786);
fs.mkdirSync(out,{recursive:true});
const match=origin+'/guest/match/800000000000001';
const errors=[],timings=[],checks=[];
const passed=name=>{checks.push(name);console.log('PASS',name)};
const run=async()=>{
 const b=await chromium.launch({channel:process.env.QA_BROWSER||'msedge',headless:true});
 try{
 const p=await b.newPage({viewport:{width:1380,height:900},reducedMotion:'reduce'});
 p.setDefaultTimeout(6500);
 p.on('pageerror',e=>{errors.push(e.message);console.log('error',e.stack.slice(0,330))});
 let state='',reads=0,curves=0;
 await p.route('**/*',async route=>{
   const url=new URL(route.request().url());
   if(url.origin!==origin)return route.abort();
   if(!url.pathname.startsWith('/guest/feed'))return route.continue();
   reads++;if(url.searchParams.has('curve87'))curves++;
   if(state==='outage')return route.abort();
   const response=await route.fetch();
   if(!response.ok())return route.fulfill({response});
   const v=await response.json();
   const set=f=>{
     if(!f)return;
     f.received=f.stamp=Math.floor(v.now/60)*60-2;
     if(!state||f.status!=='Live'||!f.notes69)return;
     if(state==='stale')f.received-=130;
     if(state==='revised')f.periods[0].runs=18;
     if(state==='wicket'){f.periods[0].wickets=2;f.notes69.unshift({...f.notes69[0],tag:'extra',over:'2.1'})}
     if(state==='boundary'){f.periods[0].runs=24;f.notes69.unshift({...f.notes69[1],tag:'extra',over:'2.1'})}
     if(state==='duplicate')f.notes69.unshift({...f.notes69[0]});
     if(state==='innings')f.periods.push({team:f.teams[1],innings:2,runs:1,wickets:0,overs:0.1});
     if(state==='complete'){f.status='Completed';f.result='Match tied'}
   };
   set(v.match);for(const s of Object.values(v.sections||{}))s.items.forEach(set);
   await route.fulfill({response,json:v})
 });
 const click=async s=>p.locator(s).first().click(),text=async s=>p.locator(s).first().innerText();
 const ready=async s=>p.locator(s).first().waitFor({state:'visible'});
 const fits=async label=>{
   const diff=await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
   assert(diff<=1,label+' overflow '+diff)
 };
 const shot=async name=>p.screenshot({path:path.join(out,name+'.png')});
 const tab=async name=>{
   const t=performance.now();
   await click('[data-view69="'+name+'"]');await ready('[data-view69="'+name+'"][aria-pressed=true]');
   timings.push(Math.round(performance.now()-t))
 };
 const visit=async(url,sel)=>{await p.goto(url);await ready(sel)};
 await visit(origin,'[data-main87="Home"]');await ready('.pick54 .fixture');await shot('desktop');
 assert.equal(await p.locator('.brand .mark87').count(),1);
 assert.equal(await p.locator('.emblem87 video').count(),0);
 assert.doesNotMatch(await text('#matches'),/QA preview|Received |Auto-refresh|Score refresh|Update time unavailable/i);
 passed('Home, reduced motion and clean status');
 const film=await b.newPage({viewport:{width:390,height:844},reducedMotion:'no-preference'});
 film.setDefaultTimeout(6500);
 await film.goto(origin);
 await film.waitForFunction(()=>document.querySelector('.emblem87 video')?.currentTime>0);
 await film.screenshot({path:path.join(out,'animation-phone.png')});
 await film.waitForSelector('.emblem87 video',{state:'detached'});
 await film.screenshot({path:path.join(out,'home-phone.png')});
 await film.reload();await film.waitForSelector('.emblem87 img');
 assert.equal(await film.locator('.emblem87 video').count(),0);
 await film.click('[data-film51]');
 await film.waitForFunction(()=>document.querySelector('.emblem87 video')?.currentTime>0);
 await film.click('[data-film51]');assert.equal(await film.locator('.emblem87 video').count(),0);
 await film.close();passed('actual video decode, first-session policy, replay and stop');
 await click('[data-main87="Live"]');await ready('.competition87');
 await click('[data-tab="Upcoming"]');await ready('#span52');
 assert.match(await text('.fixture'),/Match 4/);
 await click('[data-tab="Completed"]');await ready('#Completed');assert.match(await text('.fixture'),/Match 5/);
 await click('[data-tab="Live"]');await ready('#Live');
 await click('[data-scope87="Leagues"]');await ready('[data-scope87="Leagues"][aria-pressed=true]');assert.match(await text('.fixture'),/Metro League/);
 await click('#clear');await ready('[data-scope87=""][aria-pressed=true]');
 await p.selectOption('#division','female');await p.waitForFunction(()=>document.querySelectorAll('.fixture').length===1&&document.querySelector('.fixture').innerText.includes('Women'));
 await p.selectOption('#format','T20');await p.fill('#team','Mira');await p.waitForURL(/team=Mira/);
 await ready('.fixture');await click('.fixture');await ready('.nav69');await p.goBack();
 await ready('.fixture');assert.equal(await p.inputValue('#team'),'Mira');assert.equal(await p.inputValue('#format'),'T20');
 passed('live/upcoming/recent, sorting, scope, format, gender, confirmed player and back');
 await visit(origin+'/#More','.directory87');await click('a[href="#Teams"]');await ready('.group87');
 await click('.group87 summary');await ready('.group87 a');await click('[data-main87="More"]');await click('a[href="#Women"]');await p.waitForSelector('.directory87',{state:'detached'});
 assert.match(await text('#board'),/ICC rankings are unavailable/);passed('directory, team and ranking availability');
 let parity='';
 for(const [w,h] of [[1380,900],[390,844],[320,680],[360,780],[430,900],[768,1024],[844,390]]){
   await p.setViewportSize({width:w,height:h});
   await visit(origin+'/#Live','.competition87');await fits('matches '+w);
   if(w===390)await shot('matches-phone');
   await visit(match,'.content87');await fits('info '+w);
   assert.doesNotMatch(await text('#matches'),/QA preview|Received |Auto-refresh|Score refresh|Applied |Forecast record/i);
   if(w===390)await shot('info-phone');
   await tab('Commentary');await ready('.ball69');assert.equal(await p.locator('.ball69').count(),12);await fits('commentary '+w);
   if(w===390)await shot('live-phone');
   await tab('Scorecard');await ready('.table69');await fits('score '+w);
   await tab('Overs');await click('.over87:nth-child(2)');assert.equal(await p.locator('.ball69').count(),6);await fits('over '+w);
   await tab('Graphs');await ready('.line87');await click('[data-plot87="Over runs"]');
   await p.locator('[data-slide87]').press('Home');
   assert.match(await text('.legend87'),/Ov 1 · 8/);await fits('graph '+w);
   if(w===390||w===1380){await p.evaluate(()=>scrollTo(0,0));await shot('chart-'+w)}
   const count=curves;
   await tab('Series');assert.match(await text('.content87'),/competition leaders/);
   await tab('Points');assert.match(await text('.content87'),/official standings/);
   await tab('Insights');await fits('ai '+w);await tab('Graphs');assert.equal(curves,count);
   await tab('Squads');await click('.roster71');await ready('[data-part82="Formats"]');await click('[data-part82="Formats"]');await ready('[data-filter82]');
   const snapshot=await p.locator('.record86').innerText();assert.match(snapshot,/2026-12-01/);assert.match(snapshot,/211/);
   await p.selectOption('[data-filter82]','1');await p.waitForFunction(()=>document.querySelector('.record86').innerText.includes('112'));
   const full=snapshot+await text('.record86');if(parity)assert.equal(full,parity);parity=full;
   await fits('formats '+w);if(w===390)await shot('player-phone');
   await click('[data-return82]');await ready('.roster71');
   passed(w+'x'+h+' responsive, 9 tabs, both format records & cutoff, no repeat graph read')
 }
 await p.setViewportSize({width:390,height:840});
 await visit(match+'#Commentary','.ball69');
 await click('[data-star87]');assert.equal(await text('[data-star87]'),'★ Saved');
 await p.reload();await ready('[data-star87][aria-pressed=true]');passed('saved across reload');
 for(const [next,pattern] of [['boundary',/24\/1/],['wicket',/20\/2/],['revised',/18\/1/],['duplicate',/20\/1/],['innings',/1\/0/],['stale',/Feed delayed/i],['outage',/Connection lost/],['',/20\/1/],['complete',/Match tied/]]){
   state=next;await p.waitForTimeout(1550);await p.evaluate(()=>document.dispatchEvent(new Event('crease-refresh')));
   await p.waitForFunction(source=>!document.getElementById('board').hasAttribute('aria-busy')&&new RegExp(source,'i').test(document.getElementById('matches').innerText),pattern.source);
   if(next==='duplicate')assert.equal(await p.locator('.ball69').count(),12);
   if(next==='stale')assert.equal(await p.locator('.pulse62').count(),0);
   if(!next)assert.equal(await p.locator('#notice:visible').count(),0);
   passed(next||'reconnect')
 }
 assert.deepEqual(errors,[]);
 timings.sort((a,b)=>a-b);
 console.log(JSON.stringify({passed:checks.length,reads,curves,tabCount:timings.length,tabMedian:timings[Math.floor(timings.length/2)],tabP95:timings[Math.floor(timings.length*.95)]}))
 }finally{await b.close()}
};
run().catch(e=>{console.error(String(e).slice(0,700),e.stack.split('\n').slice(-3));process.exitCode=1})
