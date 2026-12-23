import {request} from './beta23.js'
const desk=async q=>{
 const r=await fetch('/api/desk',{method:'POST',cache:'no-store',redirect:'error',credentials:'same-origin',headers:{'Content-Type':'application/json','X-Crease-Client':'web'},body:JSON.stringify(q)})
 if(!r.ok)throw Error((await r.json()).error||'Check access or sign in again.')
 return r.json()
}
export async function open(view,ui){
 const {esc:E,when,stat,table,panel:P,note:N,root,chip,title,show,modal,passwordFields,fmt,icon}=ui
 const at=t=>t?when(t):'—',num=x=>x==null?'—':Number(x).toFixed(6),per=(a,b)=>b?(100*a/b).toFixed(1)+'%':'—'
 const metrics=obj=>'<div class="tiles40">'+Object.entries(obj).map(([k,v])=>stat(k,v??'—')).join('')+'</div>'
 const B=(k,label,main=false,hide=false)=>'<button type="button" '+(hide?'disabled ':'')+'class="'+(main?'primary':'')+'" data-run="'+k+'">'+E(label)+'</button>'
 const A=body=>'<div class="actions wrap">'+body+'</div>'
 const more=(name,body)=>'<details class="fold40"><summary>'+E(name)+'</summary>'+body+'</details>'
 const link=(name,path)=>'<a class="jump40" href="'+(path.startsWith('#')?'':'/admin')+path+'">'+E(name)+icon('arrow')+'</a>'
 const inp=(k,label,v='',type='text',extra='')=>'<label>'+E(label)+'<input name="'+k+'" type="'+type+'" value="'+E(v)+'" '+extra+'></label>'
 const tick=(k,label,on)=>'<label class="approval"><input type="checkbox" name="'+k+'" '+(on?'checked':'')+'> '+E(label)+'</label>'
 const form=(id,body,btn)=>'<form class="vertical" method="post" id="'+id+'">'+body+'<button class="primary">'+E(btn)+'</button></form>'
 const on=(name,f,base=root)=>{const b=base.querySelector('[data-run="'+name+'"]');if(b)b.onclick=async ev=>{ev.stopPropagation();b.disabled=true;try{await f()}catch(e){ui.toast(e.message)}finally{b.disabled=false}}}
 const submit=(name,f,base=root)=>{const el=base.querySelector('#'+name);if(el)el.onsubmit=async ev=>{ev.preventDefault();ev.stopPropagation();const b=el.querySelector('button');b.disabled=true;try{await f(Object.fromEntries(new FormData(el)))}catch(e){ui.toast(e.message)}finally{b.disabled=false}}}
 function confirmAction(label,fn,extra='',done=()=>location.reload()){
  show(label,form('confirm40',extra+'<input type="hidden" name="username" autocomplete="username" value="Owner">'+inp('current','Current owner password','','password','required autocomplete="current-password" maxlength="128"')+tick('yes','I confirm this change or access.',false),'Confirm')+'<output role="alert"></output>')
  submit('confirm40',async q=>{
   if(q.yes!=='on'){modal.querySelector('output').textContent='Tick the confirmation box.';return}
   try{const data=await fn(q.current,q);modal.close();modal.replaceChildren();await done(data)}
   catch(e){modal.querySelector('output').textContent=e.message}
  },modal)
  modal.addEventListener('close',()=>{if(!modal.open)modal.replaceChildren()},{once:true})
 }
 const activation46=async q=>{
  const r=await fetch('/api/activation',{method:'POST',cache:'no-store',redirect:'error',headers:{'Content-Type':'application/json','X-Crease-Client':'web'},body:JSON.stringify(q)})
  const v=await r.json()
  if(!r.ok)throw Error(v.error||'Request declined')
  return v
 }
 const pair=(a,b)=>'<div class="pair">'+a+b+'</div>'
 const render=(name,s,tag='')=>{
  if(view==='Operations')s=links(['Analytics & search','/analytics'],['API history','/budget'],['Worker settings','/operations#workers46'])+s
  if(view==='EngineHealth')s=links(['News, weather & pitch','/intelligence'],['Research assistant','/assistant'],['Training & resource limits','/training'],['Engine & worker switches','/operations#workers46'])+s
  if(view==='Analytics')s=links(['AI assistant & routes','/assistant'],['Advanced operations','/operations#workers46'],['Source permissions','/api-setup'])+s
  root.innerHTML='<div class="desk40">'+title(name,tag?chip(tag):'')+s+'</div>'}
 const audit=rows=>table(['Time','Account','Action'],rows.map(a=>[at(a.at),a.account||'Owner',a.event]))
 const loginLogs=rows=>table(['Time','Address','Browser','OS','Device','Result'],rows.map(a=>[at(a.at),a.ip,a.browser,a.os,a.device,a.status]))
 const links=(...pairs)=>pairs.map(([n,p])=>link(n,p)).join('')
 const counts=d=>metrics({'Registered':d.registered,'Active users':d.active,'Free accounts':d.free,'Premium':d.premium,'Paid revenue':'₹'+d.revenue,'Expiring soon':d.expiring})
 const username=x=>x.name+' · #'+x.id
 if(view==='Hosting'){
  const d=await request({op:'hosting44'}),p=d.policy
  const flags={online:'Public website',guests:'Guest home',registration:'Registration',maintenance:'Maintenance mode',canonical:'Redirect aliases to primary',fixtures:'Guest match listings',scores:'Guest scores',forecasts:'Experimental guest forecasts',history:'Completed matches and archive',research:'Public research replays'}
  const rows=Object.entries(p.domains).map(([h,x],i)=>more(h+(h===p.primary?' · Primary':'')+(x.enabled?' · Enabled':' · Disabled'),
   table(['Record','Host','Value'],[['A',h,p.public||'Set public IPv4'],['TXT','_crease.'+h,'crease='+x.proof]])+
   metrics({'Ownership verified':at(x.verified),'Trusted TLS expires':at(x.expiry),'Last HTTP':x.http})+
   A(B('verify'+i,'Check DNS')+B('edit'+i,'Edit')+B('enable'+i,x.enabled?'Disable':'Enable')+
    B('primary'+i,'Make primary',false,!x.enabled||h===p.primary)+B('test'+i,'Test HTTPS',false,!x.enabled)+B('remove'+i,'Remove')))).join('')
  const local=d.addresses.length===1?d.addresses[0]:''
  render('Domain & Hosting',metrics({'Public listener':d.status,'Launch approval':d.approved?'Current':'Required','Primary':p.primary||'None','Detected IPv4':d.addresses.join(', ')||'Unavailable'})+
   P('Domains',N('Add each DNS name separately, including www. Save the dedicated address, publish the A and TXT records, then verify and enable each name. Keep TXT records in place. Caddy manages trusted certificates on TCP 443 after approval.')+
    A(B('addHost','Add domain',true)+B('refreshHost','Refresh')+B('closeHost','Stop public access',false,!p.online)+B('restartHost','Restart public hosting',false,!p.online)+B('backupHost','Back up settings')+B('rollbackHost','Restore previous settings',false,!d.backup))+rows)+
   P('Publication settings',N('Guest content requires current distribution permission for every selected category. Each public launch still requires the separate security, rights and capacity review. Payments remain off.')+
    form('policy44',inp('bind','Dedicated local IPv4',p.bind||local)+inp('public','Public DNS IPv4 · confirm NAT mapping',p.public||local)+
     inp('capacity','Concurrent requests',p.capacity,'number','min="1" max="100000" required')+inp('rpm','Requests per IP per minute',p.rpm,'number','min="1" max="6000" required')+
     inp('until','Guest distribution expires at start of date · UTC',p.until?new Date(p.until*1000).toISOString().slice(0,10):'','date')+
     Object.entries(flags).map(([k,label])=>tick(k,label,p[k])).join(''),'Save settings'))+
   P('Hosting activity',table(['Time','Event'],d.events.map(e=>[at(e.at),e.event]))))
  const change=(action,label,args={},extra='')=>confirmAction(label,(current,v)=>request({op:'hosting44',action,current,confirm:true,...args,
   ...(action==='add'?{host:v.hostname.trim().toLowerCase()}:action==='edit'?{new:v.hostname.trim().toLowerCase()}:{})}),extra)
  on('refreshHost',()=>location.reload())
  on('closeHost',()=>change('close','Stop public access and registration'))
  on('addHost',()=>change('add','Add domain',{},inp('hostname','DNS hostname','','text','required maxlength="253"')))
  for(const a of ['restart','backup','rollback'])on(a+'Host',()=>change(a,a==='rollback'?'Restore previous settings with public access off':a+' public hosting'))
  Object.entries(p.domains).forEach(([host,x],i)=>{
   for(const a of ['edit','enable','disable','verify','primary','remove','test']){
    if(a==='disable'||a==='enable'&&x.enabled)continue
    on(a+i,()=>change(a,a+' · '+host,{host},a==='edit'?inp('hostname','New hostname · requires new proof',host,'text','required'):''))
   }
   if(x.enabled)on('enable'+i,()=>change('disable','Disable '+host,{host}))
  })
  submit('policy44',v=>{
   const settings={bind:v.bind.trim(),public:v.public.trim(),capacity:+v.capacity,rpm:+v.rpm,until:v.until?Date.parse(v.until)/1000:0}
   for(const k in flags)settings[k]=!!v[k]
   change('save','Confirm settings and distribution permissions',{settings})
  })
  return
 }
 if(view==='Users'){
  async function users(q={}){
   const d=await request({op:'users40',...q}),p=d.policy
   if(q.id){
    const x=d.users[0];if(!x)throw Error('Account unavailable')
    const actions={reveal:'Show IP details',approve:'Approve',decline:'Decline',block:'Block account',suspend:'Suspend',restore:'Restore or unblock',revoke:'Revoke sessions',recover:'Send password reset',grant:'Grant access',cancel:'Cancel grant',erase:'Delete account'}
    function detail(x){
     render(username(x),A(B('back','All users'))+P(x.email,metrics({'Account':x.state,'Verified':x.verified?'Yes':'No','Joined':at(x.joined),'Last active':at(x.activity),'Free used':x.used,'Remaining':x.remaining,'Plan':x.premium?'Premium':'Free','Expires':at(x.expires),'Registration IP':x.registration_ip,'Login IP':x.login_ip,'Browser':x.browser,'OS':x.os,'Device':x.device})+A(Object.entries(actions).filter(([k])=>k!=='recover'||d.mail&&x.verified).map(([k,t])=>B(k,t)).join(''))+N('Network address blocks are managed separately in Visitor Analytics. Deletion requires a held account. Paid history is retained separately.'))+P('Recent access',loginLogs(x.logins||[])))
     on('back',()=>users())
     for(const [action,label] of Object.entries(actions))on(action,()=>confirmAction(label+' · '+username(x),
       (current,v)=>request({op:'manage40',id:x.id,action,current,confirm:true,...(action==='grant'?{until:v.until}:{})}),
       action==='grant'?inp('until','Complimentary through (UTC)','','date','required'):action==='erase'?N('This permanently removes the customer profile. Cannot be undone.'):'',
       y=>action==='reveal'?detail(y.user):users()))
    }
    return detail(x)
   }
   render('Users & subscriptions',counts(d.counts)+P('Find a customer',form('find40',inp('search','Name or email',q.search,'search')+'<label>Status<select name="state">'+['','Approved','Pending','Suspended','Blocked','Delete requested','Declined','Premium','Free'].map(s=>'<option value="'+s+'" '+(s===q.state?'selected':'')+'>'+(s||'All accounts')+'</option>').join('')+'</select></label>','Search')+
    (d.users.length?d.users.map(x=>'<div class="user40"><div><b>'+E(username(x))+'</b>'+N(x.email+' · '+(x.verified?'Verified':'Unverified')+' · '+x.state)+'</div>'+N((x.premium?'Premium':'Free')+' · '+x.remaining+' free left')+B('user'+x.id,'View details')+'</div>').join(''):N('No matching accounts.'))+
    A(B('prev','Previous',false,d.page<=1)+chip(d.total+' users · page '+d.page)+B('next','Next',false,d.page>=d.pages)))+
    more('Registration & display permissions',N(d.mail?'Verified email signup configured.':'Private approval mode. Verified email delivery is required for public signup.')+form('access40',inp('capacity','Private seats',p.capacity,'number','min="1" max="25"')+tick('auto','Approve an invited email when there is a seat',p.auto)+tick('live','I have permission for shared fixtures and analytics',p.live)+tick('weather','I have weather redistribution permission',p.weather)+tick('experimental','Allow labelled experimental results',p.experimental),'Review permissions')+form('invite40',inp('email','Private invitation','','email','required'),'Create invitation')+link('Legacy account keys','/accounts'))+more('Administrative history',audit(d.audit)))
   submit('find40',v=>users({...v,page:1}))
   for(const x of d.users)on('user'+x.id,()=>users({id:x.id}))
   on('prev',()=>users({...q,page:d.page-1}));on('next',()=>users({...q,page:d.page+1}))
   submit('access40',v=>confirmAction('Update access rules',current=>request({op:'policy',current,capacity:+v.capacity,auto:!!v.auto,live:!!v.live,weather:!!v.weather,experimental:!!v.experimental,confirm:true})))
   submit('invite40',v=>confirmAction('Create private invitation',current=>request({op:'invite',email:v.email,current}),'',r=>show('One-time invitation',N('Share privately. Expires in 24 hours.')+'<code>'+E(r.token)+'</code>')))
  }
  return users()
 }
 if(view==='Security'){
  const s=await request({op:'security40'})
  const {policy:p}=await request({op:'hosting44'})
  render('Settings',links(['Security','#securitySlot50'],['Domains','/hosting'],['Updates','/updates'],['Backups','/operations'])+'<div id="securitySlot50"></div>'+more('Website access and accounts',P('Access rules',metrics({'Owner sign-in':'Required','Owner password':s.password?'Configured':'Setup needed'})+N('Unattended browser access cannot verify the Windows identity. Use an owner credential. Windows service passwords are managed separately.')+
   A(['guests','online','maintenance'].map((k,i)=>B('policy-'+k,['Customer login','Public website','Maintenance'][i]+' · '+((i===0?!p[k]:p[k])?'ON':'OFF'))).join(''))+links(['Domains & publishing','/hosting'],['Users & access','/users']))+metrics({'Other sessions':s.others,'Recovery':s.recovery})+pair(P('Owner password',passwordFields(s.password?'change':'reset')),P('Session protection',N('Only this browser stays signed in when you revoke the others.')+B('end','Revoke other sessions')+N('Use Owner password.cmd on this Windows account to generate an eight-digit code. It expires after ten minutes.')+B('recover','Recover with a Windows code')+link('Keys and viewer access','/accounts')))+P('Recent owner logins',loginLogs(s.logins))+more('Administrative audit',audit(s.events)))+more('Advanced diagnostics',links(['Request history','/analytics'],['Workers and backup','/operations'])))
  for(const k of ['guests','online','maintenance'])on('policy-'+k,()=>{
   const settings=Object.fromEntries(['bind','public','capacity','rpm','until','online','guests','registration','maintenance','canonical','fixtures','scores','forecasts','history','research'].map(n=>[n,p[n]]))
   settings[k]=!p[k]
   confirmAction((settings[k]?'Enable ':'Disable ')+({guests:'guest access',online:'public website',maintenance:'maintenance mode'})[k],current=>request({op:'hosting44',action:'save',settings,current,confirm:true}),N('Existing distribution and launch approvals are required.'))
  })
  on('end',()=>confirmAction('Revoke other sessions',current=>request({op:'sessions',end:true,current})))
  on('recover',()=>show('Secure local recovery',passwordFields('reset')))
  return
 }
 if(view==='Analytics'){
  const draw=d=>{
   const v=d.visitors,o=d.seo,a=d.sponsor||{}
   const tab=A(B('visits','Visitor analytics')+B('seo','Search & sharing'))
   const changes=(op,q,label)=>confirmAction(label,current=>desk({op,...q,current,confirm:true}),'',draw)
   function tabs(){on('seo',seo);on('visits',visits)}
   function seo(){
    const labels={title:'Site title',home:'Home title',public:'Public fixture description',description:'Search description',canonical:'Canonical HTTPS origin',verification:'Search Console verification code',sharing:'Sharing image · /stadium.jpg or empty'}
    render('Search & sharing',tab+P('Public pages',N('Verified external host · '+(d.host||'not connected')+'. Accounts, forecasts and owner pages remain private.')+form('editor40',
     Object.entries(labels).map(([k,label])=>inp(k,label,o[k])).join('')+tick('index','Allow search indexing on the verified public domain',o.index)+tick('fixtures','I have permission for public fixture and competition listings',o.fixtures)+tick('og','Enable Open Graph previews',o.og),'Review metadata')+N('Sitemap · /sitemap.xml     Robots · /robots.txt'))+more('Free account sponsor',form('sponsor40',inp('text','Sponsor message',a.text)+inp('url','Approved HTTPS destination',a.url,'url')+tick('home','Home',a.home)+tick('results','Results',a.results)+tick('enabled','Show this clearly marked advertisement',!!d.sponsor),'Review placement')))
    submit('editor40',x=>changes('seo',{settings:{...x,og:!!x.og,index:!!x.index,fixtures:!!x.fixtures}},'Save public metadata'))
    submit('sponsor40',x=>changes('sponsor',{ad:x.enabled?{text:x.text,url:x.url,home:!!x.home,results:!!x.results}:false},'Save advertising preference'))
    tabs()
   }
   function visits(){
    const total=v.windows[3]
    render('Visitor analytics',tab+metrics({'Page visits':total[0],'Unique browsers':total[1],'Online · 5 min':v.online,'New signups':v.registrations,'Registered → paid':per(d.paid,v.registrations),'Bot-like requests':v.bots,'Request errors':v.issues,'Log failures':v.failed})+
    N('Opted-in browsers only. Security counts include automated checks. Viewing '+v.retention+' days or less. Signups and paid accounts use registration dates. No location tracking.')+
    pair(P('Traffic',table(['Window','Visits','Browsers'],v.windows.slice(0,3).map((x,i)=>[['Day','Week','30 days'][i],...x]))+N('Opted-in visitors who registered · '+per(v.converted,total[1]))),P('Pages',table(['Page','Visits'],v.groups.page)))+
    more('Traffic sources and devices',Object.entries(v.groups).filter(([k])=>k!=='page').map(([k,rows])=>table([k,'Visits'],rows)).join(''))+
    P('Network controls',N('An address block can affect other customers on the same network. Account blocks are independent.')+table(['Blocked network','Until'],v.blocked.map(x=>[x[0],x[1]?at(x[1]):'Until removed']))+form('network40',inp('ip','Full IP address','','text','required')+inp('hours','Hours · 0 for indefinite',24,'number','required min="0" max="8760"')+'<select name="op" aria-label="Action"><option value="block">Block IP</option><option value="unblock">Unblock IP</option></select>','Review action'))+
    more('Restricted security log',B('full',v.full?'Mask addresses':'Show addresses')+table(['Time','Address','Route','Status','Account ID','Browser','Device','OS'],v.logs.map(x=>[at(x.at),x.ip,x.route,x.status,x.account||'—',x.browser,x.device,x.os]))+form('retention40',inp('days','Log retention in days',v.retention,'number','min="1" max="90" required'),'Change retention'))+
    more('Changes',table(['Time','Action'],v.audit.map(x=>[at(x[0]),x[1]]))))
    tabs()
    submit('network40',q=>changes(q.op,{ip:q.ip,hours:+q.hours},q.op==='block'?'Block address':'Unblock address'))
    submit('retention40',q=>changes('retention',{days:+q.days},'Purge expired entries and set retention'))
    on('full',()=>v.full?location.reload():changes('reveal',{},'Show recent visitor addresses'))
   }
   visits()
  }
  return draw(await desk({op:'analytics'}))
 }
 if(view==='Updates'){
  const u=await request({op:'updates31'})
  const runtime=(await request({op:'channels44'})).runtime
  const act=(token,label)=>confirmAction(label,current=>request({op:'deploy31',approval:token,current}),N('Processing pauses briefly while the supervisor creates a backup and verifies the package.'))
  const remote=async (action,fields={})=>request({op:'github44',action,...fields})
  let g=await remote('status')
  const retry=u.status==='Blocked before deployment'
  const pending=['Requested','Switching','Verifying'].includes(u.status)
  if(!pending&&!retry&&!g.busy&&!g.schedule&&!u.approval&&(!g.checked||Date.now()/1000-g.checked>900)&&!g.progress.startsWith('Stopped')){
   g=await remote('check').catch(()=>g)
  }
  const target={tag:g.latest,digest:g.digest}
  const blocked=pending||!g.configured||g.latest==='v'+g.version||g.busy||!g.compatible||!!g.schedule||!u.ok||!!u.approval
  const change=(action,label,fields={})=>confirmAction(label,current=>remote(action,{current,...fields}))
  const plan=g.schedule?N('Scheduled '+g.schedule.approved[0]+' · '+at(g.schedule.at))+B('cancelPlan','Cancel scheduled install'):
    inp('installAt','Optional installation time within 24 hours','','datetime-local')+B('schedule','Schedule this release',false,blocked)
  render('Software Updates',P('Installed release',metrics({'Crease Global':g.version,'Integrity':u.ok?'Verified':'Check files','Free space':fmt(u.free)+' MiB','Backup':u.backup||'Before update'})+more('Verify installation',table(['Check','Result'],Object.entries(runtime)))+N('Rollback · '+(u.rollback?'Available':'No verified rollback available')+' · '+(u.status==='Healthy'?'Healthy since '+at(u.at):u.status)))+
   P('GitHub releases',N('Latest · '+(g.latest||'Check required')+' · '+at(g.checked)+' · '+(g.latest==='v'+g.version?'Up to date':g.compatible?'Update available · signature checked before install':'No compatible release found'))+
    N('Public releases can be checked without a token. '+(g.reader?'Private reader configured.':'Private releases need a read-only reader.'))+
    (retry?N('Original version retained. Verify the backup issue below. Retry downloads a freshly verified release and keeps the previous staging copy.'):'')+
    '<output id="releaseProgress" role="status">'+E(g.progress==='Idle'?'':g.progress+' · ')+E(u.status==='No approved release'?'No install requested':u.status)+'</output>'+
    A(B('check44','Check for updates',false,!g.configured||g.busy)+B('get44',retry?'Retry signed update':'Install update',true,blocked))+
    '<pre style="white-space:pre-wrap">'+E(g.notes||'')+'</pre>'+
    (g.configured?plan+A(B('auto44',g.auto?'Disable daily checks':'Enable daily checks')):'')+
    table(['Time','Update activity'],g.events.slice().reverse().map(x=>[at(x.at),x.message])))+
   P('Local recovery',(u.approval?N(u.available)+N(u.notes)+B('install','Install approved local package',true):'')+A(B('rollback','Rollback',false,!u.rollback)+B('refresh','Refresh status'))+N('Only signed, compatible packages may be applied. Training stays separate. Recovery runs if startup checks fail.'))+
   more('Previous releases',table(['Version','Time','Status','Backup'],u.history.map(x=>[x.version,at(x.at),x.status,x.backup]))))
  on('install',()=>act(u.approval,'Install approved update'));on('rollback',()=>act(u.rollback,'Restore previous software'));on('refresh',()=>location.reload())
  on('check44',async()=>{await remote('check');location.reload()})
  on('auto44',()=>change('configure','Change daily checks',{auto:!g.auto}))
  on('get44',()=>confirmAction('Back up and install '+g.latest,current=>remote('install',{current,...target}),N('Includes one automatic retry within 10 minutes for the same verified package if preparation is interrupted. Reconnect using the private browser after restart.')))
  on('cancelPlan',()=>change('cancel','Cancel scheduled installation'))
  on('schedule',()=>{
   const time=Date.parse(root.querySelector('[name=installAt]').value)
   if(!(time>Date.now()&&time<Date.now()+86400000))throw Error('Choose a time within the next 24 hours.')
   return change('schedule','Install '+g.latest+' at '+new Date(time).toLocaleString(),{...target,at:time/1000})
  })
  const output=root.querySelector('#releaseProgress')
  if(g.busy||['Requested','Switching','Verifying'].includes(u.status)){
   let misses=0
   const poll=async()=>{
    if(!output.isConnected)return
    if(ui.ownerEditing?.()){setTimeout(poll,3000);return}
    try{
     const next=await remote('status')
     misses=0
     if(!next.busy){
      const state=await request({op:'updates31'})
      if(!ui.ownerEditing?.()&&!['Requested','Switching','Verifying'].includes(state.status))return location.reload()
      output.textContent=state.status
     }else{
      output.textContent=next.progress
     }
    }catch{
     output.textContent='Waiting for the private service. Your update will continue if this tab is closed.'
     if(++misses>=2){
      try{
       const health=await fetch('/health',{cache:'no-store',redirect:'error',signal:AbortSignal.timeout(3500)})
       if(health.ok&&(await health.json()).up&&!ui.ownerEditing?.())return location.reload()
      }catch{}
     }
     if(misses>=120){output.textContent='Waiting longer than expected. Check the private Windows service and refresh.';return}
    }
    setTimeout(poll,3000)
   }
   setTimeout(poll,3000)
  }
  return
 }
 const x=await desk({op:'summary',view})
 const d=x.network||{},s=d.study||{},workers=d.workers||[],jobs=(s.jobs||[]).filter(j=>j.finished),metrics6=s.metrics||[],m=x.manager,backup=x.backup||{},fb=backup.firebase||{},last=jobs[0],cost=x.cost
 const names=['Gradient boosting','Bayesian','Sequential','State bootstrap','Context intelligence','Sixth Sense AI','Combined']
 const model='league-delta39a'
 const headlines=metrics({'Production':x.engine,'Latest lab fit':at(last?.finished),'Previous Brier':num(metrics6[6]?.[0]),'Selected Brier':num(metrics6[6]?.[1]),'Test attempts':fmt(s.positions||0),'Live verified':x.verified==null?'Refreshing':String(x.verified)+' / '+String(x.target41)})
 const controls=links(['Live provider setup','/api-setup'],['News & weather','/news-weather'],['Validation & spend','/validation'],['Feed monitoring','/feeds'])
 const alerts=(x.alerts||[]).map(t=>'<p class="alert40">'+E(t)+'</p>').join('')
 const overview=metrics({'Worker heartbeat':at(d.master?.at),'Jobs running':workers.filter(w=>w.status==='Running').length,'Workers checked':workers.filter(w=>w.last_ok).length+' / 18','Queue backlog':x.backlog,'Last archive sync':at(x.relay?.last_sync),'Storage free':x.free+' GiB'})
 if(view==='Admin'){
  const [c,g,h]=await Promise.all([request({op:'channels44'}),request({op:'github44',action:'status'}).catch(()=>null),request({op:'hosting44'}).catch(()=>null)])
  const r=x.relay||{}, peer=r.peer, live=c.channels.find(i=>i.name==='api_sportmonks')
  const hold=i=>c.pauseCalls?'All calls paused':i?.disabled?'Off':i?.hold?'Paused':null
  const feed=hold(live)||x.feed.status||'Waiting for a feed'
  const sync=!m.paired?'Unpaired':!peer?'Waiting for peer':Date.now()/1000-peer.at>1800?'Peer offline or delayed':!r.roundtrip?'One-way contact':'Two-way contact'
  const connections=c.channels.filter(i=>i.name.startsWith('api_')&&(['sportmonks','sportradar','gemini','openmeteo'].includes(i.name.slice(4))||i.meter.success)).map(i=>{
   const k=i.name.slice(4),label=({sportmonks:'Sportmonks',sportradar:'Sportradar',openmeteo:'Open-Meteo',gemini:'Gemini'})[k]||k
   return '<div class="status50"><strong>'+E(label)+'</strong>'+chip(hold(i)||(c.keys[k]&&c.keys[k]!=='Saved'?c.keys[k]+' key':i.events[0]?.state||'No test recorded'))+'</div>'
  }).join('')
  render('Home','<div class="overview50">'+
   P('Website & live matches',N((h?.status||'Public status unavailable')+' · Private admin online')+N(feed+' · '+(x.feed.count??'—')+' live · '+at(x.feed.last))+link('Live matches','/validation'))+
   P('API connections',connections+link('Manage APIs','/budget'))+
   P('Connector · Laptop',N(sync)+N('Last authenticated sync · '+at(r.last_sync))+N((r.pending||0)+' waiting for receipt')+link(m.paired?'Check connector':'Add connector','/training#connector50'))+
   P('Monthly budget',N('₹'+cost.estimated.toFixed(2)+' estimated of ₹'+cost.cap)+'<progress max="'+Math.max(1,cost.cap)+'" value="'+Math.min(cost.cap,cost.estimated)+'"></progress>'+N('Alert at ₹'+cost.alert_inr)+link('Budget settings','/budget'))+
   P('Updates',N('Installed '+c.runtime.version+' · '+(g?.compatible?g.latest+' available':g?.latest==='v'+g.version?'Current at last check':'Check for updates'))+link('Software updates','/updates'))+'</div>','Private')
  return
 }
 if(view==='Budget'){
  const major=(await activation46({action:'major',page:1,filter:'Live',fixture:0}).catch(()=>null))?.major
  const c=await request({op:'channels44'}),all=c.channels.filter(i=>i.name.startsWith('api_'))
  const names={sportmonks:'Sportmonks',sportradar:'Sportradar',gemini:'Gemini',openmeteo:'Open-Meteo',openai:'OpenAI',groq:'Groq',anthropic:'Anthropic',telegram:'Telegram',opencricket:'OpenCricket',gnews:'GNews',bbc:'BBC',hindustan:'Hindustan Times',akashvani:'Akashvani',cricinfo:'Cricinfo'}
  const fields=['minute','hour','day','month']
  const billing=(await activation46({action:'laboratory'}).catch(()=>null))?.laboratory?.budget
  const ai=(await activation46({action:'newsWeather',op:'status',args:{}}).catch(()=>null))?.setup?.ai
  const budgetCall=async data=>{
   const r=await fetch('/api/providers43',{method:'POST',cache:'no-store',redirect:'error',credentials:'same-origin',headers:{'Content-Type':'application/json','X-Crease-Client':'web'},body:JSON.stringify(data)})
   if(!r.ok)throw Error('Check your owner password and spending limits.')
   return r.json()
  }
  const b=(await budgetCall({op:'status'}).catch(()=>null))?.budget
  const amounts=b?more('Edit monthly budget',form('budget50',
   '<div class="inputs46">'+inp('total','Monthly limit ₹',b.cap,'number','required min="0" max="100000000"')+
   inp('ai','Gemini allowance ₹',b.gemini,'number','required min="0" max="100000000"')+
   inp('alert','Alert %',b.alert,'number','required min="1" max="100"')+'</div>','Save')):''
  const preferred=['api_sportmonks','api_sportradar','api_gemini','api_openmeteo']
  all.sort((a,b)=>(preferred.includes(a.name)?preferred.indexOf(a.name):10)-(preferred.includes(b.name)?preferred.indexOf(b.name):10))
  const cards=all.map(i=>{
   const k=i.name.slice(4),m=i.meter,a=i.allowance,s=c.keys[k],saved=s==='Saved',external=['openai','groq','anthropic'].includes(k)
   const route=external?'/assistant':k==='gemini'||!s||k==='openmeteo'?'/news-weather':'/api-setup'
   const log=i.events.find(v=>v.state==='HTTP failure'||v.state==='Error')
   const state=i.disabled?'OFF':c.pauseCalls?'All requests paused':i.hold?'Paused':billing?.level==='Stop'?'Budget hold':s&&!saved?'Key '+s.toLowerCase():k==='gemini'&&ai&&!ai.verified?'Test required':fields.some(f=>a[f]!=null&&(f==='day'?m.runs||0:m[f]||0)>=a[f])?'Limit reached':i.events[0]?.state||'No recent test'
   const priced=billing?.services?.find(v=>v.key===(k==='gemini'?'ai':k))
   const test=['sportmonks','sportradar','gemini','telegram','gnews','openmeteo'].includes(k)
   return '<article class="provider46" id="provider-'+k+'"><header><h3>'+E(names[k]||k)+'</h3>'+chip(state)+'</header>'+
    N('Requested '+(i.disabled?'OFF':'ON')+' · '+(m.runs||0)+' attempts today · '+(m.success?'last HTTP success '+at(m.success):'no successful request recorded'))+
    (k==='gemini'?N('Shared allowance ₹'+(b?.gemini??'—')+' · '+(ai?.status||'Setup unavailable')+' · news processing '+(ai?.enabled?'requested':'off')+' · '+(ai?.used??0)+' calls today'):'')+
    N(s?(saved?'Key ••••••••':'Key · '+s):external?'Credential managed in AI routes':'Public feed · no API key')+
    metrics({'Hour · UTC':m.hour||0,'Today · UTC':m.runs||0,'Last success':at(m.success),'Last HTTP error':at(log?.at),'Estimated cost':!priced?.known?'Unknown':'₹'+priced.estimated,'Provider remaining':k==='sportmonks'&&major?.remaining!=null&&major.reset>Date.now()/1000?major.remaining+' · last endpoint':'Unverified'})+
    A((k==='gemini'?B('gem50',saved?'Edit Gemini':'Set key',false,!ai):s?B('key-'+k,saved?'Edit key':'Add API'):link(external?'Edit AI route':'Feed setup',route))+
      (s&&s!=='Missing'?B('remove-'+k,'Remove key'):'')+B('toggle-'+k,i.disabled?'Turn ON':'Turn OFF')+B('hold-'+k,i.hold?'Resume':'Pause',false,i.disabled)+
      (test?B('test-'+k,'Test connection'):link(external?'Route checks':'Review test eligibility',route))+B('log-'+k,'View logs'))+
    more('Local usage and resets',table(['Window','Used','Left','Reset UTC'],fields.map(f=>{
     const used=f==='day'?m.runs||0:m[f]||0,now=new Date(),seconds={minute:60,hour:3600,day:86400}[f]
     const next=seconds?(Math.floor(now.getTime()/1000/seconds)+1)*seconds*1000:Date.UTC(now.getUTCFullYear(),now.getUTCMonth()+1,1)
     return [f,used,a[f]==null?'Inherit':Math.max(0,a[f]-used),new Date(next).toISOString().slice(0,16).replace('T',' ')]
    })))+
    form('limits-'+k,'<div class="inputs46">'+fields.map(f=>inp(f,'Per '+f,a[f]??'','number','min="0" max="100000000" placeholder="Inherit"')).join('')+
     inp('gap','Minimum gap (s)',i.limits[0],'number','min="0" max="86400" required')+'</div>','Save limits')+
    (k==='gemini'?B('budgetGem50','Edit allowance'):link('Permissions & service settings',route))+(priced?link('Service costs','/validation#budget'):'')+'</article>'
  }).join('')
  render('APIs & Budget',(b?P('This month',metrics({'Planned and estimated':'₹'+b.estimated,'Monthly limit':'₹'+b.cap,'Alert':'₹'+b.threshold,'Gemini':'₹'+b.geminiUsed+' / ₹'+b.gemini})+N('Request counts are measured. Charges are estimates. Provider invoices are not connected.')+amounts):N('Budget unavailable. No settings changed.'))+N('Local request limits · blank inherits existing policy. Zero requests pauses that window. A zero gap adds no delay. UTC counters begin at upgrade except existing daily usage. Provider quotas and spending safeguards still apply.')+
   more('Coverage, feed approvals & costs',controls+link('Monthly spending','/validation#budget'))+'<div class="cards46">'+cards+'</div>')
  if(b){
   on('budgetGem50',()=>{const el=root.querySelector('#budget50');el.closest('details').open=true;el.elements.ai.focus()})
   submit('budget50',q=>{
    const v=[+q.total,+q.ai,+q.alert],prior=[b.cap,b.gemini,b.alert,b.ceiling]
    if(v[1]>v[0]&&v[1]!==prior[1])throw Error('Gemini allowance cannot exceed the total.')
    const raise=v.some((a,i)=>a>prior[i])
    confirmAction(raise?'Approve higher spending limit':'Save monthly limits',current=>budgetCall({op:'limits',cap:v[0],gemini:v[1],alert:v[2],prior,raiseApproved:raise,current,confirm:true}),N('Total ₹'+v[0]+' · Gemini ₹'+v[1]+' · alert at '+v[2]+'%. No subscription change.'))
   })
  }
  if(ai)on('gem50',()=>confirmAction('Gemini settings',async(current,q)=>{
    const secret=q.gemkey.trim()
    if(!secret&&ai.key!=='Saved')throw Error('Enter a Gemini API key.')
    const paid=q.funding==='credits'
    return activation46({action:'newsWeather',op:'gemini',ownerConfirmation:current,args:{
      secret,limit:Number(q.daily),prepaid:paid,free:!paid,consent:q.yes==='on',enabled:q.auto==='on',major:q.live==='on',language17:q.lang==='on'}})
  },inp('gemkey','Gemini API key','','password','autocomplete="off" spellcheck="false" placeholder="Leave blank to keep saved key"')+
   inp('daily','Daily manual fallback limit',ai.limit,'number','min="1" max="50" required')+
   '<label>Existing project<select name="funding"><option value="free">Free only</option><option value="credits" '+(ai.prepaid?'selected':'')+'>Authorized credits</option></select></label>'+
   tick('auto','Process permitted news automatically',ai.enabled)+tick('live','Include eligible live research',ai.major)+tick('lang','Include language analysis',ai.language17)+
   N('Confirm only permitted source use within the selected project. This renews the seven-day local consent. A successful test and spending limits still apply. No billing change.')))


  const saved47=sessionStorage.getItem('saved47');if(saved47){sessionStorage.removeItem('saved47');ui.toast(saved47)}
  for(const i of all){
   const k=i.name.slice(4),name=names[k]||k
   const manage=(action,args={})=>confirmAction(name+' · '+(action==='allowance'?'save limits':action),current=>request({op:'manage44',channel:i.name,action,current,confirm:true,...args}),'',()=>{sessionStorage.setItem('saved47',name+' settings saved');location.reload()})
   on('toggle-'+k,()=>manage(i.disabled?'enable':'disable'))
   on('hold-'+k,()=>manage(i.hold?'resume':'pause'))
   submit('limits-'+k,v=>manage('allowance',{allowance:Object.fromEntries(fields.map(f=>[f,v[f]===''?null:+v[f]])),gap:+v.gap}))
   on('log-'+k,()=>show(name+' · recent attempts',i.events.length?table(['Time','Result'],i.events.map(e=>[at(e.at),e.state])):N('No recorded requests.')))
   const action=(label,q,fields='')=>confirmAction(label+' · '+name,async(current,v)=>{
    return activation46({...(typeof q==='function'?q(v):q),ownerConfirmation:current})
   },fields,r=>{if(label==='Test connection')show(name,N(r.message||r.notice||(r.diagnostic?'HTTP '+r.diagnostic.http+' · '+r.diagnostic.ms+' ms':r.probe?.status||'Check finished. Review the provider report.')));else location.reload()})
   on('key-'+k,()=>action('Save key',v=>({action:'saveKey',kind:k,secret:v.secret.trim()}),inp('secret','New API credential','','password','required autocomplete="off"')))
   on('remove-'+k,()=>action('Remove local key',k==='gemini'?{action:'newsWeather',op:'geminiRemove',args:{confirm:true}}:{action:'removeKey',kind:k,confirm:true},N('Remove only this local credential. Historical matches and forecasts are kept. Subscriptions are unchanged.')))
   on('test-'+k,()=>action('Test connection',k==='sportradar'?{action:'radar19',op:'probe',confirm:true}:k==='openmeteo'?v=>({action:'newsWeather',op:'weatherTest',args:{venue:v.venue.trim(),confirm:true,noncommercial:true}}):k==='sportmonks'?{action:'majorCheck20',confirm:true,included:true}:k==='gemini'?{action:'newsWeather',op:'geminiTest',args:{confirm:true}}:{action:'check',kind:k,confirm:true},k==='openmeteo'?'<label>Authorized noncommercial weather test<select name="venue">'+c.venues.map(v=>'<option>'+E(v)+'</option>').join('')+'</select></label>'+N('Confirm eligible noncommercial use only.'):N('Confirm existing permission and included capacity before sending a request.')))
  }
  return
 }
 if(view==='Intelligence'){
  render('News, Weather & Pitch',links(['News & weather','/news-weather'],['Assistant','/assistant'])+P('Explore evidence',links(['Player histories','/players'],['Ground and pitch library','/pitch-library'],['Historical archive','/archive'],['Match evidence','/records'],['Competition and season profiles','/training'],['Live observations','/feeds']))+
   P('Evidence availability',table(['Worker','Observed','Processed','Unit','Updated'],workers.map(w=>[w.label,w.received,w.processed,w.units,at(w.last_ok)]))))
  return
 }
 if(view==='Operations'){
  const control=await request({op:'channels44'})
  const rows=control.channels.filter(i=>!i.name.startsWith('api_')&&!i.name.startsWith('engine')).map(item=>{
   const m=item.meter,l=item.limits
   const state=item.disabled?'Disabled':item.hold?'Paused':l?.[1]&&m.runs>=l[1]?'Daily limit':item.events[0]?.state||(l?'Awaiting first check':'Selected for shadow')
   return '<tr><td>'+E(item.label)+'</td><td>'+E(state)+'</td><td>'+E(l?(m.runs||0)+' / '+(l[1]||'—')+' · '+l[0]+'s':'—')+'</td><td>'+E(at(m.stamp))+'</td><td>'+
    A(B('toggle-'+item.name,item.disabled?'Enable':'Disable')+B('hold-'+item.name,item.hold?'Resume':'Pause',false,item.disabled)+
    (l?B('edit-'+item.name,'Edit limits')+B('logs-'+item.name,'Logs'):'')+B('reset-'+item.name,'Reset'))+'</td></tr>'
  }).join('')
  const sourceActions=[]
  const profiles=control.sources.map(item=>{
   const make=(action,label,key='')=>{
    const id='source44-'+sourceActions.length
    sourceActions.push(()=>on(id,()=>confirmAction(label+' · '+item.name,current=>request({op:'source44',action,name:item.name,kind:item.kind,current,confirm:true,key}),
     N(action==='check'?'Approved publisher tests use the shared request allowance.':'Existing historical records are retained.'),
     r=>action==='check'?ui.toast(r.message):location.reload())))
    return B(id,label)
   }
   return more(item.kind+' · '+item.name+' · '+(item.held?'Paused':item.enabled?'Enabled':'Disabled'),
    N(item.expires?'Permission expires '+item.expires:'')+A(item.kind==='rss'?make('remove','Remove preferences'):
     item.enabled?make('pause','Pause')+make('disable','Disable')+make('check',item.kind==='news'?'Test connection':'Validate policy')+
      item.ids.map(k=>make('unmap','Remove '+k,k)).join(''):
      (item.held?make('resume','Resume'):'')+make('remove','Remove source')))
  }).join('')
  render('Advanced Diagnostics',overview+P('Recovery copies',metrics({'Local encrypted copy':at(x.local?.at),'Encrypted size':x.local?.size?fmt(x.local.size)+' bytes':'—','Sync':x.relay?.status,'Pending':x.relay?.pending,'Feed window':'72 h','Remote verified':backup.remote_confirmed?'Yes':'No'})+N(backup.state)+N('Last encrypted local copy · '+(x.local?.name||'None found')))+
   P('Firebase Storage',N(fb.state||'Not configured')+metrics({'Destination':fb.destination||'—','Last readback':at(fb.verified_at),'Size · bytes':fb.bytes,'Next check':at(fb.next),'Retention · days':fb.retention_days,'Monthly estimate':fb.storage_inr_month==null?'Unconfirmed':'₹'+fb.storage_inr_month})+N('Use Offsite Backup.cmd on the hosting PC to configure, verify or pause. Keep the separate recovery key offline.'))+alerts+more('Server settings & local backups','<div id="legacy40"></div>'))
  const html='<div class="scroll"><table><thead><tr><th>Control</th><th>Gate or last result</th><th>Today / cap · gap</th><th>Last dispatch</th><th>Actions</th></tr></thead><tbody>'+rows+'</tbody></table></div>'
  root.querySelector('.desk40').insertAdjacentHTML('beforeend','<div id="workers46"></div>'+P('Engine & worker switches',
   N('Worker counts include scheduled checks. Connections count outbound attempts, including tests. Days use UTC. Provider permissions, shared usage limits and costs still apply. Shadow selection only affects the experimental challenger.')+
   B('refreshChannels','Refresh status')+html+more('Activity',table(['Time','Worker','Change'],
    control.history.slice().reverse().map(e=>[at(e.at),e.name,(e.action||(e.hold?'Paused':'Resumed'))+(e.limits?' · '+e.limits.join('s / '):'')]))))+
   P('Saved source policies',controls+N('Use provider setup to add or edit permissions. Disable a source before removing it. Fixed feeds retain their built-in addresses.')+profiles))
  if(location.hash==='#workers46')root.querySelector('#workers46').scrollIntoView()
  sourceActions.forEach(bind=>bind())
  on('refreshChannels',()=>location.reload())
  for(const item of control.channels){
   const change=(action,label,fields='')=>confirmAction(label+' · '+item.label,(current,v)=>request({op:'manage44',action,channel:item.name,current,confirm:true,
    ...(action==='configure'?{gap:+v.gap,cap:+v.cap}:{})}),fields)
   on('toggle-'+item.name,()=>change(item.disabled?'enable':'disable',item.disabled?'Enable':'Disable'))
   on('edit-'+item.name,()=>change('configure','Edit limits',N('Zero keeps the existing system limits. These settings can only reduce dispatch frequency.')+
    inp('gap','Minimum seconds between attempts',item.limits[0],'number','required min="0" max="86400"')+
    inp('cap','Maximum daily attempts',item.limits[1],'number','required min="0" max="100000"')))
   on('reset-'+item.name,()=>change('reset','Clear extra limits and pause',N('Resume separately. Credentials, usage and billing limits are preserved.')))
   on('logs-'+item.name,()=>show(item.label,N('Failures since tracking began · '+(item.meter.errors||0)+' · Last explicit success · '+at(item.meter.success))+
    table(['Time','Result'],item.events.map(e=>[at(e.at),e.state]))))
   on('hold-'+item.name,()=>confirmAction((item.hold?'Resume ':'Pause ')+item.label,
    current=>request({op:'hold44',channel:item.name,hold:!item.hold,current})))
  }
  return
 }
 const history=i=>table(['Format','Finished','Fit','Test','Prior Brier','Selected Brier','Log loss','ECE','Decision'],jobs.map(j=>[j.group,at(j.finished),j.fit,j.parts?.[3],num(j.old?.[i]?.brier),num(j.new?.[i]?.brier),num(j.new?.[i]?.loss),num(j.new?.[i]?.ece),j.decision]))
 if(view==='EngineHealth'){
  const gate=await request({op:'gating44'})
  const ctl=(await request({op:'channels44'})).channels.filter(i=>i.name.startsWith('engine'))
  const cards='<div class="cards46">'+names.slice(0,6).map((name,n)=>{
   const i=ctl.find(c=>c.name==='engine'+n),r=metrics6[n]
   return P(name,metrics({'Shadow':i?i.disabled?'Disabled':i.hold?'Paused':'Enabled':'No independent switch','Last lab run':at(last?.finished),'Replay Brier':num(r?.[1]),'Latest shadow weight':num(i?gate.latest?.weights?.[gate.latest?.names?.indexOf(i.label.replace('Shadow · ',''))]:null)})+
    (i?A(B('toggle-'+i.name,i.disabled?'Enable':'Disable')+B('pause-'+i.name,i.hold?'Resume':'Pause',false,i.disabled)):N('Sixth Sense · no production weight. See AI Engine Health for the local replay artifact check.')))
  }).join('')+'</div>'
  const state=m.active?'Manager busy':d.master?.stale?'Check worker heartbeat':last?'Waiting for new evidence':'Waiting for first fit'
  const engines=names.map((name,i)=>{
   const r=metrics6[i],delta=r?.[0]?(r[0]-r[1])/r[0]:null
   return more(name+'   ·   '+state+'   ·   '+num(r?.[0])+' → '+num(r?.[1]),
    metrics({'Lab version':model,'Fit attempts':fmt(x.fitted),'Log loss':num(r?.[3]),'Relative Brier change':delta==null?'—':(delta*100).toFixed(4)+'% lower','Candidate live weight':'0%','Last fit':at(last?.finished),'Latest job':last?.job})+
    N('Latest across each cohort. Production weights vary with the forecast. See the actual match trace for effective weights.')+history(i)+
    N(workers.filter(w=>w.training).map(w=>w.label+' · '+w.fields.join(', ')).join(' • ')))
  }).join('')
  const matrix=table(['Feature group','Data processed','Nonzero fit cells',...names.slice(0,6)],workers.map(w=>[w.label,fmt(w.processed),w.training||'—',...names.slice(0,6).map((_,i)=>!w.training?'—':x.effects[w.i]?.[i]==null?'Fit':num(x.effects[w.i][i]))]))
  render('AI & Learning',headlines+N('Switches affect experimental selection only. Keep at least two engines available. The production champion is unchanged.')+cards+N(x.reason41)+P('Wicket risk · chronological replay',engines)+P('Worker contributions',N('Numbers are changes in test Brier when adding a feature group. Negative is better. Fit means the design contained active cells but no isolated effect was measured. A dash means no demonstrated fit in this study. Groups overlap and cannot be added. Autonomous Research is the joint final block with disagreement, contact, weather and pitch.  All candidate production weights are zero.')+matrix)+
   P('Supervisor',overview+alerts+table(['Worker','Status','Last success','Next due','Queue','Missing','Retries','Error'],workers.map(w=>[w.label,w.status,at(w.last_ok),at(w.due),w.pending,w.missing,w.retries,w.error])))+
   P('Dynamic Context-Aware Engine Gating',metrics({'Shadow':gate.paused?'Paused':gate.authorized?'Collecting evidence':'Awaiting study permissions','Eligible comparisons':gate.n,'Champion Brier':num(gate.champion),'Challenger Brier':num(gate.probability)})+
    N('Selected · '+gate.selected.join(', '))+
    (gate.latest?N(gate.latest.cohort.join(' · ')+' · '+gate.latest.support+' neighboring deliveries · Outside prior range · '+(gate.latest.unusual.join(', ')||'None'))+
     metrics({'Issued':at(gate.latest.issued),'Oldest active condition · seconds':num(gate.latest.oldestActiveSeconds),'Vote spread':num(gate.latest.disagreement),'Prior absolute error · 90th percentile':num(gate.latest.error90),'Calibration outcomes':gate.latest.calibrationN})+
     table(['Engine','Shadow weight','Contribution'],gate.latest.names.map((name,i)=>[name,num(gate.latest.weights[i]),num(gate.latest.contributions?.[i])])):'')+
    more('Installed ensemble · '+gate.version,table(['Cohort','Available from','Records','Calibration',...gate.engines],gate.models.map(v=>[v.cohort,v.available,v.records,v.calibration,...v.weights.map(num)]))+
     N('Base weights before prospective method selection. Only listed cohorts have installed models. Test cricket has no approved model.'))+
    N('Run estimates use paired champion and condition forecasts from completed matches. Missing targets lack comparable evidence. Test cricket remains unsupported.')+
    table(['Latest shadow target','Matches','Base weight','Condition weight','Runs','Fit RMSE'],Object.entries(gate.horizons).map(([k,v])=>[k,v.matches,...v.weights.map(num),num(v.value),num(v.residualRMSE)]))+
    link('Manage monitoring','/operations'))+
   more('Live execution and model traces','<div id="legacy40"></div>'))
  for(const i of ctl){
   const set=action=>confirmAction(action+' · '+i.label,current=>request({op:'manage44',channel:i.name,action,current,confirm:true}))
   on('toggle-'+i.name,()=>set(i.disabled?'enable':'disable'))
   on('pause-'+i.name,()=>set(i.hold?'resume':'pause'))
  }
  return
 }
 if(view==='Training'){
  const cfg=(await request({op:'channels44'})).training
  const run=action=>confirmAction('Training Manager · '+action,current=>desk({op:'manager',action,current,confirm:true}),N('Heavy jobs run on the paired laptop. Deployment keeps the live champion unless every validation gate passes.'),r=>{ui.toast(r.message);setTimeout(()=>location.reload(),2200)})
  const actions={auto:m.automatic?'Automatic training · ON':'Automatic training · OFF',manager:'Import dataset',file:'Select file',folder:'Select folder',train:'Start training',custom:'Train imported data',pause:'Pause training',resume:'Resume training',sync:'Sync now',deploy:'Deploy verified model',rollback:'Rollback'}
  const files=x.imports||{}
  const importHistory=Object.entries(files.groups||{}).map(([g,r])=>more(g+' · '+r.status,
     N(r.reason||r.scope||'')+(r.scores?metrics({'Fit':r.fit,'Calibrate':r.cal,'Validate':r.validation.rows,'Test':r.test})+
     table(['Model','Test n','Brier','Log loss','ECE','Lab weight'],Object.entries(r.scores).map(([k,v])=>[k,v.n,num(v.brier),num(v.logloss),num(v.ece),num(r.weights?.[k])]))+N('Model digest · '+r.artifact):''))).join('')
  const details=files.posterior?N('Separate role study · '+fmt(files.posterior.training)+' fit / '+fmt(files.posterior.test)+' test · baseline '+num(files.posterior.brier[0])+' → '+num(files.posterior.brier[1])):''
  render('Laptop & Learning',links(['Engine performance','/engines'],['Pitch and conditions','/intelligence'])+P('Training Manager',metrics({'Machine':m.role,'Manager':m.active?'Working':'Idle','Automatic':m.automatic?'On':'Off','Local connector':m.paired?'Key saved':'Unpaired','Last change':at(m.at),'Sync':at(m.sync)})+N(m.state)+N(m.role==='Server'?'This server collects and serves. Only the laptop trains.':'Resume continues the last manual job or restores automatic checks.')+A(Object.entries(actions).filter(([k])=>m.role!=='Server'||!['file','manager','folder','train','custom','resume'].includes(k)).map(([k,v])=>B(k,m.role==='Server'&&k==='auto'?'Automatic transfer · '+(m.automatic?'ON':'OFF'):m.role==='Server'&&k==='pause'?'Pause transfer':v,k==='train')).join('')+B('accuracy','View accuracy report')+B('refresh','Refresh'))+N('File and folder pickers open on the local Windows desktop. The scheduled laptop worker checks every 15 minutes when signed in. Heavy fits need eligible new data.'))+
   P('Completed learning',headlines+history(6)+link('View all six engines','/engines'))+
   P('Imported datasets',table(['File','Date','Bytes','Games','Rows','New','Duplicates','Features','Local scan','Result'],(files.files||[]).map(v=>[v.name,at(v.at),v.size,v.matches,v.rows,v.added,v.rows-v.added,v.features,v.defender_scanned?fmt(v.defender_scanned)+' scanned · '+fmt(v.not_scanned||0)+' unchecked':'Not scanned',v.result]))+
    N(files.state||'Only completed fits count as training.')+importHistory+details+table(['Digest','Fit per eligible engine','Calibration','Validation','Test'],Object.entries(files.used||{}).map(([k,v])=>[k.slice(0,12),v.fit,v.cal,v.validation,v.test])))+
   more('Source permissions, accuracy history & league profiles','<div id="legacy40"></div>'))
  for(const k in actions)on(k,()=>run(k==='auto'?m.automatic?'off':'on':k))
  const relay=x.relay||{}, peer=relay.peer||{}, ack=relay.last_backup_ack
  root.querySelector('.desk40').insertAdjacentHTML('afterbegin','<div id="connector50"></div>'+P('Connector',
   metrics({'Local key':m.paired?'Configured':'Unpaired','Peer contact':peer.at?at(peer.at):'Unconfirmed',
     'Last verified transfer':relay.last_sync?at(relay.last_sync):'None','Awaiting receipt':relay.pending||0,
     'Acknowledged':relay.acknowledged||0,'Over 72 hours':relay.overdue||0,'Two-way check':at(relay.roundtrip),'Laptop worker check':at(peer.check),'Latest archive':at(peer.archived),'Completed memory fits':peer.fits??'Unknown','Latest fit':at(peer.fit),'Last evaluation':at(peer.evaluation)})+
   N(ack?'Archive and backup verified · '+ack.rows+' staging records cleared · '+at(ack.at)+' · '+ack.batch.slice(0,12):'No backed-up batch acknowledged yet.')+
   (relay.overdue||relay.held&&Object.keys(relay.held).length?N('Queue needs attention · '+Object.values(relay.held||{}).join(', ')+' · Unconfirmed rows stay queued within source retention limits.'):'')+
   (m.paired?B('probe50','Check connection'):'')+
   more('Connect another server or move files manually',N('On the laptop open Connector. Use your existing unsaved key or generate a separate key for a new server. Keep the form open until the same key is entered on both devices. Open Home → Add connector on that server. Use matching signed versions and one active server at a time.')+N('Link only the two private Exchange folders. For a manual check copy disk38-Server.cg35 to the laptop, run Sync now, return disk38-Laptop.cg35, then check again. Copy authorized move38 packets and return ack38 receipts the same way. Never copy keys, applications or databases. A folder alone is not a link.'))+
   N(Object.entries(x.relaySources||{}).map(([k,v])=>k+' · '+(v?'scope present':'no transfer grant')).join(' / '))+
   (x.separate49&&!m.paired?B('pair49','Add connector'):'')+N('Only authenticated messages are counted. Local configuration alone cannot confirm delivery.')))
  on('probe50',async()=>{const a=await desk({op:'probe50'});ui.toast(a.message);setTimeout(()=>location.reload(),2200)})
  if(x.separate49&&!m.paired)on('pair49',()=>confirmAction('Pair laptop',
   (current,q)=>{
    if(!/^[a-fA-F0-9]{64}$/.test(q.pairkey))throw Error('Pairing key must have exactly 64 hexadecimal characters.')
    if(q.transfer49!=='on')throw Error('Confirm transfers within existing data grants before pairing.')
    return desk({op:'pair49',key:q.pairkey,transfer:q.transfer49==='on',confirm:true,current})
   },
   N('Use the dedicated CreasePrivate30 / Exchange folder. Configure private folder synchronization separately. Never use a source repository.')+
   inp('pairkey','Training Manager pairing key','','password','required minlength="64" maxlength="64" pattern="[A-Fa-f0-9]{64}" autocomplete="off"')+
   '<label class="approval"><input type="checkbox" name="transfer49" required> Allow transfers only within existing data grants</label>'))
  root.querySelector('.desk40').insertAdjacentHTML('beforeend',P('Automatic learning limits',N('Local automatic checks only. Equal hours allow all day. Server role still prohibits heavy fitting. Below either free-space threshold the worker waits.')+
   form('schedule44',inp('start','Start hour UTC',cfg.start,'number','required min="0" max="23"')+inp('end','End hour UTC',cfg.end,'number','required min="0" max="23"')+
    inp('ram','Free RAM · MiB',cfg.ram,'number','required min="1500" max="1048576"')+inp('disk','Free disk · GiB',cfg.disk,'number','required min="2" max="10000"'),'Save limits')))
  submit('schedule44',v=>confirmAction('Save automatic learning limits',current=>request({op:'manage44',channel:'memory37',action:'training',current,confirm:true,training:{start:+v.start,end:+v.end,ram:+v.ram,disk:+v.disk}})))
  on('accuracy',()=>location.assign('/admin/engines'));on('refresh',()=>location.reload())
 }
}
