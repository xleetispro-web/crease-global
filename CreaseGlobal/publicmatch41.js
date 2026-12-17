const list=a=>Array.isArray(a)?a:[]
const stale=t=>!Number.isFinite(t)||Date.now()/1000-t>90||Date.now()/1000-t< -2
const league=r=>[r.league,r.format,{male:'Men',female:'Women'}[r.gender]].filter(Boolean).join(' · ')
// Separate customer projection. Opening a scorecard never spends a prediction credit.
const sections40={Home:'Match centre',Live:'Live matches',Upcoming:'Upcoming',Results:'Results'}
const field40='<svg class="mx-field" aria-hidden="true" viewBox="0 0 520 400" fill="none" stroke="currentColor"><g transform="rotate(26 260 200)"><ellipse cx="260" cy="200" rx="234" ry="190" stroke-width="22" opacity=".24"/><ellipse cx="260" cy="200" rx="215" ry="174" stroke-width="2"/><ellipse cx="260" cy="200" rx="194" ry="154" stroke-dasharray="3 5"/><rect x="163" y="64" width="194" height="272" rx="97" stroke-width="2" stroke-dasharray="8 6"/><path d="M232 121h56v158h-56zM220 136h80M220 264h80M244 124h32M244 276h32" stroke-width="3"/><path d="M260 263 85 206M260 263 269 47M260 263 408 95M260 263 328 340M260 263 180 298" opacity=".66"/><g fill="currentColor"><circle cx="85" cy="206" r="5"/><circle cx="269" cy="47" r="5"/><circle cx="408" cy="95" r="5"/><circle cx="328" cy="340" r="5"/><circle cx="180" cy="298" r="5"/><circle cx="260" cy="263" r="7"/></g></g></svg>'
const now40=()=>Date.now()/1000
const start40=n=>Number.isFinite(n)&&n>0?new Date(n*1000).toLocaleString('en-GB',{day:'numeric',month:'short',hour:'numeric',minute:'2-digit',hour12:true,timeZone:'Asia/Kolkata'})+' IST':'Start time pending'
const stamp40=n=>Number.isFinite(n)&&n>0?new Date(n*1000).toLocaleString('en-GB',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',second:'2-digit',timeZone:'Asia/Kolkata'})+' IST':'time unavailable'
const initials40=s=>String(s).split(/\s+/).filter(w=>w&&!['women','men','the','of','and'].includes(w.toLowerCase())).slice(0,3).map(w=>w[0]).join('').toUpperCase()||'·'
const delayed40=f=>f.status==='Live'&&(stale(f.received)||stale(f.stamp)||f.paused)
const state40=f=>delayed40(f)?'Delayed':f.status==='Completed'?'Result':f.interrupted?'Break in play':f.status==='Live'?'Live':f.status==='Upcoming'?'Upcoming':'Unavailable'
const label40=f=>'<span class="mx-tag '+(state40(f)==='Live'?'is-playing':delayed40(f)?'is-delay':'')+'">'+state40(f)+'</span>'
const format40=f=>[f.format,{male:'Men',female:'Women'}[f.gender]].filter(Boolean).join(' · ')
export function teams40(esc,f){
 const teams=list(f.teams).length===2?f.teams:String(f.title||'Teams pending').split(' vs ')
 return '<span class="mx-teams">'+teams.map((name,i)=>{
  const innings=list(f.periods).filter(x=>x.team===name)
  return '<span class="mx-team"><span class="mx-monogram mx-team'+i+'" aria-hidden="true">'+esc(initials40(name))+'</span><b>'+esc(name)+'</b>'+
   (innings.length?'<span class="mx-score">'+innings.map(v=>'<span>'+esc(v.runs)+'/'+esc(v.wickets)+' <small>('+esc(v.overs)+')</small></span>').join('')+'</span>':'')+'</span>'
 }).join('')+'</span>'+(!list(f.periods).length&&f.status!=='Upcoming'&&f.score?'<b>'+esc(f.score)+'</b>':'')
}
const rates40=(esc,f)=>{
 const x=f.equation||{}
 if(f.status!=='Live')return ''
 const rates=[x.target?'Target '+x.target:'',x.required!=null&&x.remaining!=null?'Need '+x.required+' from '+x.remaining:'',Number.isFinite(x.current_rate)?'CRR '+x.current_rate.toFixed(2):'',Number.isFinite(x.required_rate)?'RRR '+x.required_rate.toFixed(2):'',x.lead!=null?(x.lead<0?'Trail ':'Lead ')+Math.abs(x.lead):''].filter(Boolean)
 return rates.length?'<span class="mx-rates">'+esc(rates.join(' · '))+'</span>':''
}
const set40=f=>f.status==='Upcoming'?start40(f.start):f.result||(f.status==='Completed'?'Final score':'Received '+stamp40(f.received))
export function game40(ui,f,featured=false){
 const {esc}=ui
 return '<button type="button" class="mx-game '+(featured?'mx-feature':'')+'" data-open="'+esc(f.id)+'" data-kind="'+esc(f.status)+'">'+(featured?field40:'')+
  '<span class="mx-between">'+label40(f)+'<span>'+esc(format40(f))+'</span></span>'+
  '<span class="mx-competition">'+esc(f.league||'Competition pending')+'</span>'+teams40(esc,f)+rates40(esc,f)+
  '<span class="mx-result">'+esc(set40(f))+'</span>'+
  '<span class="mx-foot"><span>'+esc(f.venue||'Venue unconfirmed')+'</span><span class="mx-arrow" aria-hidden="true">↗</span></span></button>'
}
export async function openMatches(ui){
 const {root,esc}=ui
 const forecast=await import('/probability41.js')
 if(!root.isConnected||ui.current?.()===false)return {dispose(){}}
 let section=Object.hasOwn(sections40,ui.section)?ui.section:'Home'
 const home=()=>section==='Home'
 const filter=()=>section==='Results'?'Completed':home()?'Live':section
 let lastShown=0
 let fixture=Number(ui.fixture)||0,status=filter(),page=1,serial=0,timer,hide,pending,disposed=false
 let last='',busy=false,message='',returnY=0,deep=!!fixture
 const query=ui.competition?{league:String(ui.competition).slice(0,110)}:{}
 if(ui.competition&&home())section='Live'
 const button=(label,key,value,cls='mx-button')=>'<button type="button" data-'+key+'="'+esc(value)+'" class="'+cls+'">'+esc(label)+'</button>'
 const alert=s=>'<div class="mx-message" role="status">'+esc(s)+'</div>'
 const credit='Scores from Sportmonks · single source'
 const blank=(t,s)=>'<div class="mx-blank-card">'+forecast.glyph40('ball')+'<h3>'+esc(t)+'</h3><p>'+esc(s)+'</p></div>'
 root.innerHTML='<section id="betaCentre"><div data-content></div></section>'
 const box=root.firstElementChild,body=box.querySelector('[data-content]')
 let push=null,backoff=0
 function disconnect(){if(push){push.close();push=null}}
 const end=()=>{disconnect();disposed=true;clearTimeout(timer);clearTimeout(hide);pending?.abort();serial++;document.removeEventListener('visibilitychange',visible)}
 const back=()=>button('← '+sections40[section],'open',0,'mx-link')
 const restricted=()=>mast(sections40[section])+'<div class="mx-feature mx-access">'+field40+'<small>Match coverage</small><h2>Scores are currently unavailable</h2><p>Live scores, match schedules and forecasts will appear here when coverage is available. Your free matches stay untouched.</p>'+button('My Account','go','My Account')+'</div>'
 const mast=(title,side='')=>'<div class="mx-between mx-mast"><h1>'+esc(title)+'</h1>'+side+'</div>'
 function unlock(f){
   const a=f.access||{}
   if(a.eligible!==true||a.unlocked||!(f.available_until>now40()))return ''
   const action=a.remaining>0?'<details data-preserve="intent"><summary>Unlock this match</summary><p>Use 1 of your '+esc(a.remaining)+' remaining free matches. You can reopen this match at no extra cost.</p>'+button('Use 1 free match','unlock',f.id)+'</details>':button('Explore Premium','go','Premium')
   return '<section class="mx-sense"><h3>'+forecast.glyph40('lock')+'Sixth Sense AI</h3><p>Unlock the live outlook, next-ball probabilities and available scoring ranges.</p><small>'+esc(a.remaining||0)+' free matches left</small>'+action+'</section>'
 }
 function fixtureView(data){
   if(!data.detail)return back()+blank('Match unavailable','The schedule may have changed. Return to the list for the latest matches.')
   const f={...data.detail}
   f.paused=!data.enabled
   if(f.access?.premium&&Number.isFinite(f.access.expires)&&f.access.expires<=now40()){
     f.access={...f.access,premium:false,unlocked:false,eligible:false}
     delete f.weather;delete f.venue_record
   }
   const fresh=f.status==='Live'&&!f.interrupted&&!delayed40(f)
   const r=fresh&&f.review?.replay===false&&f.valid_until>now40()&&f.access?.unlocked===true?f.review:null
   if(!r)delete f.advanced
   const state=r?.outlook||f.roles||{}
   const players=fresh?[state.striker?'Batting · '+state.striker:'',state.non_striker?'Non-striker · '+state.non_striker:'',state.bowler?'Bowling · '+state.bowler:''].filter(Boolean).join('  /  '):''
   const names=players?'<div class="mx-players">'+esc(players)+'</div>':''
   const score='<article class="mx-game mx-feature mx-scorecard">'+field40+
    '<div class="mx-between">'+label40(f)+'<span>'+esc(league(f))+'</span></div>'+teams40(esc,f)+rates40(esc,f)+
    '<div class="mx-result">'+esc(set40(f))+'</div>'+
    '<div class="mx-foot"><span>'+esc([f.venue,f.toss?'Toss · '+f.toss:''].filter(Boolean).join(' · '))+'</span></div>'+names+'</article>'
   const why=delayed40(f)?'The last score is delayed. Forecasts will resume after a fresh update.':f.interrupted?'Play is on hold. Forecasts will resume when play and score updates return.':f.review&&!r?'Waiting for a fresh forecast.':f.reason
   const gate=fresh?unlock(f):''
   const outlook=r?forecast.outlook41(ui,r,f):gate||forecast.sense35(ui,{...f,reason:why},null)
   return '<div class="mx-between mx-back">'+back()+'</div>'+score+forecast.recent40(ui,f)+
    (message?alert(message):'')+outlook+forecast.conditions41(ui,f)+forecast.timeline35(ui,f)+forecast.detail40(ui,f)+
    '<p class="mx-note">'+credit+' · Last received '+stamp40(f.received)+'</p>'
 }
 const nav=(label,key)=>button(label,'go',key,'mx-link')
 function filters(d){
   const select=(name,title,items)=>'<select aria-label="'+esc(title)+'" data-filter="'+name+'"><option value="">'+esc(title)+'</option>'+
    [...new Set([query[name],...items].filter(Boolean))].map(v=>'<option value="'+esc(v)+'"'+(query[name]===v?' selected':'')+'>'+esc(({male:'Men',female:'Women'})[v]||v)+'</option>').join('')+'</select>'
   const all=[...list(d.rows),...list(d.soon),...list(d.recent)]
   return '<div class="mx-filters">'+select('league','All competitions',[...list(d.coverage).map(x=>x.name),...all.map(x=>x.league)].sort())+
    select('format','All formats',['T20','ODI','Test','T10','First-class','List A','Hundred',...all.map(x=>x.format)])+
    select('gender','All teams',['male','female'])+'</div>'
 }
 function listing(d){
   const live=list(d.rows),soon=list(d.soon),recent=list(d.recent)
   const card=(v,lead=false)=>game40(ui,{...v,paused:!d.enabled},lead)
   const unavailable=!d.enabled?alert('Updates paused. Saved scores may be delayed. Forecasts are on hold.'):''
   const meta=d.enabled?'<span class="mx-note">Updated '+stamp40(d.last_ok)+'</span>':''
   const groups=(k,title,items)=>!items.length?'':'<section class="'+(items.length>1?'whole41':'one41')+'"><div class="mx-between mx-heading"><h2>'+title+'</h2>'+nav('View all →',k)+'</div><div class="mx-grid">'+items.slice(0,3).map(v=>card(v)).join('')+'</div></section>'
   const empty=blank(section==='Live'?'No live matches right now':'No matches to show',Object.values(query).some(Boolean)?'Try another competition or format.':'The list updates automatically.')
   const foot='<div class="mx-between mx-footnote"><span>'+credit+'</span></div>'
   if(home()){
     const lead=live[0]||soon[0]||recent[0]
     const featured=lead?'<div class="mx-lead">'+card(lead,true)+
      '<section class="mx-rail"><small>'+forecast.glyph40('light')+' On the schedule</small>'+[['Live','Live now'],['Upcoming','Upcoming'],['Completed','Results']].map(([k,t])=>'<button type="button" data-go="'+(k==='Completed'?'Results':k)+'"><b>'+esc(d.counts?.[k]||0)+'</b><span>'+t+'</span><span aria-hidden="true">↗</span></button>').join('')+'</section></div>':empty
     return mast('Match centre',meta)+unavailable+featured+'<div class="groups41">'+groups('Live','Live now',live.filter(x=>x!==lead))+groups('Upcoming','Coming up',soon.filter(x=>x!==lead))+groups('Results','Latest results',recent.filter(x=>x!==lead))+'</div>'+foot
   }
   page=d.page||1
   const pages=d.pages>1?'<div class="mx-pages">'+(page>1?button('Previous','pg',page-1):'')+'<span>Page '+page+' of '+d.pages+'</span>'+(page<d.pages?button('Next','pg',page+1):'')+'</div>':''
   return mast(sections40[section],meta)+filters(d)+unavailable+(live.length?'<div class="mx-grid">'+live.map(v=>card(v)).join('')+'</div>':empty)+pages+foot
 }
 function render(html,preserve){
   if(html===last)return
   last=html
   const expanded=preserve?[...body.querySelectorAll('details[open]')].map(el=>el.dataset.preserve):[]
   const focus=document.activeElement
   const keys=['filter','unlock','open','go','pg']
   const k=keys.find(k=>focus?.dataset?.[k]!==undefined)
   const anchor=k?focus.dataset[k]:focus?.closest?.('[data-preserve]')?.dataset.preserve
   body.innerHTML=html
   for(const el of body.querySelectorAll('details[data-preserve]')){
    if(expanded.includes(el.dataset.preserve))el.open=true
    if(preserve&&!k&&anchor===el.dataset.preserve)el.querySelector('summary')?.focus({preventScroll:true})
   }
   if(preserve&&k)for(const el of body.querySelectorAll('[data-'+k+']'))if(el.dataset[k]===anchor){el.focus({preventScroll:true});break}
 }
 function show(data,refresh){
   clearTimeout(hide)
   const major=data.major
   render(fixture?fixtureView(major):listing(major),refresh)
   // Use a local deadline even when network updates hang or the browser resumes.
   const deadlines=[]
   const after=t=>{if(Number.isFinite(t)&&t>now40())deadlines.push(t)}
   for(const f of fixture?[major.detail]:list(major.rows)){
     if(f?.access?.premium)after(f.access.expires)
     if(f?.status!=='Live')continue
     after(f.valid_until);after(f.available_until)
     after(f.stamp+90);after(f.received+90)
     for(const w of list(f.weather)){after(w.received+1800);after(w.valid+3600)}
   }
   if(deadlines.length)hide=setTimeout(()=>{if(!disposed&&box.isConnected)show(data,true)},Math.min(86400000,Math.max(1,(Math.min(...deadlines)-now40())*1000+2)))
 }
 const request=async(path,obj,signal)=>{
   const r=await fetch(path,{method:'POST',credentials:'same-origin',cache:'no-store',signal,redirect:'error',
     headers:{'X-Crease-Client':'web','Content-Type':'application/json',...(obj.fixture&&ui.measure?.()?{'X-Crease-Measure':'yes'}:{})},body:JSON.stringify(obj)})
   if(r.status===401||r.status===403){
     if(!disposed&&box.isConnected&&!signal.aborted){end();body.replaceChildren();ui.login?.()}
     throw Error()
   }
   if(!r.ok)throw Error()
   return r.json()
 }
 function stream(id){
   if(!ui.push43||!fixture||status!=='Live'||document.hidden||Date.now()<backoff||typeof EventSource==='undefined')return
   const target=fixture
   const url=(location.protocol==='https:'?'':'http://127.0.0.1:8766')+'/api/stream/'+target
   const source=push=new EventSource(url,{withCredentials:true})
   const fail=()=>{
     if(push!==source)return
     disconnect()
     if(disposed||id!==serial||!box.isConnected)return
     clearTimeout(timer);clearTimeout(hide)
     render(blank('Reconnecting','Checking your access and the latest score…'),false)
     backoff=Date.now()+30000+Math.floor(Math.random()*15000)
     timer=setTimeout(()=>load(true),400+Math.random()*1600)
   }
   source.onerror=fail
   source.onmessage=e=>{
     if(disposed||push!==source||id!==serial||fixture!==target||document.hidden)return
     try{
       const {detail,plan}=JSON.parse(e.data)
       if(detail.id!==target||detail.status!=='Live'||!detail.access||!plan)throw Error()
       Object.assign(detail.access,plan)
       if(plan.premium&&plan.expires)detail.valid_until=Math.min(detail.valid_until||plan.expires,plan.expires)
       show({major:{enabled:true,detail}},true)
     }catch{fail()}
   }
 }
 async function load(refresh=false){
   disconnect()
   clearTimeout(timer);pending?.abort()
   if(disposed||!box.isConnected||busy)return
   const id=++serial
   if(!refresh){clearTimeout(hide);render('<p class="mx-note" role="status">Loading matches…</p>',false)}
   if(!ui.live){render(restricted(),false);return}
   const ctrl=pending=new AbortController()
   const timeout=setTimeout(()=>ctrl.abort(),10000)
   const current=()=>!disposed&&id===serial&&box.isConnected
   try{
       let data
       const primary=fixture?status:filter()
       const options=fixture&&deep?[primary,...['Live','Upcoming','Completed'].filter(x=>x!==primary)]:[primary]
       for(const kind of options){
         data=await request('/api/matches',{action:'matchCentre',filter:kind,page,fixture,criteria:query},ctrl.signal)
         if(!current())return
         if(!fixture||data.major.detail){status=data.major.detail?.status||kind;break}
       }
       if(fixture&&!data.major.detail&&!deep){deep=true;return load(refresh)}
       deep=false
       show(data,refresh)
       const item=data.major?.detail
       if(item?.status==='Live')stream(id)
       if(data.deliveryRef && item?.review?.published>lastShown && ui.measure?.() && !document.hidden){
         requestAnimationFrame(()=>requestAnimationFrame(()=>{
           if(!current()||document.hidden||!ui.measure?.()||item.interrupted||delayed40(item)||item.valid_until<=now40()||!item.access?.unlocked)return
           lastShown=item.review.published
           request('/api/matches',{action:'paint',ref:data.deliveryRef},AbortSignal.timeout(3000)).catch(()=>{})
         }))
       }
   }catch{
     if(current()){clearTimeout(hide);render((fixture?back():'')+blank('Updates paused','Unable to confirm fresh match data. Forecasts are hidden.'),false)}
   }finally{
     clearTimeout(timeout)
     if(current())timer=setTimeout(()=>load(true),push?240000+Math.random()*30000:document.hidden?60000:fixture&&status==='Live'||!fixture&&filter()==='Live'?12000:60000)
   }
 }
 async function spend(b){
   if(busy||!fixture||fixture!==Number(b.dataset.unlock)||!box.contains(b)||!b.closest('details[open]'))return
   disconnect();clearTimeout(timer);pending?.abort();serial++
   b.disabled=true;busy=true
   const ctrl=pending=new AbortController(),timeout=setTimeout(()=>ctrl.abort(),10000)
   try{
     const a=await request('/api/beta',{op:'unlock40',fixture},ctrl.signal)
     message=a.unlocked?'Match unlocked · '+a.remaining+' free matches left.':'Access is still pending.'
   }catch{message='Unlock could not be confirmed. Check your remaining matches in My Account.'}
   finally{clearTimeout(timeout);busy=false;if(!disposed)load()}
 }
 function visible(){
   if(disposed)return
   if(document.hidden){disconnect();clearTimeout(timer);clearTimeout(hide);pending?.abort();serial++;if(fixture)render('',false)}
   else load(!fixture)
 }
 document.addEventListener('visibilitychange',visible)
 box.addEventListener('change',e=>{
   const k=e.target.dataset?.filter
   if(busy||!['league','format','gender'].includes(k))return
   query[k]=e.target.value;page=1;load(true)
 })
 box.addEventListener('click',e=>{
   const b=e.target.closest('button')
   if(!b||busy||disposed)return
   const d=b.dataset
   if(d.unlock)return spend(b)
   if(d.go)return ui.go(d.go)
   if(d.open!==undefined){
     if(!fixture){returnY=window.scrollY;ui.track?.('Match')}
     fixture=Number(d.open);status=d.kind||filter();message=''
   }else if(d.pg)page=Number(d.pg)
   else return
   window.scrollTo({top:0})
   load().then(()=>{if(d.open==='0'&&!disposed)window.scrollTo({top:returnY})})
 })
 await load()
 return {dispose:end}
}
