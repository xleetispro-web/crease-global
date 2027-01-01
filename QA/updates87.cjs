// Run the real owner release UI with a simulated GitHub reader. No network or credentials.
const {chromium}=require('playwright-core');
const fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path');
(async()=>{
 const browser=await chromium.launch({channel:process.env.QA_BROWSER||'msedge'});
 try{
  const page=await browser.newPage();
  page.setDefaultTimeout(14000);
  const origin='http://127.0.0.1:18789';
  let checks=0,installs=0,next=false,checked=0,waiting=false,visits=0;
  const errors=[];page.on('pageerror',err=>errors.push(err.message));
  await page.clock.install();
  await page.route('**/*',route=>{
   const r=route.request(),url=new URL(r.url());
   if(url.origin!==origin)return route.abort();
   if(['/desk40.js','/beta23.js'].includes(url.pathname))return route.fulfill({contentType:'text/javascript',body:fs.readFileSync(path.join(__dirname,'../CreaseGlobal',url.pathname))});
   if(url.pathname==='/'){
    visits++;
    return route.fulfill({contentType:'text/html',body:`<!doctype html><main></main><dialog></dialog>
    <script type=module>
    import {open} from './desk40.js';
    const modal=document.querySelector('dialog'),root=document.querySelector('main');
    const str=String;
    window.panel=await open('Updates',{root,modal,esc:str,when:str,fmt:str,stat:str,note:str,chip:str,title:str,table:()=>'',panel:(title,v)=>v,
      show:(label,body)=>{modal.innerHTML=body;modal.showModal()},ownerEditing:()=>modal.open,toast:t=>{throw Error(t)}});
    </script>`});
   }
   if(url.pathname!=='/api/beta')return route.abort();
   const q=r.postDataJSON();
   if(q.op==='updates31')return route.fulfill({json:{status:'Healthy',ok:true,free:7000,history:[]}});
   if(q.op==='channels44')return route.fulfill({json:{runtime:{}}});
   assert.equal(q.op,'github44');
   if(q.action==='install')installs++;
   if(q.action==='check'){checks++;waiting=next;checked=Date.now()/1000}
   const offer=next&&!waiting;
   const json={version:'20.87',latest:offer?'v20.88':'v20.87',configured:true,busy:waiting,compatible:offer,checked,events:[],checkReady:!checked,progress:waiting?'Checking GitHub':'Idle',digest:offer?'b'.repeat(64):'a'.repeat(64)};
   if(q.action==='check')waiting=false;
   return route.fulfill({json})
  });
  await page.goto(origin);
  const install=page.locator('[data-run=get44]');
  await install.waitFor();
  assert.equal(checks,1);assert.equal(await install.isEnabled(),false);
  await page.locator('#find53').fill('local');
  await page.clock.fastForward(91000);
  assert.equal(checks,1);assert.equal(await page.locator('#find53').inputValue(),'local');
  await page.locator('#find53').fill('');
  next=true;
  await page.clock.fastForward(16000);
  await page.getByText('Checking GitHub',{exact:true}).waitFor();
  await page.clock.fastForward(2000);
  await page.getByRole('button',{name:'Install update v20.88'}).waitFor();
  assert.equal(checks,2);assert.equal(visits,2);assert.equal(installs,0);
  await install.click();await page.locator('dialog input[name=current]').waitFor();
  assert.equal(installs,0);assert.deepEqual(errors,[]);
  console.log('PASS fresh check, preserves search, async offer, one install button, no silent install and owner confirmation');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
