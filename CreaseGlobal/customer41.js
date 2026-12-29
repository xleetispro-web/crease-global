const $=selector=>document.querySelector(selector)
const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const pageNames=['Home','Live','Upcoming','Results','Premium']
const account='My Account'
const paths={
 Home:'M3 3h7v7H3Z M14 3h7v7h-7Z M3 14h7v7H3Z M14 14h7v7h-7Z',
 Live:'M2 12h5l3-9 4 18 3-9h5',
 Upcoming:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M12 6v6l4 2',
 Results:'M4 20v-6m5 6V8m5 12V4m5 16V9',
 Premium:'M12 2L3 6v6q1 7 9 10q8-3 9-10V6Z M8 12l3 3 5-6',
 [account]:'M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M4 21v-1a8 6 0 0 1 16 0v1',
 light:'M21 13A9 9 0 1 1 11 3a7 7 0 1 0 10 10Z',
 dark:'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5 M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0',
 check:'M4 12l5 5 11-11',
 next:'M3 12h17M14 5l7 7-7 7',
 ball:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M4 6q10 4 14 14M6 4q10 4 14 14'
}
const icon=k=>'<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="'+paths[k]+'"/></svg>'
const note=s=>'<p class="note">'+esc(s)+'</p>'
const panel=(title,body)=>'<article><h2>'+esc(title)+'</h2>'+body+'</article>'
const button=(k,t,style='')=>'<button type="button" data-action="'+k+'" class="'+style+'">'+esc(t)+'</button>'
const when=n=>Number.isFinite(n)&&n>0?(globalThis.CG50?.time(n)||new Date(n*1000).toLocaleString()):'—'
const cost=n=>Number.isFinite(n)&&n>0?'₹'+n.toLocaleString('en-IN'):'—'
const headers={'X-Crease-Client':'web','Content-Type':'application/json'}
const pref=(key,value)=>{try{if(value!==undefined)localStorage.setItem(key,value);return localStorage.getItem(key)}catch{return null}}
const reportError=(op,e)=>{
 if(e?.status===429)return e.wait?'Please wait '+e.wait+' seconds before trying again.':'Please wait a minute before trying again.'
 if(!e?.status||e.status>=500)return 'The service is temporarily unavailable. Please try again.'
 return ({
  login:'Check your email and password. An account pending review, awaiting email verification or suspended cannot sign in yet.',
  signup:'Check your name, email and password. If you registered before, sign in with your original password.',
  reset:'Check your email, recovery code and new password.',
  change:'Check your current password and choose a different new password.',
  rename:'Please use a name between 2 and 60 letters.',
  delete:'Check your current password to request deletion.',
  cancel40:'Please check your password and subscription status.',
  mail35:'A code could not be sent right now. Please try again shortly.'
 })[op]||'This request could not be completed. Please try again.'
}
async function request(q,path='/api/beta'){
 const r=await fetch(path,{method:'POST',credentials:'same-origin',cache:'no-store',redirect:'error',
   signal:AbortSignal.timeout(15000),headers,body:JSON.stringify(q)})
 if(!r.ok){
  const info=r.status===429?await r.json().catch(()=>null):null
  throw Object.assign(Error(),{status:r.status,wait:Number.isSafeInteger(info?.retry_after)?info.retry_after:0})
 }
 return r.json()
}
const text=(v,limit=240)=>typeof v==='string'?v.trim().slice(0,limit):''
export function siteOptions(x={}){
 const s=x&&typeof x==='object'?x:{}
 const nav=Array.isArray(s.nav)&&s.nav.length===pageNames.length&&pageNames.every(n=>s.nav.includes(n))?s.nav.slice():pageNames.slice()
 const out={nav:[...nav,account],version:Number.isSafeInteger(s.version)?s.version:0,
   logo:s.logo===true,image:s.image===true,
   theme:s.theme==='dark'?'dark':'light',layout:['compact','spacious'].includes(s.layout)?s.layout:'default',
   accent:typeof s.accent==='string'&&/^#[0-9a-f]{6}$/i.test(s.accent)?s.accent:'',
   font:new Map([['serif','Georgia,serif'],['Arial','Arial,sans-serif'],['Verdana','Verdana,sans-serif']]).get(s.font)||'Inter,"Segoe UI",sans-serif',
   component:['note','faq','cta'].includes(s.component)?s.component:'none',
   price:Number.isSafeInteger(s.price)&&s.price>0?s.price:199,
   free:Number.isSafeInteger(s.free)&&s.free>=0?s.free:3}
 for(const k of ['heading','intro','banner','announcement','label','detail','title','description'])out[k]=text(s[k],k==='detail'?600:240)
 return out
}
export function featureBlocks(s){
 const announcement=s.announcement?'<p class="announcement41">'+esc(s.announcement)+'</p>':''
 const hero=s.banner||s.image||s.heading||s.intro?'<section class="banner41">'+(s.image?'<img alt="" src="/banner.png?v='+s.version+'">':'')+
  '<div>'+(s.banner?'<small>'+esc(s.banner)+'</small>':'')+(s.heading?'<h2>'+esc(s.heading)+'</h2>':'')+(s.intro?'<p>'+esc(s.intro)+'</p>':'')+'</div></section>':''
 let feature=''
 if(s.component==='faq'&&s.label&&s.detail)feature='<details class="feature41"><summary>'+esc(s.label)+'</summary><p>'+esc(s.detail)+'</p></details>'
 if(s.component==='cta'&&s.label)feature='<div class="feature41 row">'+note(s.detail)+'<button data-page="Premium" type="button" class="primary">'+esc(s.label)+icon('next')+'</button></div>'
 if(s.component==='note'&&(s.label||s.detail))feature='<div class="feature41"><b>'+esc(s.label)+'</b>'+note(s.detail)+'</div>'
 return announcement+hero+feature
}
const fields={
 name:'<label>Name<input name="name" required minlength="2" maxlength="60" autocomplete="name"></label>',
 email:'<label>Email<input name="email" type="email" required autocomplete="username" maxlength="200" autocapitalize="none"></label>',
 password:'<label>New password<input type="password" name="password" minlength="15" maxlength="128" required autocomplete="new-password"></label><small>Use 15 to 128 characters with at least five different characters.</small>',
 current:'<label>Current password<input type="password" name="current" required maxlength="256" autocomplete="current-password"></label>',
 sign:'<label>Password<input type="password" name="password" required maxlength="256" autocomplete="current-password"></label>'
}
const form=(op,body,b)=>'<form data-form="'+op+'" class="vertical" method="post">'+body+
 '<button class="primary" type="submit">'+esc(b)+'</button><output role="status"></output></form>'
