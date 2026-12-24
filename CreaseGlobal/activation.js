// Lazy-loaded from Admin. No credential is stored in page state, URLs or browser storage.
// Keep token text in the masked control only. No automatic clipboard access.
function checkSportmonks(field,message=''){
 const value=field.value.replace(/^[\s\x00-\x1f\x7f\u200b]+|[\s\x00-\x1f\x7f\u200b]+$/g,'')
 if(field.value!==value)field.value=value
 const ready=/^[a-zA-Z0-9._~-]{8,512}$/.test(value)
 const issue='Enter the token only, without quotes, spaces or a URL.'
 field.setCustomValidity(value&&!ready?issue:'')
 field.form.querySelector('[data-token-status]').textContent=message||(value?
  value.length+' characters · '+(ready?'Format OK. Select Save key.':issue):
  'Paste here with Ctrl+V or right-click → Paste.')
 return ready
}
async function pasteSportmonks(field){
 const before=field.value
 field.focus()
 try{
  const input=await navigator.clipboard.readText()
  if(!field.isConnected||field.value!==before)return
  if(input)field.value=input
  checkSportmonks(field,input?'':'Clipboard empty. Copy the token and paste here.')
 }catch{
  if(field.isConnected&&field.value===before)checkSportmonks(field,'Use Ctrl+V or right-click → Paste in the masked field.')
 }
}
export async function openSetup({esc,note,chip,panel,stat,title,table,guard,toast,login}){
 const names={opencricket:'OpenCricket · schedules',sportradar:'Sportradar Cricket v2',sportmonks:'Sportmonks Cricket v2',openmeteo:'Open-Meteo customer',gnews:'GNews',telegram:'Telegram BotFather'}
 const pages={keys:'Overview & API keys',support:'Gemini, RSS & weather',radar:'Timeline checks',cricket:'Paired cricket',weather:'Weather mappings',commentary:'Commentary',news:'Sports news',telegram:'Telegram',checks:'Checks'}
 let screen='keys',box,s,coverage,diagnostic,trial
 const input=(n,t,type='text',v='',extra='')=>`<label>${esc(t)}<input name="${n}" type="${type}" value="${esc(v)}" autocomplete="off" ${extra}></label>`
 const txt=(n,t,h='')=>input(n,t,'text','','required maxlength="160" placeholder="'+esc(h)+'"')
 const choice=(n,t,opts)=>`<label>${esc(t)}<select name="${n}" required>${Object.entries(opts).map(([v,label])=>`<option value="${esc(v)}">${esc(label)}</option>`).join('')}</select></label>`
 const number=(n,t,v,a,b,extra='')=>input(n,t,'number',v,`required min="${a}" max="${b}" ${extra}`)
 const check=(n,t,req=false)=>`<label class="approval"><input type="checkbox" name="${n}" ${req?'required':''}> ${esc(t)}</label>`
 const btn=(t,attr='',on=false)=>`<button type="button" ${attr} class="${on?'primary':''}">${esc(t)}</button>`
 const submit=t=>`<button class="primary" type="submit">${esc(t)}</button>`
 const fields=body=>`<div class="condInputs">${body}</div>`
 const form=(k,b,action='Save and enable')=>`<form data-config="${k}" autocomplete="off">${b}<div class="actions">${submit(action)}</div></form>`
 const stage=k=>chip(s[k]?.state||'Off')
 const expiry=(prefix='')=>input(prefix+'expires','Approval expires · local time','datetime-local','','required')
 const match=()=>input('id','Live innings ID','text','','required list="liveIds" pattern="live-[a-z0-9_\\-]{1,48}" placeholder="live-wire-match-1"')
 const access=()=>fields(choice('plan','Rights',{'':'Choose access',free:'Authorized free use',prepaid:'Existing paid plan'})+txt('rights_ref','Permission reference')+expiry())+
  check('approved','I have permission for this source, fixture, storage and intended use.',true)+check('no_overage','For paid access I confirm prepaid service with no extra charges.')
 const approved=()=>fields(txt('rights_ref','Permission reference')+expiry())+check('approved','I approve the intended use, retention and disclosure of these fixture terms.',true)
 const stop=(k,n='')=>btn('Disable'+(n?' '+n:''),`data-stop="${k}" data-source="${esc(n)}"`)
 const list=k=>{
  let rows=s[k]?.items||[]
  return rows.map(r=>`<div class="accessrow"><b>${esc(r.name)}</b>${chip(r.enabled?r.valid?'Configured':'Review':'Off')}<span>${esc((r.ids||[]).join(', '))}</span>${r.enabled?stop(k,k==='weather'?'':r.name):''}</div>`).join('')
 }
 async function request(data){
  const res=await fetch('/api/activation',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'X-Crease-Client':'web','Content-Type':'application/json'},body:JSON.stringify(data)})
  if(res.status===401){login();throw Error('Please sign in again')}
  const ret=await res.json()
  if(!res.ok)throw Error(ret.error||'Setup request failed')
  if(ret.trial){trial=ret.trial;return}
  s=ret.status
  coverage=ret.coverage
  if(coverage?.radar)trial=coverage.radar.last_trial||null
  diagnostic=ret.diagnostic
  if(ret.message)toast(ret.message)
 }
 await request({action:'coverage20'})
 const when=t=>t?new Date(t*1000).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})+' IST':'Unknown'
 const cash=v=>'₹'+Number(v).toLocaleString('en-IN',{maximumFractionDigits:3})
 function overview(){
  if(!coverage)return ''
  const {budget:b,major:m,ai:a,radar,weather:w,rss}=coverage
  const funds='<div class="metrics">'+stat('Monthly ceiling',cash(b.cap))+stat('Alert',cash(b.cap*b.alert/100))+stat('Counted',cash(b.estimated))+stat('Remaining',cash(b.remaining))+'</div>'
  const controls='<div class="actions"><a class="primary" href="/admin/budget#sources40">All API switches &amp; permissions</a>'+btn('Budget controls','data-page="Laboratory"')+btn('Sportmonks controls','data-page="Major"')+btn('News & Weather Setup','data-screen="support"')+btn('Sportradar pilot','data-screen="radar"')+'</div>'
  const check=diagnostic?note('Last one-page test · HTTP '+(diagnostic.http??'Unknown')+' · '+diagnostic.ms+' ms · '+(diagnostic.count==null?'No usable fixture list':diagnostic.count+' fixtures · '+diagnostic.scorecards+' with both scorecards · '+diagnostic.with_score+' / '+diagnostic.deliveries+' delivery scores. Empty responses cannot establish competition rights.')):''
  const active=['Sportmonks Major',m.status,when(m.last_ok),m.requests_today+' trial calls today · '+(s.provider_mode?'provider quotas':m.hour_left+' local hourly calls left')]
  const audit27=radar.saved27||radar.allowance27
  const lines=[active,['Sportradar',audit27?(audit27.reason||audit27.paused?'Sampling paused':'Sampling enabled'):radar.status,audit27?'Field counts only':'Manual only',audit27?(audit27.reason||audit27.day+' used in 24 h · '+audit27.balance+' estimated left · expiry '+when(audit27.accountExpiry)):'Set up Cricket v2 usage in APIs → Automatic checks']]
  if(a)lines.push([a.model,(a.enabled?'Enabled':'Paused')+' · '+a.status,when(a.last),a.used+' / '+a.limit+' local today · '+(a.verified?'Prior probe passed':'Probe unverified')])
  if(w)lines.push(['Open-Meteo',w.latest+' · setup test',when(w.received),m.weather_today+' trial weather calls today · latest request '+when(coverage.last_weather_attempt)])
  for(const feed of rss||[])lines.push([feed.label,feed.enabled?feed.state:'Off',when(feed.success),feed.ai?'AI allowed · '+feed.matched+' matched':'AI off · use API switches → Reader & AI'])
  return funds+controls+panel('Connections and allowances',table(['Service','State','Last sync or test','Evidence'],lines)+
    note(s.provider_mode?'Provider quotas active for authorized feeds. Zero still pauses shared scheduling. Monthly spending controls remain active.':'Shared requests left today · '+Math.max(0,s.daily-s.used)+' · resets 05:30 IST. Actual provider balances, commercial rights and account-wide consumption are unconfirmed.')+
    (coverage.support_error?note(coverage.support_error):'')+
    '<details><summary>Monthly commitments and usage · '+esc(b.month)+'</summary>'+
    table(['Service','Calls','Fixed','Metered','Reserved','Counted','Invoice entered'],b.services.map(v=>[v.label,v.calls,cash(v.fixed),cash(v.metered),cash(v.reserved),cash(v.estimated),v.actual==null?'Unknown':cash(v.actual)]))+
    note('Gemini · '+cash(b.gemini.remaining)+' remaining of '+cash(b.gemini.cap)+' · tools disabled · uncommitted headroom '+cash(b.uncommitted))+
    note('The app cannot prevent external renewals. Server and ChatGPT costs sit outside this budget.')+'</details>','shield',chip(b.level))+
    panel('Sportmonks coverage',check+
    note(m.counts.Live+' live · '+m.counts.Upcoming+' upcoming · '+m.counts.Completed+' completed. Latest livescore request '+(m.http_ms==null?'unavailable':m.http_ms+' ms')+'. Delivery latency unknown. Last reported endpoint allowance '+(m.remaining??'unknown')+' · reset '+when(m.reset)+'.')+
    note(s.provider_mode?'Sportmonks · 2,000 per endpoint per hour. Last reported balance '+(m.remaining??'unknown')+'.':'Local automatic headroom today · '+m.automatic_left+'. Manual checks left under separate read limits · '+Math.min(m.manual_left,m.hour_left,Math.max(0,s.daily-s.used))+'. Use the cached results first.')+
    note('Private access ends '+(m.access_end||m.trial_end)+'. Renewal '+m.renewal+'.')+
    (m.fields.length?table(['League / season','Group','Received','Attempts','Lineup entries','Data checks'],m.fields.map(f=>[f.competition+' / '+(f.season??'Unknown'),f.format+' · '+f.gender,when(f.received),f.deliveries,f.lineup,f.eligible?'Eligible':f.consistent?'Held':'Incomplete'])):note('No active detail available to inspect.'))+
    note('Up to 25 live fixtures shown. Counts describe received records. Eligibility still depends on the individual forecast checks.')+
    '<details><summary>Competition catalogue · '+m.coverage.length+' labels</summary>'+
    table(['Competition','Cached fixtures'],m.coverage.map(v=>[v.name,v.count]))+
    note('Missing from catalogue · '+(m.missing.join(', ')||'None on the watch list'))+
    note('A listing cannot prove delivery access. SMAT, Ranji and Vijay Hazare have gaps in the published ball-by-ball coverage.')+'</details>','ball',chip(m.enabled?'Enabled':'Off'))
 }
 function trialReport(){
  if(!trial)return ''
  const {schedule:r,timeline:t,meter:m}=trial
  const info=a=>'HTTP '+(a.http??'unknown')+' · '+(a.ms==null?'timing unavailable':a.ms+' ms')+' · '+a.reason
  const counts=d=>Object.entries(d).map(([k,v])=>k+' '+v).join(' · ')
  return panel('Sportradar trial · '+new Date(trial.attempted*1000).toISOString()+' · quota at test time',
    note((trial.automatic?'Automatic field audit · ':'One-time evaluation · ')+when(trial.attempted))+
    (r?stat('Daily schedule',info(r)):'')+
    (r?.formats?stat('Scheduled events',r.fixtures+' · '+r.tournaments+' tournament IDs')+stat('Formats',counts(r.formats)||'None')+
     stat('Status',counts(r.statuses)||'None')+stat('Declared coverage',counts(r.levels)||'Unknown'):'')+
    (t?stat('Match timeline',info(t)):note('No timeline request completed.'))+
    (t?.fields?stat('Level and deliveries',t.level+' · '+t.delivery_events)+stat('All event clocks present and ordered',t.times_in_order?'Yes':'Unconfirmed')+
     note('Coded observations only. Pitch coordinates do not prove measured line, length or speed. Event age includes time between deliveries. No identity pairing, training or independent vote.')+
       stat('Latest event age at receipt',t.last_event_age_s==null?'Unavailable':t.last_event_age_s+' s')+
     table(['Recognised delivery field','Present'],Object.entries(t.counts).map(([k,v])=>[k.replaceAll('_',' '),v+' / '+t.delivery_events]))+
     table(['Condition','Present'],Object.entries(t.fields).map(([k,v])=>[k.replaceAll('_',' '),v?'Yes':'No'])):'')+
    (trial.stop?note(trial.stop):'')+
    stat('Evaluation attempts · rolling 30 days',trial.attempts+(m.period?' · shared account limit':' / 6'))+
    stat('Local account calls · rolling '+(m.period||30)+' days',m.used+' / '+m.limit+' · '+m.reserve+' reserved')+
    note('Confirm other usage and the actual product limits in Marketplace. HTTP duration and event age cannot establish stadium delay. Single sample only. No paired verification, training or prediction weight.'),'shield')
 }
 function keys(){
  let text={opencricket:'Developer · schedule discovery only',sportradar:'Match Timeline, schedules and licensed commentary',sportmonks:'Open Sportmonks Major for fixtures and private single-source research. Paired verification is separate.',openmeteo:'Paid weather only. Eligible free use needs no key.',gnews:'Optional real-time headline search. RSS needs no key.',telegram:'Private bot token. Recipients require separate approval.'}
  return trialReport()+panel('Protected credentials',note('Keys are encrypted on this server for the current Windows account. Saving a key does not prove coverage or start a subscription. Pause cricket before rotating its keys.')+
    Object.entries(names).map(([k,name])=>{
     const sm=k==='sportmonks'
     const field=`<input aria-label="${esc(name)} credential" name="secret" type="password" autocomplete="new-password" autocapitalize="off" spellcheck="false" required maxlength="512" placeholder="${s.keys[k]==='Missing'?'Enter credential':'Replace credential'}"${sm?' aria-describedby="sportmonks-hint"':''}>`
     const input=sm?'<div class="sm-field">'+field+'<small id="sportmonks-hint" role="status" data-token-status>Paste here with Ctrl+V or right-click → Paste.</small></div>':field
     const account=coverage?.radar?.saved27||coverage?.radar?.allowance27
     const valid=account&&!account.reason
     const legacy=!account&&!s.provider_mode
     const trialButton=legacy?'<button type="submit" data-trial>Save &amp; evaluate trial</button>':''
     const trialTest=(valid||legacy)&&s.keys[k]==='Saved'?'<button type="submit" formnovalidate data-trial data-saved>Evaluate saved trial</button>':''
     const test=sm?(s.keys[k]==='Saved'?btn('Test saved key once','data-major-probe'):'')+'<button type="submit" data-test-key>Save &amp; test once</button>':k==='sportradar'?trialButton+trialTest+btn('Check timeline','data-screen="radar"'):''
     const trialLimit=k==='sportradar'?'<a href="/admin/budget#sources40">Manage Cricket v2 usage in APIs</a>'+
      (valid?note(account.balance+' estimated requests left · expiry '+when(account.accountExpiry)):
       legacy?'<label>One-off pilot cap · rolling 30 days<input type="number" min="3" max="1000" name="trialCap"></label><small>For a shared balance, set up Automatic checks instead.</small>':note(account?.reason||'Save the trial allowance once under Automatic checks.')):''
     return `<form data-config="key" data-key="${k}" class="keyrow" autocomplete="off" method="post"><div><b>${esc(name)}</b> ${chip(s.keys[k])}${note(text[k])}</div>${k==='sportradar'?'<div>'+input+trialLimit+'</div>':input}<div class="actions">${sm?btn('Paste token','data-paste-token'):''}${submit('Save key')}${test}${s.keys[k]!=='Missing'?btn('Remove','data-remove="'+k+'"'):''}</div></form>`
    }).join(''),'shield')+
    panel(s.provider_mode?'Shared network access':'Daily network allowance',note('Zero pauses shared scheduled feeds. Telegram and the separately approved Sportmonks Major trial run independently. The trial has separate zero-rate cricket and stadium weather limits. Pause the Major trial on its own screen.')+
     form('limit',fields(number('daily',s.provider_mode?'Shared scheduling · zero off, positive on':'Requests per UTC day',s.daily,0,10000000)),'Save limit'),'clock')
 }
 function cricket(){
  const vendor=(k)=>`<fieldset><legend>${esc(names[k])} · ${esc(s.keys[k])}</legend>${check(k+'schedule','Discover fixtures')} ${check(k+'live','Read deliveries, store and use for modelling')}<div data-right="${k}" hidden>${fields(choice(k+'plan','Agreement',{'':'Choose access',free:'Written free access',prepaid:'Prepaid production'})+txt(k+'permission','Permission reference')+expiry(k)+number(k+'calls','30-day allowance','',1,100000000))}<div data-paid="${k}" hidden>${fields(txt(k+'owner','Purchase approval reference')+number(k+'cost','Monthly cost in INR','',1,100000000)+number(k+'hour','Hourly cap','',1,2000))}</div></div></fieldset>`
  const cr=s.cricket
  return panel('Advanced cricket permissions',note((cr.reason||'')+(cr.fixtures?' Primary · '+names[cr.primary||'sportradar']+' · Secondary · '+names[cr.secondary||'sportmonks']:''))+note('Choose up to three schedule sources. OpenCricket is schedule only. The independent delivery study requires two verified scorers and matching innings. Ordinary forecasts can use a permitted primary live feed. Manage keys and daily limits in APIs.')+
   (cr.enabled?`<div class="actions">${stop('cricket')}${chip((cr.fixtures||0)+' innings')}${chip((cr.sources||[]).join(' + ')||'Discovery off')}</div>`:'')+
   form('cricket',fields(choice('primary','Primary score feed',{sportradar:'Sportradar · verify with Sportmonks',sportmonks:'Sportmonks · verify with Sportradar'}))+vendor('sportradar')+vendor('sportmonks')+vendor('opencricket').replace(check('opencricketlive','Read deliveries, store and use for modelling'),'')+
    `<div id="scheduleFields" hidden>${fields(number('days','Days ahead incl. today',1,1,14)+number('minutes','Schedule refresh · min',360,30,1440)+number('pages','Max pages',3,1,20))}</div>
    <div id="pairFields" hidden>${fields(txt('independence','Scorer independence reference')+number('seconds','Pair poll interval · sec',30,15,60))}${check('independent','I verified distinct original scoring operations for these fixtures.',true)}
    <label>Approved innings mappings · JSON array from FEEDS.md, no credentials<textarea name="fixtures" required rows="7" placeholder="Paste the reviewed fixtures array here"></textarea></label>${note('Use a wire- ID per innings. For example, wire-a-1 becomes live-wire-a-1 in Weather, Commentary and Sports news. A schedule entry alone cannot enable prediction.')}</div>`+
    check('approval','I confirm these rights, caps, no overages or auto-renewal, and owner approval for any prepaid access. This replaces the cricket setup.',true),'Apply cricket setup'),'ball',stage('cricket'))+
   `<details><summary>Optional prospective study · ${s.study?'Approved':'Off'}</summary>${panel('Independent delivery clocks',note('Only for authorized retention and training. Each source must supply actual delivery timestamps. Use the exact source IDs from the two normalized inbox snapshots. Last-update times do not qualify. Saving replaces the current authorization and starts a new period.')+
    (s.study?stop('study'):'')+form('study',fields(input('live_ids','Approved live IDs · comma-separated','text','','required maxlength="51000"')+input('sourceA','First feed ID','text','','required maxlength="48" pattern="[a-zA-Z0-9_\\-]+"')+txt('a','First original scorer family')+input('sourceB','Second feed ID','text','','required maxlength="48" pattern="[a-zA-Z0-9_\\-]+"')+txt('b','Second original scorer family'))+approved()+check('allow','I have retention and training rights and verified independent event clocks.',true),'Approve study'))}</details>`
 }
 function weather(){
  return panel('Open-Meteo',note(s.weather.instructions)+list('weather')+form('weather',
   fields(match()+txt('venue','Exact stadium name')+number('lat','Latitude','',-90,90,'step="any"')+number('lon','Longitude','',-180,180,'step="any"')+number('interval_minutes','Refresh interval · min',30,15,180))+
   check('verified','I verified these coordinates for this ground.',true)+check('noncommercial','Free tier only · this use is noncommercial.')+check('model_use','Allow structured model research within these rights.')+access()),'sun',stage('weather'))
 }
 function commentary(){
  return panel('Live commentary',note('Sportradar uses already authorized timeline events after the two score feeds agree. It records supported literal observations only. A licensed local publisher may instead supply a structured JSON bulletin.')+
   list('commentary')+form('commentary',fields(choice('mode','Source',{radar:'Sportradar timeline',file:'Local bulletins'})+match()+number('poll_seconds','Minimum interval · sec',15,15,3600))+
    `<div id="localFields" hidden>${fields(txt('name','Source name')+txt('family','Original source family')+txt('host','Source domain'))}</div>`+
    check('model_use','I have permission to use these reports for structured conditions.',true)+access()),'wave',stage('commentary'))
 }
 function news(){
  const terms=()=>txt('terms','Match terms · comma-separated','Team A, Team B')
  return panel('GNews · real-time headlines',note('Requires an authorized paid plan. Enter the two exact team names first, then up to three additional terms. Only approved terms go to GNews. Headlines enter the existing review queue and cannot change a forecast by themselves.')+
   note(s.gnews.reason||'')+chip((s.gnews.count||0)+' approved')+stop('gnews')+form('gnews',fields(match()+terms())+approved()+check('no_overage','I have prepaid access with no extra charges, including permission to store and display headline titles.',true),'Enable GNews'),'grid',stage('gnews'))+
   panel('Licensed RSS headlines',note(s.news.instructions)+list('news')+form('news',fields(txt('name','Source name','desk-a')+input('url','Public RSS URL','url','','required maxlength="1500" placeholder="https://…"')+txt('publisher','Publisher')+txt('region','Region')+txt('assessment','Source assessment')+match()+terms())+access(),'Enable RSS source'),'wave',stage('news'))
 }
 function telegram(){
  return panel('Private Telegram reader',note(s.telegram.reason||'')+
   `<div class="actions">${btn('Test bot identity','data-test="telegram"')}${stop('telegram')}${chip((s.telegram.recipient_count||0)+' recipients')}</div>`+
   form('telegram',fields(txt('ids','Private numeric user IDs','12345678, 87654321'))+check('approved','I authorize delivery of permitted data to Telegram and these private recipients.',true),'Approve recipients')+
   note('The identity check sends no message. Run Start Telegram.cmd for one approved reader, separate from web polling. Reapprove after changing tokens.'),'user',stage('telegram'))
 }
 function checks(){
  let labels={providers:'Paired scores',discovery:'Fixture discovery',weather:'Weather',research:'RSS',gnews:'GNews',conditions:'Local commentary',wire:'Timeline evidence'}
  return panel('Worker checks',note('A saved key means local storage only. Checks use the same permissions, quota and schedule as normal polling. No eligible match or a cooldown may result in zero requests.')+
   table(['Channel','Last run · local time','Status','Counts'],Object.entries(labels).map(([k,v])=>{const r=s.workers[k]||{};return [v,r.checked?new Date(r.checked*1000).toLocaleString():'—',r.status||'Pending',Object.entries(r).filter(([f])=>!['checked','status'].includes(f)).map(([f,n])=>f+' '+n).join(' · ')||'—']}))+
   `<div class="actions">${Object.entries({schedule:'Schedules',cricket:'Score pair',weather:'Weather',news:'RSS',gnews:'GNews',commentary:'Bulletins'}).map(([k,v])=>btn('Check '+v,'data-test="'+k+'"')).join('')}</div>`,'shield')+
   panel('Fresh live innings',s.events.length?table(['ID','Teams','Venue','Age'],s.events.map(e=>[e.id,e.match,e.venue,e.age+' s'])):note('No verified live innings in the last 90 seconds.'))
 }
 function render(){
  box.innerHTML=`<style>
   #activate form[data-config]{display:grid;gap:14px;margin-top:18px;padding-top:18px;border-top:1px solid var(--line)}
   #activate .keyrow{grid-template-columns:minmax(0,1fr) minmax(160px,26%) minmax(160px,35%)}
   #activate fieldset{min-width:0;border:1px solid var(--line);padding:16px;border-radius:12px}
   #activate legend,#activate summary{font-weight:650}#activate summary{cursor:pointer}
   #activate .actions{flex-wrap:wrap}#activate [hidden]{display:none!important}
   #activate .approval{display:flex;align-items:center;gap:7px}#activate input[type=checkbox]{min-height:18px}
   #activate textarea{width:100%;background:var(--surface);border:1px solid var(--line);border-radius:8px;padding:10px;color:inherit}
   #activate article,#activate details,#activate .actions,#activate .condInputs{margin-top:12px}
   #activate .condInputs{grid-template-columns:repeat(auto-fit,minmax(min(210px,100%),1fr))}
   #activate .keyrow .note{margin:5px 0}#activate .keyrow .actions{margin-top:0}
   #activate .sm-field{min-width:0;display:grid;gap:5px}#activate .sm-field small{color:var(--sub);overflow-wrap:anywhere}
   #activate .accessrow{overflow-wrap:anywhere}
   @media(max-width:820px){#activate .keyrow{grid-template-columns:minmax(0,1fr)}}
  </style>${title('API Setup & Coverage',btn('Back to Admin','data-page="Admin"'))}
  <div class="actions">${chip('Owner only')}${chip(s.offline?'Offline mode':s.provider_mode&&s.daily?'Provider quotas · '+s.used+' shared calls today':s.daily?'Shared allowance · '+s.used+' / '+s.daily+' today':'Shared polling off')}${chip(s.events.length+' fresh innings')}${btn('Refresh status','data-refresh="yes"')}${btn('Sportmonks Major','data-page="Major"')}</div>
  <div class="actions">${Object.entries(pages).map(([k,t])=>btn(t,'data-screen="'+k+'"',screen===k)).join('')}</div>
  <datalist id="liveIds">${s.events.map(e=>`<option value="${esc(e.id)}">${esc(e.venue)}</option>`).join('')}</datalist>
  ${({keys:()=>overview()+keys(),support:()=>'<div id="support20"></div>',cricket,weather,commentary,news,telegram,checks,radar:()=>'<div id="radar19"></div>'})[screen]()}`
  if(screen==='support'){
   const el=box.querySelector('#support20')
   import('/news-weather.js').then(async mod=>{
    if(!el?.isConnected)return
    const mount=await mod.openWeather({esc,note,chip,panel,stat,title,table,guard,toast,login})
    if(el.isConnected)mount(el)
   }).catch(()=>toast('News and weather panel unavailable'))
  }
  if(screen==='cricket')box.querySelector('[name=primary]').value=s.cricket.primary||'sportradar'
  if(screen==='radar')import('/radar19.js').then(mod=>{const el=box.querySelector('#radar19');if(el)mod.mount(el,{esc,note,chip,panel,stat,title,table,guard,toast,login})}).catch(()=>toast('Timeline panel unavailable'))
  visibility()
 }
 function visibility(){
  const f=box.querySelector('form[data-config="'+screen+'"]')
  if(!f)return
  function reveal(sel,yes){let el=box.querySelector(sel);el.hidden=!yes;for(let item of el.querySelectorAll('input,select,textarea'))item.disabled=!yes}
  if(screen==='cricket'){
   for(const k of ['sportradar','sportmonks','opencricket']){
    const on=f.elements[k+'schedule'].checked||f.elements[k+'live']?.checked
    reveal('[data-right="'+k+'"]',on)
    reveal('[data-paid="'+k+'"]',on&&f.elements[k+'plan'].value==='prepaid')
   }
   reveal('#scheduleFields',f.elements.sportradarschedule.checked||f.elements.sportmonksschedule.checked||f.elements.opencricketschedule.checked)
   reveal('#pairFields',f.elements.sportradarlive.checked||f.elements.sportmonkslive.checked)
  }
  if(screen==='commentary')reveal('#localFields',f.elements.mode.value==='file')
 }
 function config(k,q){
  const iso=v=>new Date(v).toISOString(), split=v=>v.split(',').map(x=>x.trim()).filter(Boolean)
  if(k==='limit')return {daily:+q.daily}
  if(k==='telegram')return {enabled:true,approved:!!q.approved,ids:q.ids}
  if(k==='study')return {enabled:true,approved:!!q.approved&&!!q.allow,matches:split(q.live_ids),sources:{[q.sourceA]:q.a,[q.sourceB]:q.b},rights_ref:q.rights_ref,expires:iso(q.expires)}
  if(k==='cricket'){
   const sources=[],rights={},live=[]
   for(const n of ['sportradar','sportmonks','opencricket']){
    if(q[n+'schedule'])sources.push(n)
    if(q[n+'live'])live.push(n)
    if(!q[n+'schedule']&&!q[n+'live'])continue
    if(s.keys[n]!=='Saved')throw Error('Save the '+names[n]+' key first.')
    const free=q[n+'plan']==='free';if(n==='opencricket'&&free)throw Error('OpenCricket discovery needs paid access with schedule permissions.')
    rights[n]={free,overages:false,auto_renew:false,total_inr:free?0:+q[n+'cost'],max_calls:+q[n+'calls'],expires:iso(q[n+'expires']),permission_ref:q[n+'permission'],schedule_storage_display:!!q[n+'schedule'],private_storage_display_and_model_use:!!q[n+'live']}
    if(!free)Object.assign(rights[n],{owner_approved:!!q.approval,prepaid:true,approval_ref:q[n+'owner'],hourly_calls:+q[n+'hour']})
   }
   if(live.length===1)throw Error('Use both providers for delivery verification.')
   if(!live.length&&!sources.length)throw Error('Choose at least one source.')
   let fixtures=[]
   if(live.length){
    try{fixtures=JSON.parse(q.fixtures)}catch{throw Error('Check the JSON array in the fixture field.')}
    if(!Array.isArray(fixtures)||!fixtures.length)throw Error('Provide a verified fixture mapping.')
   }
   return {enabled:true,primary:q.primary,secondary:q.primary==='sportradar'?'sportmonks':'sportradar',rights,discovery:sources.length?{enabled:true,sources,days:+q.days,interval_minutes:+q.minutes,max_pages:+q.pages}:{enabled:false},fixtures,...(live.length?{independent:!!q.independent,independence_ref:q.independence,interval_seconds:+q.seconds}:{})}
  }
  const c={enabled:true,approved:!!q.approved,id:q.id,expires:iso(q.expires),rights_ref:q.rights_ref,no_overage:!!q.no_overage}
  if(k==='gnews')return {...c,terms:split(q.terms)}
  c.plan=q.plan
  if(k==='weather')return {...c,venue:q.venue,lat:+q.lat,lon:+q.lon,verified:!!q.verified,model_use:!!q.model_use,noncommercial:!!q.noncommercial,interval_minutes:+q.interval_minutes}
  if(k==='news')return {...c,name:q.name,url:q.url,publisher:q.publisher,region:q.region,assessment:q.assessment,terms:split(q.terms)}
  if(k==='commentary')return {...c,...(q.mode==='radar'?{name:'sportradar',host:'developer.sportradar.com',family:'sportradar'}:{name:q.name,host:q.host,family:q.family}),model_use:!!q.model_use,poll_seconds:+q.poll_seconds}
  throw Error('Unknown form')
 }
 return root=>{
  root.innerHTML='<section id="activate"></section>';box=root.firstElementChild
  box.addEventListener('change',visibility)
  const sportSelector='[data-key="sportmonks"] input[name="secret"]'
  const canDiscard=()=>!box.querySelector(sportSelector)?.value||
   confirm('Discard the unsaved Sportmonks token? Choose Cancel to keep editing it.')
  box.addEventListener('input',e=>{
   if(e.target.matches(sportSelector))checkSportmonks(e.target)
  })
  box.addEventListener('paste',e=>{
   if(!e.target.matches(sportSelector))return
   const input=e.clipboardData?.getData('text/plain')
   if(!input)return
   e.preventDefault()
   e.target.value=input
   checkSportmonks(e.target)
  })
  const authorizeTest=()=>confirm('I have active Major access and permission for one included livescores request. This uses a shared request and does not enable polling.')
  const probe=()=>request({action:'majorCheck20',confirm:true,included:true})
  box.addEventListener('submit',e=>{
   e.preventDefault()
   const f=e.target,k=f.dataset.config
   guard(async()=>{
    const withSummary=!!coverage
    if(f.dataset.key!=='sportmonks'&&!canDiscard())return
    if(k==='key'){
     const kind=f.dataset.key
     if(kind==='sportradar'&&e.submitter?.hasAttribute('data-trial')){
      const saved=e.submitter.hasAttribute('data-saved')
      const a=coverage?.radar?.saved27||coverage?.radar?.allowance27
      const limit=a?a.limit:Number(f.elements.trialCap?.value)
      if(!Number.isInteger(limit)||limit<3||limit>(a?1000000:1000))throw Error('Review the Cricket v2 allowance in APIs.')
      if(saved&&f.elements.secret.value)throw Error('Clear the replacement field before evaluating the saved key.')
      if(!saved&&s.keys[kind]!=='Missing'&&!confirm('Replace the existing Sportradar key with this trial credential?'))return
      if(!confirm(a?'Use up to two included requests from the saved Cricket v2 allowance to check today’s schedule and one timeline?':'I verified private field-count rights, at least 1 QPS and two included calls without overage. Check one schedule and up to one timeline under this pilot cap?'))return
      const secret=saved?'':f.elements.secret.value.trim()
      f.elements.secret.value=''
      if(!saved&&!secret)throw Error('Enter a trial key.')
      trial=null
      await request({action:'radar19',op:'trial',secret,limit,included:true,approved:true})
      await request({action:'coverage20'})
      render()
      return
     }
     if(kind==='sportradar')trial=null
     if(kind==='sportmonks'&&!checkSportmonks(f.elements.secret))return
     const test=kind==='sportmonks'&&e.submitter?.hasAttribute('data-test-key')
     if(test&&!authorizeTest())return
     if(s.keys[kind]!=='Missing'&&!confirm('Replace this credential? Review the account and approve it again before use.'))return
     const secret=f.elements.secret.value
     if(kind!=='sportmonks')f.elements.secret.value=''
     await request({action:'saveKey',kind,secret})
     f.elements.secret.value=''
     if(test){
      try{await probe()}
      catch(err){await request({action:'coverage20'});render();throw Error('Key saved. '+err.message)}
     }
    }else{
     let cfg=config(k,Object.fromEntries(new FormData(f)))
     if((k==='cricket'&&s.cricket.enabled||k==='limit'&&cfg.daily>s.daily||k==='study'&&s.study)&&!confirm('Apply this change to all affected sources? Approved workers may start making requests.'))return
     await request({action:'configure',kind:k,config:cfg})
    }
    if(screen==='keys'&&!coverage&&withSummary)await request({action:'coverage20'})
    render()
   })
  })
  box.addEventListener('click',e=>{
   const b=e.target.closest('button[type=button]')
   if(!b||b.dataset.page||b.closest?.('#support20,#radar19'))return
   if(b.hasAttribute('data-paste-token')){
    e.preventDefault()
    if(e.isTrusted===true)return pasteSportmonks(b.form.elements.secret)
    return
   }
   guard(async()=>{
    let d=b.dataset
    if(!canDiscard())return
    if(d.screen){screen=d.screen;if(screen==='keys')await request({action:'coverage20'})}
    else if(b.hasAttribute('data-major-probe')){
     if(!authorizeTest())return
     await probe()
    }
    else if(d.remove){
     if(!confirm('Remove this local key? The supplier account will stay open.'))return
     await request({action:'removeKey',kind:d.remove,confirm:true})
     if(d.remove==='sportradar')trial=null
    }else if(d.stop){
     if(!confirm('Disable this source for all its saved fixtures or recipients?'))return
     await request({action:'configure',kind:d.stop,config:{enabled:false,...(d.source?{name:d.source}:{})}})
    }else if(d.test){
     if(!confirm(d.test==='telegram'?'Send a getMe token check to Telegram? No chat message will be sent.':'Run this approved worker now? It may use your API allowance.'))return
     await request({action:'check',kind:d.test,confirm:true})
    }else if(d.refresh)await request({action:'coverage20'})
    if(screen==='keys'&&!coverage)await request({action:'coverage20'})
    render()
   })
  })
  render()
 }
}
