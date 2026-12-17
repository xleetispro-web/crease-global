// Private fixture-detail controls. No third-party requests or local credential storage.
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c])
const time=t=>t?new Date(t*1000).toLocaleString('en-GB',{timeZone:'Asia/Kolkata'})+' IST':'Unknown'
const words=s=>s.replaceAll('_',' ')
const flags=['ground_dew','wet_ball','wet_outfield','rain_wetness','drying','ball_replaced','cracks','grass','holding_up','uneven_bounce']
const enums={pitch:['dry','damp','flat','slow','spin','seam','balanced'],strip_usage:['fresh','used'],
 fitness:['injured','fit','unavailable','available','recovering from injury'],style:['spin','pace','cutters'],intent:['attacking','defensive'],
 form:['in form','out of form'],technique:['changed stance','changed grip','changed action','shortened run up']}
for(const f of ['turn','movement','grip','pace','bounce'])enums[f]=['low','normal','high']
const numeric={boundary_short_m:[15,150],boundary_long_m:[15,150],ball_age:[0,1200],strip_id:[1,999]}
const options=values=>values.map(v=>'<option value="'+esc(v)+'">'+esc(words(v))+'</option>').join('')
const category=['Direct observation','Official report','Commentary','Curator interview','Captain interview','Player interview','End of innings interview','Expert opinion','Former player opinion','News report','Pitch report']
const select=(label,name,opts)=>'<label>'+label+'<select required name="'+name+'">'+opts+'</select></label>'
const input=(label,name,attrs='required maxlength="80"')=>'<label>'+label+'<input name="'+name+'" '+attrs+'></label>'
function entry(f,s){
 const players='<option value="0">No player</option>'+(s.players||[]).map(p=>'<option value="'+esc(p.player_id)+'">'+esc(p.name)+' · '+esc(p.player_id)+'</option>').join('')
 const dates='type="datetime-local" step="1" required'
 return '<button type="button" data-evidence="open">Record permitted observation</button>'+
  '<dialog style="max-width:min(94vw,620px);max-height:90vh;border:none;border-radius:16px;padding:20px"><form autocomplete="off" data-observation>'+
  '<div class="row"><strong>Private evidence · '+esc(f.title)+'</strong><button type="button" data-evidence="close">Close</button></div>'+
  '<p>'+esc(f.venue)+' · innings '+esc(f.innings)+' · '+esc(s.count)+' recorded deliveries. Do not submit score details or information about a later delivery.</p>'+
  select('Original source','category',options(category))+
  input('Original publisher or observer','publisher')+input('Source or transcript ID · no URLs or credentials','reference')+
  input('Permission reference · required for published material or text extraction','permission','maxlength="80"')+
  input('Optional article link · HTTPS only, no tracking or access codes. Never fetched.','url','type="url" maxlength="350"')+
  input('Speaker · required for quotes and opinions','speaker','maxlength="80"')+
  select('Observation','field',options(['pitch'])+'<option value="extract">Extract permitted phrases locally</option>'+options([...Object.keys(enums).filter(k=>k!=='pitch'),...flags,...Object.keys(numeric)]))+
  '<div data-value></div>'+select('Select one player for player evidence only','player',players)+
  '<details data-vocabulary><summary>Accepted report phrases</summary><p>Ground · '+esc((s.phrases?.ground||[]).join(' · '))+'</p>'+
  '<p>Player · '+esc((s.phrases?.player||[]).join(' · '))+'</p></details>'+
  '<p data-phrase></p>'+input('Matching phrase or permitted extract','excerpt','required maxlength="240"')+
  input('Observation time · IST','claimed',dates)+input('First publication or direct observation · IST','published',dates)+
  input('Valid minutes after observation','minutes','type="number" min="1" max="180" value="15" required')+
  '<label><input type="checkbox" required name="rights"> I have permission for this source, private local processing, minimal excerpt storage and permanent research audit records. Revocation stops new use. No AI sharing, training or redistribution.</label>'+
  '<label><input type="checkbox" required name="safe"> I verified this match, date, ground and innings. This source reveals no later outcome and is not a postmatch report.</label>'+
  '<p role="status"></p><button type="submit">Save local evidence</button></form></dialog>'
}
export function evidenceForm(f){
 const s=f?.evidence
 if(!s)return ''
 const list=(s.reports||[]).map(r=>'<li><b>'+esc(words(r.field))+' · '+esc(r.value)+'</b> · '+esc(r.status)+'<br>'+
   esc(r.category)+' · '+esc(r.publisher)+' · '+esc(r.reference)+(r.speaker?' · '+esc(r.speaker):'')+' · '+esc(r.excerpt)+'<br>'+
   (r.player?'Player · '+esc(r.player.name)+' ('+esc(r.player.player_id)+')<br>':'')+
   (r.url?esc(r.url)+'<br>':'')+(r.permission?'Permission · '+esc(r.permission)+'<br>':'')+
   esc(r.parser||'Owner selection')+' · '+esc(r.confidence)+'<br>'+
   'Observed '+time(r.claimed)+' · published '+time(r.published)+' · received '+time(r.received)+' · expires '+time(r.expires)+' '+
   '<button type="button" data-evidence="revoke" data-proof="'+esc(r.proof)+'">Revoke</button></li>').join('')
 const met=(s.weather||[]).map(w=>'<p>Open-Meteo '+esc(w.kind)+' · '+time(w.valid)+' · received '+time(w.received)+' · issue time '+time(w.issued)+'<br>'+
  Object.entries(w.values).map(([k,v])=>esc(words(k))+' '+esc(v)+' '+esc(w.units[k])).join(' · ')+'<br>'+esc(w.uncertainty)+'</p>').join('')
 const refs=(s.references||[]).map(r=>'<li>'+esc(r.source)+' · '+esc(r.category)+' · '+esc(r.claim)+' · '+time(r.received)+' · '+esc(r.proof.slice(0,12))+'</li>').join('')
 return '<section class="card" data-observations data-fid="'+esc(f.id)+'" data-binding="'+esc(s.binding)+'" data-count="'+esc(s.count)+'" data-anchor="'+esc(s.anchor)+'">'+
  '<h3>Today’s strip and conditions</h3><p>'+esc(s.status)+' · atmospheric dew probability not estimated. A model grid does not establish a wet ball.</p>'+
  '<p>Owner evidence stays local. Eligible phrases update the experimental record only. Opinions are display only. Gemini calls and forecast weight from these submissions are both zero.</p>'+
  met+(refs?'<ul>'+refs+'</ul>':'')+(list?'<ul>'+list+'</ul>':'<p>No active owner observations.</p>')+
  (s.binding?entry(f,s):'')+'</section>'
}
function sync(form,reset){
 const field=form.elements.field.value,player=form.elements.player
 const extract=field==='extract',source=form.elements.category.value
 form.elements.permission.required=extract||source!=='Direct observation'||!!form.elements.url.value
 form.elements.speaker.required=/interview|opinion/.test(source)
 form.querySelector('[data-vocabulary]').hidden=!extract
 if(reset){
  form.querySelector('[data-value]').innerHTML=extract?'':numeric[field]?input('Whole number','value','type="number" required min="'+numeric[field][0]+'" max="'+numeric[field][1]+'"'):
   select('Reported value','value',options(enums[field]||['yes','no']))
  player.disabled=!extract&&!['style','intent','fitness','technique','form'].includes(field)
  player.value='0'
  form.elements.excerpt.value=''
  form.elements.excerpt.maxLength=extract?240:100
  const short=['ground_dew','wet_ball','wet_outfield','rain_wetness','drying','ball_replaced','ball_age','grip','movement','intent'].includes(field)
  form.elements.minutes.max=short?'15':'180'
  form.elements.minutes.value='15'
 }
 if(extract){
  form.querySelector('[data-phrase]').textContent='Enter up to five matching phrases separated by semicolons, for example “dry pitch; low bounce”. Use one field per phrase. Submit ground and player evidence separately. Short-lived conditions expire in at most 15 minutes.'
  return
 }
 const v=form.elements.value.value
 const phrase=numeric[field]?words(field.replace(/_m$/,''))+' '+v+(field.endsWith('_m')?' m':''):
  flags.includes(field)?(v==='yes'?'':'no ')+words(field):!player.disabled?v:v+' '+(field==='strip_usage'?'strip':field)
 form.querySelector('[data-phrase]').textContent='Accepted phrase only if supported by your source · '+phrase
}
export function wireEvidence(box,request,refresh){
 box.addEventListener('click',async e=>{
  const b=e.target.closest('[data-evidence]')
  if(!b)return
  const s=b.closest('[data-observations]'),dlg=s.querySelector('dialog')
  if(b.dataset.evidence==='open'){sync(dlg.querySelector('form'),true);dlg.showModal()}
  else if(b.dataset.evidence==='close')dlg.close()
  else if(confirm('Stop using this observation for new forecasts? Existing audit records remain unchanged.')){
   try{await request({action:'situationEvidence',op:'revoke',fixture:+s.dataset.fid,proof:b.dataset.proof,confirm:true});await refresh()}
   catch{alert('Revocation was not confirmed. Check the owner session and refresh.')}
  }
 })
 box.addEventListener('input',e=>{
  const f=e.target.closest('form[data-observation]')
  if(f&&['field','value','category','url'].includes(e.target.name))sync(f,e.target.name==='field')
 })
 box.addEventListener('submit',async e=>{
  const f=e.target.closest('form[data-observation]')
  if(!f)return
  e.preventDefault()
  const d=f.closest('[data-observations]').dataset,q=Object.fromEntries(new FormData(f))
  const status=f.querySelector('[role="status"]'),btn=f.querySelector('button[type="submit"]')
  const extract=q.field==='extract'
  if(extract)delete q.field
  else if(!f.elements.player.disabled&&!+q.player){status.textContent='Select the exact player.';return}
  btn.disabled=true
  try{
   const result=await request({...q,action:'situationEvidence',op:extract?'extract':'add',fixture:+d.fid,binding:d.binding,position:+d.count,anchor:d.anchor,
    claimed:Date.parse(q.claimed+'+05:30')/1000,published:Date.parse(q.published+'+05:30')/1000,
    player:+q.player||0,minutes:+q.minutes,rights:!!q.rights,safe:!!q.safe,
    ...(extract?{}:{value:numeric[q.field]?+q.value:flags.includes(q.field)?q.value==='yes':q.value})})
   if(result.duplicate)alert('This evidence was already recorded. The original expiry remains unchanged.')
   f.closest('dialog').close()
   await refresh()
  }catch{status.textContent='Save not confirmed. Check permission, link, time and speaker. Use only accepted phrases. Select a player for player claims only. Refresh if the fixture changed.'}
  finally{btn.disabled=false}
 })
}
