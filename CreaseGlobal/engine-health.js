// Private execution evidence. Refresh only reads the local owner endpoint.
const fmt=t=>Number.isFinite(t)?new Date(t*1000).toLocaleString('en-GB'):'—'
const pct=p=>Number.isFinite(p)?(p*100).toFixed(4)+'%':'—'
const dec=x=>Number.isFinite(x)?x.toFixed(3):'—'
const raw=x=>x==null?'—':typeof x==='object'?JSON.stringify(x):String(x)
const labels={ball:'Next delivery · runs',current:'Current over · remaining',current_total:'Current over · total',next:'Next over',innings:'Final innings',chase:'Chase',match:'Regulation outcome'}
export async function openHealth({esc,note,chip,panel,stat,title,table,guard,login}){
 let data,box,timer,busy=false
 async function get(){
  const res=await fetch('/api/activation',{method:'POST',credentials:'same-origin',cache:'no-store',
    headers:{'X-Crease-Client':'web','Content-Type':'application/json'},body:JSON.stringify({action:'engineHealth'})})
  if(res.status===401){login();throw Error('Owner sign-in required')}
  if(!res.ok)throw Error('Engine health unavailable')
  return (await res.json()).engineHealth
 }
 const badge=v=>'<span class="hFlag '+(v==='PASS'?'hOK':v==='FAIL'?'hBad':'hHold')+'">'+esc(v)+'</span>'
 const css='<style>#healthOwner{overflow-wrap:anywhere}#healthOwner .actions{flex-wrap:wrap;gap:8px}#healthOwner details{border-top:1px solid #8994aa44;padding:12px 0}#healthOwner summary{cursor:pointer;font-size:14px;font-weight:600}#healthOwner .hFlag{display:inline-block;font-size:10px;letter-spacing:.45px;padding:4px 7px;border-radius:5px;margin:0 10px 0 4px}#healthOwner .hOK{color:#07594e;background:#dbf8ef}#healthOwner .hHold{color:#784f10;background:#fff0c6}#healthOwner .hBad{color:#982e1c;background:#ffe3d8}#healthOwner .hMeta{float:right;font-size:12px;font-weight:500}#healthOwner td{white-space:normal;vertical-align:top;min-width:88px}#healthOwner .hInput{font-family:Consolas,monospace;white-space:pre-wrap;line-height:1.5;font-size:12px}#healthOwner .stat b{max-width:70%;text-align:right} @media(max-width:650px){#healthOwner .hMeta{float:none;display:block;padding-top:5px}}</style>'
 const plain=v=>'<div class="hInput">'+esc(v)+'</div>'
 const roles=['State and resource terms from learned tree splits','Player and direct pair rates with shrinkage','Recent outcome sequence with pooled fallback','Smoothed historical state cohort','Venue, batting team and competition lookups']
 function registry(z,live){
  const d=z.trace?.decision,rv=z.review
  const rows=data.names.map((name,i)=>{
   const x=(z.engines||[]).find(e=>e.name===name)
   const exclusion=x?.weight===0?'Excluded by '+(d?.method||'selection')+' policy':''
   return [name,roles[i]+' · wicket',x?.status||'No execution',d?.version||'—',fmt(x?.at),x?.us!=null?x.us.toFixed(1)+' µs':'—',pct(x?.value),pct(x?.weight),[x?.error,exclusion].filter(Boolean).join(' · ')||(!x?z.hold:'—')]
  })
  rows.push(['Review & Explanation','Checks and wording · '+(rv?.language?.method||rv?.method||'unavailable'),rv?.review_status||'No execution',rv?.version||'—',fmt(rv?.generated_at),rv?.review_ms!=null?dec(rv.review_ms)+' ms':'—',rv?.language?.summary?.join(' ')||rv?.summary?.join(' ')||'—','No vote',rv?.limitations?.join(' ')||z.hold||'—'])
  return panel('Six components · '+(live?'live publication':'historical replay'),
   note('All six are enabled subject to eligibility. The first five estimate wicket risk. Only selected estimates affect the first simulated delivery. Run categories use horizon models. Later transitions use phase and available player rates. The reviewer checks consistency and explains the result. It cannot verify a feed independently.')+
   table(['Component','Role','Execution','Version','Executed','Duration','Output','Effective weight','Fallback or exclusion'],rows)+
   (rv?'<details><summary>Records used · '+esc(rv.forecast_id?.slice(0,16))+'</summary>'+stat('Evidence cutoff',fmt(rv.cutoff))+stat('State version',rv.state?.id||'Unknown')+(rv.records_used||[]).map(r=>note(r)).join('')+
    plain(JSON.stringify({features:rv.proof?.sensitivity,models:rv.historical,excluded:rv.withheld},null,2))+'</details>':'')+
   note('Weights describe model contribution. See API setup for provider quotas and Budget for costs and reserves.')+
   '<div class="actions"><a href="/admin/api-setup">API setup</a><a href="/admin/budget">Budget</a><button data-mix>Replay weight experiment</button></div><div data-mix-output></div>','wave')
 }
 async function experiment(box,q){
  const output=box.querySelector('[data-mix-output]')
  output.textContent='Checking the archived prefix…'
  try{
   const res=await fetch('/api/beta',{method:'POST',credentials:'same-origin',cache:'no-store',
    headers:{'X-Crease-Client':'web','Content-Type':'application/json'},body:JSON.stringify(q)})
   if(res.status===401){login();return}
   if(!res.ok)throw Error()
   const {revision,names,config,result:r,history,groups27={}}=await res.json()
   output.innerHTML='<h4>Historical replay · research revision '+esc(revision)+'</h4>'+
     note('These switches affect only this uncalibrated mix of frozen replay votes. Relative weights are normalized over enabled rows. The reference uses the replay policy before cricket rules. The checked production configuration stays locked.')+
     '<form data-study="'+esc(revision)+'">'+names.map((name,i)=>'<div class="row"><label><input type="checkbox" name="e'+i+'" '+(config.enabled[i]?'checked':'')+'> '+esc(name)+'</label><input aria-label="'+esc(name)+' relative weight" type="number" min="0" max="1000" required name="w'+i+'" value="'+esc(config.weights[i])+'"></div>').join('')+
     '<label><input type="checkbox" name="review" '+(config.review?'checked':'')+'> Include local arithmetic explanation</label><button type="submit">Save research revision and compare</button></form>'+
     (r?stat('Replay reference / hypothetical mix',pct(r.reference)+' / '+pct(r.estimate))+
     stat('Replay state',r.state.slice(0,16))+table(['Component','Raw vote','Scenario share'],names.map((n,i)=>[n,pct(r.votes[i]),pct(r.effective[i])]))+
     note(r.review||'Scenario explanation disabled.'):'')+
     '<details><summary>First-innings wicket research by phase</summary>'+
     note('2024 fit, 2025 retrospective comparison. No live accuracy credit. Weights follow the five engines above. Lower Brier is better.')+
     table(['Group','Train / compare matches','Status','Incumbent','Phase prior','Candidate','Weights'],Object.entries(groups27).map(([k,g])=>[k,g.train+' / '+g.comparison,g.status,...['reference','phase_prior','candidate'].map(x=>g.scores?.[x]?.brier.toFixed(6)??'—'),g.weights?.map(w=>w.toFixed(3)).join(' / ')??'—']))+'</details>'+
     (history.length?table(['Revision','Saved','State','Hypothetical'],history.map(x=>[x.revision,fmt(x.at),x.state,pct(x.estimate)])):'')
  }catch{output.textContent='Comparison unavailable. Reload the research revision and keep at least one enabled weight above zero.'}
 }
 function entries(names,rows,engine=false){
  return names.map(name=>{
   const z=(rows||[]).find(x=>x.name===name)||{status:'NOT TESTED',error:'No execution recorded for this source'}
   const use=engine?(z.status!=='PASS'?'No verified execution here':z.weight>0?'Selected for this forecast':'Calculated with zero selected weight'):
    z.status!=='PASS'?'Insufficient evidence for this record':
    ({Match:'Score, wickets and legal balls feed state features',Phase:'Phase is used in state and prior features',Batting:'Identity can select the Bayesian prior. Form summary is separate.',Bowling:'Identity can select the Bayesian prior. Form summary is separate.',Matchup:'Pair IDs can select the Bayesian prior. Check voter support.',Ground:'Venue key feeds Context. Check effective weight.',Teams:'Team key feeds Context. Workload here is descriptive.',Tournament:'Competition key feeds Context. Check effective weight.',History:'Archive context only on this panel',News:'Eligible evidence for shadow evaluation only',Experts:'Eligible evidence for shadow evaluation only',Weather:'Grid estimate for research only',Pitch:'Research only',Toss:'Context display only'}[name]||'Diagnostic check only')
   const value=engine?pct(z.value):z.output||'—'
   return '<details><summary>'+badge(z.status)+esc(name)+'<span class="hMeta">'+esc((engine&&z.value!=null?value+' · ':'')+(Number.isFinite(z.us)?z.us.toFixed(1)+' µs':'—'))+'</span></summary>'+
      note(use)+stat('Last attempt',fmt(z.at))+stat('Last successful execution',fmt(z.last))+
      (engine?stat('Selected weight',pct(z.weight))+stat('Stored blend weight',pct(z.blend)):'')+
      '<h4>Inputs</h4>'+plain(raw(z.inputs))+'<h4>Output</h4>'+plain(value)+
      (z.context?note('Separate match context · '+z.context):'')+note('Error or limitation · '+(z.error||'None recorded'))+'</details>'
  }).join('')
 }
 function bundle(z,live){
  const i=z.input,t=z.trace||{},a=t.decision,c=i?.clock
  const fresh=!live||!z.expires||Date.now()/1000<z.expires
  const captured=fresh?z.engines:(z.engines||[]).map(r=>({
   name:r.name,us:r.us,at:r.at,last:r.last,
   status:r.status==='PASS'?'PARTIAL':r.status,
   error:[r.error,'Expired. Previous execution time retained.'].filter(Boolean).join(' ')
  }))
  let s='<div class="actions">'+chip(z.kind)+chip(z.source||'Local archive')+chip('No independent verification')+'</div>'
  if(z.error)s+=note('Check failed · '+z.error)
  if(z.hold||!fresh)s+=note(!fresh?'Expired. Refresh for a new eligible record.':z.hold)
  if(z.issues?.length)s+=note(z.issues.join(' · '))
  if(live&&z.linkage){
   const link=z.linkage
   s+=stat('Players linked to archive',link.assigned+' / '+link.regular)+
    stat('Earlier games at this venue',(link.venue||'Unresolved')+' · '+link.n)+
    note(link.active?'Identity mapping is pinned to this fixture. Only available history can affect forecasts.':'This match retains its earlier forecast inputs. New identity links are available for player and ground summaries.')+
    (link.reason?note(link.reason):'')
  }
  if(live&&z.context)s+=stat('Context experiment',z.context.status)+note([z.context.reason,...(z.context.present||[])].filter(Boolean).join(' · '))
  if(i)s+=stat('Fixture '+z.id,i.match)+stat('Batting',i.team+' · '+c.score+'/'+c.lost+' · '+c.legal+' legal balls')+
    note([i.competition,i.venue,i.format,i.gender,i.date].join(' · '))+
    '<details><summary>Input evidence</summary>'+plain(JSON.stringify(i,null,2))+'</details>'
  if(live)s+=stat('Feed received',fmt(z.received))+stat('Last recorded publication',fmt(z.issued))+
    stat('Archive label mapping',Object.keys(z.labels||{}).length?raw(z.labels):'Provider spellings')+
    stat('Recorded position',z.observed_pos??'—')+stat('Scored outcomes',z.metrics?.scored??0)
  else s+=note('Archived first innings. The model sees only the first '+(i?.attempts??0)+' attempts. No new live record, training or provider request.')
  if(a&&fresh)s+=stat('Wicket method',a.method)+stat('Next delivery · wicket',pct(a.final))+stat('Candidate spread',pct(a.spread))+
   '<details><summary>Weights and calibration</summary>'+stat('Version',a.version+' · '+a.partition)+stat('Training events',a.training)+
   stat('Weighted candidates',pct(a.raw))+stat('Platt intercept and slope',a.platt.map(dec).join(' / '))+
   stat('Calibrated blend',pct(a.calibrated))+stat('Selected before rules',pct(a.selected))+
   note('The blend is used only when the reviewed method is ensemble. A 0% weight means that estimate did not affect this decision.')+'</details>'
  const e=panel('Wicket engines',note('Open a row for inputs, output, errors and timestamps. Timings cover each computation in microseconds. Stored weights can differ from the selected method.')+
    entries(data.names,captured,true)+note('Sixth Sense AI · '+(live?'No separate live execution attested here':z.sixth?.value!=null?'Historical shadow '+pct(z.sixth.value)+' · '+z.sixth.us+' µs · model '+z.sixth.version.slice(0,12)+' through '+z.sixth.through:'Unavailable · '+(z.sixth?.reason||'No verified replay'))+' · production weight 0'),'wave')
  const modules=panel('Intelligence modules',note('PASS means that the function returned evidence for this input. A summary does not automatically change a probability. Context supplied by another component is listed separately.')+entries(data.module_names,z.modules),'shield')
  let more=''
  if(!live&&z.horizons?.length)more=panel('Forecast checks',table(['Horizon','Execution','Output','Model','Review'],z.horizons.map(h=>[
   labels[h.name]||h.name+' overs',h.status,typeof h.value==='number'?dec(h.value):h.value?Object.entries(h.value).map(([k,v])=>k+' '+pct(v)).join(' · '):'—',
   h.version,h.warning||'Weights reconciled']))+note('Rolling estimates are additional runs. Innings and over totals include runs already scored. The match model is separate. Team 1 and team 2 follow fixture order.'),'ball')
  if(live&&fresh&&Array.isArray(z.horizons))more+=note('Published horizons · '+z.horizons.map(k=>labels[k]||k).join(', '))
  const rv=fresh&&z.review
  const review=rv?panel('AI Review & Explanation',chip(rv.review_status)+note(rv.summary.join(' '))+note(rv.proof.summary)+note(rv.limitations.join(' '))+
      '<details><summary>Exact input trace and effective weights</summary>'+plain(JSON.stringify({id:rv.forecast_id,inputs:rv.proof,other_models:rv.historical,weights:rv.votes},null,2))+'</details>','shield'):note('AI review · Not reviewed. No current supported publication.')
  return panel(live?'Latest live fixture':'Historical replay',s,'clock')+review+e+more+modules
 }
 function contextPanel(){
  const v=data.live.situation||{},x=v.result,s=v.state,o=data.operations||{},a=o.activity||{},ev=data.live.evidence
  let body=stat('Trial ends',o.trial_end||'Unknown')+note('Renewal · '+(o.renewal||'Unconfirmed'))+
   stat('Sportmonks requests today',o.requests_today??'Unknown')+stat('Shadow records',o.shadow_records??0)+
   stat('Live / updating / eligible',[a.live,a.updating,a.eligible].map(n=>n??'—').join(' / '))+
   stat('Last successful sync',fmt(o.last_ok))
  if(o.cost)body+=stat('Estimated usage / ceiling','₹'+dec(o.cost.estimate)+' / ₹'+o.cost.cap)+note('Alert at '+o.cost.alert+'%. External renewals excluded.')
  if(s)body+=stat('Current state',s.format+' · '+s.rules.scope+' · '+s.rules.restrictions)+stat('Target / remaining / required rate',[s.target,s.remaining,dec(s.required_rate)].map(n=>n??'—').join(' / '))+
    stat('Lineup observed',fmt(data.live.worker?.lineup_at))+stat('Latest delivery update',fmt(s.stamp))+
    '<details><summary>Resources and state version</summary>'+plain(JSON.stringify(s,null,2))+'</details>'
  if(ev)body+=stat('Current strip evidence',ev.values?.pitch||'Unknown')+stat('Dew probability',ev.dew_risk||'Not estimated')+
   stat('Observed wet ball',String(ev.values?.wet_ball??'Unknown'))+
   '<details><summary>Time, conflicts and sources</summary>'+plain(JSON.stringify({reports:ev.reports,conflicts:ev.conflicts,licensed:ev.references,weather:ev.weather},null,2))+'</details>'
  if(x&&v.expires>Date.now()/1000&&data.live.expires>Date.now()/1000)body+=stat('Research revision',v.revision+' · '+fmt(v.issued))+
    stat('Baseline / experimental',pct(x.baseline)+' / '+pct(x.model.wicket))+
    note(x.excluded)+note('Model contributions use log odds. They do not establish cause.')+
    '<details><summary>Inputs, model effects and exclusions</summary>'+plain(JSON.stringify({features:x.features,model:x.model,history:v.history},null,2))+'</details>'
  const live=Boolean(x&&v.expires>Date.now()/1000&&data.live.expires>Date.now()/1000)
  const fields=[['pitch','Pitch · wicket weight change %',0,-50,50],['wet','Wet ball · boundary weight change %',0,-50,50],['combined','Joint pitch and wetness · extra wicket weight change %',0,-50,50],
    ['chance','Assumed wet path share %',0,0,100],['onset','Start after legal balls',0,0,300],['duration','Wet period in legal balls',12,1,300]]
  const scenario='<details><summary>Run a hypothetical pitch and wet-ball scenario</summary>'+
    note((live?'Current live prefix':'Historical replay · Gujarat Titans vs Royal Challengers Bengaluru')+' · 320 simulated paths. Enter your assumptions. No measured dew probability, publication, learning or API request.')+
    '<form data-whatif data-fixture="'+(live?data.live.id:0)+'" data-state="'+esc(live?s.id:'replay')+'">'+fields.map(([k,l,v,min,max])=>'<label>'+esc(l)+'<input type="number" step="1" required min="'+min+'" max="'+max+'" name="'+k+'" value="'+v+'"></label>').join('')+
    '<button type="submit">Compare paths</button><div role="status"></div></form></details>'
  return panel('Match conditions and research',body+scenario,'ball')
 }
 function draw(){
  clearTimeout(timer)
  const s=data.study, count=(data.replay.engines||[]).filter(x=>x.status==='PASS').length
  box.innerHTML=css+title('AI Engine Health','<div class="actions"><button data-page="Admin">Back to Admin</button><button data-page="Major">Sportmonks Major</button><button data-page="Training">Sixth Sense &amp; automatic learning</button><button data-health="refresh" class="primary">Refresh evidence</button></div>')+
    '<div class="actions">'+chip('Owner only')+chip('Replay engines · '+count+' / 5')+chip('Published · '+s.published)+chip('Independent · '+(s.verified??'Pending')+' / '+s.target)+'</div>'+
    (data.words32?.games?note('Commentary intelligence · '+data.words32.games+' archived matches · '+data.words32.attempts+' score-derived attempts · '+(data.words32.status||'Local replay')+' · Production weight 0. See Automatic learning for source eligibility.'):'')+
   note('Last check '+fmt(data.now)+' · Replay cached for 60 seconds. Session history resets on restart. No additional provider calls.')+
    note('Two-source study '+(s.authorized?'authorized':'inactive')+' · '+s.paired+' receipts. Live weather and licensed news have no published adjustment. No live accuracy or calibration claim.')+
    note('Opening model review · '+(data.learning?.action||'Pending')+(data.learning?.asof?' · '+data.learning.asof:''))+
    registry(data.live.review&&data.live.expires>Date.now()/1000?data.live:data.replay,Boolean(data.live.review&&data.live.expires>Date.now()/1000))+
    contextPanel()+'<div class="pair"><div>'+bundle(data.replay,false)+'</div><div>'+bundle(data.live,true)+'</div></div>'
  if(data.live.expires>Date.now()/1000)timer=setTimeout(()=>{if(box.isConnected)draw()},Math.max(1,Math.ceil(data.live.expires*1000-Date.now())+1))
 }
 data=await get()
 return root=>{
   root.innerHTML='<section id="healthOwner" aria-label="AI Engine Health"></section>'
   box=root.firstElementChild
   box.addEventListener('submit',async e=>{
    const study=e.target.closest('form[data-study]')
    if(study){
     e.preventDefault()
     const f=new FormData(study)
     await experiment(box,{op:'components',revision:+study.dataset.study,review:f.has('review'),
        weights:data.names.map((_,i)=>Number(f.get('w'+i))),enabled:data.names.map((_,i)=>f.has('e'+i))})
     return
    }
    const form=e.target.closest('form[data-whatif]')
    if(!form)return
    e.preventDefault()
    const output=form.querySelector('[role="status"]'),btn=form.querySelector('button')
    output.textContent='Computing…';btn.disabled=true
    try{
     const values=Object.fromEntries([...new FormData(form)].map(([k,v])=>[k,Number(v)]))
     const res=await fetch('/api/activation',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'X-Crease-Client':'web','Content-Type':'application/json'},
       body:JSON.stringify({action:'conditionScenario',fixture:Number(form.dataset.fixture),state:form.dataset.state,values})})
     const t=(await res.json()).stress
     if(!res.ok||!t||t.expires&&Date.now()>=t.expires*1000)throw Error()
     output.innerHTML=note(t.scope)+table(['Outcome','Reference','Scenario'],Object.keys(t.reference).map(k=>[labels[k]||(/^\d+$/.test(k)?'Next '+k+' overs':k),dec(t.reference[k]),dec(t.scenario[k])]))+
       note(t.wet_steps+' of '+t.steps+' simulated future attempts used your wet regime. Probabilities are fractions, score estimates are in runs.')
    }catch{output.textContent='No result. Refresh the current state and check the assumptions.'}
    finally{btn.disabled=false}
   })
   box.addEventListener('click',e=>{
    if(e.target.closest('[data-mix]')){experiment(box,{op:'components'});return}
    if(!e.target.closest('[data-health]')||busy)return
    guard(async()=>{
      busy=true
      try{data=await get();if(box.isConnected)draw()}
      catch(err){box.innerHTML=note('Health check unavailable. Reopen from Admin.');throw err}
      finally{busy=false}
    })
   })
   draw()
 }
}
