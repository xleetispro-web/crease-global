// Passwords never enter this panel. The existing DPAPI form handles credentials.
export function mount(root,{esc,note,chip,panel,stat,table,guard,toast,login}){
 if(!root)return
 let busy=false
 const clock=t=>new Date(t).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})+' IST'
 function report(r){
  if(!r)return ''
  const result=stat('HTTP',r.http??'Unavailable')+note(r.reason)
  return panel('Last manual check',result+(r.fields?
   stat('Received',clock(r.received*1000))+stat('Request and checks',r.ms+' ms')+
   stat('Reported level',r.level)+stat('Delivery events',r.delivery_events)+stat('Other parameter events',r.other_parameter_events)+
   stat('Times present and ordered',r.times_in_order?'Yes':'Unconfirmed')+
   table(['Conditions field','Present'],Object.entries(r.fields).map(([k,v])=>[k.replaceAll('_',' '),v?'Yes':'No']))+
   table(['Per-delivery field','Count'],Object.entries(r.counts).map(([k,v])=>[k.replaceAll('_',' '),v+' / '+r.delivery_events]))+
   note('Counts describe this response only. Edge and play miss count those recorded outcomes. Boolean fields count valid values including false. Missing or unrecognised codes are excluded.')+
   note('Pitch coordinates lack confirmed units and orientation. Time order cannot prove stadium latency. Commentary origin and scorer independence are unverified. No training or forecast weight.'):''))
 }
 function render(s){
  const active=s.status==='Approved'
  const m=s.meter
  const limits=m?note('Rolling 30 days · '+m.used+' / '+m.limit+' account requests tracked locally · '+m.reserve+' held back · '+m.hourly+' / '+m.hour+' this hour.')+
    note('Diagnostic attempts · '+m.attempts+(m.maximum?' / '+m.maximum:'')+' · fixtures '+m.fixtures+(m.sample?' / '+m.sample:'')+' · available before cooldown, budget and shared limits '+m.available)+
    (m.wait_until?note('Earliest retry · '+clock(m.wait_until*1000)):''):''
  const j=s.alignment27
  const paired=j?.accepted?note(j.accepted+' paired deliveries · median Sportmonks update minus Sportradar event '+j.median_update_difference+' s · '+j.negative+' negative differences. Agreement only. Missing fields: '+Object.entries(j.missing).map(([k,n])=>k+' '+n).join(', ')):note(j?.held?'Paired research unavailable. Review permissions.':'No retained paired observations. Matching accuracy and independent timing unavailable.')
  const a=s.allowance27
  const scheduler=panel('Automatic free trial · private field counts',
   note('Use the confirmed Marketplace allowance across all routes. Look up unseen timelines only. Slow down on empty schedules and respect provider cooldowns.')+
   (a?(a.reason?note(a.reason):note('Owner-confirmed '+a.limit+' / '+a.period+' days · used in last 24 h '+a.day+' · available before cooldown '+a.available+' · remaining '+a.remaining_after_reserve+' · expiry '+clock(a.expires)))+'<button type="button" data-op="stop27">Stop automatic sampling</button>':note('Off. No quota inferred from the key.'))+
   '<form data-audit27><div class="condInputs"><label>Marketplace period<select name="period"><option value="30">Rolling 30 days</option><option value="1">Daily only, confirmed</option></select></label><label>Included requests per period<input type="number" min="3" max="1000000" name="limit" required></label><label>Unused calls allocated to this app<input type="number" min="3" max="1000000" name="remaining" required></label><label>Trial expiry, local time<input type="datetime-local" name="expires" required></label></div>'+
   '<label><input type="checkbox" name="included" required>I checked Cricket v2 trial details, all applicable limits, at least 1 QPS, permission to retain aggregate counts and no overages. Start automatic checks. Refresh this snapshot when exhausted.</label><button type="submit">Enable included field checks</button></form>')
  const actions='<div class="actions">'+chip('Key · '+s.key)+chip(s.status)+
    (s.offline?chip('Offline'):'')+
    (active?'<button type="button" class="primary" data-op="probe">Test one timeline</button>':'')+
    (s.status!=='Off'?'<button type="button" data-op="disable">Disable diagnostic</button>':'')+'</div>'
  const docs='<a href="https://developer.sportradar.com/cricket/reference/cricket-match-timeline" target="_blank" rel="noopener noreferrer">Timeline reference</a>'
  const form=`<form autocomplete="off" method="post">
   <div class="condInputs">
    <label>Existing included access<select name="plan" required><option value="">Select plan</option><option value="trial">Trial</option><option value="prepaid">Prepaid production</option></select></label>
    <label>Match route ID<input name="match" placeholder="sr:match:…" pattern="sr:match:[1-9][0-9]{0,14}" required></label>
    <label>Confirmed response ID<input name="event" placeholder="sr:sport_event:… or sr:match:…" pattern="sr:(sport_event|match):[1-9][0-9]{0,14}" required></label>
    <label>Approved cap per 30 days<input name="limit" type="number" min="1" max="10000000" required></label>
    <label>Hourly cap<input name="hour" type="number" min="1" max="2000" required></label>
    <label>Permission reference<input name="rights_ref" maxlength="120" placeholder="Agreement reference only" required></label>
    <label>Expiry · up to 30 trial or 31 prepaid days · local time<input name="expires" type="datetime-local" required></label>
   </div>
   <label class="approval"><input type="checkbox" name="approved" required>I have permission to read this fixture for private field checks and verified both provider IDs.</label>
   <label class="approval"><input type="checkbox" name="included" required>Requests are included, without overages. Any prepaid fee is already recorded in this month's budget.</label>
   <div class="actions"><button type="submit">Approve diagnostic only</button><button class="primary" type="submit" data-once>Save &amp; test once</button></div>
  </form>`
  root.innerHTML=scheduler+paired+panel('Sportradar Cricket v2 · field coverage',actions+
    (active?stat('Approved route',s.match)+stat('Expires',clock(s.expires))+limits:'')+
    note('Manual diagnostic only. Provider quota mode uses the confirmed account balance across authorized routes. Legacy profiles without this mode retain pilot controls. Enter a lower quota if others share the account. Actual access and expiry must be confirmed with the supplier.')+
    note('Save the encrypted Sportradar credential under API keys and set the shared daily allowance there. Use provider IDs from the licensed schedule and mapping. '+(active?'Select Test one timeline for a single request.':'Approval makes no request.'))+
    note('Manual timeline approval never enables polling or a second scoring vote. Configure independently qualified feeds separately in Cricket. Raw responses stay in memory. Disable removes this diagnostic approval only.')+
    docs+report(s.probe)+(s.key==='Saved'?'<details '+(active?'':'open')+'><summary>'+(active?'Replace approval':'Authorize one fixture')+'</summary>'+form+'</details>':''),'shield')
 }
 async function run(op,args={}){
  if(busy)return
  busy=true
  try{
   const r=await fetch('/api/activation',{method:'POST',credentials:'same-origin',cache:'no-store',
     headers:{'Content-Type':'application/json','X-Crease-Client':'web'},body:JSON.stringify({action:'radar19',op,...args})})
   if(r.status===401){login();return}
   const obj=await r.json()
   if(!r.ok)throw Error(obj.error||'Diagnostic unavailable')
   if(root.isConnected)render(obj.radar)
   return true
  }catch(e){toast(e.message||'Diagnostic unavailable')}
  finally{busy=false}
 }
 root.addEventListener('submit',e=>{
  e.preventDefault();e.stopPropagation()
  const q=Object.fromEntries(new FormData(e.target))
  if(e.target.hasAttribute('data-audit27')){
    guard(()=>run('enable27',{limit:+q.limit,remaining:+q.remaining,period:+q.period,included:!!q.included,expires:new Date(q.expires).toISOString()}))
    return
  }
  const test=e.submitter?.hasAttribute('data-once')
  if(test&&!confirm('Approve this fixture and spend one included request for the timeline field check?'))return
  guard(async()=>{
   const ok=await run('approve',{cfg:{...q,approved:!!q.approved,included:!!q.included,limit:+q.limit,hour:+q.hour,expires:new Date(q.expires).toISOString()}})
   if(ok&&test&&root.isConnected)await run('probe',{confirm:true})
  })
 })
 root.addEventListener('click',e=>{
  const op=e.target.closest('button')?.dataset.op
  if(!op)return
  e.stopPropagation()
  if(op==='probe'&&!confirm('Use one included request for this approved match?'))return
  guard(()=>run(op,op==='stop27'?{}:{confirm:true}))
 })
 root.innerHTML=note('Checking local permissions…')
 return run('status')
}