function gate(mode,mail,msg,s,registration=false,instant=false){
 const signup=mode==='signup',reset=mode==='reset',login=mode==='login'
 const heading=signup?'Create an account':reset?'Reset password':'Sign in'
 const label=signup?'Sign up':reset?'Save new password':'Sign in'
 const intro=signup?mail?'Verify your email to start following matches.':instant?'Create your free account and start exploring matches.':'Create a free account with your name and email.':
  reset?mail?'Request a one-time code sent to your registered email.':'Email recovery is currently unavailable. You can still use a valid recovery code.':
  'Welcome back to Crease Global.'
 const code=mail||reset?'<label>'+(mail?'Email verification code':'Recovery code')+'<input type="password" name="code" autocomplete="one-time-code" maxlength="128" required></label>':''
 const input=(signup?fields.name:'')+fields.email+(mail?button('send','Send email code','send41'):'')+code+(login?fields.sign:fields.password)
 return '<section class="gateway35"><div class="mast35"><div class="eyebrow35">CREASE GLOBAL</div><h2>'+
  (s.heading?esc(s.heading):'Read the game.<br> See what’s next.')+'</h2><p>'+esc(s.intro||'Follow every over with live scores, match outlooks and scoring ranges where available.')+
  '</p><div class="gatewayTags35"><span>Live matches</span><span>Upcoming</span><span>Results</span></div></div>'+
  '<article class="login"><h1>'+heading+'</h1>'+note(msg||intro)+form(mode,input,label)+
  '<div class="actions">'+(login?(registration?button('signup','Sign up'):'')+button('reset','Forgot password?','link41'):button('login','Back to sign in','link41'))+'</div>'+
  '<p class="note legal41"><a href="/">Continue to matches</a> · Learn how we use your information in our <a href="/privacy">privacy notice</a>.</p></article></section>'
}
const points=['Unlimited access to supported match predictions','Detailed Sixth Sense AI explanations','Player matchups, ground trends and weather where available','An ad-free match centre']
export function memberPage(page,x,site){
 const premium=x.premium===true
 const label=premium?'Premium':'Free'
 const count=Number.isSafeInteger(x.remaining)?Math.max(0,x.remaining):0
 const heading=premium?'All supported matches':count+' free '+(count===1?'match':'matches')+' left'
 const duration=premium?'Access through '+when(x.expires)+'. No automatic charge.':
    'Use one free match to unlock a forecast. Reopen that match without using another.'
 const price=cost(x.price||site.price)
 const plan=x.cohort?note(label+' · '+count+' free matches remaining. Paid checkout is closed.'):'<div class="pass40"><small>'+icon('ball')+' '+label+' plan</small><h2>'+esc(heading)+'</h2><p>'+esc(duration)+'</p>'+
   '<button type="button" data-page="'+(page==='Premium'?'Live':'Premium')+'">'+(page==='Premium'?'Find a match':'View Premium')+icon('next')+'</button></div>'
 const buy='<article class="buy41"><div class="row"><h2>Crease Global Premium</h2><span><b>'+esc(price)+'</b> / month</span></div>'+
  '<ul>'+points.map(v=>'<li>'+icon('check')+v+'</li>').join('')+'</ul>'+
  note('Free scores and commentary remain available where covered. Predictions are estimates.')+
  (x.checkout===true?button('checkout',premium?'Renew for '+price:'Continue to secure checkout','primary'):
   note(premium?'Your current access continues until expiry.':'Checkout is currently unavailable.'))+
  note('One month per verified payment. No automatic renewals.')+'<output role="status"></output></article>'
 const history=Array.isArray(x.history)?x.history:[]
 const payments=panel('Payment history',history.length?'<ul class="receipts">'+history.map(v=>'<li><div class="row"><b>'+esc(cost(v.amount))+' · '+esc(v.status)+'</b><span>'+esc(when(v.at))+'</span></div>'+
   (v.expires?note('Access through '+when(v.expires)):'')+(v.refund>0?note('Refunded '+cost(v.refund)):'')+'</li>').join('')+'</ul>':note('No payments recorded.'))
 const user=panel(x.name,note(x.email+' · '+(x.verified?'Verified':'Email unverified'))+note(count+' free matches remaining · '+(x.used??0)+' used')+
   '<details><summary>Edit profile</summary>'+form('rename',fields.name,'Update name')+'</details>'+
   '<details><summary>Change password</summary>'+form('change',fields.current+fields.password,'Save password')+'</details>'+
   '<details><summary>Request account deletion</summary>'+note('Access ends immediately. Required transaction and security records may remain.')+
   form('delete',fields.current,'Request deletion')+'</details>'+button('logout','Sign out'))+
   payments+(premium&&!x.cancelled?'<details class="feature41"><summary>End Premium at expiry</summary>'+form('cancel40',fields.current,'Confirm cancellation')+'</details>':'')
 return '<section class="member40"><h1>'+esc(page)+'</h1>'+plan+(page==='Premium'?buy:user)+'</section>'
}
function sponsor(x,page){
 const ad=x?.ads
 if(!ad||x.premium||!['Home','Live','Upcoming','Results'].includes(page)||ad[page.toLowerCase()]!==true||!text(ad.text))return ''
 try{
  const url=new URL(ad.url)
  if(url.protocol==='https:'&&!url.username&&!url.password)return '<aside class="sponsor40">Advertisement · <a target="_blank" rel="sponsored noopener noreferrer" href="'+esc(url.href)+'">'+esc(ad.text)+'</a></aside>'
 }catch{}
 return ''
}
const loading='<div class="empty" role="status">Loading…</div>'
let site=siteOptions(),state=null,screen='',revision=0,currentPage=null
const track=(page,remove=false)=>{
 if(!remove&&pref('measurement')!=='yes')return
 let source='Direct'
 if(document.referrer){
  try{
   const u=new URL(document.referrer)
   source=u.origin===location.origin?'Internal':/^(www\.)?(google|bing|duckduckgo)\./.test(u.hostname)?'Search':'Referral'
  }catch{return}
 }
 fetch('/api/visit',{method:'POST',credentials:'same-origin',cache:'no-store',redirect:'error',headers,body:JSON.stringify({page,source,consent:!remove})}).catch(()=>{})
}
function chrome(){
 const mode=document.documentElement.dataset.mode
 $('nav').hidden=!state
 document.body.classList.toggle('member',!!state)
 $('nav').innerHTML=state?site.nav.map(name=>'<button type="button" data-page="'+name+'"'+(name===screen?' aria-current="page"':'')+'>'+icon(name)+'<span>'+name+'</span></button>').join(''):''
 $('.tools').innerHTML='<button type="button" class="round" data-action="appearance" aria-label="Appearance / Theme">'+icon(mode)+'</button>'+
  (state?'<button type="button" class="avatar" data-page="My Account" aria-label="Account">'+esc(state.account?.[0]?.toUpperCase()||'•')+'</button>':'')
}
function applySite(){
 const el=document.documentElement
 const preference=pref('appearance')
 if(!window.CG50)el.dataset.mode=['light','dark'].includes(preference)?preference:site.theme
 el.dataset.layout=site.layout
 el.style.setProperty('--family',site.font)
 if(site.accent)el.style.setProperty('--accent',site.accent)
 if(site.logo){
  const logo=new Image()
  logo.alt='Crease Global';logo.onload=()=>$('.brand').replaceChildren(logo)
  logo.src='/logo.png?v='+site.version
 }
 chrome()
}
function transition(page){
 currentPage?.dispose();currentPage=null
 const id=++revision
 screen=page
 chrome()
 $('#main').replaceChildren()
 window.scrollTo(0,0)
 return id
}
async function entry(mode='login',msg=''){
 window.CG50?.logout()
 try{sessionStorage.removeItem("crease.member64")}catch{}
 state=null
 const rev=transition(mode)
 track(mode==='signup'?'Sign up':'Sign in')
 const root=$('#main')
 root.innerHTML=loading
 let mail=false,registration=false,instant=false
 try{
  const policy=await request({op:'policy35'})
  mail=mode!=='login'&&policy.mail35===true
  registration=policy.registration===true
  instant=policy.instant===true
 }catch{if(mode!=='login'){if(rev===revision)entry('login','Account access is temporarily unavailable. Please try again.');return}}
 if(mode==='signup'&&!registration)return entry('login','Registration is closed.')
 if(rev!==revision)return
 root.innerHTML=gate(mode,mail,msg,site,registration,instant)
 if(mode==='signup'&&!mail)root.querySelector('form').dataset.review='yes'
}
function failed(){
 $('#main').innerHTML='<div class="empty"><h2>Temporarily unavailable</h2><p>Please try again in a moment.</p>'+button('retry','Try again')+'</div>'
}
async function go(page,deep=false){
 if(!state)return entry()
 if(!site.nav.includes(page))return
 const id=transition(page),root=$('#main')
 const fixture=deep&&/^\/match\/\d+$/.test(location.pathname)?Number(location.pathname.split('/')[2]):0
 const competition=deep&&location.pathname.startsWith('/competition/')?document.body.dataset.name:undefined
 track(fixture?'Match':competition?'Competition':page)
 root.innerHTML=loading
 try{
  if(page==='Premium'||page===account){
   const profile=await request({op:'profile'})
   if(id!==revision)return
   state={...state,account:profile.name,premium:profile.premium,expires:profile.expires,remaining:profile.remaining}
   chrome()
   root.innerHTML=memberPage(page,{...profile,cohort:state.members44},site)
   const rename=root.querySelector('input[name=name]')
   if(rename)rename.value=profile.name
   return
  }
  if(state.members44){
   if(['Live','Upcoming','Results'].includes(page)){location.assign('/#'+page);return}
   const link='<a class="jump40" href="/">Open the match centre →</a>'
   root.innerHTML='<section class="member40">'+panel('Match centre',link+
     note(state.tier+' · '+state.remaining+' free match unlocks remaining. Replays are free.')+
     '<div class="choices47"><a href="/guest/match/c1545498#replay">Big Bash League</a><a href="/guest/match/c1564610#replay">Pakistan vs West Indies · Women</a><a href="/guest/match/c1565673#replay">Cambodia vs Indonesia</a><a href="/guest/match/c1557472#replay">International League T20</a></div>')+'<div class="member40" id="sample44"></div></section>'
   const sample=$('#sample44')
   let ticket=0
   async function loadStage(overs){
    const current=++ticket
    sample.innerHTML=loading
    try{
     const {sample:x}=await request({action:'replay44',overs},'/api/matches')
     if(id!==revision||current!==ticket)return
     if(!x||x.kind!=='historical'||x.overs!==overs)throw Error()
     const chance=(100*x.prob).toFixed(2)+'%'
     const stages=[3,6,10,15].map(n=>'<button type="button" data-over="'+n+'" aria-pressed="'+(n===overs)+'" '+(n===overs?'class="primary" disabled':'')+'>'+n+' overs</button>').join('')
     const row=(label,value)=>'<div class="row"><span>'+esc(label)+'</span><strong>'+esc(value)+'</strong></div>'
     const windowLabel=w=>w.overs===1?'Over '+(overs+1):'Next '+w.overs+' overs'
     sample.innerHTML=panel('Archive replay · '+esc(x.teams.join(' vs ')),
      note('Cricsheet · '+x.date+' · Choose a point in the first innings.')+'<div class="actions replay45">'+stages+'</div>'+
      '<h3>'+esc(x.batting)+' '+x.runs+'/'+x.lost+' after '+overs+' overs</h3>'+
      note('Forecasts use the first '+x.attempts+' deliveries, including extras. These are historical estimates.')+
      row('Next delivery · wicket',chance)+x.windows.map(w=>row(windowLabel(w),w.mean.toFixed(1)+' runs')).join('')+
      row('First innings projection',x.projection.toFixed(1)+' runs')+
      '<details><summary>Show actual outcome</summary>'+note('Next delivery · '+x.actualRuns+(x.actualRuns===1?' run':' runs')+', '+(x.actualWicket?'wicket':'no wicket')+'.')+
      x.windows.map(w=>row(windowLabel(w),w.actual+' runs')).join('')+row('First innings',x.total+' runs')+'</details>'+
      '<a href="/guest/match/'+encodeURIComponent(x.fixture)+'">Full scorecard · Cricsheet</a>')
     for(const step of sample.querySelectorAll('[data-over]'))step.onclick=()=>loadStage(Number(step.dataset.over))
    }catch(e){
     if(id!==revision||current!==ticket)return
     if(e.status===401)return entry('login','Please sign in to continue.')
     sample.innerHTML=note('Archive example unavailable.')+button('retry','Try again')
    }
   }
   await loadStage(6)
   return
  }
  const mod=await import('/publicmatch41.js')
  if(id!==revision)return
  root.innerHTML=(page==='Home'&&!fixture?featureBlocks(site):'')+'<div id="matches41"></div>'+sponsor(state,page)
  const view=await mod.openMatches({root:$('#matches41'),push43:state.push43===true,measure:()=>pref('measurement')==='yes',section:page,live:state.live===true,fixture,competition,esc,go,track,
   login:()=>{if(id===revision)entry('login','Sign in to access your matches.')},current:()=>id===revision})
  if(id!==revision)view.dispose()
  else currentPage=view
 }catch(e){
  if(id!==revision)return
  if([401,403].includes(e.status))entry('login','Sign in to access your account.')
  else failed()
 }
}
async function start(){
 const id=++revision
 try{
  const x=await request({op:'home'},'/api');window.CG50?.sync()
  if(id!==revision)return
  if(!x||typeof x.account!=='string'||typeof x.live!=='boolean')return entry()
  state=x
  try{sessionStorage.setItem('crease.member64','1')}catch{}
  if(x.members44)site.nav=['Home','Live','Upcoming','Results','Premium',account]
  return go(site.nav.includes(document.body.dataset.section)?document.body.dataset.section:'Home',true)
 }catch(e){
  if(id!==revision)return
  if([401,403].includes(e.status))return entry()
  failed()
 }
}
async function submit(f){
 const op=f.dataset.form
 const values=Object.fromEntries(new FormData(f))
 const confirm=op==='delete'?'Request account deletion and sign out now?':op==='cancel40'?'End your Premium membership when access expires?':''
 if(confirm&&!window.confirm(confirm))return
 const b=f.querySelector('button[type=submit]'),o=f.querySelector('output')
 if(b.disabled)return
 b.disabled=true;f.setAttribute('aria-busy','true');o.setAttribute('role','status');o.dataset.state='pending';o.textContent='Checking…'
 try{
  if(op==='signup'&&!values.code)values.code=''
  if(values.code)values.code=values.code.trim()
  const response=await request({op,...values})
  f.reset()
  if(!f.isConnected)return
  if(op==='login'||(op==='signup'&&response.signedIn===true))return start()
  if(op==='signup')return entry('login',f.dataset.review?'Registration received. Sign in once your account is active.':'Email verified. Sign in to continue.')
  if(op==='change'||op==='reset')return entry('login','Password updated. Sign in again.')
  if(op==='delete')return entry('login','Your deletion request has been submitted.')
  await go(account)
  if(op==='rename'){
   const node=document.createElement('p');node.className='saved62';node.setAttribute('role','status');node.textContent='✓ Profile saved';
   document.querySelector('main')?.prepend(node)
  }
 }catch(e){o.dataset.state='error';o.setAttribute('role','alert');o.textContent=reportError(op,e)}
 finally{b.disabled=false;f.removeAttribute('aria-busy')}
}
async function action(b){
 const k=b.dataset.action
 if(k==='appearance'){return window.CG50?.open()}

 if(['signup','reset','login'].includes(k))return entry(k)
 if(k==='retry')return state?go(screen):start()
 if(k==='send'){
  const f=b.form,addr=f.elements.email,o=f.querySelector('output')
  if(!addr.reportValidity())return
  b.disabled=true;o.textContent='Requesting a code…'
  try{
    await request({op:'mail35',purpose:f.dataset.form,email:addr.value.trim()})
    o.textContent='If eligible, check your inbox for a one-time code. It expires in ten minutes.'
  }catch(e){o.textContent=reportError('mail35',e)}
  setTimeout(()=>{b.disabled=false},90000)
 }
 if(k==='checkout'){
  b.disabled=true
  try{
    const u=new URL((await request({op:'checkout40'})).url)
    if(u.protocol!=='https:'||u.host!=='rzp.io'||u.username||u.password)throw Error()
    if(b.isConnected)location.assign(u.href)
  }catch{if(b.isConnected)b.parentElement.querySelector('output').textContent='Checkout could not start. Check payment history before trying again.';b.disabled=false}
 }
 if(k==='logout'){
  b.disabled=true
  try{await request({op:'logout'},'/api');window.CG50?.logout();entry()}
  catch(e){if([401,403].includes(e.status))entry();else{b.disabled=false;b.textContent='Retry sign out'}}
 }
}
function events(){
 document.addEventListener('submit',e=>{if(e.target.matches('form[data-form]')){e.preventDefault();submit(e.target)}})
 document.addEventListener('click',e=>{
   const b=e.target.closest('button')
   if(!b||b.disabled)return
   if(b.dataset.page)return go(b.dataset.page)
   if(b.dataset.action)return action(b)
   const dialog=$('#consent')
   if(b.id==='privacy40'){
      $('#choice').textContent='Optional measurement is '+(pref('measurement')==='yes'?'on.':'off.')
      dialog.showModal()
   }
   if(b.dataset.choice){
     pref('measurement',b.dataset.choice)
     track(state?'Home':'Sign in',b.dataset.choice!=='yes')
     dialog.close()
   }
   if(b.hasAttribute('data-close'))dialog.close()
 })
 window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()})
}
async function boot(){
 try{
   const r=await fetch('/site.json',{credentials:'same-origin',cache:'no-store',redirect:'error',signal:AbortSignal.timeout(5000)})
   if(r.ok)site=siteOptions(await r.json())
 }catch{}
 applySite()
 events()
 await start()
}
if(typeof document!=='undefined')boot()
