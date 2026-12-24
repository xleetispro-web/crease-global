// Loaded only from the owner workspace. Credentials never enter global application state.
export async function openWeather({esc,note,chip,panel,stat,title,table,guard,toast,login}){
 let data,box,selected='',message=''
 const time=v=>v?new Date(v*1000).toISOString().slice(0,19).replace('T',' ')+' UTC':'—'
 const ist=t=>new Date(t*1000).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})+' IST'
 const cash=x=>'₹'+Number(x).toLocaleString('en-IN',{maximumFractionDigits:3})
 const button=(text,attr,on=false)=>'<button type="button" '+attr+(on?' class="primary"':'')+'>'+esc(text)+'</button>'
 const action=(id,text)=>button(text,'data-nw="'+id+'"')
 const send=(text,on=true)=>'<button type="submit"'+(on?' class="primary"':'')+'>'+esc(text)+'</button>'
 const check=(k,label,must=false,on=false)=>'<label class="approval"><input type="checkbox" name="'+k+'" '+(must?'required ':'')+(on?'checked':'')+'> '+esc(label)+'</label>'
 const num=(k,label,v,a,b)=>'<label>'+esc(label)+'<input name="'+k+'" type="number" min="'+a+'" max="'+b+'" value="'+esc(v)+'" required></label>'
 const form=(k,s,att='')=>'<form data-nw-form="'+k+'" '+att+' method="post" autocomplete="off" class="vertical">'+s+'</form>'
 const link=(u,l)=>/^https:\/\/[^/]/.test(u)?'<a href="'+esc(u)+'" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer">'+esc(l)+'</a>':esc(l)
 const safe=s=>note(s)
 const linked=html=>'<p class="note">'+html+'</p>'
 const fields=s=>'<div class="condInputs">'+s+'</div>'
 const buttons=s=>'<div class="actions" style="flex-wrap:wrap">'+s+'</div>'
 async function request(op='status',args={}){
  const options={method:'POST',credentials:'same-origin',cache:'no-store',headers:{'X-Crease-Client':'web','Content-Type':'application/json'},
   body:JSON.stringify({action:'newsWeather',op,args})}
  delete args.secret
  const result=await fetch('/api/activation',options)
  if(result.status===401){login();throw Error('Sign in again')}
  const r=await result.json()
  if(!result.ok)throw Error(r.error||'Review source permissions and limits')
  data=r.setup;message=r.message||''
 }
 await request()
 function gemini(){
  const a=data.ai,saved=a.key==='Saved',audit=a.audit||{},paid=audit.credit||audit.prior_meter,q=audit.queue||{}
  return panel('Gemini · news review',
   '<div class="row wrap">'+chip(a.model)+chip(a.verified?'Probe passed':'Live test pending')+'</div>'+
   safe(a.status+' · '+time(a.last)+' · '+(a.provider_mode?a.used+' calls today · project limits':a.used+' of '+a.limit+' local requests today'))+
   safe(a.enabled?'Scheduled news requested. A successful test, licensed feed and polling allowance are required.':'Scheduled news off.')+
   (audit.prior_meter&&!audit.credit?safe('A metered call exists for this key. Save Existing credits to use it. The old free setting cannot call this project.'):'')+
   (!a.provider_mode&&audit.remaining===0?safe('Shared application quota '+audit.shared+'/'+audit.shared_limit+' · reset 05:30 IST. '+(q.active&&audit.shared_limit?'Existing-credit queue has separate limits.':'No scheduled requests available.')):'')+
   (q.active?safe(q.queued+' eligible items in queue · '+q.rolling+' / '+q.limit+(a.provider_mode?' local calls since Pacific midnight · remaining monthly allowance '+cash(q.available):' calls in 25 hours · paced balance '+cash(q.available))+' · ₹1 held per request until settlement.'):'')+
   (audit.credit?form('geminiQueue',fields(num('rpd','Available project calls per day · 0 unknown, local fallback 5',q.rpd||0,0,10000000)+num('tpm','Available project input TPM · 0 unknown',q.tpm||0,0,1000000000))+
    check('active','Separate existing-credit queue for approved Gemini tasks only. Shared schedule off still stops requests.',false,q.active)+
    check('confirm','I confirm the local safeguards. Google limits still apply. No change to billing or consent expiry.',true)+send('Save queue limits')):'')+
   (audit.blocked_by?safe('Local preflight · '+audit.blocked_by):'')+
   (audit.reset?safe('App counters reset '+ist(audit.reset)+'. Google limits are project-wide. Published daily reset '+ist(audit.project_rpd_reset)+'. Tier and Google project usage are unknown.'):'')+
   (audit.retry?safe('Request cooldown until '+ist(audit.retry)):'')+
   safe('Google Search Grounding off. Automated analysis of grounded results is restricted. No search requests.')+
   (data.research?safe('Live and next 24 hours · '+data.research.eligible+' eligible fixtures · '+data.research.grants+' permitted feeds · unverified leads only, weight 0')+
    data.research.items.map(x=>'<p>'+esc(x.match)+' · '+esc(x.topics.join(', '))+' · '+link(x.url,x.source)+' · '+esc(ist(x.published))+'</p>').join(''):safe('Local topic scan unavailable'))+
   (audit.gemini?safe('Monthly Gemini cap '+cash(audit.gemini.cap)+' · available '+cash(audit.gemini.remaining)+' · held '+cash(audit.gemini.reserved)+' · search and tools off'):'')+
   safe('Hosted AI estimate '+cash(audit.ai_estimate||0)+' · '+(audit.hold_count||0)+' charges awaiting reconciliation · '+(audit.processed||0)+' headline extraction records')+
   (audit.history?.length?'<details><summary>Token usage and checks</summary>'+table(['Time','Operation','Result','In / out','Duration','Estimated'],audit.history.map(v=>[time(v.started),v.kind,v.code+(v.http?' · HTTP '+v.http+' · '+v.reason:''),(v.inputs??'—')+' / '+(v.outputs??'—'),v.ms==null?'—':v.ms+' ms',v.estimate==null?'—':cash(v.estimate)]))+'</details>':'')+
   safe(a.language17?'Hinglish glossary · '+(a.language_report||'Awaiting eligible review'):'Hinglish explanations use local templates.')+
   (a.until?safe('Current approval expires '+time(a.until)):'')+
   form('gemini','<label>Gemini API key<input type="password" data-gemini autocomplete="new-password" autocapitalize="off" maxlength="512" spellcheck="false" '+(saved?'placeholder="Saved · leave blank to keep"':'required placeholder="Enter key here only"')+'></label>'+
   num('limit',a.provider_mode?'Fallback if no project entitlement':'Daily Gemini limit · local safeguard',a.limit,1,100000000)+
   '<label>Project mode<select name="project"><option value="prepaid" '+(paid?'selected':'')+'>Existing credits</option><option value="free" '+(!paid?'selected':'')+'>Unbilled project</option></select></label>'+
   check('consent','I confirm the selected project mode. I authorize synthetic tests and eligible de-identified cues under these limits. Existing credits may incur charges. Unpaid requests may be used by Google to improve its services.',true)+
   check('enabled','Analyze eligible licensed headlines automatically until disabled.',false,a.enabled)+
   check('major','Include active Sportmonks fixtures individually approved for study. Only licensed headlines under this same quota.',false,a.major)+
   check('language17','Allow one shared Gemini wording request after this save, unless disabled. Only preset Hinglish phrases leave this server. No match data. Requires a passed test and available request allowance.',false,a.language17)+
   buttons(send('Save securely')+send('Save & test once',false).replace('type="submit"','type="submit" data-test-free')))+
   (saved?buttons(action('geminiTest','Test once')+(a.enabled||a.language17?action('pause','Pause Gemini'):'')+action('geminiRemove','Remove key')):'')+
   linked('Windows account protection · '+link('https://aistudio.google.com/api-keys','Google AI Studio')+' · '+link('https://ai.google.dev/gemini-api/terms','Terms'))+
   note('No billing changes. A test sends one synthetic example. Names and publisher text stay local. For existing credits the app reserves ₹1 per call. New text estimates use ₹100/USD plus 25% planning headroom for FX, tax and card costs. Credit expiry, balance and invoices are unavailable.'),
   'shield',chip(a.key))
 }
 function readings(t,w){
  if(!t||!t.attempted)return note('No local test yet. A stadium check is separate from a match observation.')
  let out=safe(t.venue+' · '+t.latest+' · received '+time(t.received))+(t.error?safe(t.error):'')
  if(t.latest!=='Fresh')return out+note('Current values unknown.')
  const display=(x,k)=>{const v=x?.values?.[k];return v==null?'Unknown':v+' '+(w.units[k]||'')}
  const labels={air_c:'Temperature',humidity:'Humidity',dew_c:'Dew point',wind_kmh:'Wind',cloud_pct:'Cloud',liquid_rain_mm:'Rain',rain_mm:'Total precipitation',rain_interval_min:'Precipitation window',rain_probability_pct:'Rain probability'}
  return out+table(['Weather','Model estimate','Forecast'],[['Valid time',time(t.estimate?.valid),time(t.forecast?.valid)],...Object.entries(labels).map(([k,l])=>[l,display(t.estimate,k),display(t.forecast,k)])])+
   (t.grid?safe('Model grid '+t.grid.join(', ')):'')
 }
 function weather(){
  const w=data.weather,t=w.test
  selected=selected||t?.venue||w.stadiums[0].venue
  const station=w.stadiums.find(x=>x.venue===selected)||w.stadiums[0]
  const shown=(w.tests||[t]).find(x=>x?.venue===selected)
  const opts=w.stadiums.map(x=>'<option '+(station.venue===x.venue?'selected':'')+'>'+esc(x.venue)+'</option>').join('')
  const available=data.matches.filter(m=>m.venue===selected)
  const formMatch=available.length?form('mapWeather','<label>Active innings<select name="id">'+available.map(m=>'<option value="'+esc(m.id)+'">'+esc(m.name+' · '+m.date+' · '+m.id)+'</option>').join('')+'</select></label>'+
    num('minutes','Refresh interval in minutes',30,15,180)+check('confirm','I checked the ground and coordinates for this match.',true)+
    check('noncommercial','This is private noncommercial use.',true)+check('model_use','Allow experimental condition research.')+buttons(send('Link this stadium'))):note('No verified current innings at this stadium. Linking requires an exact match.')
  return panel('Open-Meteo · stadium weather',
   form('weatherTest','<label>Stadium<select name="venue">'+opts+'</select></label>'+
    linked(link(station.source,'Coordinate source')+' · '+esc(station.lat+', '+station.lon))+
    check('noncommercial','Private noncommercial use only. Run one free check for this stadium.',true)+buttons(send('Test stadium weather')))+
    readings(shown,w)+note('Dew probability · Not estimated. Ground dew and a wet ball require separate reports. Humidity is not a dew probability.')+
    '<details><summary>Match weather and refresh interval</summary>'+formMatch+
    (w.configured.length?table(['Linked innings','Venue','Minutes'],w.configured.map(x=>[x.id,x.venue,x.minutes])):'')+
    (w.stations||[]).map(x=>readings(x,w)).join('')+(w.error?safe(w.error):'')+'</details>'+
    linked('Weather data by '+link('https://open-meteo.com/','Open-Meteo')+' · '+link('https://creativecommons.org/licenses/by/4.0/','CC BY 4.0')+' · model grid estimates and next-hour forecasts.'),
    'sun',chip(shown?.latest||'Untested'))
 }
 function source(r){
  const stories=(r.headlines||[]).map(x=>'<p>'+link(x.url,x.title)+'</p>'+safe(r.label+' · published '+time(x.published)+' · received '+time(x.received))).join('')
  return panel(r.label,
    safe(r.rights)+linked(link(r.terms,'Source terms')+' · '+link(r.url,'RSS'))+
    safe('Last check '+time(r.last)+' · success '+time(r.success))+
    (r.test_only&&!r.ai?note('Connectivity only under the current permissions.'):safe(r.total+' items · '+r.fresh+' fresh · '+r.cricket+' cricket · '+r.matched+' matched reports'))+
    buttons(button('Test feed','data-probe="'+esc(r.id)+'"')+chip(r.enabled?(data.daily?'Scheduled':'Ready · polling off'):'Off')+chip(r.ai?'AI permission recorded':'No AI'))+
    '<details open><summary>Collection and permissions</summary>'+
    form('rss',num('interval','Polling interval · minutes',r.interval,30,1440)+
     check('enabled','I confirm permission for private reading and scheduled collection.',false,r.enabled)+
     (r.can_ai?check('ai','I have written permission for retention, research and Gemini processing under the selected project terms.',false,r.ai)+
     '<label>Written permission reference · required for AI<input name="ai_ref" maxlength="120" autocomplete="off" placeholder="Agreement reference only"></label>':'')+
     buttons(send('Save feed settings')),'data-id="'+esc(r.id)+'"')+'</details>'+
     (stories?'<details><summary>Recent cricket headlines</summary>'+stories+'</details>':''),
    'grid',chip(r.state))
 }
 function review(x){
  const a=x.claim
  const label=[a.category,a.subject,a.claim,a.attribution].filter(Boolean).join(' · ')
  return '<section class="report"><h4>'+esc(label)+'</h4>'+safe(x.fixture+' · '+a.kind+' · '+a.polarity+' · '+a.certainty)+
   link(x.url,x.title)+safe(x.source+' · published '+time(x.published)+' · received '+time(x.received)+' · extracted '+time(x.processed))+
   safe((x.model||'Gemini')+' · '+(a.evidence||'No excerpt')+' · event time unknown · no automatic prediction weight')+
   buttons((x.eligible?button('Confirm reviewed evidence','data-accept="'+x.index+'" data-digest="'+esc(x.digest)+'"'):'')+
   button('Dismiss','data-reject="'+x.index+'" data-digest="'+esc(x.digest)+'"'))+'</section>'
 }
 function draw(){
  const b=data.budget
  const metrics=stat('Shared requests today',data.provider_mode?data.used+' · provider limits':data.used+' / '+(data.daily||'Off'))+stat('Monthly estimate',cash(b.estimated))+stat('Monthly ceiling',cash(b.cap))+stat('Alert threshold',cash(b.alert_inr)+' · '+b.alert+'%')
  box.innerHTML=title('News & Weather Setup',button('Back to Admin','data-page="Admin"'))+
   buttons(chip(data.offline?'Offline mode':data.daily?'Shared polling enabled':'Shared polling off')+chip(b.level)+action('status','Refresh status')+button('Budget controls','data-page="Laboratory"')+button('Shared limits & sources','data-page="Activation"')+button('Sportmonks Major','data-page="Major"'))+
   '<div class="metrics">'+metrics+'</div>'+
   (message?'<p role="status">'+esc(message)+'</p>':'')+
   note(data.provider_mode?'Zero pauses shared scheduled feeds. Positive values use provider quotas and authorized credit. Sportmonks has its own activation switch. Offline mode blocks all connections.':'At zero daily allowance, scheduled news and weather stop. Manual free checks are available only while shared usage is below six requests per UTC day. The Sportmonks Major trial has separate polling approval. Live trial weather uses its own free allowance. Offline mode blocks all connections.')+
   '<details><summary>Shared request limits and budget</summary>'+
   form('limits',fields(num('daily',data.provider_mode?'Shared scheduling · zero off, positive on':'Scheduled requests per UTC day',data.daily,0,10000000)+num('cap','Monthly ceiling · INR',b.cap,0,b.ceiling??9000)+num('alert','Alert at %',b.alert,1,100))+
     note('Owner ceiling '+cash(b.ceiling??9000)+' monthly. Current alert '+cash(b.alert_inr)+'.')+
     check('confirm','I checked all existing sources. Raising the shared limits can start previously approved workers.',true)+buttons(send('Save shared limits')))+'</details>'+
   '<div class="pair">'+gemini()+weather()+'</div>'+
   panel('News review',note('Only new, matched and explicitly licensed headlines qualify. Review the original report, player, venue, fixture date and scorer. Corroboration and forecast cutoffs still apply. Player form comes from prior match statistics.')+
    (data.queue.length?data.queue.map(review).join(''):note('No claims awaiting review.')),'ball',chip(data.queue.length+' waiting'))+
   '<h2>RSS sources</h2><div class="pair">'+data.rss.map(source).join('')+'</div>'
 }
 async function perform(op,args={}){
  await request(op,args)
  draw()
  if(message)toast(message)
 }
 return root=>{
  root.innerHTML='<section id="nwOwner"></section>';box=root.firstElementChild
  draw()
  box.addEventListener('change',e=>{
   if(e.target.name==='venue'){
    selected=e.target.value
    const tmp=document.createElement('div');tmp.innerHTML=weather()
    e.target.closest('article').replaceWith(tmp.firstElementChild)
   }
  })
  box.addEventListener('submit',e=>{
   e.preventDefault();e.stopPropagation()
   const f=e.target,op=f.dataset.nwForm,q=Object.fromEntries(new FormData(f)),test=e.submitter?.hasAttribute('data-test-free')
   guard(async()=>{
    if(op==='gemini'){
     const field=f.querySelector('[data-gemini]')
     const params={secret:field.value.trim(),limit:+q.limit,free:q.project==='free',prepaid:q.project==='prepaid',consent:!!q.consent,enabled:!!q.enabled,major:!!q.major,language17:!!q.language17}
     field.value=''
     await perform(op,params)
     if(test)await perform('geminiTest',{confirm:true})
    }else if(op==='geminiQueue')await perform(op,{active:!!q.active,rpd:+q.rpd,tpm:+q.tpm,confirm:!!q.confirm})
    else if(op==='limits')await perform('limits',{month:data.budget.month,daily:+q.daily,cap:+q.cap,alert:+q.alert,confirm:!!q.confirm,higher:!!q.higher})
    else if(op==='rss')await perform(op,{id:f.dataset.id,enabled:!!q.enabled,interval:+q.interval,ai:!!q.ai,ai_ref:q.ai_ref||''})
    else if(op==='weatherTest')await perform(op,{venue:q.venue,noncommercial:!!q.noncommercial,confirm:true})
    else if(op==='mapWeather')await perform(op,{id:q.id,noncommercial:!!q.noncommercial,confirm:!!q.confirm,minutes:+q.minutes,model_use:!!q.model_use})
   })
  })
  box.addEventListener('click',e=>{
   const b=e.target.closest('button[type=button]')
   if(!b||b.dataset.page)return
   const d=b.dataset
   guard(async()=>{
    if(d.nw==='status')return perform('status')
    if(d.probe){if(confirm('Use one private, noncommercial RSS connection check?'))await perform('rssTest',{id:d.probe,confirm:true});return}
    if(d.digest){
     if(d.accept&&!confirm('I verified the original publication, article rights, player, team, attribution, fixture, venue and timestamp. Record this evidence for future research?'))return
     return perform('review',{digest:d.digest,index:+(d.accept??d.reject),accept:d.accept!==undefined,confirm:true})
    }
    if(d.nw==='geminiRemove'&&!confirm('Remove this local credential and stop analysis?'))return
    if(d.nw==='geminiTest'&&!confirm(data.ai.audit?.credit?'Send one synthetic example using existing credits?':'I confirm billing remains disabled. Send one free synthetic example?'))return
    await perform(d.nw,{confirm:true})
   })
  })
 }
}
