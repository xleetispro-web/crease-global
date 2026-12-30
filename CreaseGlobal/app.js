'use strict'
const $=s=>document.querySelector(s), root=$('#main'), modal=$('#modal')
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&#39;'}[c]))
const num=(n,d=1)=>n==null?'—':Number(n).toFixed(d), pct=(p,d=1)=>p==null?'—':num(100*p,d)+'%', fmt=n=>Number(n).toLocaleString('en-US')
const divName=g=>g==='male'?'Men':g==='female'?'Women':'Unspecified', date=d=>d?new Date(d+'T00:00:00Z').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'}):'—'
const when=t=>window.CG50?.time(t)||new Date(t*1000).toLocaleString('en-GB'), sum=(arr,f)=>arr.reduce((s,v)=>s+Number(f(v)),0)
const unit=m=>m.format==='Hundred'?5:6, overs=(n,u)=>Math.floor(n/u)+'.'+n%u
const short=s=>s==='Royal Challengers Bengaluru'?'RCB':s?.trim().split(/\s+/).length>1?s.split(/\s+/).map(x=>x[0]).join('').toUpperCase().slice(0,4):s?.slice(0,3).toUpperCase()
const paths={sun:'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5 M17 12a5 5 0 1 0-10 0a5 5 0 1 0 10 0',
moon:'M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10Z',next:'M5 5l11 7-11 7Z M19 5v14',down:'M6 9l6 6 6-6',shield:'M12 2L3 6v6q1 7 9 10q8-3 9-10V6Z M8 12l3 3 5-6',ball:'M22 12a10 10 0 1 0-20 0a10 10 0 1 0 20 0 M5 5q9 1 14 14 M4 7q9 2 13 13',
bars:'M4 20v-6m5 6V8m6 12V4m5 16V9',clock:'M22 12a10 10 0 1 0-20 0a10 10 0 1 0 20 0 M12 6v6l4 2',
wave:'M2 12h5l3-9 4 18 3-9h5',swap:'M3 7h17l-4-4 M21 17H4l4 4',arrow:'M4 12h16m-6-6 6 6-6 6',
replay:'M4 10a8.5 8.5 0 1 1 2 8 M4 4v6h6 M11 8l5 4-5 4Z',pin:'M12 22S4 15 4 9a8 8 0 1 1 16 0c0 6-8 13-8 13Z M15 9a3 3 0 1 1-6 0a3 3 0 1 1 6 0',
close:'M6 6l12 12 M6 18L18 6',user:'M16 8a4 4 0 1 0-8 0a4 4 0 1 0 8 0 M4 21v-1a8 6 0 0 1 16 0v1',grid:'M3 3h7v7H3Z M14 3h7v7h-7Z M3 14h7v7H3Z M14 14h7v7h-7Z'}
const icon=(name,size=18)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`
const table=(cols,rows)=>`<div class="scroll"><table><thead><tr>${cols.map(x=>'<th>'+esc(x)+'</th>').join('')}</tr></thead><tbody>${rows.map(row=>'<tr>'+row.map(x=>'<td>'+esc(x)+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`
const panel=(title,body,ic='',right='',cls='')=>`<article class="${cls}"><div class="row"><h3>${ic?icon(ic):''}${esc(title)}</h3>${right}</div>${body}</article>`
const empty=s=>'<div class="empty">'+esc(s)+'</div>', chip=(s,cls='')=>`<span class="chip ${cls}">${esc(s)}</span>`,note=s=>'<p class="note">'+esc(s)+'</p>'
const stat=(k,v)=>`<div class="stat"><span>${esc(k)}</span><b>${esc(v)}</b></div>`, title=(t,b='')=>`<div class="row heading"><h1>${esc(t)}</h1>${b}</div>`
let state,view='Match centre',tab='Forecasts',filter={},page=0,listing,scope='Archive',report,coverage,card,accountKey='',busy=false,timer,mode=document.documentElement.dataset.mode||'dark'
const adminPath=location.pathname.replace(/\/$/,'')
const adminSite=adminPath==='/admin'||adminPath.startsWith('/admin/')
const destinations={
 Analytics:['/analytics','SEO & Visitor Analytics'],Intelligence:['/intelligence','Cricket Intelligence'],
 Assistant:['/assistant','Gemini Admin Assistant'],Admin:['','Overview'],Users:['/users','Users & Subscriptions'],Security:['/account/security','Settings'],Pitch:['/pitch-library','Pitch library'],Budget:['/budget','Connections'],Roanuz:['/roanuz','Roanuz'],Activation:['/api-setup','API setup & coverage'],Major:['/feeds','Matches'],
 NewsWeather:['/news-weather','News & weather'],Laboratory:['/validation','Validation & spend'],
 EngineHealth:['/engines','AI Engines & Workers'],Training:['/training','AI Training'],Players:['/players','Player intelligence'],Updates:['/updates','Software Updates'],Records:['/records','Records used'],
 Hosting:['/hosting','Domain & Hosting'],Matches:['/archive','Archive & evidence'],Accounts:['/accounts','Accounts'],Operations:['/operations','Workers & Backups']
}
const destination=Object.keys(destinations).find(k=>'/admin'+destinations[k][0]===adminPath)||'Admin'
const primary40=['Admin','Users','Analytics','EngineHealth','Training','Intelligence','Assistant','Operations','Budget','Roanuz','Updates','Security','Hosting']
const sections40=['Home','Live','Upcoming','Results','Premium','My Account']
let active40
function sidebar(){
 const y=$('#ownerNav')
 if(!y)return
 const menu=[
 ['Admin','Overview','grid'],['Major','Matches','wave'],['Users','Users & subscriptions','users'],['Roanuz','Roanuz','wave'],['Budget','Connections','swap'],['NewsWeather','Gemini & weather','wave'],['Training','Training','grid'],['EngineHealth','Accuracy','wave'],['Updates','Backups & updates','grid'],['Security','Security & settings','shield']]
 const section=({Admin:'Admin',Users:'Users',Updates:'Updates',Operations:'Updates',Major:'Major',Matches:'Major',Laboratory:'EngineHealth',EngineHealth:'EngineHealth',Intelligence:'EngineHealth',Training:'Training',Activation:'Budget',Budget:'Budget',Roanuz:'Roanuz',NewsWeather:'NewsWeather'})[destination]||'Security'
 y.innerHTML='<div class="adminBadge">CREASE / ADMIN</div>'+menu.map(([key,label,glyph,hash=''])=>'<a href="/admin'+destinations[key][0]+hash+'"'+(section===key?' aria-current="page"':'')+'>'+icon(glyph,16)+E40(label)+'</a>').join('')
 if(window.CG50)y.insertAdjacentHTML('beforeend','<button type="button" data-owner50="feed52">Feed efficiency &amp; scale</button><button type="button" data-owner50="brand">'+window.CG50.icon('paint',16)+' Branding &amp; Experience</button><button type="button" data-owner50="review">'+window.CG50.spark('Sixth Sense · Reviewer',18)+' Sixth Sense</button>')
 function E40(v){return esc(v)}
}
// Do not replace an edited form on a background refresh or a failed request.
function ownerEditing(){
 return adminSite && (modal?.open || document.querySelector('form:focus-within,form[data-draft]') ||
  [...document.querySelectorAll('input[type=password]')].some(f=>f.value))
}
if(adminSite){
 document.addEventListener('input',e=>{if(e.target.form)e.target.form.dataset.draft='1'})
 document.addEventListener('reset',e=>{delete e.target.dataset.draft})
 document.addEventListener('focusin',e=>{
  const f=e.target
  if(f.type!=='password'||f.dataset.eye||f.autocomplete==='one-time-code'||!f.closest('label')||f.closest('[data-provider34]'))return
  f.dataset.eye='1'
  const b=document.createElement('button')
  b.type='button';b.className='eye50';b.textContent='Show';b.setAttribute('aria-pressed','false')
  b.onmousedown=ev=>ev.preventDefault()
  const mask=()=>{f.type='password';b.textContent='Show';b.setAttribute('aria-pressed','false')}
  b.onclick=ev=>{
   ev.preventDefault()
   const a=f.selectionStart,z=f.selectionEnd
   if(f.type==='password'){f.type='text';b.textContent='Hide';b.setAttribute('aria-pressed','true')}else mask()
   f.focus({preventScroll:true});f.setSelectionRange(a,z)
  }
  f.addEventListener('blur',e=>{if(e.relatedTarget!==b)mask()})
  f.insertAdjacentElement('afterend',b)
 })
}
const signoutChannel=typeof BroadcastChannel==='function'?new BroadcastChannel('crease-sign-out'):null
if(signoutChannel)signoutChannel.onmessage=e=>{if(e.data==='end')location.reload()}
function clearAdmin(){
 document.body.classList.remove('ownerSite')
 $('#ownerNav')?.remove()
}
const openPasswordSetup=location.search==='?setup=owner'
sessionStorage.removeItem('cg');history.replaceState(null,'',location.pathname+(['#budget','#workers46','#backups','#connector50','#securitySlot50','#advanced34'].includes(location.hash)?location.hash:''))
document.documentElement.dataset.mode=mode
function toast(message){let n=$('#notice');n.hidden=false;n.textContent=message;clearTimeout(timer);timer=setTimeout(()=>n.hidden=true,4400)}
function track40(page,remove=false){
 if(adminSite||!remove&&localStorage.measurement!=='yes')return
 fetch('/api/visit',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json','X-Crease-Client':'web'},body:JSON.stringify({page,consent:!remove,source:document.referrer?(new URL(document.referrer).origin===location.origin?'Internal':/^(www\.)?(google|bing|duckduckgo)\./.test(new URL(document.referrer).hostname)?'Search':'Referral'):'Direct'})}).catch(()=>{})
}
$('#privacy40')?.addEventListener('click',()=>{
 show('Privacy options',note('Optional page visit counts use a first-party cookie for up to 30 days. Essential account and security logs remain active. You can withdraw at any time.')+note('Optional measurement is '+(localStorage.measurement==='yes'?'on.':'off.'))+'<div class="actions wrap"><button id="allow40">Allow measurement</button><button id="decline40">Decline & clear</button></div><a href="/privacy">Read privacy notice</a>')
 for(const b of modal.querySelectorAll('button'))b.onclick=()=>{
   if(b.id){const ok=b.id==='allow40';localStorage.measurement=ok?'yes':'no';track40(state?'Home':'Sign in',!ok)}
   modal.close()
 }
})
function passwordFields(mode){
 const reset=mode==='reset', change=mode==='change', editing=reset||change
 const input=(label,name,autocomplete)=>`<label>${label}<input type="password" required name="${name}" autocomplete="${autocomplete}" maxlength="256" spellcheck="false" autocapitalize="none"></label>`
 const tip=reset?note('Open Owner password.cmd in your CreaseGlobal folder. Type the one-time code shown on this PC within 10 minutes. Only the latest code works.'):''
 return tip+`<form class="vertical ownerForm" id="ownerPassword" data-mode="${mode}" method="post">
  <input type="hidden" name="username" autocomplete="username" value="Owner">
  ${reset?'<label>Windows code<input name="code" required type="password" autocomplete="one-time-code" inputmode="numeric" pattern="[0-9]{8}" minlength="8" maxlength="8" placeholder="8 digits, no spaces"></label>':''}
  ${change?input('Current password','current','current-password'):''}
  ${input(editing?'New password':'Owner password','password',editing?'new-password':'current-password')}
  ${editing?'<small>Use 15 to 128 characters. A phrase with spaces works.</small>'+input('Confirm new password','confirm','new-password'):''}
  <div role="alert" hidden></div>
  <label>Second factor<input required type="password" name="factor" maxlength="32" autocomplete="one-time-code"></label><small>Use a verified authenticator or the local Windows code from the server setup utility.</small>
  <button class="primary" type="submit">${reset?'Save password and sign in':change?'Change password':'Sign in'}</button>
 </form>`+(editing?note('Saving signs out other owner sessions. Access keys and provider settings stay unchanged.'):'')
}
function login(mode='login'){
  if(adminSite){location.replace('/admin');return}
  active40?.dispose?.();active40=null
  document.body.classList.remove('customer40')
  clearAdmin()
  if(modal.open)modal.close()
  state=null;view='Match centre';tab='Forecasts';audited=null;accountKey='';sessionStorage.removeItem('signed');sessionStorage.removeItem('cg');$('nav').innerHTML='';$('.tools').innerHTML=''
  if(!adminSite&&mode==='login')return import('/beta23.js').then(m=>m.entry({root,esc,note,login,track40}))
  const reset=mode==='reset', key=mode==='key'
  const body=key?'<form id="login" method="post"><input type="password" required name="key" autocomplete="off" placeholder="Access key" aria-label="Access key"><button class="primary">Sign in</button></form>':passwordFields(reset?'reset':'login')
  root.innerHTML='<article class="login ownerLogin"><h1>'+(reset?'Set or reset password':key?'Access key sign-in':adminSite?'Owner sign-in':'Private sign-in')+'</h1>'+body+
    '<div class="actions wrap">'+(key||reset?'<button type="button" data-auth="login">Back to sign-in</button>':'')+
    (!reset?'<button type="button" data-auth="reset">Set or reset password</button>':'')+
    (!key?'<button type="button" data-auth="key">Use access key</button>':'')+'</div></article>'
}
async function submitOwnerPassword(form){
 const op=form.dataset.mode, error=form.querySelector('[role=alert]'),submit=form.querySelector('button[type=submit]')
 error.hidden=true
 const q=Object.fromEntries(new FormData(form))
 delete q.username
 if(op!=='login'&&q.password!==q.confirm){
   error.textContent='Passwords do not match.';error.hidden=false;return
 }
 submit.disabled=true
 try{
   const factor=q.factor;delete q.factor
   const r=await fetch('/api/owner-password',{method:'POST',credentials:'same-origin',cache:'no-store',redirect:'error',
      headers:{'X-Crease-Client':'web','X-Crease-Factor':factor,'Content-Type':'application/json'},body:JSON.stringify({op,...q})})
   const data=await r.json()
   if(!r.ok||data.ok!==true)throw Error(data.error||'Sign-in failed.')
 }catch(e){
   error.textContent=e.message;error.hidden=false;return
 }finally{submit.disabled=false}
 form.reset()
 accountKey=''
 sessionStorage.setItem('signed','1')
 if(modal.open)modal.close()
 const admin=state?.owner&&view==='Admin'
 if(!admin||primary40.includes(destination)){state=null;await landing()}
 else{await act({panel:'Admin'});render()}
 if(op!=='login')toast('Password saved. You are signed in.')
}
async function api(q={}){
  let res=await fetch('/api',{method:'POST',credentials:'same-origin',headers:{...(accountKey?{Authorization:'Bearer '+accountKey}:{}),'X-Crease-Client':'web','Content-Type':'application/json'},body:JSON.stringify(q)})
  let data=await res.json()
  if(res.status===401){login();throw Error('Please sign in again')}
  if(!res.ok)throw Error(data.error||'Request failed')
  accountKey='';delete data.session
  return data
}
async function act(q={}){const panel=q.panel||(view==='Match centre'?tab:view);state=await api({id:state?.id||'ipl24',panel,...q});state.panel=panel;sessionStorage.setItem('signed','1');if(state.token){show('New viewer access','<p>Copy this key once. Share it only through a secure channel.</p><code>'+esc(state.token)+'</code>');delete state.token}}
async function guard(fn){
 if(busy)return;busy=true;document.body.setAttribute('aria-busy','true')
 try{await fn()}catch(e){toast(e.message)}finally{busy=false;document.body.removeAttribute('aria-busy')}
}
function show(name,html){modal.innerHTML=`<div class="row"><h2>${esc(name)}</h2><button data-do="close" aria-label="Close">${icon('close')}</button></div>`+html;if(!modal.open)modal.showModal()}
async function landing(){
 state=await api({op:'home'})
 sessionStorage.setItem('signed','1')
 tab='Forecasts'
 if(adminSite){
  if(!state.owner){
   clearAdmin()
   root.innerHTML=title('Owner access required')+note('This account has no access to administration.')+'<a href="/">Return to match centre</a>'+btn('Sign out','data-do="logout"')
   return
  }
  document.body.classList.add('ownerSite')
  if(!$('#ownerNav'))root.insertAdjacentHTML('beforebegin','<aside id="ownerNav" aria-label="Owner navigation"></aside>')
  document.title='Crease Global · '+destinations[destination][1]
  sidebar()
  nav()
  return go(destination,true)
 }
 return go(document.body.dataset.section||'Home',true)
}
function nav(){
 $('nav').innerHTML=adminSite?'<strong class="adminLabel">Owner dashboard</strong><a class="backSite" href="/__customer__">Match centre ↗</a>':['Home','Reviews','Matches','Coverage',...(state.tier==='Standard'?[]:['Directory','Accuracy','Simulator'])].map(v=>`<button data-page="${v}" class="${(v===view||view==='Match centre'&&v==='Reviews'||view==='Scorecard'&&v==='Matches'||['Activation','Laboratory','NewsWeather','Major'].includes(view)&&v==='Admin')?'active':''}">${({Home:'Match centre',Reviews:'Replays',Matches:'Archive'})[v]||v}</button>`).join('')
 if(!adminSite&&(state?.beta||state?.owner)){
   document.body.classList.add('customer40')
   $('nav').innerHTML=sections40.map((n,i)=>'<button data-page="'+n+'" '+(view===n?'class="active" aria-current="page"':'')+'>'+icon(['grid','wave','clock','bars','shield','user'][i])+'<span>'+n+'</span></button>').join('')
 }
 $('.tools').innerHTML=`<button data-do="mode" class="round" aria-label="Appearance / Theme">${window.CG50?.icon('paint',18)||'◐'}</button><button data-do="account" class="avatar" aria-label="Account">${esc(state.account[0].toUpperCase())}</button>`
}
function team(name,i){return `<div class="team"><span class="shield c${i}">${esc(short(name))}</span><strong>${esc(name)}</strong></div>`}
function dots(balls,n=8){
 return '<div class="dots">'+balls.slice(-n).map(b=>`<span title="${esc(b.bowler+' to '+b.batter+' · '+b.runs+' runs')}" class="${b.wicket?'out':b.bat===6?'six':b.bat===4?'four':''}">${b.wicket?'W':b.wide?'Wd':b.noball?'Nb':b.runs}</span>`).join('')+'</div>'
}
function controls(){
 let s=state
 return `<div class="actions"><button data-do="switch">${icon('swap')} Switch match</button>${s.owner&&['Synthetic','Replay'].includes(s.status)&&!s.ended?`<button data-do="next" class="primary">${icon('next')}Next delivery</button>`:''}</div>`
}
function names(m){let t=m.teams||m.name.split(' vs '),a=m.team||t[1]||m.name,b=t.find(x=>x!==a)||'Opposition';return [a,b]}
function hero(){
 let {meta:m,balls:b,status,forecast:p}=state,[a,c]=names(m),u=unit(m),n=state.score?.legal??sum(b,x=>x.legal),score=state.score?.runs??sum(b,x=>x.runs),w=state.score?.wicket??sum(b,x=>x.wicket),limit={T20:120,Hundred:100,T10:60,ODI:300,'List A':300}[m.format]
 let label=status==='Replay'?'Historical replay':status==='Live'?'Live · '+Math.max(0,Math.round(Date.now()/1000-state.stamp))+'s ago':status
 let chase=m.target-score
 return `<div class="duo top"><article class="hero">
 <div class="meta"><span class="tag">${icon('replay',15)}${esc(label)}</span><b>${esc(m.competition)}</b><span>·</span>${esc(m.format)}${m.gender?' · '+divName(m.gender):''}</div>
 <div class="place">${icon('pin',14)} ${esc([m.venue,m.city&&!m.venue.includes(m.city)?m.city:null,date(m.date)].filter(Boolean).join(' · '))}</div>
 <div class="scores"><div>${team(a,0)}<div><b>${score}/${w}</b><small>${u===5?n+' balls':overs(n,u)+' ov'}</small></div></div>
 <div>${team(c,1)}<div><b>${m.first?m.first[1]+'/'+m.first[2]:m.target?m.target-1:'—'}</b><small>${m.first?(u===5?m.first[3]+' balls':overs(m.first[3],u)+' ov'):''}</small></div></div></div>
 <div class="situation">${state.ended?'Innings finished':status==='Conflict'?'Conflicting feeds · forecasts paused':m.target?`<b>${esc(short(a))}</b> need <b>${chase}</b> runs from <b>${limit-n}</b> balls`:'First innings · '+(limit-n)+' balls left'}</div>
 <div class="overline"><span>CRR <b>${n?num(score*u/n,2):'—'}</b></span>${m.target&&limit>n?'<span>RRR <b>'+num(chase*u/(limit-n),2)+'</b></span>':''}<span class="recent">Recent</span>${dots(b)}</div>
 </article>${chance(p,a,c)}</div>`
}
function chance(p,a,b){
 const v=p.innings
 if(!v||v.win==null)return panel('Innings outlook',v?`<strong class="huge">${num(v.mean)}</strong> projected runs<p>Middle 80% of simulations · ${v.low}–${v.high}</p>`+note(p.warning):empty(state.ended?'Final ball reached. See the scorecard.':'Forecast withheld. The feed, state or fitted model is unavailable.'),'wave')
 const arc=(start,end,col)=>`<path d="M 15 128 A 113 113 0 0 1 241 128" pathLength="1" stroke="${col}" stroke-width="16" fill="none" stroke-dasharray="${Math.max(0,end-start)} 1" stroke-dashoffset="${-start}"/>`
 return panel('Win probability',`<div class="gauge"><svg viewBox="0 0 256 134">${arc(0,v.win,'#ffcb4b')}${arc(v.win+0.003,v.win+v.tie-0.003,'#8290a1')}${arc(v.win+v.tie,1,'#ff6b71')}</svg><div><strong>${pct(Math.max(v.win,v.loss))}</strong><span>${esc(short(v.win>=v.loss?a:b))} win</span></div></div>
 <div class="legend">${[[short(a),v.win,'#ffcb4b'],['Tie',v.tie,'#8290a1'],[short(b),v.loss,'#ff6b71']].map(([name,value,color])=>`<span><i style="background:${color}"></i>${esc(name)} <b>${pct(value)}</b></span>`).join('')}</div>
 <div class="fine">${fmt(p.trials)} simulations · Regulation innings only</div>`,'wave',chip('Simulation'),'prob')
}
function distribution(x,t,group=1){
 if(!x)return ''
 const arr=Object.entries(x.distribution);let bins=new Map()
 for(let [r,v] of arr){let k=Math.floor(Number(r)/group)*group;bins.set(k,(bins.get(k)||0)+v)}
 const max=Math.max(...bins.values())
 return `<div class="hist" aria-label="${esc(t)}">${[...bins].map(([k,v])=>`<div title="${k}${group>1?'–'+(k+group-1):''} runs · ${pct(v)}"><i style="height:${Math.max(2,v/max*100)}%"></i><small>${k}</small></div>`).join('')}</div>`
}
function over(x,next=false){
 if(!x)return ''
 let total=x.total||x
 return panel((next?'Next ':'Current ')+(unit(state.meta)===5?'set':'over'),`<div class="big"><b>${num(total.mean)}</b> <span>expected runs</span></div>
 ${distribution(total,'Runs distribution')}<div class="row mini"><span>${next?'Middle 80%':'Remaining'} <b>${next?total.low+'–'+total.high:'+'+num(x.mean)}</b></span>${!next?'<span>Scored <b>'+x.scored+'</b></span>':''}</div>
 <div class="events">${stat('Wicket',pct(x.wicket))}${stat('Boundary',pct(x.boundary))}</div>`,next?'bars':'clock',chip(next?(unit(state.meta)===5?'Five balls':'Full over'):x.balls_left+' ball'+(x.balls_left===1?'':'s')+' left'))
}
const conditionLabels={air_c:['Air temperature','°C'],humidity:['Relative humidity','%'],dew_c:['Dew point','°C'],spread_c:['Temperature spread','°C'],ground_dew:['Ground dew'],wet_ball:['Wet ball'],wet_surface:['Wet surface'],severity:['Dew severity'],grip:['Grip difficulty'],wind_kmh:['Wind','km/h'],gust_kmh:['Gusts','km/h'],cloud_pct:['Cloud cover','%'],rain_mm:['Precipitation','mm'],rain_interval_min:['Precipitation period','min'],rain_probability_pct:['Rain chance','%'],daylight:['Daylight'],pitch:['Pitch'],ball_age:['Ball age','legal balls'],style:['Bowling style'],dew_risk:['Dew outlook']}
const condName=k=>(k.startsWith('forecast.')?'Forecast · ':'')+(conditionLabels[k.replace('forecast.','')]?.[0]||k.replaceAll('_',' '))
const condWhen=t=>t==null?'Unknown':new Date(t*1000).toISOString().replace('T',' ').slice(0,19)+' UTC'
function condValue(k,v){
 if(v==null)return 'Unknown'
 if(typeof v==='boolean')return v?'Yes':'No'
 return String(v).replaceAll('_',' ')+(conditionLabels[k]?.[1]?' '+conditionLabels[k][1]:'')
}
function evidenceAnchor(r){
 const s=String(r?.ref||'')
 return /^https:\/\/[a-z0-9.-]+(?:\/|$)/i.test(s)?'<a href="'+esc(s)+'" target="_blank" rel="noopener noreferrer">Source ↗</a>':''
}
function conditionStrip(){
 const g=state.groundConditions
 if(!g||state.status!=='Live')return ''
 let d=g.values
 return '<button class="condStrip" data-tab="Conditions">'+icon('pin')+'<b>Ground conditions</b><span>'+esc([condValue('air_c',d.air_c),'Humidity '+condValue('humidity',d.humidity),'Wet ball · '+condValue('wet_ball',d.wet_ball),'Dew chance · not estimated'].join('   ·   '))+'</span>'+chip(g.status==='Shadow'?'Shadow only':'No adjustment')+icon('arrow')+'</button>'
}
function conditionForm(){
 const s=state
 if(!adminSite||!s.owner||s.status!=='Live'||s.ended)return ''
 function options(k,title,vals,skip=true){
  return '<label>'+title+'<select name="'+k+'">'+(skip?'<option value="">Unknown</option>':'')+vals.map(v=>'<option value="'+v+'">'+v.replaceAll('_',' ')+'</option>').join('')+'</select></label>'
 }
 const field=(key,name,required=false,type='text',length=90)=>'<label>'+name+'<input name="'+key+'" maxlength="'+length+'" '+(required?'required ':'')+'type="'+type+'" '+(type==='number'?'step="any"':'')+'></label>'
 const number=k=>field(k,conditionLabels[k].join(' · '),false,'number')
 const flags=['ground_dew','wet_ball','wet_surface','grip','daylight']
 return '<details id="conditionEntry"><summary>Record an observation</summary>'+note('Owner only · '+s.meta.venue+' · '+s.meta.date+' · innings '+(s.meta.target?2:1)+' · next attempt '+(s.pos+1)+'. Enter only values stated by your source. Leave unknowns blank.')+
 '<form id="condition"><div class="condInputs">'+options('kind','Type',['observed','reported','forecast','opinion'],false)+
 options('uncertainty','Uncertainty',['medium','high','low'],false)+field('observed','Observed or issued · local time',true,'datetime-local')+field('valid','Forecast valid at · local time',false,'datetime-local')+
 field('summary','Brief source observation',true,'text',320)+field('link','Public HTTPS permalink',false,'url',600)+field('speaker','Speaker or reporter')+
 flags.map(k=>options(k,condName(k),['yes','no'])).join('')+options('severity','Reported dew severity',['light','moderate','heavy'])+options('pitch','Pitch',['dry','flat','slow','seam','spin','balanced','damp','green'])+
 options('dew_risk','Dew outlook · forecast only',['low','moderate','high'])+field('bowler','Bowler for this delivery')+options('style','Bowling style',['pace','spin','seam','swing','leg_spin','off_spin'])+
 ['ball_age','air_c','humidity','dew_c','wind_kmh','gust_kmh','cloud_pct','rain_mm','rain_interval_min','rain_probability_pct'].map(number).join('')+'</div>'+
 note('Local times are converted to UTC. Future forecasts need a valid time. An opinion requires a named speaker. Weather readings and reported observations are stored separately.')+
 '<label><input type="checkbox" required name="rights" value="yes"> I have permission to record, retain and use this evidence.</label><div class="actions"><button class="primary">Save and review</button><button type="button" data-tab="Conditions">Discard edits</button></div></form></details>'
}
function condPanel(g){
 const d=g.values||{}, f=g.forecast||{}, rec=g.records||[], lookup=Object.fromEntries(rec.map(r=>[r.proof,r]))
 const tile=(k,v,future=false)=>{
   const key=future?'forecast.'+k:k, conflict=g.conflicts.includes(key),r=lookup[g.sources?.[key]],source=r?[r.kind,r.family||r.source].join(' · '):''
   const supported=g.used?.includes(key.replace('.','_'))||g.used?.includes(key)
   return '<div class="condTile"><small>'+esc(condName(k))+'</small><b>'+esc(conflict?'Disputed':condValue(k,v))+'</b><small>'+esc([source,supported?'Shadow only':'Unused'].filter(Boolean).join(' · '))+'</small>'+(r?'<small>'+esc(condWhen(r.valid))+'</small>':'')+'</div>'
 }
 let active=['air_c','humidity','dew_c','spread_c','ground_dew','wet_ball','wind_kmh','pitch']
 let keys=[...active,...Object.keys(conditionLabels).filter(k=>!active.includes(k)&&d[k]!=null&&k!=='dew_risk')]
 let future=Object.entries(f).filter(([k,v])=>v!=null)
 if(d.dew_risk&&f.dew_risk==null)future.push(['dew_risk',d.dew_risk])
 let warn=(g.conflicts.length?'Disputed · '+g.conflicts.map(condName).join(', ')+'. ':'')+(g.stale?g.stale+' expired or stale. ':'')
 let grid='<div class="condGrid">'+keys.map(k=>tile(k,d[k])).join('')+'</div>'
 let intro=panel('Current ground conditions',note('Dew chance: not estimated. Humidity and temperature spread are separate weather readings.')+grid+note((warn||'')+'Last received · '+condWhen(g.latest)+' · All times UTC.'),'pin',chip(g.status==='Shadow'?'Shadow experiment':'Adjustment unavailable'))
 let forecast=future.length?panel('Forecast for later',note('Forecasts are shown at their valid time. Current conditions may differ.')+'<div class="condGrid">'+future.map(([k,v])=>tile(k,v,true)).join('')+'</div>','clock'):''
 const labels={runs:'Next ball · runs',wicket:'Wicket',boundary:'Boundary',extras:'Extras',current:'Current over left',next:'Next over',6:'Next 6',10:'Next 10',12:'Next 12',innings:'Innings total',match:'First listed side wins',chase:'Reach target'}
 const estimate=(a,k)=>a?.[k]==null?'—':(['wicket','boundary','extras','match','chase'].includes(k)?pct(a[k],2):num(a[k],2))
 const range=(a,k)=>Array.isArray(a?.[k+'_interval'])?a[k+'_interval'].map(x=>num(x)).join('–'):'—'
 const comparisons=Object.keys(labels).filter(k=>g.shadow?.[k]!=null).map(k=>[labels[k],estimate(g.base,k),estimate(g.shadow,k),range(g.base,k),range(g.shadow,k)])
 let diff=panel('Why this forecast changed',note(g.reason)+(g.detail?note(g.detail):'')+
 note('Conditions have no validated effect on the official forecast. A new evidence check can leave every number unchanged.')+
 (comparisons.length?table(['Measure','Baseline','Shadow','Baseline range','Shadow range'],comparisons)+note('Experimental estimates have no prospective calibration. A dash means the range is unavailable. No shadow value replaces a saved baseline.'):'')+
 (g.history?.length?g.history.map(h=>'<section class="condReview"><div class="row wrap"><b>Review '+h.revision+'</b><small>'+esc(condWhen(h.cutoff))+'</small></div>'+note(h.reason)+(h.changed.length?note(h.changed.map(condName).join(' · ')):'')+(h.numeric.length?note('Revised · '+h.numeric.map(k=>labels[k]||k).join(' · ')):'')+h.evidence.map(r=>evidenceAnchor(r)).filter(Boolean).join(' · ')+'</section>').join(''):''),'wave')
 const refs=rec.length?panel('Sources and timing',rec.map(r=>'<section class="condReview"><div class="row wrap">'+chip(r.kind)+'<b>'+esc(r.family||r.source)+'</b>'+chip(r.mode)+(r.status?chip(r.status):'')+'</div>'+note((r.speaker?r.speaker+' · ':'')+r.summary)+note('Valid '+condWhen(r.valid)+' · Received '+condWhen(r.received)+' · Expires '+condWhen(r.expires))+note('Uncertainty · '+r.uncertainty)+evidenceAnchor(r)+'</section>').join(''),'clock'):''
 const ns=g.newsSignals
 const msg=ns?note('Reviewed news · '+ns.facts+' facts · '+ns.opinions+' opinions · '+(ns.used?'used in research only':ns.facts+ns.opinions?'withheld':'unavailable')):''
 return intro+msg+forecast+diff+refs
}
function groundView(){
 const s=state,g=s.groundConditions
 const preview=typeof sampleConditionView==='function'
 if(preview)return sampleConditionView()
 return (g?condPanel(g):empty('No current evidence for this position.'))+conditionForm()
}

function forecast(){
 let p=state.forecast
 if(state.t10)return panel('T10 · '+state.t10.remaining+' legal balls remaining',note(state.t10.reason),'clock')
 if(!p.probs)return empty(state.ended?'This innings is complete. Open Scorecard or switch matches.':'No forecast available. Check source agreement, playing conditions and model history.')
 let x=p.probs,dist=[['0','Dot ball'],['1','1 run'],['2','2 runs'],['3','3 runs'],['4','4 runs'],['6','6 runs'],['other','5 or other']]
 let i=p.innings
 const g=p.guarded||Object.fromEntries(Object.entries(p.expanded?.horizons||{}).filter(([k,r])=>r.status==='Enabled').map(([k,r])=>[k,r.value]))
 for(const [k,v] of Object.entries(p.supplement?.horizons||{}))if(v.status==='Enabled'&&v.value!=null)g[k]=v.value
 let summary=''
 if(Object.keys(g).length){
    const u=unit(state.meta)===5?'set':'over'
    const values=[['current','This '+u+' · left'],['current_total','This '+u+' · total'],['next','Next '+u],['2','Next 2'],['3','Next 3'],['5','Next 5'],['6','Next 6'],['10','Next 10'],['12','Next 12'],['innings','Final total'],['chase','Reach target']].filter(([k])=>g[k]!=null)
    summary=panel('Five-engine estimates',(g.ball?table(Object.keys(g.ball).map(x=>x==='other'?'Other':x+' runs'),[Object.values(g.ball).map(x=>pct(x))]):'')+
        (values.length?table(values.map(x=>x[1]),[values.map(([k])=>k==='chase'?pct(g[k]):num(g[k]))]):'')+
        note('Only estimates that passed their historical screen are shown. Over figures are additional runs. Open Engines for ranges and withheld estimates. The separate simulation follows.'),'bars',chip(p.scope||p.expanded?.scope))
 }
 return conditionStrip()+matchReview(p.match)+(p.review?.suppressed?.length?note('Independent checks withheld '+p.review.suppressed.join(', ')):'')+summary+`<div class="grid forecasts">${panel('Next ball',`<div class="bars">${dist.map(([k,t])=>`<div><span>${t}</span><div><i style="width:${x[k]*100}%"></i></div><b>${pct(x[k])}</b></div>`).join('')}</div><div class="events">${stat('Wicket',pct(x.wicket))}${stat('Extras',pct(x.extras))}</div>`,'ball',chip('Total runs'))}${over(p.over)}${over(p.next_over,true)}</div>
 <div class="explain">Wickets and extras can overlap total runs. ${x.unknown_extra?'Extras split unavailable.':'Wide '+pct(x.wide)+' · No-ball '+pct(x.noball)+' · Other extras '+pct(x.other_extras)+'.'} Over event chances cover future deliveries only. Next-over runs include zero if the innings ends early.</div>
 <div class="duo">${panel('Innings projection',`<div class="big"><b>${num(i.mean)}</b> expected total</div>${distribution(i,'Projected innings total',Math.max(1,Math.ceil(Object.keys(i.distribution).length/18)))}${note('Bars start at the labelled run total. Middle 80% of paths span '+i.low+'–'+i.high+' runs.')}<div class="events">${stat('Wickets lost',num(i.expected_wickets_lost))}${stat('Remaining',num(i.remaining_wickets))}${stat('Full length',pct(i.full_length))}</div>${i.conformal?note('Exploratory adjusted interval '+num(i.conformal.low,0)+'–'+num(i.conformal.high,0)):''}${p.study?study([p.study]):''}`,'bars')}${panel('Score milestones',table(['Runs','Chance of reaching'],Object.entries(i.milestones).map(([s,v])=>[s+'+',pct(v)]))+note('Later checkpoints retain the terminal score if an innings ends early.'),'wave')}</div>
 <div class="pair">${horizon('Additional runs',p.increments,'Next ')}${horizon('Projected totals',p.checkpoints,'At ')}</div>
 ${p.opening?note("Opening estimate · "+num(p.opening.mean)+" runs · "+p.opening.model+" · trained through "+p.opening.through):""}${p.news?note("Sports news · "+p.news.reason):""}${note(p.warning)}`
}
function horizon(t,rows,pre){
 return Object.keys(rows).length?panel(t,table([unit(state.meta)===5?'Sets':'Overs','Mean','10–90%','Wicket','Reach'],Object.entries(rows).map(([k,v])=>[pre+k,num(v.mean),v.low+'–'+v.high,pct(v.wicket),pct(v.reach)])),'clock'):''
}
function study(items){
 return items?.length?'<h4>First-innings checkpoint study</h4>'+table(['Balls','At score','Estimate','Interval','Group n','Coverage'],items.map(x=>[x.legal,x.score+'/'+x.wickets,num(x.estimate),num(x.low)+'–'+num(x.high),x.n,pct(x.coverage)]))+note('Separate historical model. Coverage is for the full test group at this checkpoint.'):''
}
function oddsRow(z){
 return '<div class="events">'+stat(z.team1,pct(z.win1))+stat('Tie',pct(z.tie))+stat(z.team2,pct(z.win2))+'</div>'+note(z.method+' · '+z.scope+' · regulation only')
}
function matchReview(z){
 if(!z||z.status==='Unavailable')return ''
 let b=z.score_interval
 return panel(z.stage==='Pre-match'?'Before the toss':'Match outlook', (z.status==='Enabled'?oddsRow(z):note('Outcome withheld · '+z.reason))+
 (z.warning?note(z.warning):'')+(b?'<div class="events">'+stat('Final score estimate',num(b.mean))+stat('80% target range',b.low+'–'+b.high)+'</div>'+note('Separate score model. The range is calibrated on earlier matches.'):''),'wave',chip(z.status==='Enabled'?'Regulation':'Selective'))
}
function phases(){
 const x=state.splits
 if(!x?.bat&&!x?.bowl)return ''
 let left='',right=''
 if(x.bat){
  let d=x.bat.metrics
  left=panel('Batter under pressure',stat('Batting first or chasing at this venue',(d.groundRuns||0)+' runs in '+(d.local||0)+' appearances')+
    stat('Late chase',d.urgent?d.rush+' runs from '+d.urgent+' balls':'No eligible balls')+
    note('Up to 30 balls remaining and at least eight runs needed per six balls. Dismissals below cover '+(d.covered||0)+' matched appearances, across all phases.')+table(['Dismissal','Count'],Object.entries(x.bat.dismissals)))
 }
 if(x.bowl){
   let d=x.bowl.metrics
   right=panel('Bowler by phase',table(['Phase','Balls','Runs','Wickets','Econ / 6'],[['Powerplay','pp','pr','pw'],['Middle','mb','mr','mw'],['Death','db','dr','dw']].map(([k,a,b,c])=>[k,d[a]||0,d[b]||0,d[c]||0,d[a]?num(d[b]*6/d[a],2):'—']))+
      stat('Wickets at this ground',d.groundWickets||0)+note((d.covered||0)+' matched appearances. Phase boundaries use the standard model for the format.'))
 }
 return '<div class="pair">'+left+right+'</div>'
}
function deeper(p){
 const z=p.expanded
 if(!z)return ''
 const names={ball:'Next ball',current_total:'Current over · total',current:'Current over · remaining',next:'Next over',innings:'Final score',chase:'Reach target'}
 const label=k=>(names[k]||'Next '+k+' overs').replace('over',state.meta.format==='Hundred'?'set':'over')
 let rows=Object.entries({...z.horizons,...(p.supplement?.horizons||{})})
 if(!rows.length)return panel('Five-engine outlook',note(z.warning),'bars')
 const value=(k,x)=>x==null?'—':k==='ball'?Object.entries(x).map(([b,v])=>b+' · '+pct(v)).join('   '):k==='chase'?pct(x):num(x)
 const results=rows.filter(([k,r])=>k!=='ball').map(([k,r])=>[label(k),value(k,r.value),r.low==null?'—':num(r.low,0)+'–'+num(r.high,0),r.status,r.warning||r.reason])
 const b=z.horizons.ball
 let bins=b?.value?table(Object.keys(b.value).map(x=>x==='other'?'Other':x+' runs'),[Object.values(b.value).map(x=>pct(x))]):note(b?.reason||'Unavailable')
 let details=rows.map(([k,r])=>[label(k),r.metric,num(r.loss,5),num(r.baseline_loss,5),r.baseline,fmt(r.n)])
 const weights=rows.filter(([k,r])=>r.value!=null).map(([k,r])=>[label(k),...(r.weights||[]).map(x=>pct(x)),pct(r.prior_weight)])
 return panel('Five-engine outlook',note(z.warning)+(p.supplement?note(p.supplement.warning):'')+bins+table(['Horizon','Estimate','80% range','Decision','Review'],results)+note('Rolling windows start at this position. Current over total includes runs already scored this over. The final score includes all runs already made. The main forecast tab shows the separate simulation.'),'wave',chip(z.scope))+
 engineCells(p,rows,label,value)+panel('Model review',note('2025 validation loss. Smaller values indicate better forecasts. The gate also checks uncertainty and interval coverage. Withheld estimates carry no weight.')+table(['Horizon','Loss','Ensemble','Best simple','Baseline','Matches'],details)+
 (weights.length?'<h4>Fitted shares</h4>'+table(['Horizon',...z.names,'Prior mix'],weights):''),'shield')
}
function longStudy(f){
 if(!f)return ''
 if(!f.available)return panel('Multi-day research',note(f.reason||'No eligible checkpoint for this innings.'))
 return panel('Multi-day research',note('Archived estimates at fixed legal-ball checkpoints. The next 30 and 90 overs are run budgets, independent of session or day boundaries. A tie is not estimated.')+
 table(['Balls','At score','Batting',f.teamA,'Draw',f.teamB,'Next 30','Next 90','Final','Range','Earlier games'],
 f.frames.map(x=>[x.legal,x.score+'/'+x.wickets,x.batting+(x.followOn?' · following on':''),pct(x.winA),pct(x.draw),pct(x.winB),num(x.next30),num(x.next90),num(x.final),x.low+'–'+x.high,x.support])),'bars',chip('Retrospective'))
}
function board(){
 const s=state,z=s.newsBoard
 if(!z)return ''
 let reports=[...z.notes,...z.current.reports]
 let feed=reports.map(r=>'<section class="report"><div class="row wrap">'+chip(r.category)+(r.opinion?chip('Opinion'):'')+chip(r.status)+'</div><h4>'+esc(r.subject)+(r.claim?' · '+esc(r.claim):'')+'</h4><p>'+esc(r.summary)+'</p>'+
 (r.speaker?note('Attributed to '+r.speaker):'')+note('Published '+r.published+' · '+(r.received?'Received '+r.received:'Reviewed '+r.reviewed))+
 '<a target="_blank" rel="noreferrer noopener" href="'+esc(r.link)+'">'+esc(r.publisher)+' ↗</a></section>').join('')
 let p=z.features
 let headline=p?note('Decision at '+p.cutoff+' · '+p.reason+' · '+p.features.length+' corroborated signals. Later reports cannot revise a saved forecast.'):note('Replays keep published reports separate from forecasts. Only evidence received before a live prediction can qualify.')
 let form=''
 if(adminSite&&s.owner&&s.status==='Live'){
    const select=(name,items)=>'<select required name="'+name+'">'+items.map(x=>'<option>'+esc(x)+'</option>').join('')+'</select>'
    const field=(key,title,max=80,required=true)=>'<label>'+esc(title)+'<input name="'+key+'" maxlength="'+max+'" '+(required?'required':'')+'></label>'
    form=panel('Review a report','<form class="vertical" id="news"><label>Category'+select('category',Object.keys(z.kinds))+'</label><label>Claim'+select('claim',z.kinds.Injury)+'</label><label>Affected side'+select('side',['batting','fielding','ground'])+'</label>'+
      field('subject','Player, team or ground')+field('speaker','Named expert, commentator or former player',90,false)+field('summary','Brief observation in your words',320)+field('publisher','Independent reporting group')+field('published','Publication time with zone, e.g. 2026-12-15T09:00:00Z')+field('link','Public HTTPS permalink without query',600)+
      '<label><input name="rights" value="yes" type="checkbox" required> Authorized to record and display</label><label><input name="reviewed" value="yes" type="checkbox"> I verified the claim, original publisher, fixture and permission to retain it for local predictive evaluation.</label><button class="primary">Save report</button></form>','shield')
 }
 let x=s.intel||{}
 let recent=Object.entries(x.teams||{}).map(([k,r])=>stat(k,r.join(' ')||'No prior record')).join('')
 const b=s.balls.at(-1)
 if(x.bat?.length)recent+=stat(b.batter+' · last '+x.bat[0].n,x.bat[0].r+' runs')
 if(x.bowl?.length)recent+=stat(b.bowler+' · last '+x.bowl[0].n,x.bowl[0].wkts+' wickets')
 return researchPanel(s)+panel('Sports news intelligence',headline+(feed?'<div class="bulletins">'+feed+'</div>':empty('No eligible observations for this innings.')),'clock',chip(reports.length+' reports'))+
 (recent?panel('Recent form',recent+note('Earlier matches in this format and division, most recent first.')):'')+form
}
function engines(){
 const p=state.forecast
 if(!p.engines)return empty('No forecast available')
 return '<div class="duo">'+panel('Next-ball wicket models',table(['Engine','Wicket','Weight','Status'],p.engines.map(x=>[x.name,pct(x.wicket,2),pct(x.weight),x.status]))+note('Zero weight excludes a member. A simple pooled or phase estimate can replace the entire blend after review. Context uses historical venue, team and competition.'),'grid')+panel('Combined estimate','<div class="big"><b>'+pct(p.ensemble_wicket,2)+'</b> wicket</div>'+stat('Model spread',p.engine_spread==null?'—':num(p.engine_spread*100,2)+' points')+stat('After playing constraints',pct(p.probs.wicket,2))+note(p.warning),'shield')+'</div>'+deeper(p)+panel('Prediction history',table(['Attempt','Chase probability'],state.trend.map(([k,v])=>[k+1,pct(v)]))+note('Latest 20 stored forecasts. '+state.model+' · '+when(state.created)),'wave')
}

function scorecard(balls,u){
 let bat=new Map(),bowl=new Map()
 const batRow=k=>{if(!bat.has(k))bat.set(k,[k,'',0,0,0,0]);return bat.get(k)}
 for(const b of balls){
  let a=batRow(b.batter)
  if(b.non_striker)batRow(b.non_striker)
  a[2]+=b.bat;a[3]+=!b.wide
  if(!b.non_boundary){a[4]+=b.bat===4;a[5]+=b.bat===6}
  if(b.wicket)batRow(b.player_out||b.batter)[1]=b.dismissal||'out'
  if(!bowl.has(b.bowler))bowl.set(b.bowler,[b.bowler,0,0,0,0])
  let z=bowl.get(b.bowler);z[1]+=b.legal;z[2]+=b.bat+(b.wide||0)+(b.noball||0);z[3]+=Number(['bowled','caught','caught and bowled','lbw','stumped','hit wicket'].includes(b.dismissal));z[4]+=b.legal&&!b.runs
 }
 return '<div class="pair">'+panel('Batting',table(['Batter','Dismissal','R','B','4','6','SR'],[...bat.values()].map(a=>[...a,a[3]?num(a[2]*100/a[3]):'—']))+note('Delivery extras · '+sum(balls,x=>x.extras)),'ball')+panel('Bowling',table(['Bowler',u===5?'Sets':'Overs','Runs','W','Dots','Econ'],[...bowl.values()].map(([name,n,r,w,d])=>[name,overs(n,u),r,w,d,n?num(r*u/n,2):'—'])),'bars')+'</div>'
}
function timeline(balls,u,penalty){
 let n=0,score=penalty?.pre||0,w=0
 return panel('Delivery timeline',table(['Attempt','Legal progress','Bowler','Batter','Outcome','Score'],balls.map((b,k)=>{
 n+=b.legal;score+=b.runs;w+=b.wicket
 return [k+1,overs(n,u),b.bowler,b.batter,[b.runs+' run'+(b.runs===1?'':'s'),b.wide?'wide':b.noball?'no-ball':b.extras?'extras':'',b.wicket?b.dismissal||'wicket':''].filter(Boolean).join(' · '),score+'/'+w]
 }).reverse()),'clock')
}
function intelligence(){
 let {intel:x,balls,meta:m,forecast:p}=state,b=balls.at(-1),z=x.pair
 const profiles=!z?empty('No prior pair to display.'): `<div class="pair">${panel(b.batter+' · batting',table(['Games','Runs','Balls','SR','4s / 6s %','Outs'],x.bat.map(a=>[a.n,a.r,a.b,a.b?num(a.r*100/a.b):'—',a.b?pct(a.bounds/a.b):'—',a.outs])))}${panel(b.bowler+' · bowling',table(['Games','Balls','W','Econ / 6','Dots','W / event'],x.bowl.map(a=>[a.n,a.legal,a.wkts,a.legal?num(a.conceded*6/a.legal):'—',a.legal?pct(a.dots/a.legal):'—',pct(a.wkts/a.attempts)])))}</div>
 ${panel('Last delivery matchup',`<div class="events">${stat('Attempts',z.events)}${stat('Bat runs',z.runs)}${stat('Bowler dismissals',z.outs)}</div>`+note('Up to 20 prior shared matches. '+(z.events<80?'Small sample. ':'')+'Players on the next ball can change. Each table uses the last available relevant games up to 5, 10, 20 and 50.'))}`
 return `<div class="pair">${panel('Match situation',Object.entries(p.analysis||{}).map(([k,v])=>stat(k,v)).join('')+note(m.toss?.winner?m.toss.winner+' won the toss · '+m.toss.decision:'No toss record.'),'wave')}
 ${panel(m.venue,x.n?`<div class="events">${stat('First innings',num(x.average))}${stat('Range',x.minimum+'–'+x.maximum)}${stat('Chases won',x.chases+'/'+x.n)}</div>`+note('Last first-innings totals · '+x.last.join(' / '))+note('Toss winner won '+x.won+' of '+x.toss+' decisive games. Runs per six by phase · '+x.rates.map(a=>num(a,2)).join(' / ')):empty('No earlier standard matches in this group.'),'pin')}</div>
 ${m.gps?'<p>Candidate venue coordinates · <a target="_blank" rel="noreferrer noopener" href="'+esc(m.gps.source)+'">'+esc(m.gps.lat+', '+m.gps.lon)+' · Wikidata ↗</a></p>':''}
 ${profiles}${phases()}${panel('Teams and competition',Object.entries(x.teams||{}).map(([name,results])=>stat(name,results.join(' ')||'No earlier results')).join('')+note('Newest first by exact team name. Earlier competition first-innings average · '+num(x.compMean)+' ('+(x.competition||0)+' matches).')+Object.entries(m.lineups||{}).map(([t,players])=>'<h4>'+esc(t)+'</h4>'+note(players.join(' · '))).join(''))}
 ${panel('Intelligence coverage',table(['Module','Observation'],state.modules),'grid')}
 ${note('Profiles use earlier match dates within the same format and division. Ground results use standard matches with an earlier end date. Squad lists come from the completed archive and can include replacements. They are excluded from inference.')}`
}
function evidence(){
 return board()+(state.reliability?.length?panel('Reporting groups',table(['Publisher','Speaker','Current','Corroborated','Disputed','Mean delay · min'],state.reliability)+note('Delay measures time from publication to local receipt. Agreement alone cannot establish truth or independence.')):'')+'<div class="pair">'+['pitch','weather','news','expert'].map((k,j)=>{
 let entries=state.evidence.filter(x=>x.kind===k)
 return panel(['Pitch reports','Weather','Global news','Expert opinion'][j],entries.length?entries.map(r=>`<p>${esc(r.title)}</p>${note((r.labels?.join(' · ')||r.kind)+' · '+r.credibility+' · '+(r.published||r.retrieved)+(r.review?' · Local suggestion · '+[r.review.category,r.review.kind,r.review.language,r.review.relevance].join(' · '):''))}${/^https:\/\//i.test(r.url)?'<a target="_blank" rel="noreferrer noopener" href="'+esc(r.url)+'">Source ↗</a>':''}`).join(''):empty(state.status==='Live'?'No current authorized reports.':'No timestamped reports for this replay.'))
 }).join('')+'</div>'+note('Headlines need review. A named opinion remains an opinion. Model adjustments require independent corroboration and two successful time-based tests.')
}
function centre(){
 const choices=['Forecasts','Conditions','Scorecard','Timeline',...(state.tier==='Standard'?[]:['Intelligence',...(adminSite?['Engines']:[]),'Sources'])]
 const render=[forecast,groundView,()=>scorecard(state.balls,unit(state.meta)),()=>timeline(state.balls,unit(state.meta)),intelligence,engines,evidence]
 return title(state.status==='Live'?'Local feed':'Historical replay',controls())+hero()+`<div class="sub"><div class="tabs">${choices.map(k=>`<button data-tab="${k}" class="${k===tab?'active':''}">${k==='Sources'?'Sports news':k}</button>`).join('')}</div><span class="check">${icon('shield',16)}${state.forecast.verified?'Math checks passed':'No forecast'} · Research only</span></div>`+render[['Forecasts','Conditions','Scorecard','Timeline','Intelligence','Engines','Sources'].indexOf(tab)]()
}
function btn(s,attrs,cl=''){return `<button ${attrs} class="${cl}">${esc(s)}</button>`}
const rowName=x=>esc(x.name)+'<small>'+esc([x.competition,x.format,x.status].filter(Boolean).join(' · '))+'</small>'
function menu(items){return items.map(x=>`<button class="item" data-match="${esc(x.id)}"><div>${rowName(x)}</div>${icon('arrow')}</button>`).join('')}
function matches(){
 let f=listing.facets
 const pick=(k,label)=>`<select aria-label="${label}" name="${k}"><option value="">${label}</option>${f[k].map(v=>`<option value="${esc(v)}" ${filter[k]===v?'selected':''}>${esc(k==='gender'?divName(v):v)}</option>`).join('')}</select>`
 let rows=listing.items.map(x=>`<button class="match" data-card="${esc(x.id)}"><div class="row"><span>${date(x.date)}</span>${chip(x.format+' · '+divName(x.gender))}</div><small>${esc(x.competition)}</small><b>${esc(x.team1)} <em>vs</em> ${esc(x.team2)}</b><span>${esc(x.venue)}</span><div class="row"><span>${esc(x.result===x.team1||x.result===x.team2?x.result+' won':x.result)}</span>${icon('arrow')}</div></button>`).join('')
 let local=state.matches.filter(m=>scope==='Live'?['Live','Conflict'].includes(m.status):!['Live','Conflict'].includes(m.status))
 let content=scope==='Upcoming'?upcomingView():menu(local)||empty('No connected live matches. Two matching source snapshots are required.')
 const pager=`<div class="row pager"><span>${fmt(listing.total)} results · Page ${page+1} of ${Math.max(1,Math.ceil(listing.total/24))}</span><div>${page?btn('Previous','data-step="-1"'):''}${listing.total>(page+1)*24?btn('Next','data-step="1"'):''}</div></div>`
 return title('Worldwide matches',chip(fmt(f.games)+' archived'))+`<div class="tabs sectiontabs">${['Archive','Open replays','Live','Upcoming'].map(x=>btn(x,'data-scope="'+x+'"',x===scope?'active':'')).join('')}${adminSite&&state.owner?btn('Sportmonks Major','data-page="Major"'):''}</div>`+
 (scope==='Archive'?`<form id="filters"><input name="term" value="${esc(filter.term)}" placeholder="Team, ground, year or ID" maxlength="80" aria-label="Search matches">${pick('country','All countries')}${pick('competition','All competitions')}${pick('format','All formats')}${pick('gender','All divisions')}${pick('scope','All levels')}<button class="primary">Search</button></form><div class="row"><label><input type="checkbox" id="ready" ${filter.ready==='yes'?'checked':''}> Recent replay candidates</label>${btn('Reset filters','data-do="reset"')}</div>${pager}<div class="grid">${rows||empty('No matches found.')}</div>${pager}${note('Completed archive through '+date(f.latest)+'. Ground countries are inferred. Recent candidates use regular playing conditions from 2024 onwards. Replay selection is retrospective.')}`:content)
}
let browse={directory:'Results',term:'',page:0},directoryData,profileData,calendar,calendarPage=0,audited
function pagination(key,p,total,size){
 let pages=Math.max(1,Math.ceil(total/size))
 return '<div class="row pager"><span>'+fmt(total)+' records · '+(p+1)+' / '+pages+'</span><div class="actions">'+(p?btn('Previous','data-'+key+'="'+(p-1)+'"'):'')+(p+1<pages?btn('Next','data-'+key+'="'+(p+1)+'"'):'')+'</div></div>'
}
function directoryView(){
 let {items,counts,total,page}=directoryData
 const k=browse.directory,matchRows=k==='Results',reference=matchRows||k==='Seasons'
 const label=matchRows?'Match summaries':k
 let cards=items.map(x=>{
   if(reference){
    let left=matchRows?x.team1:x.winner,right=matchRows?x.team2:x.runner
    return '<article class="archiveRef"><div class="row wrap">'+chip(x.format+' · '+divName(x.gender))+'<span>'+esc(matchRows?date(x.day):x.season)+'</span></div><h4>'+esc(x.competition)+'</h4>'+
     '<div class="row"><b>'+esc(left)+'</b><strong>'+esc(matchRows?x.score1:'Champion')+'</strong></div><div class="row"><b>'+esc(right)+'</b><strong>'+esc(matchRows?x.score2:'Runner-up')+'</strong></div>'+
     (matchRows?note((x.result===left||x.result===right?x.result+' won':x.result)+(x.venue?' · '+x.venue:'')):'')+
     '<a rel="noopener noreferrer" target="_blank" href="'+esc(x.source.startsWith("https://en.wikipedia.org/wiki/")?x.source:"#")+'">Source & contributors ↗</a></article>'
   }
   return '<button class="match" data-entity="'+esc(x.pid||x.vid)+'">'+chip(fmt(x.games)+' matches')+'<h4>'+esc(x.name)+'</h4><span>'+esc(x.country||x.pid)+'</span><div class="row"><small>'+esc(x.first.slice(0,4))+'–'+esc(x.last.slice(0,4))+'</small>'+icon('arrow')+'</div></button>'
 }).join('')
 let intro=reference?'Reference archive · Scores by team or season placements only. Excluded from the delivery models. Listed dates can be scheduled end dates. Ties describe regulation play. Revised targets may determine the winner.':
    'Select a record for the full-history breakdown and latest matches. These totals are for browsing and never feed an earlier replay.'
 return title('Cricket directory',chip('Historical records'))+'<div class="tabs sectiontabs">'+Object.entries(counts).map(([kind,n])=>btn(kind+' · '+fmt(n),'data-collection="'+kind+'"',kind===k?'active':'')).join('')+'</div>'+
 '<article><div class="row wrap"><h3>'+esc(label)+'</h3><form id="directory"><input name="term" maxlength="80" value="'+esc(browse.term)+'" placeholder="'+(reference?'Ranji, Vijay Hazare, T10…':'Name or identifier')+'" aria-label="Search directory"><button class="primary">Search</button></form></div>'+note(intro)+'</article>'+
 pagination('browse',page,total,25)+'<div class="grid">'+(cards||empty('No matching records in this collection.'))+'</div>'+
 (reference?note('Selected facts adapted from English Wikipedia by its contributors under CC BY-SA 4.0. Records may be incomplete. Use the source links for revisions.')+'<a href="https://creativecommons.org/licenses/by-sa/4.0/" rel="noopener noreferrer" target="_blank">Licence ↗</a>':'')
}
function profileView(){
 const {profile:r,stats, recent}=profileData
 let person=!!r.pid
 let body=person?table(['Format','Division','Matches','Runs','Strike rate','Dismissals','Boundaries','Wickets','Econ / 6','Dot rate'],stats.map(q=>[q.format,divName(q.gender),q.games,q.runs,q.faced?num(q.runs*100/q.faced):'—',q.dismissals,q.boundaries,q.wickets,q.bowled?num(q.conceded*6/q.bowled,2):'—',q.bowled?pct(q.dots/q.bowled):'—'])):
 table(['Format','Division','Matches','Mean first','Low','High','Chases won','Toss winner won'],stats.map(q=>[q.format,divName(q.gender),q.games,q.mean,q.lo,q.hi,q.chases,q.tossWins+'/'+q.decisive]))
 return title(r.name,btn('Back to directory','data-page="Directory"'))+
 panel(person?'Player history':'Venue history',note((person?r.pid+' · '+r.aliases:r.country)+' · '+date(r.first)+' to '+date(r.last))+
 (r.coords?'<a target="_blank" rel="noreferrer noopener" href="'+esc(r.coords.source)+'">Candidate location · '+esc(r.coords.lat)+', '+esc(r.coords.lon)+' ↗</a>':'')+body+
 note(person?'Matched by Cricsheet registry ID. Totals describe the available archive, which may omit appearances.':'The ground comparison uses regulation limited-overs matches only. All available formats appear below. Coordinates require review before forecast requests.'),'pin',chip(fmt(r.games)+' records'))+
 panel('Latest matches',recent.map(x=>'<button class="item" data-card="'+esc(x.id)+'"><div>'+esc(x.team1+' vs '+x.team2)+'<small>'+esc([date(x.date),x.format,x.competition,person?x.r+' runs · '+x.wkts+' wickets':x.result].join(' · '))+'</small></div>'+icon('arrow')+'</button>').join(''))
}
function upcomingView(){
 return calendar?.items.length?pagination('calendar',calendar.page,calendar.total,20)+calendar.items.map(m=>panel(m.name,note(when(m.start)+' · '+m.competition+' · '+m.venue)+note(m.source+(m.synced_at?' · retrieved '+when(m.synced_at):''))+(m.pre?.status==='Enabled'?oddsRow(m.pre):note('No eligible pre-match probability.')),'clock',chip('Scheduled'))).join(''):empty('No authorized fixture schedule is active.')
}
function auditedRows(){
 return panel('Settled horizon checks',(audited?audited.length?table(['Origin','Group','Horizon','Events','Games','Metric','Loss','Coverage'],audited.map(a=>[a.origin,a.format+' · '+divName(a.gender),a.horizon,a.n,a.games,a.metric,num(a.loss,5),pct(a.coverage)])):empty('No qualifying settled horizons. Check the ledger in Admin.'):note('Reads the sealed ledger only on request. Partial innings contribute only when the relevant outcome is observable.'))+btn('Verify and score','data-do="audit"'),'shield')
}
function completed(){
 let {game:g,number:n,balls,unit:u,info,study:points}=card
 return title('Match scorecard',btn('Back to matches','data-page="Matches"'))+panel(g.team1+' vs '+g.team2,note([g.competition,g.format,divName(g.gender),g.venue,date(g.date)].join(' · '))+
 table(['Innings','Batting','Score',u===5?'Sets':'Overs'],g.innings.map(([name,r,w,l,s,d,f],i)=>[s?'Super over':i+1,name,f?'Forfeited':r+'/'+w+(d?' dec.':''),f?'—':overs(l,u)]))+
 note('Result · '+g.result+(card.outcome.method?' · '+card.outcome.method:'')+(info.toss.winner?' · '+info.toss.winner+' chose to '+info.toss.decision:''))+
 '<div class="actions wrap">'+g.innings.map((a,i)=>btn('Innings '+(i+1),'data-inn="'+(i+1)+'"',i+1===n?'on':'')).join('')+(!g.reason&&state.owner?btn('Open replay','data-do="replay"','primary'):'')+'</div>'+note(g.reason?'Archive only · '+g.reason:g.date<'2024'?'Replay available. The delivery model needs a later date.':'The archived result is visible here. Replays do not count as prospective evidence.')+study(points),'ball')+matchReview(card.pre)+longStudy(card.longform)+scorecard(balls,u)+(card.penalty?note('Penalty runs · '+(card.penalty.pre||0)+' before the innings and '+(card.penalty.post||0)+' after the final delivery.'):'' )+timeline(balls,u,card.penalty)
}
function coverageView(){
 let f=coverage.facets
 return title('Coverage matrix',chip('Cricsheet · '+date(f.latest)))+`<div class="metrics">${stat('Archived matches',fmt(f.games))}${stat('Delivery records',fmt(f.attempts))}${stat('Venue keys',f.venues)}${stat('Regular replays',fmt(f.candidates))}</div>
 <article><div class="row wrap"><h3>Competition history</h3><input id="find" placeholder="Filter event, code or format" aria-label="Filter coverage"></div>${note('Live access requires two authorized feeds. Player counts are player-match records. Standard replay eligibility is separate from fitted model coverage. The archive includes tours and renamed events.')}<div id="matrix"></div></article>`
}
function matrix(s){
 let rows=coverage.items.filter(x=>[x.competition,x.code,x.format,divName(x.gender)].join(' ').toLowerCase().includes(s.toLowerCase()))
 $('#matrix').innerHTML=note(fmt(coverage.total??rows.length)+' groups · Page '+((coverage.page||0)+1))+(coverage.page?'<button data-cpage="'+(coverage.page-1)+'">Previous</button>':'')+((coverage.page+1)*60<coverage.total?'<button data-cpage="'+(coverage.page+1)+'">Next page</button>':'')+table(['Event','Code','Division','Format','Years','Games','Balls*','Players','Grounds','Replays','Status'],rows.slice(0,150).map(x=>[x.competition,x.code,divName(x.gender),x.format,x.first.slice(0,4)+'–'+x.last.slice(0,4),x.matches,fmt(x.attempts),fmt(x.player_records),x.venue_ids,x.replay_candidates,x.readiness]))+note('* Includes wides and no-balls. Search to narrow the list. The full archive is searchable in the Windows app.')
}
function accuracy(){
 let s=report.science,o=s.overall
 return title('Historical accuracy',chip('Research only'))+
 '<div class="metrics">'+stat('Opening estimates',fmt(o.n))+stat('Mean absolute error',num(o.mae,2)+' runs')+stat('Baseline error',num(o.baseline,2)+' runs')+stat('80% target coverage',pct(o.coverage,2))+'</div>'+
 panel('Opening total · walk-forward tests',note('First innings from '+date(s.testStart)+'. Rolling histories use prior settled matches. The pooled score mixes formats. Review each group and interval width before interpreting it.')+
 table(['Format','Group','Matches','MAE','Baseline','Coverage','Width','Milestone','Brier','Log loss'],s.groups.map(x=>[x.format,divName(x.gender),fmt(x.n),num(x.mae,2),num(x.baseline,2),pct(x.coverage),num(x.width),x.threshold,num(x.brier,4),num(x.logloss,4)]))+
 note('Brier score and log loss measure the probability of reaching the listed milestone. Lower is better. Width is in runs.'),'bars')+
 (report.wickets?.length?panel('Selected wicket methods · 2026 review',table(['Group','Method','Attempts','Brier','Best simple Brier'],report.wickets.map(([k,m,n,a,b])=>[k,m,fmt(n),num(a,6),num(b,6)]))+note('Decisions used 2024 and 2025. The subsequent 2026 review could block a selection. No prospective accuracy claim.'),'shield'):'')+
 (report.outlook?.length?panel('Five-engine estimates · future research',table(['Group','Passed out of 8','Withheld'],report.outlook)+note('Eligibility is checked again for every match position. A chase estimate requires an announced target.'),'wave'):'')+
 panel('Next-ball wicket · independent date holdout',table(['Partition','Attempts','Blend Brier','Pooled Brier','Blend log loss','Pooled log loss'],Object.entries(report.engines.partitions).map(([k,v])=>[k,fmt(v.test_events),num(v.scores.ensemble.brier,6),num(v.scores.pooled.brier,6),num(v.scores.ensemble.logloss,5),num(v.scores.pooled.logloss,5)]))+note('These scores apply only to wickets. In a separate 722-match simulation test, the middle 80% of paths covered 49.86% of actual totals. Exploratory widening reached 73.55%. See MODEL.md for limitations.'),'wave')+
 panel('Original IPL result · independently reproduced',table(['Model','Matches','MAE','Interval coverage'],[['Original simulation',s.legacy.n,num(s.legacy.mae,2),pct(s.legacy.coverage,2)],['Opening model',s.ipl.n,num(s.ipl.mae,2),pct(s.ipl.coverage,2)],['Rolling baseline',s.ipl.n,num(s.ipl.baseline,2),'—']])+note('The old model issued the same opening estimate on every match. The rolling baseline beat both models on error. These are retrospective experiments.'))+
 (typeof auditedRows==='function'?auditedRows():'')+panel('Local prediction audit',table(['Mode','Settled','Matches','Wicket Brier','Log loss','Run Brier','Drift'],report.ledger.modes.map(x=>[x.mode,x.n,x.matches,num(x.brier,5),num(x.logloss,5),num(x.run_brier,5),x.drift]))+note(report.ledger.pending+' pending · '+report.ledger.excluded+' excluded. Alert threshold is a 0.02 Brier increase between two 100-event windows. Local receipt times cannot verify arrival before play.'))
}
function simulator(){
 let [balance,entries]=state.lab,finished=entries.filter(x=>x.pnl!=null),p=state.forecast.probs,
 enabled=state.canEnter&&p&&['Synthetic','Replay'].includes(state.status)&&!entries.some(x=>x.id===state.id&&x.pos===state.pos)
 return title('Research simulator',btn('Export JSON','data-do="export"'))+'<div class="metrics">'+stat('Virtual credits',balance)+stat('Settled',finished.length)+stat('Net change',num(sum(finished,x=>x.pnl),2))+stat('Pending',entries.length-finished.length)+'</div>'+
 panel(state.meta.name,note('Virtual credits only. The reciprocal probability sets the hypothetical return. Small samples, rare outcomes and uncertain probabilities can distort results. No cash value.')+
 (enabled?`<form id="entry"><select name="event" aria-label="Outcome">${['0','1','2','3','4','6','wicket','extras'].map(k=>`<option value="${k}">${isNaN(+k)?k:k+' runs'} · ${pct(p[k])}</option>`).join('')}</select><input type="number" name="stake" min="1" max="${Math.min(100,Math.floor(balance))}" required value="10" aria-label="Virtual credits"><button class="primary">Record scenario</button></form>`:note('No entry available at this position.'))+controls(),'replay')+
 panel('Virtual ledger',table(['Replay','Attempt','Outcome','Credits','Multiplier','Net'],entries.slice().reverse().map(x=>[x.id,x.pos+1,x.event,x.stake,x.price,x.pnl??'Pending'])))
}
function admin(){
 let s=state,h=s.health,a=s.settings
 return title('Administration','<div class="actions wrap">'+chip('Owner access')+'<button class="primary" data-page="Activation">Live API setup</button><button data-page="Major">Sportmonks Major</button><button data-page="EngineHealth">AI Engine Health</button><button data-page="NewsWeather">News &amp; Weather Setup</button><button data-page="Laboratory">Live validation lab</button></div>')+
 panel('Owner password','<div class="actions wrap"><button data-do="passwordChange">Change password</button><button data-do="passwordReset">Set or reset password</button></div>'+note('Change with your current password. For first use or recovery, run Owner password.cmd on this PC.'),'shield')+
 note('Sportmonks Major · Owner-reported trial ends 2026-12-30. Review the €29/month plan before expiry. Automatic renewal is unconfirmed. Pausing requests here does not cancel a subscription.')+
 '<div class="metrics">'+Object.entries(h.resources).map(([k,v])=>stat(k,v)).join('')+stat('Database',num(s.size/1048576,2)+' MiB')+'</div><div class="pair">'+
 panel('Viewer access','<form id="viewer"><input name="name" required pattern="[A-Za-z0-9_\\-]{2,25}" placeholder="Viewer name"><button>Add viewer</button></form>'+s.access.map(r=>'<form class="accessrow" data-person="'+esc(r.name)+'"><b>'+esc(r.name)+(r.expired?' · expired':'')+'</b><select name="tier" aria-label="Membership">'+['Standard','Research','Suspended'].map(t=>'<option '+(r.tier===t?'selected':'')+'>'+t+'</option>').join('')+'</select><input aria-label="Active through UTC" type="date" name="until" value="'+esc(r.until)+'"><button>Save</button><button type="button" data-rotate="'+esc(r.name)+'">New key</button><button type="button" data-revoke="'+esc(r.name)+'">Revoke</button></form>').join('')+note('Standard includes match forecasts, scorecards and timelines. Research adds analysis and the optional simulator. The date is the last active UTC day. Blank leaves access open. Saving signs the viewer out.'),'user')+
 panel('Backups and integrity','<div class="actions">'+btn('Back up database','data-do="backup"')+btn('Check chain','data-do="verify"')+'</div>'+note('Restore offline with Restore.cmd. Save this digest separately after verification.')+(s.backupProof?'<code id="proof">'+esc(s.backupProof.name)+' · SHA-256 '+esc(s.backupProof.sha256)+'</code>':'')+(s.chain?'<code>'+s.chain.n+' records · '+esc(s.chain.head)+'</code>'+(s.chain.conditions?'<code>Condition journal · '+s.chain.conditions.n+' · '+esc(s.chain.conditions.head)+'</code>':''):''),'shield')+
 panel('Access and budgets',`<form id="settings" class="vertical"><label>Monthly price in cents · billing disabled<input type="number" min="0" max="10000000" name="monthly_cents" value="${a.monthly_cents}"></label><label>Shared scheduled feeds · zero pauses, positive uses configured policy. Sportmonks Major has separate approval.<input type="number" min="0" max="10000000" name="daily_requests" value="${a.daily_requests}"></label><label><input type="checkbox" name="viewer_simulator" ${a.viewer_simulator?'checked':''}> Allow viewer simulations</label><button>Save settings</button></form>`)+
 panel('Ingestion monitor',note('Last inbox scan · '+(h.checked?when(h.checked):'Starting'))+table(['Source','Status'],Object.entries(h.feeds||{}))+note('External usage depends on approved contracts. Local inference incurs no API charges. See FEEDS.md and COSTS.md.')+note('Delivery model · '+s.model),'wave')+'</div>'+
 panel('Source reliability · last 168 hours',(h.sourceStats?.length?table(['Source','Attempts','Accepted','Disputed','Stale','Mean ms','p95 ms','Mean age s'],h.sourceStats)+note('Pair acceptance requires matching snapshots. Durations include local checks. Age uses supplier timestamps. The second source is queried only if the first succeeds.'):empty('No authorized polling observations yet.')),'clock')+
 panel('Condition study',note((s.conditionTraining?.status||'Waiting')+' · '+(s.conditionTraining?.reason||'No verified condition effects on official forecasts.'))+stat('Eligible examples',s.conditionTraining?.eligible_rows??0)+stat('Shadow targets',s.conditionTraining?.active_targets??0)+note('To roll back an experimental artifact, stop the worker and follow CONDITIONS_READINESS.md. Official estimates stay separate.'),'shield')+
 panel('Data and models',note('See the monthly cap in Live validation lab · Provider activation requires owner approval')+table(['Service','Last result'],[['Archive',(h.maintenance?.archive?.status||'Waiting')+(h.maintenance?.archive?.stamp?' · '+when(h.maintenance.archive.stamp):'')],['Training',(h.maintenance?.training?.status||'Waiting')+(h.maintenance?.training?.stamp?' · '+when(h.maintenance.training.stamp):'')],['Live providers',h.providers?.status||'No verified pair'],['Fixture discovery',h.discovery?.status||'Off'],['Weather',h.weather?.status||'No eligible venue'],['Reviewed reports',h.bulletins?.saved??'Waiting']]))+
 panel('Research worker',note('UTC requests today · '+s.usage.calls+' · Estimated USD '+num(s.usage.estimated_usd,4)+' · Local source definitions '+s.usage.configured)+note('Latest check · '+(h.research_checked?when(h.research_checked):'Starting')+' · '+(h.research?.status||((h.research?.errors?.length??0)+' issues')))+table(['Module','Observation for selected match'],s.modules))+
 panel('Prediction log',table(['Innings','Attempt','Saved','Model'],s.predictionLog.map(([k,i,t,m])=>[k,i+1,when(t),m])))+panel('Audit trail',table(['Time','User','Action','Detail'],s.audit.map(([t,...v])=>[when(t),...v])))
}
function render(){
 if(!state)return login()
 nav()
 let content={'Match centre':centre,Matches:matches,Scorecard:completed,Directory:directoryView,Profile:profileView,Accuracy:accuracy,Coverage:coverageView,Simulator:simulator,Admin:admin}
 root.innerHTML=content[view]()
 if(adminSite&&view==='Admin'){
  const blocks=[...root.querySelectorAll('article')]
  const kind=destination==='Accounts'?'Accounts':destination==='Operations'?'Operations':'Admin'
  root.querySelector('h1').textContent=destinations[kind][1]
  const accounts=['Owner password','Viewer access','Access and budgets']
  if(kind!=='Admin'){
    for(const b of blocks){
      const name=b.querySelector('h3')?.textContent.trim()
      if((kind==='Accounts')!==accounts.includes(name))b.remove()
    }
  }
 }
 if(view==='Coverage')matrix('')
}
async function go(name,initial=false){
 if(!adminSite&&name!=='Matches'&&Object.hasOwn(destinations,name))throw Error('Open the owner dashboard separately.')
 if(adminSite&&!initial&&name==='Home'){location.assign('/__customer__');return}
 if(adminSite&&!initial&&Object.hasOwn(destinations,name)&&name!==destination){
  location.assign('/admin'+destinations[name][0]);return
 }
 active40?.dispose?.();active40=null
 if(modal.open)modal.close()
 const tools40={root,esc,note,chip,panel,stat,title,table,guard,login,icon,empty,pct,num,when,fmt,passwordFields,show,modal,toast,ownerEditing}
 if(adminSite&&primary40.includes(name)){
   view=name;nav()
   const send41=path=>async q=>{
     const r=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-Crease-Client':'web'},cache:'no-store',redirect:'error',body:JSON.stringify(q)})
     if(r.status===401){login();throw Error('Please sign in again')}
     const z=await r.json()
     if(!r.ok||z.error)throw Error(z.error||'Request declined')
     return z
   }
   if(name==='Assistant'){
     await (await import('/assistant41.js')).mount(root,send41('assistant'))
     if(view!==name)return
     const panel=document.createElement('section')
     panel.id='providers43'
     root.append(panel)
     try {await (await import('/providers43.js')).mount(panel,send41('providers43'))}
     catch {panel.textContent='Provider configuration is temporarily unavailable.'}
     return
   }
   const desk=await import('/desk40.js')
   active40=await desk.open(name,tools40)
   if(name==='EngineHealth' && view===name && root.querySelector('.desk40')){
     const el=document.createElement('section')
     el.id='arena42'
     root.querySelector('.desk40').firstElementChild.after(el)
     try {await (await import('/arena42.js')).mount(el,send41('arena'))}
     catch {el.textContent='AI Performance Arena is temporarily unavailable.'}
     if(view!==name)return
   }
   if(name==='Security'){
     const slot=root.querySelector('#securitySlot50')||root.querySelector('.desk40')
     if(view!==name||!slot)return
     const box=document.createElement('article')
     box.id='security41'
     slot.prepend(box)
     try {await (await import('/shield41.js')).mount(box,send41('shield41'))}
     catch {box.textContent='Could not load security controls. Refresh Settings to retry.'}
   }
   const target=$('#legacy40')
   if(target){
    target.closest('details').addEventListener('toggle',async function(){
      if(!this.open||target.childNodes.length)return
      target.innerHTML=empty('Loading details…')
      try{
        if(name==='Training'||name==='EngineHealth'){
          const mod=await import(name==='Training'?'/training28.js':'/engine-health.js')
          const screen=await (name==='Training'?mod.openTraining:mod.openHealth)(tools40)
          screen(target)
        }else{
          await act({panel:'Admin'})
          target.innerHTML=admin()
          if(name==='Operations')for(const block of target.querySelectorAll('article')){
            if(['Owner password','Viewer access','Access and budgets'].includes(block.querySelector('h3')?.textContent.trim()))block.remove()
          }
        }
      }catch{target.innerHTML=note('Details unavailable. Refresh to retry.')}
    })
   }
   if(name==='Operations'&&location.hash==='#backups'&&target){
     target.closest('details').open=true
     target.closest('details').scrollIntoView({block:'start'})
   }
   return
 }
 if(!adminSite&&(state.owner||state.beta)&&sections40.includes(name)){
   view=name;nav();window.scrollTo(0,0)
   const deep=initial&&location.pathname.startsWith('/match/')
   const competition=initial&&location.pathname.startsWith('/competition/')?document.body.dataset.name:undefined
   track40(deep?'Match':competition?'Competition':name)
   root.innerHTML=empty('Loading…')
   try{
     if(['My Account','Premium'].includes(name)){
       const mod=await import('/beta23.js')
       return await mod.account40(name,tools40,state)
     }
     const mod=await import('/major-ui.js')
     active40=await mod.openBeta({...tools40,section:name,owner:!!state.owner,live:state.owner||!!state.live,
       fixture:deep?Number(location.pathname.split('/')[2]):0,competition,go:n=>guard(()=>go(n))})
     if(state?.ads&&!state.premium&&state.ads[name.toLowerCase()]){
       root.insertAdjacentHTML('beforeend','<aside class="sponsor40">Advertisement · <a rel="sponsored noreferrer noopener" target="_blank" href="'+esc(state.ads.url)+'">'+esc(state.ads.text)+'</a></aside>')
     }
   }catch{
    if(state)root.innerHTML=title(name)+note('This page is temporarily unavailable.')+btn('Try again','data-page="'+name+'"')
   }
   return
 }
 if(adminSite&&['Accounts','Operations'].includes(name))name='Admin'
 if(adminSite&&name==='Budget')name='Laboratory'
 if(adminSite&&['Users','Security','Pitch'].includes(name)){
    view=name
    const mod=await import('/beta23.js')
    return mod.owner(name,{root,esc,panel,table,note,title,when,passwordFields})
 }
 if(name==='Records'){
   if(!state?.owner||!adminSite)throw Error('Owner access required')
   view='Records';nav()
   const mod=await import('/forecast17.js')
   await mod.replays(root,{esc,note,chip,panel,stat,title,table,guard,login,icon,empty,pct,num,admin:true})
   return
 }

 if(modal.open)modal.close()
 $('#notice').hidden=true
 if(name==='Home'||name==='Reviews'){
  view=name;nav()
  root.innerHTML=empty('Opening '+(name==='Home'?'match centre':'historical replays')+'…')
  const common={esc,note,chip,panel,stat,title,table,guard,login,icon,empty,pct,num}
  try{
   if(state.beta){
    const mod=await import('/major-ui.js')
    await mod.openBeta({...common,root,live:state.live})
   }else if(!state.owner){
    if(name==='Reviews')return go('Match centre')
    root.innerHTML=title('Match centre')+panel('Live · Upcoming · Results',note('The current Sportmonks licence is set up for private owner research. Sign in as owner for fixtures. Your archive remains available.')+btn('Browse archive','data-page="Matches"'))
   }else if(name==='Home'){
    const mod=await import('/major-ui.js')
    const screen=await mod.openMajor({...common,home:true})
    screen(root)
   }else{
    const mod=await import('/forecast17.js')
    await mod.replays(root,common)
   }
   window.scrollTo(0,0)
  }catch(e){if(state)root.innerHTML=title('Match centre')+note(e.message)+btn('Try again','data-page="'+name+'"');throw e}
  return
 }
 if(name==='Updates'){
  if(!state?.owner)throw Error('Owner access required')
  const mod=await import('/training28.js')
  view=name;nav();await mod.updates31(root,{esc,note,chip,panel,stat,title,login,when,fmt});window.scrollTo(0,0);return
 }
 if(name==='Players'){
  if(!state?.owner)throw Error('Owner access required')
  const mod=await import('/training28.js')
  view=name;nav();mod.openPlayers({esc,note,panel,table,when},root);window.scrollTo(0,0);return
 }
 if(name==='Training'){
  if(!state?.owner)throw Error('Owner access required')
  const mod=await import('/training28.js')
  const screen=await mod.openTraining({esc,note,chip,panel,stat,title,table,guard,login,when,num,fmt,pct})
  view=name;nav();screen(root);window.scrollTo(0,0);return
 }
 if(name==='EngineHealth'){
  if(!state?.owner)throw Error('Owner access required')
  const mod=await import('/engine-health.js')
  const screen=await mod.openHealth({esc,note,chip,panel,stat,title,table,guard,login})
  view=name;nav();screen(root);window.scrollTo(0,0);return
 }
 if(name==='Major'){
  if(!state?.owner)throw Error('Owner access required')
  const mod=await import('/major-ui.js')
  const screen=await mod.openMajor({esc,note,chip,panel,stat,title,table,guard,login,icon,empty,pct,num,simple:true})
  view=name;nav();screen(root);window.scrollTo(0,0);return
 }
 if(name==='NewsWeather'){
  if(!state?.owner)throw Error('Owner access required')
  const mod=await import('/news-weather.js')
  const screen=await mod.openWeather({esc,note,chip,panel,stat,title,table,guard,toast,login})
  view=name;nav();screen(root);window.scrollTo(0,0);return
 }
 if(name==='Laboratory'){
  if(!state?.owner)throw Error('Owner access required')
  const mod=await import('/laboratory.js')
  const screen=await mod.openLab({esc,note,chip,panel,stat,title,table,guard,toast,login})
  view=name;nav();screen(root);window.scrollTo(0,0);return
 }
 if(name==='Activation'){
  if(!state?.owner)throw Error('Owner access required')
  const setup=await import('/activation.js')
  const screen=await setup.openSetup({esc,note,chip,panel,stat,title,table,guard,toast,login})
  view=name;nav();screen(root);window.scrollTo(0,0);return
 }
 if(name==='Directory')directoryData=await api({op:'directory',...browse})
 if(name==='Matches'&&scope==='Upcoming')calendar=await api({op:'upcoming',page:calendarPage})
 if(name==='Matches'&&scope==='Archive'||name==='Matches'&&!listing)listing=await api({op:'search',...filter,page})
 if(name==='Coverage')coverage=await api({op:'coverage',page:0})
 if(name==='Match centre'&&state.panel!==tab)await act({panel:tab})
 if(name==='Accuracy')report=await api({op:'research'})
 if(['Admin','Simulator','Matches'].includes(name))await act({panel:name})
 view=name;render();window.scrollTo(0,0)
}
async function lookup(n=0){
 filter=Object.fromEntries(new FormData($('#filters')))
 filter.ready=$('#ready').checked?'yes':'no';page=n;await go('Matches')
}
setInterval(async()=>{
 if(adminSite||!state?.beta||ownerEditing())return
 try{const x=await api({op:'home'});if(ownerEditing())return;if(x.live!==state?.live||x.premium!==state?.premium)location.reload();else Object.assign(state,x)}
 catch{if(state?.beta)login()}
},30000)
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()})
window.addEventListener('pagehide',()=>{if(adminSite||state?.beta){active40?.dispose?.();root.replaceChildren();clearAdmin();modal.replaceChildren()}})
document.addEventListener('click',e=>guard(async()=>{
 let b=e.target.closest('button')
 if(b?.dataset.do==='retryOpen')return location.reload()
 if(!state&&b?.dataset.auth)return login(b.dataset.auth)
 if(!b||b.type==='submit'&&b.form||!state||b.closest('#activate,#labOwner,#nwOwner,#majorOwner,#healthOwner')&&!b.dataset.page)return
 let d=b.dataset,k=d.do
 if(d.collection){browse={directory:d.collection,term:'',page:0};return go('Directory')}
 if(d.entity){profileData=await api({op:'profile',directory:browse.directory,entity:d.entity});return go('Profile')}
 if(d.browse!==undefined){browse.page=Number(d.browse);return go('Directory')}
 if(d.calendar!==undefined){calendarPage=Number(d.calendar);return go('Matches')}
 if(d.page)return go(b.classList.contains('brand')?'Home':d.page)
 if(d.tab){await act({panel:d.tab});tab=d.tab;render();return}
 if(d.cpage!==undefined)return loadCoverage(+d.cpage)
 if(d.match){await act({id:d.match,panel:'Forecasts'});tab='Forecasts';return go('Match centre')}
 if(d.scope){scope=d.scope;return go('Matches')}
 if(d.step){page+=Number(d.step);return go('Matches')}
 if(d.card||d.inn){card=await api({op:'card',game:d.card||card.game.id,number:Number(d.inn||1)});return go('Scorecard')}
 if(d.rotate){if(!confirm('Replace the key and sign out this viewer?'))return;await act({op:'rotate',name:d.rotate});render();return}
 if(d.revoke){await act({op:'revoke',name:d.revoke});toast('Viewer revoked');render();return}
 switch(k){
 case 'audit':audited=(await api({op:'audit'})).metrics;render();return
 case 'replay':await act({op:'open',panel:'Forecasts',game:card.game.id,number:card.number});tab='Forecasts';return go('Match centre')
 case 'reset':filter={};page=0;return go('Matches')
 case 'switch':return show('Switch match',btn('Browse worldwide archive','data-page="Matches"','primary')+menu((await api({id:state.id,panel:'Switch'})).matches))
 case 'close':return modal.close()
 case 'account':if(!adminSite&&(state.beta||state.owner))return go('My Account');return show(state.account,note(state.owner?'Private owner session':'Viewer session')+btn('Sign out','data-do="logout"'))
 case 'passwordChange':case 'passwordReset':
   if(!adminSite||!state.owner||view!=='Admin')return
   return show(k==='passwordReset'?'Set or reset password':'Change password',passwordFields(k==='passwordReset'?'reset':'change'))
 case 'mode':return window.CG50?.open()
 case 'logout':await api({op:k});signoutChannel?.postMessage('end');modal.close();view='Match centre';tab='Forecasts';return login()
 case 'export':{
    let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify({mode:'Virtual research',balance:state.lab[0],entries:state.lab[1],note:'Retrospective outcomes. Probabilities are uncertain.'},null,2)],{type:'application/json'}));a.download='crease-scenarios.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);return}
 case 'next':await act({op:k,pos:state.pos});render();return
 case 'backup':case 'verify':{
   if(!adminSite||!state.owner)return
   // Operations embeds these controls. It has no legacy page renderer.
   const result=await api({op:k,id:state.id||'ipl24',pos:state.pos,panel:'Admin'})
   const digest=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s)
   const validChain=c=>Number.isSafeInteger(c?.n)&&c.n>=0&&digest(c.head)
   const missing='No valid receipt returned. Check the local backup folder or audit log before retrying.'
   if(!result?.owner)throw Error(missing)
   if(k==='backup'){
     const p=result.backupProof
     if(!/^\d+\.db$/.test(p?.name)||!digest(p.sha256))throw Error(missing)
     return show('Local database backup','<p>Saved under private/backups. This copy covers the application database only.</p><code id="proof">'+esc(p.name)+' · SHA-256 '+esc(p.sha256)+'</code>')
   }
   const c=result.chain
   if(!validChain(c)||(c.conditions!=null&&!validChain(c.conditions)))throw Error(missing)
   const line=(label,r)=>'<p>'+label+' · '+r.n+' records</p><code>'+esc(r.head)+'</code>'
   return show('Ledger verified',line('Prediction journal',c)+(c.conditions?line('Condition journal',c.conditions):''))
 }
 }
}))
document.addEventListener('submit',e=>{
 if(e.defaultPrevented||e.target.closest('#activate,#labOwner,#nwOwner,#majorOwner,#security41,[data-beta],.gateway35'))return
 e.preventDefault()
 if(e.target.id==='ownerPassword')return guard(()=>submitOwnerPassword(e.target))
 guard(async()=>{
 let q=Object.fromEntries(new FormData(e.target))
 if(e.target.dataset.person){await act({op:'access',name:e.target.dataset.person,tier:q.tier,until:q.until});render();return toast('Access saved')}
 switch(e.target.id){
 case 'login':accountKey=q.key.trim();return landing()
 case 'condition':{
   for(const k of Object.keys(q))if(!q[k])delete q[k]
   for(const k of ['observed','valid'])if(q[k])q[k]=new Date(q[k]).toISOString()
   const m=state.meta
   await act({op:'condition',...q,pos:state.pos,fixture:m.name,venue:m.venue,date:m.date,innings:m.target?'2':'1'})
   toast('Evidence recorded. Check the adjustment status.');break
 }
 case 'news':await act({op:'news',...q});toast('Report saved for future checks');break
 case 'directory':browse.term=q.term.trim();browse.page=0;return go('Directory')
 case 'filters':return lookup()
 case 'entry':await act({op:'entry',event:q.event,stake:Number(q.stake),pos:state.pos});toast('Virtual scenario recorded');break
 case 'viewer':await act({op:'add',name:q.name});break
 case 'settings':await act({op:'settings',monthly_cents:+q.monthly_cents,daily_requests:+q.daily_requests,viewer_simulator:Number(!!q.viewer_simulator)});toast('Settings saved');break
 }
 render()
 })
})
document.addEventListener('change',e=>{if(e.target.id==='ready'||e.target.matches('#filters select'))guard(lookup)})
let coverageTimer,serial=0
async function loadCoverage(page=0){
 const term=$('#find')?.value||'',n=++serial
 const data=await api({op:'coverage',term,page})
 if(n===serial&&view==='Coverage'&&term===$('#find')?.value){coverage=data;matrix('')}
}
document.addEventListener('input',e=>{
 if(['news','condition'].includes(e.target.form?.id))e.target.form.dataset.editing='yes'
 if(e.target.id==='find'){clearTimeout(coverageTimer);coverageTimer=setTimeout(()=>{if(view==='Coverage')loadCoverage().catch(e=>toast(e.message))},250)}
})
document.addEventListener('change',e=>{
 if(['news','condition'].includes(e.target.form?.id))e.target.form.dataset.editing='yes'
 if(e.target.name==='category'&&e.target.form?.id==='news'){
  const name=e.target.value
  $('#news [name=speaker]').required=['Expert','Former player','Commentator'].includes(name)
  $('#news [name=claim]').replaceChildren(...state.newsBoard.kinds[name].map(k=>new Option(k,k)))
  $('#news [name=side]').value=['Injury','Team','Form','Availability','XI','Strategy','Batting order'].includes(name)?'batting':'ground'
 }
})
setInterval(()=>{if(!modal.open&&!ownerEditing()&&state&&['Live','Conflict'].includes(state.status)&&view==='Match centre'&&!document.hidden&&!$('#conditionEntry[open]')&&(!$('#news')||!$('#news').dataset.editing))guard(async()=>{await act();render()})},5000)
modal.addEventListener('close',()=>{if(!modal.open&&modal.querySelector('#ownerPassword'))modal.replaceChildren()})
guard(async()=>{if(!accountKey&&openPasswordSetup)return login('reset');try{await landing()}catch(e){if(e.message!=='Please sign in again'){root.innerHTML=empty(e.message)+btn('Reload','data-do="retryOpen"');throw e}}})
function researchPanel(s){
 const r=s.newsIntel
 if(!r)return ''
 const t=s.newsTrial, active=t?.outputs
 const policy=note('Sports news and commentary are reviewed separately. Two independent, verified sources are required. Opinions remain distinct from factual claims.')
 let result=note(r.reason+' · '+Object.keys(r.features).length+' factual signals · '+Object.keys(r.opinions).length+' opinion signals · '+r.conflicts.length+' conflicts.')
 if(active)result+=table(['Research comparison','Wicket','Expected runs'],[['Control',pct(t.base.wicket),num(t.base.runs,3)],...Object.entries(active).map(([k,x])=>[k+(t.selected===k?' · selected':''),pct(x.wicket),num(x.runs,3)])])+note('Research only · issued '+condWhen(t.issued)+' · revision '+t.revision)
 const list=r.reports.slice(0,25).map(a=>'<section class="report"><div class="row wrap">'+chip(a.category)+chip(a.status)+chip(a.confidence+' confidence')+'</div><h4>'+esc(a.subject)+' · '+esc(a.claim)+'</h4><p>'+esc(a.summary)+'</p>'+note([a.mode,a.region,a.publisher,a.speaker].filter(Boolean).join(' · '))+note('Published '+condWhen(a.published)+' · received '+condWhen(a.received)+' · processed '+condWhen(a.processed))+evidenceAnchor({ref:a.link})+'</section>').join('')
 return panel('Match research',policy+result+(list?'<div class="bulletins">'+list+'</div>':note('No qualifying research records yet.')),'grid',chip('Review '+r.reports.length))
}
function engineCells(p,rows,label,value){
 const bands=p.supplement?.candidate_intervals||{},names=p.expanded.names
 let votes=[]
 for(const [k,r] of rows){
  if(r.status!=='Enabled'||r.candidates?.length!==5)continue
  for(const [i,v] of r.candidates.entries()){
   const b=bands[k]?.[i]
   votes.push([label(k),names[i],value(k,v),b?b[0]+'–'+b[1]:'—',pct(r.weights?.[i]),value(k,r.value)])
  }
 }
 const status=state.status==='Live'?'Matched score feeds · delivery time verified separately for scoring':'Recorded example · historical research'
 return panel('Individual predictions',note(status)+note('Weights are fitted shares before any prior mixture. The five candidates share information. Their agreement does not verify a score or a delivery time.')+(votes.length?table(['Target','Candidate','Prediction','80% range','Weight','Ensemble'],votes):note('No approved candidate set at this position.')),'bars')
}
