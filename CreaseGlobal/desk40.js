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
 const link=(name,path)=>'<a class="jump40" href="/admin'+path+'">'+E(name)+icon('arrow')+'</a>'
 const inp=(k,label,v='',type='text',extra='')=>'<label>'+E(label)+'<input name="'+k+'" type="'+type+'" value="'+E(v)+'" '+extra+'></label>'
 const tick=(k,label,on)=>'<label class="approval"><input type="checkbox" name="'+k+'" '+(on?'checked':'')+'> '+E(label)+'</label>'
 const form=(id,body,btn)=>'<form class="vertical" method="post" id="'+id+'">'+body+'<button class="primary">'+E(btn)+'</button></form>'
 const on=(name,f,base=root)=>{const b=base.querySelector('[data-run="'+name+'"]');if(b)b.onclick=async ev=>{ev.stopPropagation();b.disabled=true;try{await f()}catch(e){ui.toast(e.message)}finally{b.disabled=false}}}
 const submit=(name,f,base=root)=>{const el=base.querySelector('#'+name);if(el)el.onsubmit=async ev=>{ev.preventDefault();ev.stopPropagation();const b=el.querySelector('button');b.disabled=true;try{await f(Object.fromEntries(new FormData(el)))}catch(e){ui.toast(e.message)}finally{b.disabled=false}}}
 function confirmAction(label,fn,extra='',done=()=>location.reload()){
  show(label,form('confirm40',extra+inp('current','Current owner password','','password','required autocomplete="current-password" maxlength="128"')+tick('yes','I confirm this change or access.',false),'Confirm')+'<output role="alert"></output>')
  submit('confirm40',async q=>{
   const field=modal.querySelector('input[type=password]');field.value=''
   if(!q.yes){modal.querySelector('output').textContent='Tick the confirmation box.';return}
   try{const data=await fn(q.current,q);modal.close();modal.replaceChildren();await done(data)}
   catch(e){modal.querySelector('output').textContent=e.message}
  },modal)
 }
 const pair=(a,b)=>'<div class="pair">'+a+b+'</div>'
 const render=(name,s,tag='')=>{root.innerHTML='<div class="desk40">'+title(name,tag?chip(tag):'')+s+'</div>'}
 const audit=rows=>table(['Time','Account','Action'],rows.map(a=>[at(a.at),a.account||'Owner',a.event]))
 const loginLogs=rows=>table(['Time','Address','Browser','OS','Device','Result'],rows.map(a=>[at(a.at),a.ip,a.browser,a.os,a.device,a.status]))
 const links=(...pairs)=>pairs.map(([n,p])=>link(n,p)).join('')
 const counts=d=>metrics({'Registered':d.registered,'Active users':d.active,'Free accounts':d.free,'Premium':d.premium,'Paid revenue':'₹'+d.revenue,'Expiring soon':d.expiring})
 const username=x=>x.name+' · #'+x.id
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
  render('Account & security',metrics({'Password':s.password?'Configured':'Setup needed','Other sessions':s.others,'Recovery':s.recovery,'Two-factor':s.twofactor?'Active':'Unavailable'})+pair(P('Owner password',passwordFields(s.password?'change':'reset')),P('Session protection',N('Only this browser stays signed in when you revoke the others.')+B('end','Revoke other sessions')+N('Use Owner password.cmd on this Windows account to generate an eight-digit code. It expires after ten minutes.')+B('recover','Recover with a Windows code')+link('Keys and viewer access','/accounts')))+P('Recent owner logins',loginLogs(s.logins))+more('Administrative audit',audit(s.events)))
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
  const act=(token,label)=>confirmAction(label,current=>request({op:'deploy31',approval:token,current}),N('Processing pauses briefly while the supervisor creates a backup and verifies the package.'))
  const remote=async (action,fields={})=>request({op:'github44',action,...fields})
  const g=await remote('status')
  const target={tag:g.latest,digest:g.digest}
  const blocked=g.busy||!g.compatible||!!g.schedule||!u.ok||!!u.approval
  const change=(action,label,fields={})=>confirmAction(label,current=>remote(action,{current,...fields}))
  const plan=g.schedule?N('Scheduled '+g.schedule.approved[0]+' · '+at(g.schedule.at))+B('cancelPlan','Cancel scheduled install'):
    inp('installAt','Optional installation time within 24 hours','','datetime-local')+B('schedule','Schedule this release',false,blocked)
  render('Software updates',P('Installed release',metrics({'Crease Global':g.version,'Integrity':u.ok?'Verified':'Check files','Free space':fmt(u.free)+' MiB','Backup':u.backup||'Before update'})+N('Installed package · '+u.installed))+
   P('Private GitHub releases',N(g.configured?'Latest · '+(g.latest||'Check required')+' · '+at(g.checked):'Provision the read-only GitHub App under the service account.')+
    '<output id="releaseProgress" role="status">'+E(g.progress)+' · '+E(u.status)+'</output>'+
    A(B('check44','Check for updates',false,!g.configured||g.busy)+B('get44','Download and install update',true,blocked))+
    '<pre style="white-space:pre-wrap">'+E(g.notes||'')+'</pre>'+
    (g.configured?plan+A(B('auto44',g.auto?'Disable daily checks':'Enable daily checks')):'')+
    table(['Time','Update activity'],g.events.slice().reverse().map(x=>[at(x.at),x.message])))+
   P('Available release',N(u.available||'No staged release')+N(u.notes||u.status)+N(u.compatible?'Compatible package verified':'No compatible change approved')+A(B('install','Install update',true,!u.approval)+B('rollback','Rollback',false,!u.rollback)+B('refresh','Refresh status'))+N('Only signed, compatible packages may be applied. Training stays separate. Recovery runs if startup checks fail.'))+
   more('Previous releases',table(['Version','Time','Status','Backup'],u.history.map(x=>[x.version,at(x.at),x.status,x.backup]))))
  on('install',()=>act(u.approval,'Install approved update'));on('rollback',()=>act(u.rollback,'Restore previous software'));on('refresh',()=>location.reload())
  on('check44',()=>change('check','Check private releases'))
  on('auto44',()=>change('configure','Change daily checks',{auto:!g.auto}))
  on('get44',()=>change('install','Back up and install '+g.latest,target))
  on('cancelPlan',()=>change('cancel','Cancel scheduled installation'))
  on('schedule',()=>{
   const time=Date.parse(root.querySelector('[name=installAt]').value)
   if(!(time>Date.now()&&time<Date.now()+86400000))throw Error('Choose a time within the next 24 hours.')
   return change('schedule','Install '+g.latest+' at '+new Date(time).toLocaleString(),{...target,at:time/1000})
  })
  const output=root.querySelector('#releaseProgress')
  if(g.busy||['Requested','Switching','Verifying'].includes(u.status)){
   const poll=async()=>{
    if(!output.isConnected)return
    try{
     const next=await remote('status')
     if(!next.busy){
      const state=await request({op:'updates31'})
      if(!['Requested','Switching','Verifying'].includes(state.status))return location.reload()
      output.textContent=state.status
     }else{
      output.textContent=next.progress
     }
    }catch{output.textContent='Waiting for the local service to restart'}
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
  render('Overview',counts(x.counts)+metrics({'Online · opt-in':x.online,'Live matches':x.feed.count,'Live feed':x.feed.status,'Website':'Responding','API estimate':'₹'+cost.estimated.toFixed(2),'Latest backup':at(x.local?.at)})+
   pair(P('Learning activity',N('Historical next-delivery wicket study. Lower Brier is better.')+headlines+N(x.reason41)+N('Latest study evaluated '+Math.min(6,metrics6.length)+' engines. Current inference count requires an active forecast.')+link('Engines & workers','/engines'),'wave'),P('System health',overview+alerts+link('Storage & backups','/operations'),'shield'))+
   more('Advanced operations','<div id="legacy40"></div>'),'Private')
  return
 }
 if(view==='Budget'){
  render('API & budget',metrics({'Monthly ceiling':'₹'+cost.cap,'Alert':'₹'+cost.alert_inr,'Committed':'₹'+cost.fixed,'Estimated':'₹'+cost.estimated.toFixed(2),'Gemini allowance':'₹'+cost.gemini.cap,'Feed updated':at(x.feed.last)})+P('Connections',controls)+N('API estimates use the local commitment and usage ledger. The provider invoice is authoritative.'))
  return
 }
 if(view==='Intelligence'){
  render('Cricket intelligence',P('Explore evidence',links(['Player histories','/players'],['Ground and pitch library','/pitch-library'],['Historical archive','/archive'],['Match evidence','/records'],['Competition and season profiles','/training'],['Live observations','/feeds']))+
   P('Evidence availability',table(['Worker','Observed','Processed','Unit','Updated'],workers.map(w=>[w.label,w.received,w.processed,w.units,at(w.last_ok)]))))
  return
 }
 if(view==='Operations'){
  const control=await request({op:'channels44'})
  const rows=control.channels.map(item=>{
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
  render('Storage & backups',overview+P('Recovery copies',metrics({'Local encrypted copy':at(x.local?.at),'Encrypted size':x.local?.size?fmt(x.local.size)+' bytes':'—','Sync':x.relay?.status,'Pending':x.relay?.pending,'Feed window':'72 h','Remote verified':backup.remote_confirmed?'Yes':'No'})+N(backup.state)+N('Last encrypted local copy · '+(x.local?.name||'None found')))+
   P('Firebase Storage',N(fb.state||'Not configured')+metrics({'Destination':fb.destination||'—','Last readback':at(fb.verified_at),'Size · bytes':fb.bytes,'Next check':at(fb.next),'Retention · days':fb.retention_days,'Monthly estimate':fb.storage_inr_month==null?'Unconfirmed':'₹'+fb.storage_inr_month})+N('Use Offsite Backup.cmd on the hosting PC to configure, verify or pause. Keep the separate recovery key offline.'))+alerts+more('Server settings & local backups','<div id="legacy40"></div>'))
  const html='<div class="scroll"><table><thead><tr><th>Control</th><th>Gate or last result</th><th>Today / cap · gap</th><th>Last dispatch</th><th>Actions</th></tr></thead><tbody>'+rows+'</tbody></table></div>'
  root.querySelector('.desk40').insertAdjacentHTML('beforeend',P('Automatic monitoring',
   N('Worker counts include scheduled checks. Connections count outbound attempts, including tests. Days use UTC. Provider permissions, shared usage limits and costs still apply. Shadow selection only affects the experimental challenger.')+
   B('refreshChannels','Refresh status')+html+more('Activity',table(['Time','Worker','Change'],
    control.history.slice().reverse().map(e=>[at(e.at),e.name,(e.action||(e.hold?'Paused':'Resumed'))+(e.limits?' · '+e.limits.join('s / '):'')]))))+
   P('Saved source policies',controls+N('Use provider setup to add or edit permissions. Disable a source before removing it. Fixed feeds retain their built-in addresses.')+profiles))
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
  const state=m.active?'Manager busy':d.master?.stale?'Check worker heartbeat':last?'Waiting for new evidence':'Waiting for first fit'
  const engines=names.map((name,i)=>{
   const r=metrics6[i],delta=r?.[0]?(r[0]-r[1])/r[0]:null
   return more(name+'   ·   '+state+'   ·   '+num(r?.[0])+' → '+num(r?.[1]),
    metrics({'Lab version':model,'Fit attempts':fmt(x.fitted),'Log loss':num(r?.[3]),'Relative Brier change':delta==null?'—':(delta*100).toFixed(4)+'% lower','Candidate live weight':'0%','Last fit':at(last?.finished),'Latest job':last?.job})+
    N('Latest across each cohort. Production weights vary with the forecast. See the actual match trace for effective weights.')+history(i)+
    N(workers.filter(w=>w.training).map(w=>w.label+' · '+w.fields.join(', ')).join(' • ')))
  }).join('')
  const matrix=table(['Feature group','Data processed','Nonzero fit cells',...names.slice(0,6)],workers.map(w=>[w.label,fmt(w.processed),w.training||'—',...names.slice(0,6).map((_,i)=>!w.training?'—':x.effects[w.i]?.[i]==null?'Fit':num(x.effects[w.i][i]))]))
  render('AI engines & workers',headlines+N(x.reason41)+P('Wicket risk · chronological replay',engines)+P('Worker contributions',N('Numbers are changes in test Brier when adding a feature group. Negative is better. Fit means the design contained active cells but no isolated effect was measured. A dash means no demonstrated fit in this study. Groups overlap and cannot be added. Autonomous Research is the joint final block with disagreement, contact, weather and pitch.  All candidate production weights are zero.')+matrix)+
   P('Supervisor',overview+alerts+table(['Worker','Status','Last success','Next due','Queue','Missing','Retries','Error'],workers.map(w=>[w.label,w.status,at(w.last_ok),at(w.due),w.pending,w.missing,w.retries,w.error])))+
   P('Dynamic Context-Aware Engine Gating',metrics({'Shadow':gate.paused?'Paused':gate.authorized?'Collecting evidence':'Awaiting study permissions','Eligible comparisons':gate.n,'Champion Brier':num(gate.champion),'Challenger Brier':num(gate.probability)})+
    N('Selected · '+gate.selected.join(', '))+
    (gate.latest?N(gate.latest.cohort.join(' · ')+' · '+gate.latest.support+' neighboring deliveries · Outside prior range · '+(gate.latest.unusual.join(', ')||'None'))+
     metrics({'Vote spread':num(gate.latest.disagreement),'Prior absolute error · 90th percentile':num(gate.latest.error90),'Calibration outcomes':gate.latest.calibrationN})+
     table(['Engine','Shadow weight','Contribution'],gate.latest.names.map((name,i)=>[name,num(gate.latest.weights[i]),num(gate.latest.contributions?.[i])])):'')+
    more('Installed ensemble · '+gate.version,table(['Cohort','Available from','Records','Calibration',...gate.engines],gate.models.map(v=>[v.cohort,v.available,v.records,v.calibration,...v.weights.map(num)]))+
     N('Base weights before prospective method selection. Only listed cohorts have installed models. Test cricket has no approved model.'))+
    N('Experimental next-wicket estimates use authorized paired observations. Production uses the existing champion.')+link('Manage monitoring','/operations'))+
   more('Live execution and model traces','<div id="legacy40"></div>'))
  return
 }
 if(view==='Training'){
  const run=action=>confirmAction('Training Manager · '+action,current=>desk({op:'manager',action,current,confirm:true}),N('Heavy jobs run on the paired laptop. Deployment keeps the live champion unless every validation gate passes.'),r=>{ui.toast(r.message);setTimeout(()=>location.reload(),2200)})
  const actions={auto:m.automatic?'Automatic training · ON':'Automatic training · OFF',manager:'Import dataset',file:'Select file',folder:'Select folder',train:'Start training',custom:'Train imported data',pause:'Pause training',resume:'Resume training',sync:'Synchronize live data',deploy:'Deploy verified model',rollback:'Rollback'}
  const files=x.imports||{}
  const importHistory=Object.entries(files.groups||{}).map(([g,r])=>more(g+' · '+r.status,
     N(r.reason||r.scope||'')+(r.scores?metrics({'Fit':r.fit,'Calibrate':r.cal,'Validate':r.validation.rows,'Test':r.test})+
     table(['Model','Test n','Brier','Log loss','ECE','Lab weight'],Object.entries(r.scores).map(([k,v])=>[k,v.n,num(v.brier),num(v.logloss),num(v.ece),num(r.weights?.[k])]))+N('Model digest · '+r.artifact):''))).join('')
  const details=files.posterior?N('Separate role study · '+fmt(files.posterior.training)+' fit / '+fmt(files.posterior.test)+' test · baseline '+num(files.posterior.brier[0])+' → '+num(files.posterior.brier[1])):''
  render('AI training',P('Training Manager',metrics({'Machine':m.role,'Manager':m.active?'Working':'Idle','Automatic':m.automatic?'On':'Off','Site link':m.paired?'Paired':'Unpaired','Last change':at(m.at),'Sync':at(m.sync)})+N(m.state)+N('Resume continues the last manual job. If no job was saved, it restores automatic checks. No change runs a new fit until eligible data exists in automatic mode.')+A(Object.entries(actions).map(([k,v])=>B(k,v,k==='train',m.role==='Server'&&['file','manager','folder','train','custom','resume'].includes(k))).join('')+B('accuracy','View accuracy report')+B('refresh','Refresh'))+N('File and folder pickers open on the local Windows desktop. Automatic checks run every three minutes. Heavy fits need eligible new data.'))+
   P('Completed learning',headlines+history(6)+link('View all six engines','/engines'))+
   P('Imported datasets',table(['File','Date','Bytes','Games','Rows','New','Duplicates','Features','Local scan','Result'],(files.files||[]).map(v=>[v.name,at(v.at),v.size,v.matches,v.rows,v.added,v.rows-v.added,v.features,v.defender_scanned?fmt(v.defender_scanned)+' scanned · '+fmt(v.not_scanned||0)+' unchecked':'Not scanned',v.result]))+
    N(files.state||'Only completed fits count as training.')+importHistory+details+table(['Digest','Fit per eligible engine','Calibration','Validation','Test'],Object.entries(files.used||{}).map(([k,v])=>[k.slice(0,12),v.fit,v.cal,v.validation,v.test])))+
   more('Source permissions, accuracy history & league profiles','<div id="legacy40"></div>'))
  for(const k in actions)on(k,()=>run(k==='auto'?m.automatic?'off':'on':k))
  on('accuracy',()=>location.assign('/admin/engines'));on('refresh',()=>location.reload())
 }
}
