/* Offline, synthetic browser acceptance. Run after QA/play_preview.py on fixed loopback ports. */
const {chromium}=require('playwright-core'),path=require('node:path'),assert=require('node:assert/strict');
const base=n=>'http://127.0.0.1:'+(18786+n);
const shot=(p,n)=>p.screenshot({path:path.resolve(n+'.png'),fullPage:true});
const click=async(p,x)=>p.locator('[data-do="'+x+'"]').first().click({timeout:4000});
const delay=t=>new Promise(r=>setTimeout(r,t));
(async()=>{
const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-timer-throttling','--disable-renderer-backgrounding']});
const errors=[];
try{
 const clients=[];
 for(const [n,width,height] of [[0,390,844],[1,1366,880],[2,412,880]]){
  const c=await browser.newContext({viewport:{width,height},reducedMotion:n==2?'reduce':'no-preference'});
  const p=await c.newPage();
  p.on('pageerror',e=>{console.log('page error',e.message);errors.push(e.message)});
  p.setDefaultTimeout(5000);
  await p.goto(base(n)+'/play');
  await p.locator('.hero').waitFor();
  await shot(p,['mobile','desktop','umpire'][n]);
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  clients.push(p)
 }
 const [guest,writer,ump]=clients;
 const game=(await (await fetch(base(0)+'/api/play/v1?op=search')).json()).items.find(v=>v.status==='live'&&v.name.includes('Comets'));
 const url='/play/matches/'+game.id;
 for(const [n,p] of clients.entries()){
  await p.goto(base(n)+url);await p.locator('.total').waitFor();
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 }
 if(await writer.locator('[data-do=acquire]').count())await click(writer,'acquire');
 if(await writer.locator('[data-do=replace]:visible').count()){await click(writer,'replace');await writer.locator('dialog .big').click()}
 await writer.locator('.runs').waitFor();
 await shot(writer,'score-desktop');await shot(guest,'match-mobile');
 assert.equal(await guest.locator('.runs').count(),0);
 const synced=[],scoreStart=await writer.evaluate(()=>current.rev);
 for(let j=0;j<16;j++){
  if(await writer.locator('[data-do=replace]:visible').count()){
    await click(writer,'replace');
    await writer.evaluate(()=>{let a=document.querySelector('[name=bowler]');a.value=[...a.options].find(r=>r.value!==inn().previous).value});
    const prev=await writer.evaluate(()=>current.rev);
    await writer.locator('dialog .big').click();await writer.waitForFunction(r=>current.rev>r,prev);
  }
  const old=await writer.evaluate(()=>current.rev);
  await delay(32+j%3*47);
  const start=performance.now();
  await click(writer,'run:'+(j%2?'2':'4'));
  await Promise.all(clients.map(p=>p.waitForFunction(n=>current?.rev>n,old)));
  synced.push(Math.round(performance.now()-start));
  const states=await Promise.all(clients.map(p=>p.evaluate(()=>JSON.stringify([current.rev,current.state]))));
  assert.equal(new Set(states).size,1);
 }
 const quantile=p=>[...synced].sort((a,b)=>a-b)[Math.ceil(p*synced.length)-1];
 console.log(JSON.stringify({network:'local HTTP polling, 3 isolated Chrome contexts',scoreStart,synced,p50:quantile(.5),p95:quantile(.95),p99:quantile(.99),errors}));
 await click(guest,'tab:1');await shot(guest,'scorecard');
 await click(writer,'tab:2');await shot(writer,'timeline');await click(writer,'tab:0');
 if(!await writer.locator('.runs').count()){await click(writer,'replace');await writer.locator('dialog .big').click();await writer.locator('.runs').waitFor()}
 await writer.context().setOffline(true);
 await click(writer,'run:2');await writer.locator('[data-do=sync]').waitFor();
 await writer.context().setOffline(false);await writer.reload();
 await writer.locator('[data-do=sync]').waitFor();
 const before=await writer.evaluate(()=>current.rev);
 await click(writer,'sync');await writer.locator('dialog .big').click();
 await writer.waitForFunction(n=>current.rev===n+1&&getQueue().length===0,before);
 await click(writer,'nav:1');
 const next=async()=>writer.locator('#wizard .big').click();
 await writer.locator('[name=size]').fill('2');await next();
 for(let i=0;i<2;i++){await writer.locator('[name=team'+i+']').fill(i?'Deccan':'Coast');await writer.locator('[name=list'+i+']').fill(i?'Ajay\nSanjay':'Neel\nAmit')}
 await click(writer,'draft');await writer.waitForFunction(()=>document.querySelector('#notice').textContent.includes('saved'));
 await next();await writer.locator('[name=ground]').fill('QA Arena '+Array.from({length:10},()=>String.fromCharCode(65+Math.floor(Math.random()*26))).join(''));await writer.locator('[name=city]').fill('Pune');await next();await next();
 await writer.locator('[name=consent]').check();await next();await writer.locator('[data-do=acquire]').waitFor();
 await click(writer,'acquire');await click(writer,'start');await writer.locator('dialog .big').click();await writer.locator('.runs').waitFor();
 await click(writer,'run:6');await writer.waitForFunction(()=>inn().runs===6);
 await writer.setViewportSize({width:360,height:780});await shot(writer,'score-mobile');
 await writer.locator('#sun').click();await shot(writer,'sunlight');
 assert.equal(errors.length,0);console.log('Offline queue, reconnect, draft, wizard, toss and first delivery passed');
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
