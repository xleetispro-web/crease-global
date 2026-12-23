// Owner-only laboratory. Keep the public application bundle independent of the research dashboard.
export async function openLab({esc,note,chip,panel,stat,title,table,guard,toast,login}){
 let data,box,screen=location.hash==='#budget'?'Budget':'Summary',matches=[],feed,selected,control,channels,filter='Live',page=1
 const {request}=await import('./beta23.js')
 async function refresh(){
  const r=await fetch('/api/activation',{method:'POST',cache:'no-store',redirect:'error',headers:{'Content-Type':'application/json','X-Crease-Client':'web'},body:JSON.stringify({action:'major',page,filter,fixture:0})})
  feed=r.ok?(await r.json()).major:null
  matches=feed?.rows||[]
  page=feed?.page||1;channels=await request({op:'channels44'})
  control=channels.channels.find(i=>i.name==='live_validation')
 }
 await refresh()
 function live(){
  const m=matches.find(m=>String(m.id)===selected)||matches[0]
  const p=channels.pipeline
  return panel('Match collection',note(p.state+' · UTC schedule · equal hours run all day. Start resumes discovery, capture and validation within existing permissions. Stop keeps history.')+
   '<div class="actions wrap">'+[['collect','Start'],['pauseCapture','Pause'],['stopCapture','Stop']].map(([v,k])=>b(k,'data-study46="'+v+'"')).join('')+'</div>'+
   '<div class="condInputs">'+input('start','From hour UTC',p.hours[0],0,23)+input('end','Until hour UTC',p.hours[1],0,23)+b('Save schedule','data-study46="scheduleCapture"')+'</div>'+
   show(['Worker','Last action UTC','Status'],Object.entries(p.pulse).map(([k,v])=>[k,utc(v.at),v.state]),'Waiting for first heartbeat')+
   note(p.pending+' due · '+p.published+' single-source publications · '+p.observed+' observed outcomes · '+p.disputed+' under correction. These counts do not establish independent accuracy.')+
   show(['Match','Innings','Position','Receipt UTC','Last consistent UTC','Skipped positions','Revisions','Attention'],p.samples.map(([f,i,n,r,l,g,c,w])=>[f,i,n,utc(r),utc(l),g,c,w||'—']),'Waiting for a recorded match.'))+
   panel('Matches & results','<div class="actions wrap">'+['Live','Upcoming','Completed'].map(k=>b(k==='Completed'?'Results':k,'data-filter47="'+k+'"',filter===k)).join('')+
   (page>1?b('Previous','data-page47="-1"'):'')+(page<feed?.pages?b('Next','data-page47="1"'):'')+'</div>'+b('Refresh match list','data-refresh46')+' <a class="jump40" href="/admin/feeds">Discover live matches & feed settings</a>'+
   (m?'<label>Match<select id="fixture46">'+matches.map(t=>'<option value="'+esc(t.id)+'" '+(t===m?'selected':'')+'>'+esc(t.title)+'</option>').join('')+'</select></label>'+note('Last reported score · '+(m.score||'Unavailable')+' · received '+utc(m.received)+' UTC') :note(feed?'No accessible matches in this section. Check feed permissions and discovery.':'Live feed status unavailable.'))+
   note('Validation worker · '+(control.disabled?'Stopped':control.hold?'Paused':data.authorized?'Enabled':'Waiting for an approved study')+'. All eligible matches are assessed together. Pausing stops new assessments. Receipt collection and history continue.')+
   '<div class="actions wrap">'+[['startStudy','Start validation'],['pauseValidation','Pause validation'],['stopValidation','Stop validation']].map(([v,n])=>b(n,'data-study46="'+v+'"')).join('')+b('Validation history','data-screen="Deliveries"')+'</div>'+
   approval())
 }
 const money=x=>'₹'+Number(x).toLocaleString('en-IN',{maximumFractionDigits:3})
 const n=(x,d=3)=>x==null?'—':Number(x).toFixed(d)
 const utc=t=>t?new Date(t*1000).toISOString().slice(0,-1).replace('T',' '):'—'
 const b=(name,attr,on=false)=>`<button type="button" ${attr} class="${on?'primary':''}">${esc(name)}</button>`
 const input=(name,label,value,min,max,opt=false)=>`<label>${esc(label)}<input name="${name}" type="number" min="${min}" max="${max}" step="1" value="${esc(value)}" ${opt?'':'required'}></label>`
 const show=(cols,rows,empty)=>rows.length?table(cols,rows):note(empty)
 const action=(k,name)=>b(name,'data-operation="'+k+'"')
 async function call(q){
  const response=await fetch('/api/activation',{method:'POST',credentials:'same-origin',cache:'no-store',
   headers:{'X-Crease-Client':'web','Content-Type':'application/json'},body:JSON.stringify(q)})
  if(response.status===401){login();throw Error('Please sign in again')}
  const ret=await response.json()
  if(!response.ok)throw Error(q.action==='budget'?'Review the month, whole-rupee amounts and owner-approved ceiling.':ret.error||'Unable to fetch owner report')
  data=ret.laboratory
 }
 await call({action:'laboratory'})
 function summary(){
  const z=data.report,i=data.intake,r=data.news
  return `<div class="metrics">${stat('Eligible matches',z.games+' / '+data.budget.target)}${stat('Eligible calls',z.eligible)}${stat('Server publications',i.published)}${stat('Median event lag',z.median==null?'—':n(z.median,2)+' s')}</div>`+
  panel('Prospective validation',note(data.authorized?'Study permission covers '+data.allowlist+' innings. '+(data.asof?'Last assessment '+utc(data.asof)+' UTC.':'Awaiting the first assessment.'):'Set up an approved study under Live API setup → Cricket. Two independently verified delivery clocks are required. A provider update time cannot qualify.')+
  note('The pilot counts distinct games with at least one eligible call. Replays, late publications and positions without qualifying event times are excluded. Refresh after new outcomes. A larger sample is needed for subgroup conclusions.')+
  `<div class="actions">${b('Live API setup','data-page="Activation"')}${b('Review spending','data-screen="Budget"')}</div>`,'shield',chip(data.reviewing?'Scoring…':data.authorized?'Approved scope':'No approved study'))+
  '<div class="pair">'+panel('Feed quality',table(['Observation','Value'],[['Distinct snapshots',i.receipts],['Started after first ball',i.joinedLate],['Unobserved positions',i.missed],['Feed suspensions',i.suspended],['Mean snapshot age',i.age==null?'—':n(i.age,1)+' s'],['p95 event to local receipt',z.p95==null?'—':n(z.p95,2)+' s']])+note('Snapshot age uses the older feed update. Gaps count deliveries already present when the score jumped. Their individual predictions cannot be reconstructed.'),'wave')+
  panel('News research',table(['Observation','Reports'],[['Captured',r.total],['In date',r.active],['From news feeds',r.headlines],['Reviewed or manual',r.manual]])+note('Last processed '+utc(r.last)+' UTC. Only reviewed, corroborated, pre-event signals qualify for the news experiment.'),'grid')+'</div>'+
  panel('Competition coverage',show(['Competition','Format','Division','Games'],z.groups,'No eligible matches yet. The same match counts once across its two innings.'),'ball')+
  panel('Excluded from scoring',show(['Reason','Count'],Object.entries(z.excluded).map(([k,v])=>[k.replaceAll('_',' '),v]),'No scored exclusions in this scope.'))
 }
 function scores(){
  const r=data.report
  return panel('Scoring and calibration',note('Brier and log loss use the same eligible events. MAE is in runs. Bias is prediction minus outcome. Coverage is the fraction inside the published interval. A lower loss is better. Counts can differ by target.')+
   `<label>Filter metrics <input id="metricSearch" placeholder="Wicket, 5, News, Competition…" autocomplete="off"></label><div id="metricTable">${metrics('')}</div>`,'bars')+
   panel('Wicket calibration',show(['Predicted band','Calls','Mean probability','Observed rate'],r.calibration.map(([k,c,p,y])=>[k*10+'–'+(k+1)*10+'%',c,n(p),n(y)]),'Requires 30 eligible calls across at least five games in a band.')+note('Recent drift · '+r.drift.state+(r.drift.change==null?'':' · Brier change '+n(r.drift.change,5))))
 }
 function metrics(t){
  return show(['Method and target','Metric','Calls','Games','Loss','Log loss','Bias','Coverage'],data.report.metrics.filter(x=>x[0].toLowerCase().includes(t.trim().toLowerCase())).map(x=>[...x.slice(0,4),...x.slice(4).map(y=>n(y,5))]),'No qualifying calls for this selection.')
 }
 function events(){
  return panel('Recent eligible deliveries',show(['Innings','Ball attempt','Rev','Generated UTC','Published UTC','Delivery UTC','Received UTC','Settled UTC','Wicket p','Runs','Wicket'],data.report.recent.map(x=>[...x.slice(0,3),utc(x[9]),...x.slice(3,6).map(utc),utc(x[10]),n(x[6],4),x[7],x[8]?'Yes':'No']),'No independently timed settlement yet.')+note('The published time is when the server first read back the committed version. It does not measure when a browser rendered it. Only one revision can score per position.'),'clock')+
  panel('Latest server observations',show(['Innings','Ball attempt','Revision','Available UTC'],data.intake.latest.map(x=>[...x.slice(0,3),utc(x[3])]),'Waiting for a verified live match.')+note('This list includes unscored publications. A rejected update cannot replace an earlier eligible forecast.'))
 }
 function learning(){
  const d=data.decisions
  return panel('News study',note('Weekly training compares the frozen forecast, facts, attributed opinions and their combination. Each division and format needs at least 50 matches, 30 dates and 600 eligible positions before further checks. A model may enter the research comparison after beating the baseline and incumbent on separate dates. Official forecasts remain independent.')+
   `<div class="actions">${action('pauseStudy',data.budget.paused?'Resume news study':'Pause news study')}${action('rollbackStudy','Restore news baseline')}</div>`+
   note('A rollback retires the active research models and pauses training. It leaves forecast history intact.')+
   show(['Decision UTC','Group','State','Games','Fit / select / test','Selection','Reason'],d.map(v=>[utc(v.created),v.cohort,v.state,v.games??'—',v.split?.join(' / ')||'—',v.winner||'—',v.reason]),'No authorized training decision yet.'),'shield',chip(data.budget.paused?'Paused':'Research only'))+
   panel('Held-out contribution',show(['Group','Variant','Last date','Games','Δ Brier','Δ log loss','Δ run MAE'],d.flatMap(v=>Object.entries(v.holdout||{}).filter(([_,x])=>x).map(([k,x])=>[v.cohort,k,v.through,x.games,...x.delta.map(a=>n(a,6))])),'No independent holdout has been consumed.')+note('Negative values indicate lower average loss than the same forecast with the news adjustment disabled.'))
 }
 const approval=()=>'<form id="validate46" hidden><label>Owner password<input type="password" required autocomplete="current-password"></label><button>Confirm</button></form>'
 function budget(){
  const t=data.budget
  return `<div class="metrics">${stat('Monthly cap',money(t.cap))}${stat('Tracked estimate',money(t.estimated))}${stat('Remaining',money(t.remaining))}${stat('Reported invoices',t.reported?money(t.recorded):'Unknown')}</div>`+
   '<div class="metrics">'+stat('Fixed commitments',money(t.fixed))+stat('Metered estimate',money(t.metered))+stat('Pending cost holds',money(t.reserved))+stat('Alert threshold',money(t.alert_inr))+'</div>'+
   panel('API spending controls',note(t.manual?'Manually paused · resume to allow eligible calls.':t.level==='Stop'?'Blocked by spending policy. Check commitments, estimate and alert.':'Requests subject to provider and spending limits.')+
     note((t.stopAtAlert?'Pause at alert':'Warn at alert')+' · always block metered requests at the cap. Pausing does not cancel subscriptions.')+
     b(t.manual?'Resume API calls':'Pause API calls','data-study46="'+(t.manual?'resumeCalls':'pauseCalls')+'"')+
     b(t.stopAtAlert?'Warn at alert':'Pause at alert','data-study46="'+(t.stopAtAlert?'alertWarn':'alertStop')+'"')+approval())+
   panel('Monthly plan',note('Gemini ceiling '+money(t.gemini.cap)+' · counted '+money(t.gemini.estimated)+' · remaining '+money(t.gemini.remaining)+' · uncommitted reserve '+money(t.uncommitted))+
     note('Gemini includes text extraction and review. Search and tools are off. The allowance is independent of your account credit balance.')+
     note(t.renewal)+note('Existing Windows Server and ChatGPT are outside this cap. Amounts unknown. External invoices, renewal and other clients remain independent.'))+
   panel('Monthly spending',note('India time · '+t.month+'. The app counts local requests and approved cricket commitments. Record other contracts, taxes and actual invoices in INR. There is no supplier billing connection. Zero pauses metered requests. The cap cannot cancel charges outside the app.')+
   `<form data-budget="policy" class="vertical"><div class="condInputs">${input('cap','Monthly INR ceiling',t.cap,0,100000000)}${input('alert','Alert at %',t.alert,1,100)}${input('target','Pilot target · games',t.target,50,10000)}</div>
   <p>Owner ceiling ${money(t.ceiling??9000)} monthly. The current alert is ${money(t.alert_inr)}.</p>
   <label>Owner password<input type="password" name="current" required autocomplete="current-password"></label><button class="primary">Save controls</button></form>`,'shield',chip(t.level))+
   panel('Service totals',table(['Provider','Calls','Contract floor','Declared / rolled','Per 1,000 calls','Invoice','Metered','Reserved','Counted'],t.services.map(r=>[r.label,r.calls,money(r.floor),r.known?money(r.committed):'Unknown',r.price_known?money(r.per_thousand):'Unknown',r.actual==null?'Unknown':money(r.actual),r.known?money(r.metered):'Unknown',money(r.reserved),r.known?money(r.estimated):'Unknown']))+
    note('Sportmonks planning amounts carry over in India time. A reported invoice replaces the ₹3,625 planning provision for that month. Record a zero commitment only after cancellation. Other manual contracts must be renewed in this ledger monthly. Enter prices including taxes, FX and card fees. New calls count on top of an invoice. Unit prices persist until edited.')+
    `<form data-budget="service" class="vertical"><div class="condInputs"><label>Service<select name="key">${t.services.map(r=>'<option value="'+esc(r.key)+'">'+esc(r.label)+'</option>').join('')}</select></label>
    ${input('committed','Monthly contract · INR',0,0,100000000)}${input('per_thousand','INR per 1,000 future calls',0,0,10000000)}${input('actual','Invoice · blank if unknown','',0,100000000,true)}</div>
    <button>Record monthly amount</button></form>`)+
   panel('Previous months',table(['Month','Reported invoices','Tracked total'],t.previous.map(r=>[r.month,r.reported?money(r.recorded):'—',money(r.estimated)])))
 }
 function choose(){
  const f=box.querySelector('[data-budget="service"]')
  if(!f)return
  const r=data.budget.services.find(x=>x.key===f.elements.key.value)
  for(const k of ['committed','per_thousand','actual'])f.elements[k].value=r[k]??''
 }
 function draw(){
  const t=data.budget
  box.innerHTML=title(screen==='Budget'?'Budget & Usage':'Live Matches & Results',b('Back to Admin','data-page="Admin"'))+
   `<div class="actions" style="flex-wrap:wrap;margin-bottom:16px">${chip(data.offline?'Offline mode':data.daily?data.calls+' / '+data.daily+' requests today':'Polling off')}${chip(t.level+' · '+money(t.estimated)+' / '+money(t.cap))}${action('laboratory','Refresh results')}</div>
   <div class="actions" style="flex-wrap:wrap;margin-bottom:18px">${['Summary','Scores','Deliveries','Learning','Budget'].map(k=>b(k,'data-screen="'+k+'"',k===screen)).join('')}</div>`+
   (screen==='Summary'?live():'')+({Summary:summary,Scores:scores,Deliveries:events,Learning:learning,Budget:budget})[screen]()
  choose()
 }
 return root=>{
  root.innerHTML='<section id="labOwner"></section>';box=root.firstElementChild;draw()
  box.addEventListener('change',e=>{if(e.target.id==='fixture46'){selected=e.target.value;draw()}})
  window.onhashchange=()=>{if(box.isConnected){
   screen=location.hash==='#budget'?'Budget':'Summary'
   for(const a of document.querySelectorAll('#ownerNav a')){if(a.href===location.href)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')}
   draw()
  }}
  box.addEventListener('input',e=>{if(e.target.id==='metricSearch')box.querySelector('#metricTable').innerHTML=metrics(e.target.value)})
  box.addEventListener('change',e=>{if(e.target.name==='key')choose()})
  box.addEventListener('click',e=>{
   const target=e.target.closest('button[type=button]');if(!target||target.dataset.page)return
   guard(async()=>{
    if(target.dataset.filter47||target.dataset.page47){filter=target.dataset.filter47||filter;page=target.dataset.page47?page+Number(target.dataset.page47):1;selected=null;await refresh();draw();return}
    if(target.hasAttribute('data-refresh46')){await refresh();await call({action:'laboratory'});draw();return}
    if(target.dataset.study46){
     if(target.dataset.study46==='scheduleCapture'&&[...box.querySelectorAll('[name=start],[name=end]')].some(i=>!i.reportValidity()))return
     const f=box.querySelector('#validate46')
     f.dataset.action=target.dataset.study46;target.parentElement.after(f);f.hidden=false
     f.querySelector('button').textContent='Confirm · '+target.textContent
     f.querySelector('input').focus();return
    }
    if(target.dataset.screen){screen=target.dataset.screen;draw();return}
    const action=target.dataset.operation
    if(action!=='laboratory'&&!confirm('Change the news study? This can pause all active research corrections.'))return
    await call(action==='laboratory'?{action}:{action,confirm:true});draw()
   })
  })
  box.addEventListener('submit',e=>{
   e.preventDefault()
   if(e.target.id==='validate46'){
    const f=e.target,field=f.querySelector('input'),current=field.value
    field.value=''
    const action=f.dataset.action,channel=['startStudy','pauseValidation','stopValidation'].includes(action)?'live_validation':'major'
    const hours=action==='scheduleCapture'?{start:+box.querySelector('[name=start]').value,end:+box.querySelector('[name=end]').value}:{}
    guard(async()=>{await request({op:'manage44',channel,action,current,confirm:true,...hours});await refresh();await call({action:'laboratory'});draw();toast('Controls saved')})
    return
   }
   const f=e.target,q=Object.fromEntries(new FormData(f)),month=data.budget.month
   guard(async()=>{
    if(f.dataset.budget==='policy'){
     const t=data.budget
     f.elements.current.value=''
     if((+q.cap>t.cap||+q.alert>t.alert)&&!confirm('Raise the local spending limit or alert threshold? No subscription changes.'))return
     await request({op:'budget47',current:q.current,month,confirm:true,cap:+q.cap,alert:+q.alert,target:+q.target,gemini:t.gemini.cap,prior:[t.cap,t.gemini.cap,t.alert,t.ceiling],raiseApproved:true})
     await call({action:'laboratory'});draw();toast('Budget saved');return
    }
    const settings={month,key:q.key,committed:+q.committed,per_thousand:+q.per_thousand,actual:q.actual===''?null:+q.actual}
    await call({action:'budget',settings});draw();toast('Local monthly settings saved')
   })
  })
 }
}
