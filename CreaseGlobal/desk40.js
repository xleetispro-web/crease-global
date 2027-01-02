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
 const submit=(name,f,base=root)=>{const el=base.querySelector('#'+name);if(el)el.onsubmit=async ev=>{ev.preventDefault();ev.stopPropagation();const b=el.querySelector('button:not([type=button])');if(b.disabled)return;b.disabled=true;try{await f(Object.fromEntries(new FormData(el)))}catch(e){ui.toast(e.message)}finally{b.disabled=false}}}
 function confirmAction(label,fn,extra='',done=()=>location.reload()){
  show(label,form('confirm40',extra+'<input type="hidden" name="username" autocomplete="username" value="Owner">'+inp('current','Current owner password','','password','required autocomplete="current-password" maxlength="128"')+tick('yes','I confirm this change or access.',false),'Confirm')+'<output role="alert"></output>')
  submit('confirm40',async q=>{
   if(q.yes!=='on'){modal.querySelector('output').textContent='Tick the confirmation box.';return}
   const out=modal.querySelector('output')
   const password=modal.querySelector('[name=current]')
   password.value=''
   try{const data=await fn(q.current,q);if(out.isConnected){modal.close();modal.replaceChildren()}await done(data)}
   catch(e){if(out.isConnected){out.textContent=e.message;password.focus()}else ui.toast(e.message)}
   finally{q.current=''}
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
  const flags={online:'Public website',guests:'Guest home',registration:'Registration',maintenance:'Maintenance mode',canonical:'Redirect aliases to primary',fixtures:'Supplier match listings',scores:'Guest scores',forecasts:'Experimental guest forecasts',history:'Supplier results and archive',research:'Public research replays'}
  const rows=Object.entries(p.domains).map(([h,x],i)=>more(h+(h===p.primary?' · Primary':'')+(x.enabled?' · Enabled':' · Disabled'),
   table(['Record','Host','Value'],[['A',h,p.public||'Set public IPv4'],['TXT','_crease.'+h,'crease='+x.proof]])+
   metrics({'Ownership verified':at(x.verified),'Trusted TLS expires':at(x.expiry),'Last HTTP':x.http})+
   A(B('verify'+i,'Check DNS')+B('edit'+i,'Edit')+B('enable'+i,x.enabled?'Disable':'Enable')+
    B('primary'+i,'Make primary',false,!x.enabled||h===p.primary)+B('test'+i,'Test HTTPS',false,!x.enabled)+B('remove'+i,'Remove')))).join('')
  const local=d.addresses.length===1?d.addresses[0]:''
  render('Domain & Hosting',metrics({'Public listener':d.status,'Launch approval':d.approved?'Current':'Required','Primary':p.primary||'None','Detected IPv4':d.addresses.join(', ')||'Unavailable'})+
   (p.online&&p.domains[p.primary]?.viewer34?P('Certificate checks',N(p.domains[p.primary].viewer34.redirect?'HTTPS with HTTP redirect · TCP 443 and 80':'HTTPS only · TCP 443 · HTTP redirect off')+(d.certificate36||[]).slice().reverse().map(r=>N(at(r.at)+' · '+r.event)).join('')):'')+
   P('Server headroom',N('Refresh to read recent Windows samples. Collection ends after three minutes away.')+
      Object.entries(d.samples40||{}).filter(([,r])=>r.samples).map(([s,r])=>N(at(r.start)+' – '+at(r.end)+' · '+r.samples+' intervals · host CPU '+r.cpu+'% mean / '+r.peak+'% peak · '+r.free+' MiB available · disk '+r.disk+' GiB free · service CPU '+r.seconds+' s · process writes '+r.write+' MiB · '+r.threads+' threads')).join('')+A(B('measure40','Refresh samples')))+
   P('Free visitor website',N(p.online?'Verify HTTPS externally. You can change primary coverage here while the viewer stays configured.':'A temporary name needs this server’s direct public IPv4 and a free TCP 443. Open TCP 80 only for redirects. Private admin stays on loopback. No account, payments or research study required.')+
    A(B('launch34','Launch visitor website',true,p.online))+(p.online&&p.primary?N('https://'+p.primary+'/'):'')+
    N('Starts with the open viewer. The provider connection controls verified coverage.'))+
   (p.online&&p.guests&&p.domains[p.primary]?.viewer34?P('Customer data',N('Website coverage follows the verified connection. Existing access and subscription rules still apply.')+link('Manage connections','/budget')):'')+
   (p.online&&p.guests&&!p.fixtures&&p.domains[p.primary]?.viewer34?P('Open cricket results',N('Separate from supplier permissions. Publish the verified local Cricsheet archive with attribution and a selection of dated fixtures from Wikipedia. No live scores, private data, research, customer accounts or payments.')+
     metrics({'Open results':d.open40?'Published':'Off','Host':p.primary,'Until':at(p.until)})+
     A(B('open40',d.open40?'Withdraw open results':'Publish open results',!d.open40))):'')+
   (p.online&&p.guests&&p.domains[p.primary]?.viewer34?P('Customer access',metrics({'Sign in':d.members44?.mode?'On':'Off','New accounts':d.members44?.registration?'Open':'Closed','Access':({mail:'Verified email',instant:'Instant free access',review:'Individual review'})[d.members44?.mode]||'Closed'})+
    N('Free access only. Up to 500 accounts, subject to mailbox capacity. Shared change listeners have a separate ceiling of 500. Neither figure measures tested capacity. To preserve sign-in during coverage changes, reconfirm customer access in the same form.')+
    A(B('members44',d.members44?.mode?'Manage customer access':'Open customer access',true)+(d.members44?.mode?B('close44','Close customer access'):'')+(d.members44?.mode?'<a class="jump40" target="_blank" rel="noopener" href="https://'+E(p.primary)+'/account">Customer sign-in</a>':''))):'')+
   P('Domains',N('Custom domains need A and TXT checks. The generated sslip.io name uses a direct public interface, exact DNS and an ACME certificate instead. Keep the name pointed to this server for automatic renewal.')+
    A(B('addHost','Add domain',true)+B('refreshHost','Refresh')+B('closeHost','Stop public access',false,!p.online)+B('restartHost','Restart public hosting',false,!p.online)+B('backupHost','Back up settings')+B('rollbackHost','Restore previous settings',false,!d.backup))+rows)+
   P('Publication settings',N('Guest content requires current distribution permission for every selected category. Each public launch still requires the separate security, rights and capacity review. Payments remain off.')+
    form('policy44',inp('bind','Dedicated local IPv4',p.bind||local)+inp('public','Public DNS IPv4 · confirm NAT mapping',p.public||local)+
     inp('capacity',p.online&&p.domains[p.primary]?.viewer34?'Concurrent requests · managed hosting':'Concurrent requests',p.capacity,'number',p.online&&p.domains[p.primary]?.viewer34?'min="1" max="32" readonly required':'min="1" max="100000" required')+inp('rpm','Requests per IP per minute',p.rpm,'number','min="1" max="6000" required')+
     inp('until','Guest distribution expires at start of date · UTC',p.until?new Date(p.until*1000).toISOString().slice(0,10):'','date')+
     Object.entries(flags).map(([k,label])=>tick(k,label,p[k])).join(''),'Save settings'))+
   P('Hosting activity',table(['Time','Event'],d.events.map(e=>[at(e.at),e.event]))))
  const change=(action,label,args={},extra='')=>confirmAction(label,(current,v)=>request({op:'hosting44',action,current,confirm:true,...args,
   ...(action==='add'?{host:v.hostname.trim().toLowerCase()}:action==='edit'?{new:v.hostname.trim().toLowerCase()}:{})}),extra)
  on('measure40',()=>location.reload())
  const cohort={op:'hosting44',action:'members44',host:p.primary,scope:p.domains[p.primary]?.viewer34?.digest,revision:d.members44?.at||0,confirm:true}
  on('members44',()=>confirmAction('Free customer access on '+p.primary,(current,v)=>request({...cohort,current,enabled:true,registration:!!v.registration,instant:!!v.instant,reviewed:!!v.reviewed}),
    N('This opens /account and the customer-only API until '+at(p.until)+'. Instant access opens a free session after signup. Pending free accounts from this registration window can sign in with their original password. Email remains unverified. Bans, payment settings and data permissions stay in force.')+
    tick('registration','Accept new customer registrations',d.members44?.registration??true)+
    (d.members44?.mode==='mail'?N('Email verification stays enabled.'):tick('instant','Instant free access · sign in on signup and accept eligible pending sign-ins',d.members44?.mode==='instant'))+
    tick('reviewed','I approve the free cohort, customer privacy notice, recovery and moderation on this host.',false)))
  on('close44',()=>confirmAction('Close customer access',current=>request({...cohort,current,enabled:false}),N('Keep guest access and all account records.')))
  on('open40',()=>change(d.open40?'holdOpen40':'publishOpen40',d.open40?'Withdraw open results':'Publish open results',{},N('Only the attributed open-data section on this domain changes. Supplier categories stay unchanged.')))
  on('refreshHost',()=>location.reload())
  on('launch34',()=>confirmAction('Launch the free viewer',(current,v)=>request({op:'hosting44',action:'publishGuest',current,confirm:true,
   bind:v.bind.trim(),temporary:!!v.temporary,redirect:!!v.redirect,reference:'',rights:false,
   fixtures:false,scores:false,forecasts:false,history:false,secondary:false,until:Date.parse(v.until)/1000}),
   inp('bind','Dedicated IPv4',p.bind||local,'text','required')+
   tick('temporary','Use the generated crease-IP.sslip.io address',!p.primary)+tick('redirect','Redirect HTTP to HTTPS on unused TCP 80',false)+
   inp('until','Review date or earlier rights expiry · UTC',new Date(Date.now()+30*86400000).toISOString().slice(0,10),'date','required')+
   N('Provider coverage is managed once under Connections.')))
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
    const actions={reveal:'Show IP details',approve:'Approve',decline:'Decline',block:'Ban user',suspend:'Suspend',restore:x.state==='Blocked'?'Unban user':'Restore access',revoke:'Revoke sessions',recover:'Send password reset',grant:'Grant access',cancel:'Cancel grant',erase:'Delete account'}
    function detail(x){
     const held=['Blocked','Suspended','Declined'].includes(x.state)
     const visible=k=>{
      if(k==='recover')return d.mail&&x.verified&&x.state==='Approved'
      if(k==='restore')return held
      if(k==='block')return !['Blocked','Delete requested'].includes(x.state)
      if(k==='approve'||k==='decline')return x.state==='Pending'
      if(k==='erase')return held||x.state==='Delete requested'
      if(['grant','suspend','revoke'].includes(k))return x.state==='Approved'
      return true
     }
     render(username(x),A(B('back','All users'))+P(x.email,metrics({'Account':x.state,'Verified':x.verified?'Yes':'No','Joined':at(x.joined),'Last sign-in':at(x.last),'Last active':at(x.activity),'Free used':x.used,'Remaining':x.remaining,'Plan':x.premium?'Premium':'Free','Expires':at(x.expires),'Registration IP':x.registration_ip,'Login IP':x.login_ip,'Browser':x.browser,'OS':x.os,'Device':x.device})+A(Object.entries(actions).filter(([k])=>visible(k)).map(([k,t])=>B(k,t)).join(''))+N('Network address blocks are managed separately in Visitor Analytics. Deletion requires a held account. Paid history is retained separately.'))+P('Recent access',loginLogs(x.logins||[])))
     on('back',()=>users())
     for(const [action,label] of Object.entries(actions))on(action,()=>confirmAction(label+' · '+username(x),
       (current,v)=>request({op:'manage40',id:x.id,action,current,confirm:true,...(action==='grant'?{until:v.until}:{})}),
       action==='block'?N('This stops sign-in and invalidates all current sessions. Registration details remain on file.'):action==='restore'?N('The user will need to sign in again. This does not verify their email.'):action==='grant'?inp('until','Complimentary through (UTC)','','date','required'):action==='erase'?N('This permanently removes the customer profile. Cannot be undone.'):'',
       y=>action==='reveal'?detail(y.user):action==='erase'?users():users({id:x.id})))
    }
    return detail(x)
   }
   render('Users & access',counts(d.counts)+N('Select View details to check activity, ban a user or restore access. Public signup is managed in Domains.')+link('Customer access settings','/hosting')+P('Find a customer',form('find40',inp('search','Name, email or account ID',q.search,'search')+'<label>Status<select name="state">'+['','Approved','Pending','Suspended','Blocked','Delete requested','Declined','Premium','Free'].map(s=>'<option value="'+s+'" '+(s===q.state?'selected':'')+'>'+(s||'All accounts')+'</option>').join('')+'</select></label>','Search')+
    (d.users.length?d.users.map(x=>'<div class="user40"><div><b>'+E(username(x))+'</b>'+N(x.email+' · '+(x.verified?'Verified':'Unverified')+' · '+x.state)+N('Joined '+at(x.joined)+' · Last sign-in '+at(x.last))+'</div>'+N((x.premium?'Premium':'Free')+' · '+x.remaining+' free left')+B('user'+x.id,'View details')+'</div>').join(''):N('No matching accounts.'))+
    A(B('prev','Previous',false,d.page<=1)+chip(d.total+' users · page '+d.page)+B('next','Next',false,d.page>=d.pages)))+
    more('Advanced · private invitations only',N(d.mail?'Verified email signup configured.':'Private invitations only. Visitor scores and forecasts are controlled in Connections.')+form('access40',inp('capacity','Private invitations only (not the public audience)',p.capacity,'number','min="1" max="25"')+tick('auto','Approve an invited email when there is a seat',p.auto)+tick('live','I have permission for shared fixtures and analytics',p.live)+tick('weather','I have weather redistribution permission',p.weather)+tick('experimental','Allow labelled experimental results',p.experimental),'Review permissions')+form('invite40',inp('email','Private invitation','','email','required'),'Create invitation')+link('Legacy account keys','/accounts'))+more('Administrative history',audit(d.audit)))
   submit('find40',v=>users({...v,page:1}))
   for(const x of d.users)on('user'+x.id,()=>users({id:x.id}))
   on('prev',()=>users({...q,page:d.page-1}));on('next',()=>users({...q,page:d.page+1}))
   submit('access40',v=>confirmAction('Update access rules',current=>request({op:'policy',current,capacity:+v.capacity,auto:!!v.auto,live:!!v.live,weather:!!v.weather,experimental:!!v.experimental,confirm:true})))
   submit('invite40',v=>confirmAction('Create private invitation',current=>request({op:'invite',email:v.email,current}),'',r=>show('One-time invitation',N('Share privately. Expires in 24 hours.')+'<code>'+E(r.token)+'</code>')))
  }
  return users()
 }
 if(view==='Security'){
  const s=await request({op:'security40'}).catch(()=>null)
  const account=s?more('Owner password and sessions',
    P('Owner password',passwordFields(s.password?'change':'reset'))+
    P('Recovery',N('Run Owner password.cmd on this Windows account for a reset code. Enter it within ten minutes, along with your usual sign-in verification.')+
      B('recover','Recover with a Windows code'))+
    P('Other sessions',N(s.others+' other sessions. Revoking them keeps this browser signed in.')+B('end','Revoke other sessions'))+
    P('Recent owner logins',loginLogs(s.logins))+more('Administrative audit',audit(s.events))):
    N('Could not read your session history. Sign in again before managing passwords or sessions.')
  render('Settings','<div class="settings34">'+links(['Laptop & Learning','/training'],['Domains','/hosting'],
    ['Users & access','/users'],['Security','#securitySlot50'],['Software Updates','/updates'],['Backups','/operations#backups'],
    ['Technical diagnostics','/operations#workers46'])+'</div>'+
    '<div id="securitySlot50"></div>'+account+
    more('Advanced',links(['Viewer access','/accounts'],['Visitor analytics and search','/analytics'],
     ['Engines and workers','/engines'],['Cricket intelligence','/intelligence'],['Research assistant','/assistant'],
     ['Historical records','/archive'],['Independent validation','/validation'])))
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
    render('Search & sharing',tab+P('Public pages',N('Verified external host · '+(d.host||'not connected')+'. Accounts and owner pages remain private.')+form('editor40',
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
  // A visit should discover a newly published package without the old 15-minute delay.
  // The reader shares its 30-second request guard between all owner tabs.
  const canCheck=g.configured&&!pending&&!retry&&!g.schedule&&!u.approval
  if(canCheck&&!g.busy&&!document.hidden&&g.checkReady&&!g.progress.startsWith('Stopped')){
   g={...g,...await remote('check').catch(()=>({}))}
  }
  const target={tag:g.latest,digest:g.digest}
  // Routing metadata belongs to the signed-update reader, not the changelog.
  const notes=(g.notes||'').split(/\r?\n/).filter(line=>!/^CreaseBase [a-f0-9]{64} [A-Za-z0-9_.-]+\.zip\s*$/.test(line)).join('\n').trim()
  const blocked=pending||!g.configured||g.latest==='v'+g.version||g.busy||!g.compatible||!!g.schedule||!u.ok||!!u.approval
  const change=(action,label,fields={})=>confirmAction(label,current=>remote(action,{current,...fields}))
  const plan=g.schedule?N('Scheduled '+g.schedule.approved[0]+' · '+at(g.schedule.at))+B('cancelPlan','Cancel scheduled install'):
    inp('installAt','Optional installation time within 24 hours','','datetime-local')+B('schedule','Schedule this release',false,blocked)
  render('Software Updates',P('Installed release',metrics({'Crease Global':g.version,'Integrity':u.ok?'Verified':'Check files','Free space':fmt(u.free)+' MiB','Backup':u.backup||'Before update'})+more('Verify installation',table(['Check','Result'],Object.entries(runtime)))+N('Rollback · '+(u.rollback?'Available':'No verified rollback available')+' · '+(u.status==='Healthy'?'Healthy since '+at(u.at):u.status)))+
   P('GitHub releases',N('Latest · '+(g.latest||'Check required')+' · '+at(g.checked)+' · '+(g.latest==='v'+g.version?'Up to date':g.compatible?'Update available · signature checked before install':'No compatible release found'))+
    N(g.compatible?'Confirm once to download, verify, back up and restart.':g.reader?'Private reader configured.':'Public releases are available without a token.')+
    (retry?N('Original version retained. Verify the backup issue below. Retry downloads a freshly verified release and keeps the previous staging copy.'):'')+
    '<output id="releaseProgress" role="status">'+E(g.progress==='Idle'?'':g.progress+' · ')+E(u.status==='No approved release'?'No install requested':u.status)+'</output>'+
    A(B('check44','Check for updates',false,!g.configured||g.busy)+B('get44',retry?'Retry signed update':'Install update'+(g.compatible&&g.latest?' '+g.latest:''),true,blocked))+
    (notes?'<pre style="white-space:pre-wrap">'+E(notes)+'</pre>':'')+
    (g.configured?plan+A(B('auto44',g.auto?'Disable daily checks':'Enable daily checks')):'')+
    table(['Time','Update activity'],g.events.slice().reverse().map(x=>[at(x.at),x.message])))+
   P('Local recovery',(u.approval?N(u.available)+N(u.notes)+B('install','Install approved local package',true):'')+A(B('rollback','Rollback',false,!u.rollback)+B('refresh','Refresh status'))+N('Only signed, compatible packages may be applied. Training stays separate. Recovery runs if startup checks fail.'))+
   P('Release history',N('Installation dates require a local receipt. Publisher metadata alone cannot authorize an update.')+
   '<div class="actions wrap"><label>Search <input id="find53" type="search" placeholder="Version or change"></label><label><input type="checkbox" id="local53"> Local attempts</label></div>'+
   '<div class="historyRow53 head53"><b>Version</b><b>Released</b><b>Machine · Installed</b><b>Changes</b><b>Status</b></div><div id="rows53"></div><div class="actions"><button id="prev53">Previous</button><output id="page53"></output><button id="next53">Next</button></div>')+
   more('Previous releases',table(['Version','Time','Status','Backup'],u.history.map(x=>[x.version,at(x.at),x.status,x.backup]))))
  const receipt53=()=>{
   const all=g.history53||[],label=t=>typeof t==='string'?new Date(t).toLocaleDateString():at(t)
   let page=0
   const draw=()=>{
    const query=root.querySelector('#find53').value.trim().toLowerCase(),only=root.querySelector('#local53').checked
    const rows=all.filter(v=>(!only||v.at)&&[v.tag,v.status,v.summary,v.machine,v.target].join(' ').toLowerCase().includes(query))
    const last=Math.max(0,Math.ceil(rows.length/8)-1)
    page=Math.min(page,last)
    root.querySelector('#rows53').innerHTML=rows.slice(page*8,page*8+8).map(v=>{
     const when=v.installed?label(v.installed):'—'
     const lines=[['Published',label(v.published)],['Installed',when],['Local event',at(v.at)],['Manifest',v.target||'Unavailable'],['Update SHA-256',v.digest||'Unavailable'],['Action',v.direction||'—'],['Changed modules',v.modules?.join(', ')||'Unavailable'],['Migration',v.migration?.join(', ')||'No recorded table change'],['Backup',v.backup?'Recorded':'No receipt here'],['Checks',v.verified]]
     return '<article class="historyRow53"><b>'+E(v.tag)+'</b><span>'+E(label(v.published))+'</span><span>'+E(v.machine)+'<br>'+E(when)+'</span><span>'+E((v.summary||'Change summary unavailable').slice(0,180))+'</span><span>'+E(v.status)+'<br><small>'+E(v.verified)+'</small></span>'+more('Details',table(['Evidence','Result'],lines))+'</article>'
    }).join('')||N('No matching release records.')
    root.querySelector('#page53').textContent=rows.length+' records · '+(page+1)+' / '+(last+1)
    root.querySelector('#prev53').disabled=page===0
    root.querySelector('#next53').disabled=page===last
   }
   root.querySelector('#prev53').onclick=()=>{page--;draw()}
   root.querySelector('#next53').onclick=()=>{page++;draw()}
   for(const el of root.querySelectorAll('#find53,#local53'))el.oninput=()=>{page=0;draw()}
   draw()
  }
  receipt53()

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
   setTimeout(poll,1200)
  }else if(canCheck&&!g.compatible){
   // Check releases only while the owner is viewing this panel. Polling can
   // discover an offer, never accept it. Keep drafts and password prompts intact.
   const draft=()=>ui.ownerEditing?.()||root.querySelector('[name=installAt]')?.value||root.querySelector('#find53')?.value
   const idle=()=>!document.hidden&&!draft()
   let timer,inFlight=false,stopped=false,observing=false,lastTry=Date.now()
   function dispose(){
    stopped=true;clearTimeout(timer)
    window.removeEventListener('focus',wake)
    document.removeEventListener('visibilitychange',wake)
   }
   function wake(){
    if(!inFlight&&idle()&&(observing||Date.now()-lastTry>=30000))check()
   }
   async function check(){
    if(stopped||!output.isConnected)return dispose()
    if(inFlight)return
    clearTimeout(timer)
    if(!idle()){timer=setTimeout(check,15000);return}
    inFlight=true
    try{
     if(!observing)lastTry=Date.now()
     const next=await remote(observing?'status':'check')
     if(stopped||!output.isConnected)return dispose()
     observing=!!next.busy
     if(!idle()){observing=true;return}
     if(!observing&&(next.latest!==g.latest||next.digest!==g.digest||next.compatible!==g.compatible||next.schedule)){
      dispose();location.reload();return
     }
     output.textContent=next.progress
    }catch{
     observing=false
     if(output.isConnected)output.textContent='Could not check GitHub. Retrying shortly.'
    }finally{
     inFlight=false
     if(!stopped)timer=setTimeout(check,observing?1500:90000)
    }
   }
   document.addEventListener('visibilitychange',wake)
   window.addEventListener('focus',wake)
   timer=setTimeout(check,document.hidden?15000:90000)
   return {dispose}
  }
  return
 }
 if(view==='Admin'){
  let timer,busy=false
  render('Overview',links(['Roanuz','/roanuz'])+'<div id="overview34" aria-live="polite"></div>')
  const box=root.querySelector('#overview34')
  const refresh=async()=>{
   if(!box.isConnected||busy)return
   busy=true
   clearTimeout(timer)
   try{
    if(document.hidden||modal.open)return
    const {site,resources,feed,link:peer,at:now,workers48}=await desk({op:'overview34'})
    if(!box.isConnected)return
    const cards=[],issues=[]
    const add=(title,value,detail,path,label,problem=false)=>{
     cards.push(P(title,'<strong class="reading34">'+E(value)+'</strong>'+N(detail)+link(label,path),'','',problem?'attention34':''))
     if(problem)issues.push(title)
    }
    const ready=site?.ready&&site.guests
    add('Public website',!site?'Status unavailable':site.maintenance?'Maintenance':!site.enabled?'Offline':!site.guests?'Guests restricted':ready?'Local HTTPS ready':'HTTPS unverified',
      ready?site.host+' · Check this address from another network to confirm public access.':
      !site?'Reopen Domains to check local hosting settings.':!site.host?'Add and verify your primary host in Domains.':
      site.maintenance?'Turn off maintenance in Domains when ready.':!site.guests?'Review guest access in Domains.':
      (site.state||'No successful HTTPS check')+'. Review DNS and certificate status in Domains.','/hosting','Domains',!ready)
    if(site)add('Public coverage',site.scores?'Scores enabled':site.fixtures?'Fixtures only':'Provider off',
     (site.fixtures?(site.source||'Owner scope')+' · ':'Review website coverage in Connections. ')+(site.forecasts?'Forecasts enabled':'No public forecast')+' · Concurrent requests '+site.capacity+' · per IP '+(site.rpm??'—')+'/min','/hosting','Review access')
    if(resources)add('Server resources',resources.rss+' MiB in use',
      'Sampled peak '+resources.peak+' MiB · '+resources.points+' samples over '+resources.seconds+'s · host CPU '+(resources.host??'pending')+'% · app CPU '+(resources.app??'pending')+'% · '+at(resources.at),'/feeds','Matches')
    const traffic=resources?.traffic
    if(resources?.matchReceipts?.length){
      const checks=resources.matchReceipts
      const failures=checks.filter(r=>r.status>=400)
      const list=(failures.length?failures:checks).slice(0,3)
      add('Customer match requests',failures.length?'Recent denials or errors':'Recent reads',
        'Last 35 minutes, up to three recent '+(failures.length?'failures':'reads')+'. '+
        list.map(r=>at(r.at)+' · '+r.status+' · '+r.component+' / '+r.reason+' · '+r.requestId).join(' | '),
        '/hosting','Review access')
    }
    if(traffic?.samples)add('Public HTTP · last 35 min',fmt(traffic.samples)+' requests',
      'Server p95 '+traffic.server95+' ms · p99 '+(traffic.server99??'—')+' ms · admission p95 '+traffic.admission95+' ms · peak in use '+traffic.peak+' · peak queue '+traffic.queue+
      ' · cold read p95 '+(traffic.read95??'—')+' ms · peak app '+resources.peakWindow+' MiB · 5xx '+traffic.errors+' · 429 '+traffic.rejected+' · minimum free RAM '+(resources.low??'unknown')+' MiB · Client load test separate.','/hosting','Hosting')
    if(traffic?.dispatch){
      const w=traffic.dispatch
      add('Web handlers · all routes',w.current+' of '+w.workers+' in use',
         'Peak '+w.peak+' · all handlers occupied on '+w.full+' of '+w.requests+' starts. Last 35 min, up to 8,192 starts. Includes this dashboard. Excludes streaming and time before dispatch.','/hosting','Hosting')
    }
    if(traffic?.parts&&Object.keys(traffic.parts).length)add('Read timing · p95 / p99','Last 35 minutes',
      Object.entries(traffic.parts).map(([label,v])=>label+' '+v.p95+' / '+v.p99+' ms ('+v.n+' samples, '+v.busy+' SQLite busy errors)').join(' · ')+
      '. Up to 2,048 samples per stage. Times can overlap. Network time is excluded.','/hosting','Hosting')
    const running=feed?.current
    const state=feed?.state||'Status unavailable'
    const reason=feed?.issue||({
     'Not activated':'Save your cricket key and confirm permitted access in APIs.',
     'Check worker heartbeat':'No recent worker check. Open Technical diagnostics in Settings.',
     'Paused':'Resume collection in APIs when ready.',
     'Stopped':'Review the collection pause in Settings.',
     'Stale':'Feed delayed. Check the provider status and remaining requests.',
     'Awaiting live sync':'Waiting for the first successful live check.',
     'Trial stopped':'Review your subscription expiry before resuming.'
    })[state]||'Review the provider status and permissions in APIs.'
    add('Live feed',running?'Running':state,running?(feed.source||'Sportmonks')+' · Last successful check '+at(feed.last):reason,feed?.source?'/roanuz':'/budget','Manage APIs',!running)
    add('Live matches',running?fmt(feed.live):'Unconfirmed',feed?(running?'':(feed.stale??feed.live)+' last marked live · ')+fmt(feed.upcoming)+' upcoming on the saved schedule.'+(running&&feed.stale?' · '+feed.stale+' delayed':''):'Open Matches to retry loading the schedule.','/feeds','View matches')
    add('Predictions',!running?'Waiting for feed':!feed.live?'Waiting for play':feed.predictions?'Updating':'Waiting for valid data',
      feed?.issued?feed.predictions+' with a current forecast · Last issued '+at(feed.issued):
      running&&feed.live?'Open Matches to check coverage and the latest delivery.':'Forecasts need a supported live match and fresh deliveries.','/feeds','Check coverage')
    const recent=t=>Number.isFinite(t)&&now-t>=-2&&now-t<=1800
    const connected=peer?.paired&&recent(peer.peer)&&recent(peer.roundtrip)
    add(peer?.role==='Laptop'?'Server connection':'Laptop connection',!peer?'Status unavailable':!peer.paired?'Unpaired':connected?'Connected':recent(peer.peer)?'One-way contact':'Disconnected',
     !peer?'Open Laptop & Learning to retry.':!peer.paired?'Set up a connection for transfers and learning.':
     (connected?'Last two-way check '+at(peer.roundtrip):'Check the paired machine and shared folder. Local forecasting can continue.')+
     ' · '+peer.pending+' pending transfers.','/training#connector50','Laptop & Learning',!connected||peer?.overdue>0)
    if(peer?.role==='Server')add('Laptop research',workers48?(workers48.stale?'Report overdue':workers48.stage):'Awaiting laptop report',
      workers48?'Last check '+at(workers48.at)+' · '+fmt(workers48.reviews)+' historical studies · '+workers48.decision+' · '+at(workers48.reviewAt):'A connection check alone cannot prove training. Both devices need the current update.',
      '/engines','View workers',!!workers48?.stale)
    add('Needs attention',issues.length?issues.length+' to review':'No current alerts',issues.length?issues.join(' · '):'Hosting, live feed and connection checks are current.','/account/security','Settings')
    box.innerHTML='<div class="status50">'+N('Checked '+at(now))+B('refresh34','Refresh')+'</div><div class="overview50">'+cards.join('')+'</div>'
   }catch(e){box.innerHTML=N('Overview could not refresh. '+e.message+' Sign in again if the session expired.')+B('refresh34','Retry')}
   finally{busy=false;if(box.isConnected){on('refresh34',refresh);timer=setTimeout(refresh,30000)}}
  }
  await refresh()
  return {dispose(){clearTimeout(timer)}}
 }
  function provider66(info,full=false){
   if(!info)return
   const s=info.scope||{},a=info.account||{},m=info.metrics||{},y=info.sync||{}
   const rzBox=root.querySelector('#rz66')
   const status=(view==='Roanuz'?'':'<h2>Roanuz</h2>')+'<p role="status"><b>'+E(info.state)+'</b>'+
    (info.saved?' · '+E(info.mode||'Waiting for match'):'')+'</p>'+(info.reason?N(info.reason):'')
   const line=info.saved&&s.included?'<small>'+E([
     (m.completed||0)+' matches',(m.unique||0)+' deliveries',
     (m.acked||0)+' records received by laptop',(info.pending||0)+' pending',
     y.training?'Historical evaluation · '+y.training:'Waiting for training',
     y.recent68||'',y.reason||'',m.coveredRefresh78?m.coveredRefresh78+' periodic reads avoided':'',a.left!=null?a.left+' requests left':''].filter(Boolean).join(' · '))+'</small>':''
   const issue=info.saved&&s.transfer&&info.channel&&/held|allows|permission|paired server/i.test(info.channel)?N('Laptop sync needs attention. '+info.channel):''
   const measured=info.saved&&m.requests?N([m.requests+' upstream calls',(m.unique||0)+' distinct deliveries',
       (m.duplicates||0)+' duplicate deliveries',(m.corrections||0)+' corrected',(m.embeddedOverHits||0)+' embedded overs',
       (m.sharedFixturePages||0)+' schedule pages reused', (m.unchanged78||0)+' unchanged summaries',m.hookApplied78?'Mean webhook queue delay '+Math.round(m.hookMillis78/m.hookApplied78)+' ms':'Awaiting a full push','Win series · '+(info.capabilities?.winning||'not checked')].join(' · ')):''
   const facts=info.saved?'<details class="rzMetrics72"><summary>Feed &amp; diagnostics</summary>'+measured+
    (info.matchCheck73?.at?N('Match check · '+info.matchCheck73.result+' · '+new Date(info.matchCheck73.at*1000).toLocaleString()):'')+
    (info.historyHeld73?N('History access on hold. A successful live check does not enable the archive.'):'')+
    N(['Live '+(m['traffic.live']||0),'History '+(m['traffic.history']||0),'Discovery '+(m['traffic.discovery']||0),'Reference '+(m['traffic.reference']||0)].join(' · ')+' calls since update')+
    N(['Webhook '+(m.webhookAccepted||0),'Full updates '+(m.hookFull||0),'Duplicates '+(m.hookDuplicates||0),'Queued '+(info.hookQueue||0),'Due polls replaced '+(m.duePollsReplaced||0),'Schedules restored '+(m.recoveredSchedules||0),'Sixth Sense '+(info.sixth||'waiting'),'Aggregate receipts '+(m.sixEvidenceReceipts||0)].join(' · '))+
    N(['Match subscriptions '+(info.activeHooks74||0),'HTTP 202 · waiting for first push '+(info.pendingHooks75||0),'Queued requests '+(m.subscribeQueued75||0),'Last authenticated push '+(info.hookAccepted74?new Date(info.hookAccepted74*1000).toLocaleString():'waiting'),
       'Ingress before commit '+(info.hookQueueMs74!=null?info.hookQueueMs74+' ms':'--'),'Full push applied '+(info.webhookAt?new Date(info.webhookAt*1000).toLocaleString():'waiting'),
       'Socket '+(info.pushAt?new Date(info.pushAt*1000).toLocaleString():'waiting'),'Cross-channel duplicates '+(m.duplicateTransport74||0),
       'Subscription failures '+(m.subscriptionFailures||0),'Reconciliation '+(m.hookReconcile||0)].join(' · '))+
    N(['Last request '+(a.at?new Date(a.at*1000).toLocaleString():'unknown'),'HTTP '+(a.lastHTTP||'unknown'),'Last success '+(info.lastSuccess?new Date(info.lastSuccess*1000).toLocaleString():'unknown'),info.collectorError,info.lastError,info.subscriptionError,info.channel,y.reason].filter(Boolean).join(' · '))+
    N('Live and historical traffic are project totals. No extra daily cap. '+(info.retentionHours?'Encrypted rolling storage · '+info.retentionHours+' h.':'Storage follows the recorded grant.'))+'</details>':''
   const scored=(Array.isArray(y.scores80)?y.scores80:[]).filter(g=>g.until>Date.now()/1000)
   const audit=scored.map(g=>{
     const common=g.common||{},sample=common.Ensemble?.n||0
     const grades=Object.entries(common).filter(([,v])=>v.n===sample&&Number.isFinite(v.brier))
       .map(([name,v])=>name+' '+v.brier.toFixed(5)).join(' · ')
     const timing=g.timing||{}
     return '<details><summary>'+E('Match '+g.id+' · '+g.slots+'/'+g.attempts+' issued · '+g.n+' compared')+'</summary>'+
       N('Publication records '+g.issued+' · Unique targets '+g.slots+' · Descriptive '+(timing.descriptive||0)+' · Timed, same source '+(timing['timed-single']||0)+' · Independent '+(timing.independent||0))+
       N(sample?'Next-wicket Brier on '+sample+' common targets · lower is better · '+grades:'No common set yet')+'</details>'
   }).join('')
   const book=y.archive82,tally=book?.last
   const archive=info.saved?'<details class="rzMetrics72" id="history82"><summary>Cricket History &amp; Intelligence</summary>'+
    (book?metrics({'Archive coverage':book.start+' – '+book.end,'Competition seasons':book.seasons,
     'Indexed scorecards':book.verified+' / '+book.matches,'Incomplete':book.matches-book.verified,'Archive IDs':book.players,
     'Match identity holds':book.identityHolds,'Current source links':y.verified,'Unresolved links':y.review82?.conflicts??'Unknown',
     'Local projection':(book.size/1048576).toFixed(1)+' MiB','Last receipt':at(y.at),'Refresh':at(tally?.refreshed),
     'Last batch':(tally?.added??0)+' updated · '+(tally?.reused??0)+' reused','Research':y.training||'Waiting'}):N('Waiting for a verified laptop receipt.'))+
     N('Roanuz · '+(m.requests||0)+' requests · '+(m.embeddedOverHits||0)+' overs reused · '+(info.historyTasks82||0)+' lower-priority jobs. Reuse is not an exact count of avoided calls.')+
     (book?.groups?.length?'<details><summary>View coverage · indexed / recorded</summary>'+book.groups.map(z=>N(z.slice(0,3).join(' · ')+' · '+z[4]+' / '+z[3])).join('')+N('Cricsheet coverage only. Not every scheduled fixture is recorded.')+'</details>':'')+
     (y.review82?.names?.length?'<details><summary>Review unresolved identities</summary>'+N(y.review82.names.join(' · '))+'</details>':'')+
     N('Pause affects historical requests here. Laptop indexing follows the next encrypted batch. Live play continues.')+
     A(B('historyAction82',info.historyPaused82?'Resume backfill':'Pause backfill'))+'</details>':''
   const display=status+line+issue+archive+facts+audit
   function bindHistory(){
    const b=rzBox.querySelector('[data-run="historyAction82"]')
    if(b)b.onclick=()=>confirmAction('Change history backfill',current=>desk({op:'provider34',provider:'roanuz',
      action:info.historyPaused82?'historyResume82':'historyStop82',current,confirm:true}),'',next=>provider66(next,true))
   }
   if(!full){
    const box=rzBox.querySelector('[data-rz-status]'),open=[...box.querySelectorAll('details')].map(v=>v.open);
    box.innerHTML=display;box.querySelectorAll('details').forEach((v,i)=>v.open=!!open[i]);bindHistory();
    return
   }
   const secured=info.saved?'autocomplete="off" placeholder="Saved · leave blank to keep"':'autocomplete="off" required'
   rzBox.innerHTML='<div data-rz-status>'+display+'</div>'+
    form('connect66','<div class="inputs46">'+inp('project','Project Key','','password',secured)+inp('secret','API Key','','password',secured)+'</div>',
     'Save & Connect')+(info.saved?A(B('hold66',info.state==='Paused'?'Resume':'Pause')):'')
   if(info.saved&&s.push&&info.endpoint72){
    rzBox.insertAdjacentHTML('beforeend','<details><summary>Match delivery · '+(info.webhook?'Webhook configured':'Socket with REST recovery')+'</summary>'+
     N('Use the Match webhook in Roanuz Push Configuration. Enable only after saving this HTTPS address and checking that subscriptions are included.')+
     '<code style="overflow-wrap:anywhere">'+E(info.endpoint72)+'</code>'+
     A(B('webhook72',info.webhook?'Return to socket':'Enable included webhook'))+
     A(B('legacy72',info.legacyAuto?'Pause secondary polling':'Resume authorized secondary polling'))+'</details>')
    for(const [id,on,act,label] of [['webhook72',info.webhook,'hook','Match webhook'],['legacy72',info.legacyAuto,'legacy','Secondary background polling']]){
     on72(id,on,act,label)
    }
    function on72(id,active,action,label){
     on(id,()=>confirmAction(label,current=>desk({op:'provider34',provider:'roanuz',action:action+(active?'Off':'On'),current,confirm:true}),
      N(active?'Turn this option off. Existing credentials and history stay in place.':action==='hook'?'I configured this HTTPS URL on my Roanuz project. Match webhook subscriptions are included without any additional charge.':'Use only authorized, previously configured background providers.'),
      next=>provider66(next,true)))
    }
   }
   submit('connect66',v=>{
    confirmAction('Connect Roanuz',current=>desk({op:'provider34',provider:'roanuz',action:'connect68',
     confirm:true,current,project:v.project,secret:v.secret}),
     N('My plan allows public scores and forecasts, history, rankings, commentary and laptop training. Sync the encrypted feed for up to 72 hours. No paid extras.'),
     next=>provider66(next,true))
   })
   bindHistory()
   on('hold66',()=>confirmAction('Change Roanuz collection',current=>desk({op:'provider34',provider:'roanuz',
     action:info.state==='Paused'?'resume':'pause',current,confirm:true}),'',next=>provider66(next,true)))
  }

 if(view==='Roanuz'){
  render('Roanuz','<article class="provider46" id="rz66"><p role="status">Checking saved settings…</p></article>')
  const card=root.querySelector('#rz66')
  let timer
  const sync=async()=>{
   clearTimeout(timer)
   if(!card.isConnected)return
   try{
    if(document.hidden||modal.open)return
    const result=await desk({op:'provider34',provider:'roanuz',action:'status'})
    if(card.isConnected&&!modal.open)provider66(result,!card.querySelector('#connect66'))
   }catch{
    if(!card.isConnected)return
    const out=card.querySelector('[data-rz-status]')||card
    out.textContent='Unable to read connection status. Check your private session.'
   }finally{if(card.isConnected)timer=setTimeout(sync,20000)}
  }
  await sync()
  return ()=>clearTimeout(timer)
 }
 if(view==='Budget'){
  const names={sportmonks:'Sportmonks',sportradar:'Sportradar',gemini:'Gemini',openmeteo:'Open-Meteo',metnorway:'MET Norway · public weather',
   openai:'OpenAI',groq:'Groq',anthropic:'Anthropic',telegram:'Telegram',opencricket:'OpenCricket',gnews:'GNews',
   bbc:'BBC',hindustan:'Hindustan Times',akashvani:'Akashvani',cricinfo:'Cricinfo'}
  const main=['sportmonks','sportradar','gemini','openmeteo','metnorway']
  const ai=['openai','groq','anthropic']
  const read=()=>desk({op:'provider34',action:'status'})
  const research=async data=>{
   const r=await fetch('/api/providers43',{method:'POST',cache:'no-store',redirect:'error',credentials:'same-origin',
    headers:{'Content-Type':'application/json','X-Crease-Client':'web'},body:JSON.stringify(data)})
   const body=await r.json()
   if(!r.ok)throw Error(body.error||'Review owner access and current budget limits.')
   return body
  }
  const [initial,extra]=await Promise.all([read(),research({op:'status'}).catch(()=>null)])
  const profile=k=>extra?.providers.find(v=>v.provider===k)
  const b=extra?.budget
  const budget=b?form('budget50','<div class="inputs46">'+
   inp('total','Monthly limit ₹',b.cap,'number','required min="0" max="100000000"')+
   inp('ai','Gemini allowance ₹',b.gemini,'number','required min="0" max="100000000"')+
   inp('alert','Alert %',b.alert,'number','required min="1" max="100"')+'</div>','Save budget'):
   N('Could not read spending settings. Refresh to retry before changing limits.')
  const rows=initial.providers.filter(i=>Object.hasOwn(names,i.name))
  const featured=i=>main.includes(i.name)||i.key==='Saved'||i.key==='Locked'||i.limit!=null||i.last_attempt||profile(i.name)?.saved
  const list=items=>'<div class="cards46">'+items.map(i=>'<article class="provider46" data-provider34="'+i.name+'"></article>').join('')+'</div>'
  const keys62=k=>['sportmonks','sportradar','gemini','openmeteo','metnorway'].includes(k)
  const ordered=main.map(k=>rows.find(i=>i.name===k)).filter(Boolean).concat(rows.filter(i=>!main.includes(i.name)&&featured(i)))
  render('Connections','<div class="status50"><output id="receipt34" role="status"></output>'+B('refreshAPI','Refresh usage')+'</div>'+
   '<article class="provider46" id="rz66"></article>'+list(ordered.filter(i=>keys62(i.name)))+'<section id="sources40" aria-label="Source details"></section>'+more('Other connections',list(rows.filter(i=>!ordered.includes(i)||!keys62(i.name))))+
   '<details id="advanced34" class="fold40"><summary>Advanced · budget and permissions</summary>'+
   (b?.saved48&&(b.saved48[0]>b.ceiling||b.saved48[1]>b.gemini)?N('A higher saved budget is on hold. The limits below apply until the owner explicitly changes them. Provider invoices are separate.'):'')+
   (b?N('Estimated this month ₹'+b.estimated+' of ₹'+b.cap+' · '+b.level+'. Your provider invoice determines the actual charge.'):'')+
   budget+links(['Schedule and cricket rights','/api-setup'],['News and weather permissions','/news-weather'],
    ['Shared collection controls','/validation'],['Service costs','/validation#budget'])+
    '<details class="fold40" id="models34"><summary>Research models and task permissions</summary><div></div></details></details>')
  const receipt=root.querySelector('#receipt34')
  let timer,version=0
  const card=k=>root.querySelector('[data-provider34="'+k+'"]')
  const amount=v=>v==null?'—':fmt(v)
  const india=t=>t?new Date(t*1000).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',hour12:false})+' IST':'Not reported'
  function counter49(){
   for(const el of root.querySelectorAll('[data-reset49]')){
    const s=Math.ceil(Number(el.dataset.reset49)-Date.now()/1000)
    el.textContent=s>0?Math.floor(s/3600)+'h '+Math.floor(s/60)%60+'m '+s%60+'s':'New UTC day · refresh for current usage'
   }
  }
  const clock49=setInterval(()=>root.isConnected?counter49():clearInterval(clock49),1000)
  function stats(i){
   if(i.unavailable)return N('The local usage ledger is unavailable. Check storage in Settings and refresh.')
   const name=i.name,d=i.detail||{},p=profile(name),w=i.watch44
   const watch=w?more('Feed checks · '+(w.active?'running':'awaiting worker'),N('Local check '+at(w.checked)+' · no extra API calls. Latest page per route in the last hour. Counts show field availability, not unique balls or training rows.')+
     (w.samples.length?w.samples.map(x=>N(x.route+' · '+at(x.at)+' · '+x.state)+N(Object.entries(x.counts).map(([label,n])=>label+' '+fmt(n)).join(' · '))).join(''):N('Waiting for an eligible full live response or timeline.'))+
     (w.held?N('Unreadable samples · '+w.held):'')):''
   const reason=i.reason||(p&&ai.includes(name)?p.reason==='Off'?'No research tasks approved. Review Advanced.':p.reason:'')
   const state=i.paused?'Paused':i.remaining===0?'Daily cap reached':i.key==='Locked'?'Key locked':
    i.key==='Missing'&&name!=='openmeteo'?'No key':reason?'Check setup':i.last_ok?'Last request succeeded':'Awaiting a request'
   const period=i.period_seconds
   const v=d.vendor||[]
   const [total,bulk,empty,fixtures,rows]=d.pages_today||[]
   const receipt=d.recovery
   const estimate=name!=='sportmonks'?'':N('Live sweep · '+india(d.complete)+(d.complete?' · '+Math.max(0,Math.floor(d.measured-d.complete))+'s old at check':''))+
     N('Earliest check · '+(d.earliest?india(d.earliest):'On hold')+' · '+(d.hold||reason||'Waiting'))+
     (receipt?.reset?more('Last daily cap and recovery',N('Held '+india(receipt.held)+' · reset '+india(receipt.reset))+
         N('First complete live sweep · '+(receipt.sweep?india(receipt.sweep):'Waiting'))+
         N('Fresh internal publication · '+(receipt.issued?india(receipt.issued)+' · valid until '+india(receipt.expires):'Waiting for eligible play'))):'')+
     (period&&d.earliest&&i.remaining?N('Live plan · '+period+'s per sweep · '+d.pages+' page(s) · quiet '+d.quiet+'s'+
         (period>15?' · 15s updates cannot be sustained. Deliveries may be missed.':'')):'')+
     (total!=null?more('Where calls went today',N('Shared collector · '+bulk+' live page attempts ('+empty+' empty responses), '+fixtures+' fixture pages, '+(total-bulk-fixtures)+' other. '+fmt(rows)+' response rows including repeats. Customer reads use the saved snapshot.')+N('Route counts include attempts before dispatch. Daily usage above counts metered requests.')):'')+
     N('Provider live endpoint · '+(v[0]==null?'remaining unknown':fmt(v[0])+' left at last response')+' · reset '+india(v[1]))+
     N('Retry-After · '+india(d.header_retry)+' · cooldown through '+india(Math.max(v[2]||0,d.retry||0))+' · response '+india(v[3]))
   return '<header><h3>'+E(names[name])+'</h3>'+chip(state)+'</header>'+watch+
    (reason?'<p class="alert40">'+E(reason)+'</p>':'')+
    (i.last_ok?N('Last success · '+at(i.last_ok)):i.last_attempt?N('Last attempt · '+at(i.last_attempt)):N('No successful request recorded.'))+
    '<div class="status50"><b>'+E(amount(i.used))+' / '+E(i.limit==null?'no daily cap':fmt(i.limit))+' today</b>'+
    '<span>'+E(i.remaining==null?'Provider policy applies':fmt(i.remaining)+(name==='sportradar'?' left under local daily cap':' left'))+'</span></div>'+
    (i.limit?'<progress max="'+E(i.limit)+'" value="'+E(Math.min(i.used,i.limit))+'" aria-label="Requests used today"></progress>':'')+
    N('Local allowance resets · '+india(i.reset)+' · 00:00 UTC')+'<small data-reset49="'+E(i.reset)+'"></small>'+estimate
  }
  function technical(i){
   const d=i.detail||{},t=d.tokens||{},w=d.windows||{}
   return table(['Request detail','Value'],[
    ['Last HTTP response',d.http||'No response recorded'],['Retry after',at(d.retry)],
    ['Minimum interval',(d.gap||0)+' seconds'],['Minute / hour / month caps',[w.minute,w.hour,w.month].map(amount).join(' / ')],
    ['Cache hits since restart',amount(d.cache_hits)],['Merged requests since restart',amount(d.merged)],
    ['HTTP responses since restart',amount(d.observed?.responses)],['304 unchanged',amount(d.observed?.unchanged)],
    ['Measured body bytes / parse ms',(d.observed?.body||'—')+' / '+(d.observed?.parse_ms||'—')],
    ['Last reported provider balance',d.observed?.provider_remaining??'Not reported'],
    ['Billable units','Check supplier statement · separate from HTTP count'],
    ...(d.until?[['Access expires',at(d.until)]]:[]),
    ...(i.name==='gemini'?[['Project',i.project==='prepaid'?'Existing credits':i.project?'Free only':'Not confirmed'],
     ['Connection check',i.gemini_status],['Token reports today',amount(t.reports)],
     ['Reported input / output tokens',amount(t.input)+' / '+amount(t.output)],
     ['Cached tokens',amount(t.cached)],['Tool input tokens',amount(t.tool_input)],['Tool charges',amount(d.tool_charges)]]:[])
   ])
  }
  function applyStatus(i){
   const area=card(i.name)
   if(!area)return
   if(!area.querySelector('details[open]')&&!area.contains(document.activeElement)){build(i);return}
   area.querySelector('.readings34').innerHTML=stats(i)
   area.querySelector('.detail34').innerHTML=technical(i)
  }
  async function refresh(){
   if(!receipt.isConnected)return
   const token=++version
   clearTimeout(timer)
   try{
    if(document.hidden)return
    const data=await read()
    if(!receipt.isConnected||token!==version)return
    data.providers.forEach(applyStatus)
    if(data.roanuz&&rzBox.querySelector("[data-rz-status]"))provider66(data.roanuz)
    if(!modal.open&&centre.isConnected)await switches40(data)
    receipt.textContent='Usage checked '+at(data.at)
   }catch{receipt.textContent='Usage update failed. Showing the last reading. Check the private service and retry.'}
   finally{if(receipt.isConnected&&token===version)timer=setTimeout(refresh,60000)}
  }
  function build(i){
   const k=i.name,name=names[k],area=card(k),model=ai.includes(k),p=profile(k),saved=i.key==='Saved'||model&&p?.saved
   const rss=['bbc','hindustan','akashvani','cricinfo'].includes(k)
   const authorized=!!(model&&p?.tasks?.length)
   const masked=i.key!=null||authorized
   const key=masked?inp('secret','API key','','password','autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="512" placeholder="'+
    (saved?'Saved · leave blank to keep':k==='openmeteo'?'Optional for free use':'Enter a key')+'"'):''
   const cap=inp('daily',k==='sportradar'?'Local daily safety cap · see Automatic checks for Cricket v2 usage':'Daily limit',i.limit??'','number','inputmode="numeric" min="1" max="100000000" step="1" required')
   const route=model?'#advanced34':rss||k==='gemini'||k==='openmeteo'?'/news-weather':'/api-setup'
   const publication=i.publication
   const attention=i.unavailable?'Check the last response.':i.paused?'Collection paused.':i.remaining===0?'Waiting for allowance reset.':
    i.reason||(publication?.host&&!publication.supported.fixtures?(publication.kind==='private'?'Private feed connected. Free match scores are off. Open Edit connection and choose Save to change this.':'Check the order date and successful collection.'):'')
   const state=i.unavailable?'Unavailable':attention||(!i.last_ok&&!i.verified)?'Needs attention':'Connected'
   const issue=attention||(!i.last_ok&&!i.verified?'Waiting for the first successful check.':'')
   const opened=!!area.querySelector('.connection62[open]')
   const public65=publication?.kind==='public65'
   const canOpen65=publication?.host&&publication.scope&&saved&&i.major&&k==='sportmonks'&&publication.supported?.scores&&!publication.supported.history&&!public65
   const slots=publication?Object.entries(publication.supported).filter(([,v])=>v).map(([k])=>k).join(', '):''
   area.innerHTML='<header class="connHead62"><strong>'+E(name)+'</strong><span>'+E(state)+'</span></header>'+
    N('Last success '+at(i.last_ok)+(i.remaining!=null?' · '+fmt(i.remaining)+' local requests left':'')+(i.reset?' · Reset '+at(i.reset):''))+
    (issue?N(issue):'')+(slots?N('Website · '+slots):'')+
    (public65&&publication.supported.forecasts?N('Free public forecasts · no sign-in or match credits'):canOpen65?
      A(B('open65','Make forecasts public',true))+N('Free for everyone when a fresh forecast is available. No sign-in or match credits.'):'')+
    '<output role="status"></output><details class="connection62" '+(opened?'open':'')+'><summary>Edit connection</summary>'+
    (k==='sportmonks'&&i.major?N('Private collection through '+new Date(i.termEnd*1000).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})+' IST.'): '')+
    (k==='metnorway'?N('Open stadium forecast · no key · CC BY 4.0 · cached by location. No model adjustment.'): '')+
    (model&&!authorized?N('Choose permitted tasks and model costs in Advanced before connecting this provider.'):'')+
    form('connect-'+k,'<div class="apiFields34">'+key+cap+'</div>'+
     '<div class="actions wrap">'+(masked&&saved?B('edit-'+k,'Edit'):'')+
     (k!=='metnorway'&&(!model||authorized)?B('test-'+k,'Test connection'):'')+'</div>','Save')+
    '</details>'+more('Usage & diagnostics','<div class="readings34">'+stats(i)+'</div>'+A(B('hold-'+k,i.paused?'Resume':'Pause')+
      (saved||i.key==='Locked'?B('remove-'+k,'Remove key'):''))+
     '<div class="detail34">'+technical(i)+'</div>'+link('Review permissions',route))
   const formEl=area.querySelector('form'),keyEl=formEl.elements.secret,limit=formEl.elements.daily,feedback=area.querySelector('output')
   const editButton=area.querySelector('[data-run="edit-'+k+'"]')
   if(editButton)keyEl.readOnly=true
   const edit=()=>{
    if(editButton){
     const opening=keyEl.readOnly
     keyEl.readOnly=!opening
     editButton.textContent=opening?'Cancel edit':'Edit'
     keyEl.placeholder=opening?'Enter a replacement key':'Saved · leave blank to keep'
     if(!opening){keyEl.value='';feedback.textContent='';return}
    }
    const field=keyEl||limit
    field.focus();field.select()
   }
   on('edit-'+k,edit)
   const action=(verb,current,args={})=>desk({op:'provider34',provider:k,action:verb,current,confirm:true,...args})
   const done=msg=>async result=>{
    if(!area.isConnected)return
    ++version
    build(result.provider)
    await switches40(await read())
    const current=result.provider?.publication
    area.querySelector('output').textContent=(result.notice||msg)+(current?.host?
     (current.supported?.scores?' Free live scores are on.':' Free live scores are off.'):'')
    clearTimeout(timer);timer=setTimeout(refresh,60000)
   }
   if(canOpen65)on('open65',()=>{
    if(keyEl?.value||limit.value!==limit.defaultValue){feedback.textContent='Save or clear your edits first.';return}
    confirmAction('Make forecasts public',(current,v)=>action('save',current,{daily:Number(i.limit),secret:'',
     agreement:{kind:'public65',host:publication.host,scope:publication.scope,customer:publication.customer,
      attest:v.yes==='on'||v.yes===true,everyone65:true}}),
     N('Show supported live scores and derived forecasts to everyone on '+E(publication.host)+' without signing in. Confirm your current plan permits this display. Private accounts, history, payments, usage limits and access dates stay unchanged.'),
     done('Public forecasts saved.'))
   })
   submit('connect-'+k,v=>{
    const daily=Number(v.daily),newKey=!!v.secret?.trim()
    if(masked&&!newKey&&!saved&&k!=='openmeteo'){feedback.textContent='Enter an API key to connect.';edit();return}
    const gemini=k==='gemini'&&(newKey||!i.project)
    const major=k==='sportmonks'&&!i.major
    const permission=gemini?'<label>Existing Gemini project<select name="mode" required><option value="">Choose project mode</option>'+
     '<option value="free">Free only</option><option value="prepaid">Authorized existing credits</option></select></label>'+
     N('Authorize approved, de-identified news cues and synthetic tests until disabled. Existing credits may incur charges. Free requests may be used to improve Google services. The saved project is validated before use.'):
     major?N('Confirm existing private Sportmonks Major access. Use a confirmed term when required. Private collection only.'):
     authorized?N('Preserve the approved tasks for '+p.model+'. A replacement key requires another capability check.'):
     N('Existing permissions and subscription restrictions still apply.')
    const order=k==='sportmonks'&&i.major?more('Only if your plan was extended',inp('expiry','New end time · IST','','datetime-local')+tick('confirmedTerm','I verified this subscription term.',false)):''
    const coverage=publication?.host&&publication.scope?
     '<label>Free live scores on '+E(publication.host)+'<select name="coverage"><option value="">'+(public65?'Keep free public forecasts':publication.supported?.scores?'Keep existing coverage':'Keep scores private')+'</option>'+
     (!publication.supported?.scores||public65||publication.kind==='liveModel'?'<option value="live">Show free scores only</option>':'')+
     ((!publication.supported?.forecasts||public65)&&!publication.supported?.history?'<option value="liveModel">Free scores + forecasts for eligible customers</option>':'')+
     (publication.kind!=='private'?'<option value="private">Stop showing provider data</option>':'')+'</select></label>'+
     '<div data-access63 hidden>'+tick('allow62','I confirm my plan allows these match updates on this website for the current access period.',false)+
     N('Includes fixtures, toss, teams and scores. Uses the saved access period. No charge to viewers.')+
     '<div data-derived64 hidden>'+tick('derived64','My plan also allows Crease to display derived forecasts on this website. Keep existing customer entitlements.',false)+'</div></div>':''
    const weatherCheck=k==='openmeteo'?'<label>Private noncommercial validation<select name="station"><option value="">Keep current checks</option>'+initial.venues.map(v=>'<option>'+E(v)+'</option>').join('')+'</select></label>':''
    confirmAction('Save '+name,async(current,q)=>{
     const args={daily,secret:keyEl?.value.trim()||''}
     if(gemini)args.mode=q.mode
     if(major)args.mode='major'
     if(q.expiry||q.confirmedTerm)args.term={previous:i.termEnd,expiry:q.expiry,verified:q.confirmedTerm==='on'}
     if(q.coverage)args.agreement={host:publication.host,scope:publication.scope,customer:publication.customer,kind:q.coverage,attest:q.coverage==='private'||q.allow62==='on'}
     if(q.coverage==='liveModel')args.agreement.derived64=q.derived64==='on'
     if(q.station)args.station=q.station
     if(authorized&&args.secret){
      const data=await research({op:'save',provider:k,version:p.version,model:p.model,tasks:p.tasks,authorized:true,
        monthly:p.monthly,daily:p.daily,per:p.per,secret:args.secret,current,confirm:true})
      Object.assign(p,data.providers.find(z=>z.provider===k))
      args.secret=''
     }
     return action('save',current,args)
    },N(fmt(daily)+' requests per day. '+(newKey?'Save the entered credential.':saved?'Keep the saved credential.':'')+' One included validation request may be used. No subscription changes.')+permission+order+coverage+weatherCheck,
    done(name+' settings saved.'))
    const choice=modal.querySelector('[name=coverage]')
    if(choice){
     const box=modal.querySelector('[data-access63]')
     const sync=()=>{
      box.hidden=!['live','liveModel'].includes(choice.value)
      const grant=box.querySelector('[data-derived64]'),confirm=grant.querySelector('[name=derived64]')
      grant.hidden=choice.value!=='liveModel';confirm.checked=false;confirm.required=!grant.hidden
      const allow=box.querySelector('[name=allow62]')
      allow.checked=false;allow.required=!box.hidden
     }
     choice.onchange=sync;sync()
    }
   })
   const withCleanForm=fn=>()=>{
    if(keyEl?.value||limit.value!==limit.defaultValue){feedback.textContent='Save your edits first or clear them to use the saved settings.';return}
    fn()
   }
   on('hold-'+k,withCleanForm(()=>{
    const verb=i.paused?'resume':'pause'
    confirmAction((i.paused?'Resume ':'Pause ')+name,current=>action(verb,current),
     N('This affects requests on this provider only. Your limits, subscription and records stay unchanged.'),done(i.paused?'Connection resumed.':'Connection paused.'))
   }))
   on('remove-'+k,withCleanForm(()=>confirmAction('Remove '+name+' key',async current=>{
     if(!model)return action('remove',current)
     const data=await research({op:'disable',provider:k,version:p.version,forget:true,current,confirm:true})
     Object.assign(p,data.providers.find(z=>z.provider===k))
     return {provider:(await read()).providers.find(z=>z.name===k)}
   },N('Delete this local credential only. Historical records, usage and subscriptions stay unchanged.'),done('Credential removed.'))))
   on('test-'+k,withCleanForm(()=>{
    if(!saved&&masked&&k!=='openmeteo'){feedback.textContent='Save your key and daily limit before testing.';edit();return}
    const weather=k==='openmeteo'
    const details=weather?'<label>Authorized noncommercial weather test<select name="venue">'+initial.venues.map(v=>'<option>'+E(v)+'</option>').join('')+'</select></label>':
      model?N('Run one approved capability test using synthetic examples on '+p.model+'.'):N('Check the saved connection within your approved allowance. A request counts against your limit.')
    confirmAction('Test '+name,async(current,q)=>{
     if(model)return research({op:'bench',provider:k,version:p.version,task:p.tasks[0],current,confirm:true})
     if(k==='sportradar'||k==='opencricket')return action('test',current)
     const test=weather?{action:'newsWeather',op:'weatherTest',args:{venue:q.venue,confirm:true,noncommercial:true}}:
      k==='sportmonks'?{action:'majorCheck20',confirm:true,included:true}:
      k==='gemini'?{action:'newsWeather',op:'geminiTest',args:{confirm:true}}:
      rss?{action:'newsWeather',op:'rssTest',args:{confirm:true,id:k}}:{action:'check',kind:k,confirm:true}
     return activation46({...test,ownerConfirmation:current})
    },details,async result=>{
     const diagnostic=result.diagnostic||result.radar?.probe
     feedback.textContent=diagnostic?[(diagnostic.http?'HTTP '+diagnostic.http:'No HTTP response'),diagnostic.reason,
       diagnostic.ms!=null?diagnostic.ms+' ms':''].filter(Boolean).join(' · '):result.message||'Check complete. See the latest usage and connection status.'
     await refresh()
    })
   }))
  }
  rows.forEach(build)
  const rzBox=root.querySelector('#rz66')
  provider66(initial.roanuz,true)
  const centre=root.querySelector('#sources40')
  const keys40=['sportmonks','sportradar','gemini','openmeteo','metnorway','cricinfo','akashvani','hindustan','bbc']
  const newsCall=(op,args={},ownerConfirmation)=>activation46({action:'newsWeather',op,args,ownerConfirmation})
  let generation40=0,timer53
  function weather53(settings){
   const wx53=(settings.stadiums53||[]).map(({stadium,forecast:g})=>{
    const rows=[g.current53,...g.hours].filter(Boolean).filter((r,i,all)=>all.findIndex(x=>x.valid===r.valid)===i)
    const stamp=t=>new Intl.DateTimeFormat('en-GB',{timeZone:g.zone,day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}).format(t*1000)
    const pct=x=>Number.isFinite(x)?Math.round(x)+'%':'—'
    const detail=rows.map(r=>[r.slot===-1?'Now':r.slot?'+'+r.slot+'h':'Start',stamp(r.valid),Number.isFinite(r.air)?r.air+' °C':'—',pct(r.chance),pct(r.humidity),Number.isFinite(r.wind)?r.wind+' km/h':'—',Number.isFinite(r.point)?r.point+' °C':'—',r.dew==='Low'?'Low · estimate':r.dew==='Not enough evidence'?'Unknown':r.dew]).map(v=>'<tr>'+v.map(x=>'<td>'+E(String(x))+'</td>').join('')+'</tr>').join('')
    const sig=g.signal53
    const signal=sig?.elevated?' · Moderate or high dew risk in '+sig.elevated+'/'+sig.total+' match hours ('+pct(100*sig.elevated/sig.total)+' of hours)':''
    return '<details><summary>'+E(stadium)+' · '+stamp(g.start)+' · '+E(g.zone)+'</summary>'+N('Checked '+stamp(g.checked)+signal+' · Hourly checks during play. Dew risk is an estimate. Ground wetness has no independent measurement.')+
      '<div style="overflow:auto"><table><thead><tr><th>Hour</th><th>Ground time</th><th>🌡️ Temp</th><th>🌧️ Rain</th><th>💧 Humidity</th><th>💨 Wind</th><th>🌡️ Dew point</th><th>🌿 Dew risk</th></tr></thead><tbody>'+detail+'</tbody></table></div></details>'
   }).join('')
   return wx53?P('🌤️ Stadium weather · private',wx53+N('Forecast by Open-Meteo · CC BY 4.0 · https://open-meteo.com/ · Derived grid estimates. Rain is precipitation for the following clock hour. No model adjustment.')):N('🌦️ Stadium weather · awaiting a fresh, permitted grid near an identified ground.')
  }
  function later53(settings,seq){
   clearTimeout(timer53)
   const place=centre.querySelector('#stadium53')
   if(!place||!place.isConnected||seq!==generation40)return
   const expires=(settings.stadiums53||[]).flatMap(x=>[x.forecast.until,x.forecast.current53?.end]).filter(Number.isFinite)
   const seconds=Math.min(180,...expires.map(t=>Math.max(10,t-settings.at)))
   timer53=setTimeout(async()=>{
    if(!place.isConnected||seq!==generation40)return
    const open=Array.from(place.querySelectorAll('details[open] summary'),el=>el.textContent)
    try{
     const local=await read()
     if(!place.isConnected||seq!==generation40)return
     place.innerHTML=weather53(local)
     place.querySelectorAll('details').forEach(el=>{el.open=open.includes(el.querySelector('summary')?.textContent)})
     later53(local,seq)
    }catch{if(place.isConnected)place.textContent='Weather check unavailable. Refresh after verifying your session.'}
   },seconds*1000)
  }
  async function switches40(settings=initial){
   const seq=++generation40
   const sources=settings.providers
   const setup=await newsCall('status').then(x=>x.setup).catch(()=>null)
   const radar=await activation46({action:'radar19',op:'status'}).then(x=>x.radar).catch(()=>null)
   if(!centre.isConnected||generation40!==seq)return
   const feeds=new Map((setup?.rss||[]).map(f=>[f.id,f]))
   const permit=radar?.saved27||radar?.allowance27,ai=setup?.ai
   const valid=permit&&!permit.reason
   const quotaText=()=>!permit?'Cricket v2 usage not saved':permit.reason||
     (permit.paused?'Field checks paused'+(permit.stopped_http?' after HTTP '+permit.stopped_http:''):
       permit.sampleRoom<(permit.knownTimeline?1:2)?(permit.knownTimeline?'Known timeline needs 1 request':'Discovery and timeline need 2 requests')+' · '+permit.sampleRoom+' available after reserve · independent validation is separate':permit.retryAt?'Routine check from '+at(permit.retryAt):permit.knownTimeline?'Known timeline · 1 request, no discovery':'Field checks enabled')+
     ' · '+permit.balance+' estimated left of '+permit.limit+' / '+permit.period+' days · expires '+at(permit.accountExpiry)
   const label=i=>{
    const k=i.name,f=feeds.get(k)
    if(f)return (f.enabled?(setup.daily?'Scheduled':'Shared polling off'):'Reader off')+' · '+(f.ai?'AI approved · '+f.matched+' matched':'AI off')+' · '+f.state
    if(k==='sportradar')return !radar?'Approval status unavailable':quotaText()+' · '+receiptText()+' · Separate single-match setup '+radar.status
    if(k==='gemini'&&ai)return (ai.enabled?'Analysis on':'Analysis off')+' · '+(ai.major?'Match links on':'Match links off')+' · '+ai.status
    if(k==='openmeteo')return (setup?.weather?.test?.latest||'Unknown')+' setup test · '+(setup?.weather40?setup.weather40.grid+' / '+setup.weather40.accessible+' match forecasts current':'match data unavailable')
    if(k==='sportmonks')return i.detail?.active?'Collecting matches':i.reason||'Waiting for approval or a fresh response'
    if(k==='metnorway')return i.reason||(i.last_ok?'Public grid · last HTTP success '+india(i.last_ok):'Scheduled stadium forecasts · waiting for an eligible location')
    return 'Read permissions unavailable'
   }
   const receiptText=()=>{
    const t=radar?.last_trial
    if(!t)return 'No field-check receipt yet'
    const s=t.schedule,m=t.timeline
    const x=s?.statuses
    const stages=x?' · '+((x.live||0)+(x.started||0))+' active · '+(x.not_started||0)+' not started · '+(x.other||0)+' unclassified':''
    return (t.automatic?'Automatic':'Manual')+' · '+at(t.attempted)+' · '+
      (s?'Schedule '+(s.http||'unavailable')+(s.fixtures!=null?' · '+s.fixtures+' fixtures':''):'Schedule skipped')+
      stages+' · '+(m?'Timeline '+(m.http||'unavailable')+(m.delivery_events!=null?' · '+m.delivery_events+' deliveries':''):t.stop||s?.reason||'No timeline requested')
   }
   const row=i=>{
    const k=i.name,f=feeds.get(k)
    const go=i.unavailable?'':B('switch40-'+k,i.paused?'Turn on':'Turn off')
    return '<tr><th scope="row">'+E(names[k])+'</th><td>'+E(i.unavailable?'Unknown':i.paused?'Off':i.remaining===0?'Limit reached':'On')+'</td><td style="white-space:normal;overflow-wrap:anywhere;min-width:13rem">'+E(label(i))+'</td><td>'+A(go+
     (f?B('rss40-'+k,'Reader & AI'):k==='sportradar'&&radar?B('sr40','Automatic checks'):k==='gemini'&&ai?B('gm40','News analysis'):'')+
     (k==='metnorway'?'':B('probe40-'+k,'Test',false,!!i.paused||i.unavailable)))+'</td></tr>'
   }
   const items=keys40.map(k=>sources.find(i=>i.name===k)).filter(Boolean)
   centre.innerHTML='<div id="stadium53">'+weather53(settings)+'</div>'+more('Readers, pauses & automatic checks',N('Requests control each connection. Automatic collection and Gemini use have separate permissions. Turning a source off keeps its saved key. '+
      (!setup?'News settings unavailable. Refresh to retry.':setup.offline?'Offline mode is on.':setup.daily?'Shared scheduling is on.':'Shared scheduling is off.'))+
     '<div style="overflow:auto"><table><thead><tr><th>Source</th><th>Requests</th><th>Processing</th><th>Controls</th></tr></thead><tbody>'+items.map(row).join('')+'</tbody></table></div>'+
     A(B('checks40','Check permitted sources',true)+B('reload40','Refresh switches')+(setup?B('poll40','Shared polling'):''))
     +'<output id="result40" role="status" style="white-space:pre-line"></output>')
   const editor=ai?.editor61
   if(editor){
    const reason=ai.audit?.blocked_by||editor.reason
    const jobs=(editor.jobs||[]).slice(0,4).map(j=>N([at(j.at),j.match,j.model,j.result,j.ms+' ms',
      j.tokens.join(' / ')+' tokens',j.estimate!=null?'₹'+j.estimate.toFixed(3)+' estimate':'Cost not confirmed',
      j.reads+' shared reads this process',j.snapshot,...j.sources].join(' · '))).join('')
    centre.insertAdjacentHTML('beforeend',P('Match explanations',N([ai.enabled?editor.status:'Disabled',reason,
      (editor.ready||0)+' cached',(editor.due||0)+' due',editor.success?'Last success '+at(editor.success):'No recent completion'].filter(Boolean).join(' · '))+more('Request history',jobs)))
   }
   if(setup?.weather61?.length)centre.insertAdjacentHTML('beforeend',more('Public stadium checks',setup.weather61.map(r=>N(
    [r.site,r.checked?'Checked '+at(r.checked):'Waiting',r.http61?'HTTP '+r.http61:'',r.error,
      r.retry?'Retry after '+at(r.retry):'',r.expires61?'Expires '+at(r.expires61):''].filter(Boolean).join(' · '))).join('')))
   const done40=async msg=>{
    if(!centre.isConnected)return
    const current=await read()
    current.providers.forEach(i=>{const el=card(i.name);if(el&&el.querySelector('form')&&!el.querySelector('input[type=password]')?.value&&el.querySelector('[name=daily]').value===el.querySelector('[name=daily]').defaultValue)build(i)})
    await switches40(current)
    const result=centre.querySelector('#result40');if(result)result.textContent=msg
   }
   const saved=()=>done40('Saved · settings reloaded from the server.')
   later53(settings,seq)
   on('reload40',async()=>switches40(await read()))
   on('poll40',()=>confirmAction('Shared scheduling',(current,v)=>newsCall('limits',{month:setup.budget.month,daily:+v.daily,cap:setup.budget.cap,alert:setup.budget.alert,confirm:true,higher:false},current),
    inp('daily','Shared daily limit · 0 pauses scheduled requests',setup.daily,'number','min="0" max="10000000" required')+
    N('Positive values can restart previously approved workers. Provider and spending limits remain in force.'),saved))
   for(const i of items){
    const k=i.name,f=feeds.get(k)
    on('switch40-'+k,()=>confirmAction((i.paused?'Turn on ':'Turn off ')+names[k],current=>desk({op:'provider34',provider:k,action:i.paused?'resume':'pause',current,confirm:true}),
     N(i.paused?'Resume requests only within existing permissions and limits.':'Pause requests. No data or subscription changes.'),saved))
    on('probe40-'+k,()=>card(k).querySelector('[data-run="test-'+k+'"]').click())
    if(!f)continue
    on('rss40-'+k,()=>confirmAction(names[k]+' · Reader & AI',(current,v)=>{
     if(v.ai&&(!v.enabled||!v.ref.trim()))throw Error('Enable reading and supply the permission reference for Gemini.')
     if(k==='bbc'&&v.enabled&&!v.ai)throw Error('This feed only supports a connection check without written processing permission.')
     return newsCall('rss',{id:k,enabled:!!v.enabled,ai:!!v.ai,ai_ref:v.ai?v.ref.trim():'',interval:+v.minutes},current)
    },N(f.rights)+'<a rel="noreferrer" target="_blank" href="'+E(f.terms)+'">Source terms</a>'+
      tick('enabled','Enable permitted private reading and scheduled collection',f.enabled)+
      inp('minutes','Minimum interval in minutes',f.interval,'number','min="30" max="1440" required')+
      tick('ai','Enable Gemini. I have permission for retention, analysis and sharing with this project.',f.ai)+
      inp('ref','Written AI permission reference · no credentials','','text','maxlength="120" autocomplete="off"')+
      N('To stop collection, clear both options. To keep AI enabled, enter its reference again. Changing a grant clears cached headlines.'),saved))
   }
   on('gm40',()=>confirmAction('Gemini news analysis',(current,v)=>{
     if(!v.enabled)return newsCall('pause',{confirm:true},current)
     if(!v.consent)throw Error('Review the saved project and limits first.')
     return newsCall('gemini',{secret:'',limit:ai.limit,free:!ai.prepaid,prepaid:!!ai.prepaid,consent:true,enabled:true,major:!!v.major,language17:!!ai.language17},current)
   },N(ai.model+' · '+(ai.prepaid?'Existing credits':'Free project')+' · '+ai.limit+' local daily limit. Pausing also stops glossary processing.')+
    tick('enabled','Enable automatic analysis for approved sources',ai.enabled)+tick('major','Include eligible Sportmonks matches',ai.major)+
    tick('consent','I confirm the existing project mode, approved inputs and budget',false),saved))
   on('sr40',()=>{
    const local=t=>{const d=new Date(t*1000);return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16)}
    const zone=Intl.DateTimeFormat().resolvedOptions().timeZone
    const item=sources.find(i=>i.name==='sportradar')
    confirmAction('Sportradar · shared Cricket v2 allowance',async(current,v)=>{
     const send=args=>activation46({action:'radar19',ownerConfirmation:current,...args})
     if(valid&&!v.refresh){
      if(!!v.enabled===!permit.paused)return
      return send({op:v.enabled?'resume27':'stop27',revision:permit.revision})
     }
     const remaining=v.entry==='used'?+v.limit-Number(v.count):Number(v.count)
     if(!v.included)throw Error('Confirm the Cricket v2 field-count terms.')
     return send({op:'enable27',period:+v.period,limit:+v.limit,remaining,included:true,
       expires:new Date(v.expires).toISOString(),revision:permit?.revision??null,spent:permit?.spent??0})
    },N(quotaText())+
      N('One balance for schedule, timeline and paired checks. Pausing field checks keeps your reading. Other permissions stay separate.')+
      N('Local daily cap · '+(item?.limit??'none')+' · '+(item?.used??0)+' used today. This cap cannot confirm a Marketplace balance.')+
      tick('enabled','Automatic field checks',valid?!permit.paused:true)+
      (valid?N('Last verified '+at(permit.revision)+' · '+permit.spent+' local attempts since then · '+permit.sampleRoom+' available for sampling before cooldown.')+
        tick('refresh','Replace with a fresh Marketplace reading',false):'')+
      '<fieldset id="reading41"><legend>Cricket v2 usage</legend>'+
      '<a href="https://marketplace.sportradar.com/" target="_blank" rel="noopener noreferrer">Marketplace → Cricket v2 → Usage and subscription</a>'+
      '<label>Quota period<select name="period"><option value="30">Rolling 30 days</option><option value="1" '+(valid&&permit.period===1?'selected':'')+'>Daily only if confirmed</option></select></label>'+
      inp('limit','Included requests per period',valid?permit.limit:'','number','min="3" max="1000000" required')+
      '<label>Account figure<select name="entry"><option value="used">Calls used this period</option><option value="left">Unused calls allocated to Crease</option></select></label>'+
      inp('count','Calls used this period','','number','min="0" step="1" required')+
      '<output id="balance41" aria-live="polite"></output>'+
      inp('expires','Trial ends · '+zone,valid?local(permit.accountExpiry):'','datetime-local','required')+
      tick('included','I verified Cricket v2 trial limits, at least 1 QPS, private aggregate count permission and no overage.',false)+
      N('No permission for raw event storage, publishing or training is granted here.')+'</fieldset>',saved)
    const f=modal.querySelector('#confirm40'),fields=f.elements,box=f.querySelector('#reading41')
    const validate=()=>{
     if(valid){fields.refresh.disabled=!fields.enabled.checked;if(!fields.enabled.checked)fields.refresh.checked=false}
     box.hidden=box.disabled=!!valid&&!fields.refresh.checked
     const used=fields.entry.value==='used',limit=fields.limit.valueAsNumber,n=fields.count.valueAsNumber
     fields.count.parentElement.firstChild.textContent=used?'Calls used this period':'Unused calls allocated to Crease'
     fields.count.max=String(Number.isInteger(limit)?limit:1000000)
     const left=used?limit-n:n
     const good=fields.count.validity.valid&&fields.limit.validity.valid
     f.querySelector('#balance41').textContent=good?'Remaining allocation · '+left+' requests'+(left<2+Math.ceil(limit/10)?' · above reserve: 1 for a known timeline or 2 with discovery':''):''
     fields.expires.setCustomValidity(fields.expires.value&&new Date(fields.expires.value).getTime()<=Date.now()?'Choose the future end time shown in Marketplace.':'')
     fields.included.required=true
     fields.enabled.required=!valid
    }
    fields.entry.onchange=()=>{fields.count.value='';validate()}
    f.addEventListener('input',validate)
    validate()
   })
   on('checks40',()=>confirmAction('Check permitted sources',async(current,v)=>{
    const report=[]
    for(const i of items){
     const k=i.name
     if(k==='sportmonks'||k==='gemini'||k==='metnorway')continue
     const next=msg=>report.push(names[k]+' · '+msg)
     if(i.paused||i.remaining===0||i.unavailable){next('Skipped · paused, limit or unavailable');continue}
     if(k==='openmeteo'&&!v.private){next('Skipped · private test not selected');continue}
     try{
      if(v['read-'+k]&&feeds.has(k)&&!feeds.get(k).enabled&&k!=='bbc'){
       const live=(await newsCall('status')).setup.rss.find(r=>r.id===k)
       if(!live.enabled&&!live.ai){
        await newsCall('rss',{id:k,enabled:true,ai:false,ai_ref:'',interval:live.interval},current)
        next('Reader enabled · AI remains off')
       }
      }
      if(k==='sportradar'){
       const got=await desk({op:'provider34',provider:k,action:'test',current,confirm:true})
       next('HTTP '+got.diagnostic.http+' · '+got.diagnostic.reason)
      }else if(k==='openmeteo'){
       const got=await newsCall('weatherTest',{venue:v.venue,confirm:true,noncommercial:true},current)
       next(got.message)
      }else{
       const got=await newsCall('rssTest',{id:k,confirm:true},current)
       const item=got.setup.rss.find(f=>f.id===k)
       next(item.state+' · last check '+at(item.last))
      }
     }catch(e){next(e.message);if(/owner verification|password|sign in|session/i.test(e.message))break}
    }
    return report.join('\n')
   },N('One schedule check and four RSS connection checks, subject to current permissions, cache and limits. Sportmonks and Gemini use the last recorded response. Leave boxes clear for connection checks only.')+
     [...feeds.values()].filter(f=>!f.enabled&&f.id!=='bbc').map(f=>tick('read-'+f.id,'Enable '+f.label+' · I confirm permitted private scheduled reading only',false)).join('')+
     tick('private','Include a private noncommercial Open-Meteo test',false)+
     '<label>Weather test venue<select name="venue">'+settings.venues.map(v=>'<option>'+E(v)+'</option>').join('')+'</select></label>',done40))
  }
  await switches40()
  receipt.textContent='Usage checked '+at(initial.at)
  on('refreshAPI',refresh)
  if(b)submit('budget50',q=>{
   const v=[+q.total,+q.ai,+q.alert],prior=[b.cap,b.gemini,b.alert,b.ceiling],raise=v.some((n,i)=>n>prior[i])
   if(v[1]>v[0]&&v[1]!==prior[1])throw Error('Gemini allowance cannot exceed the total.')
   confirmAction(raise?'Approve higher budget':'Save budget',current=>research({op:'limits',cap:v[0],gemini:v[1],alert:v[2],prior,raiseApproved:raise,current,confirm:true}),
    N('Total ₹'+v[0]+' · Gemini ₹'+v[1]+' · alert at '+v[2]+'%. Existing subscriptions stay unchanged.'),
    data=>{Object.assign(b,data.budget);ui.toast('Budget saved. Refresh for updated estimates.')})
  })
  const advanced=root.querySelector('#advanced34'),models=root.querySelector('#models34')
  for(const target of root.querySelectorAll('a[href="#advanced34"]'))target.onclick=()=>{advanced.open=true;models.open=true}
  models.ontoggle=async()=>{
   if(!models.open||models.dataset.loaded)return
   models.dataset.loaded='1'
   try{await (await import('/providers43.js')).mount(models.querySelector('div'),research)}
   catch{models.querySelector('div').textContent='Could not load research settings. Refresh the page to retry.'}
  }
  if(location.hash==='#advanced34'){advanced.open=true;advanced.scrollIntoView()}
  timer=setTimeout(refresh,60000)
  return {dispose(){clearTimeout(timer);++version}}
 }
 const x=await desk({op:'summary',view})
 const d=x.network||{},s=d.study||{},workers=d.workers||[],jobs=(s.jobs||[]).filter(j=>j.finished),metrics6=s.metrics||[],m=x.manager,backup=x.backup||{},fb=backup.firebase||{},last=jobs[0],cost=x.cost
 const names=['Gradient boosting','Bayesian','Sequential','State bootstrap','Context intelligence','Sixth Sense AI','Combined']
 const model='league-delta39a'
 const headlines=metrics({'Production':x.engine,'Latest lab fit':at(last?.finished),'Previous Brier':num(metrics6[6]?.[0]),'Selected Brier':num(metrics6[6]?.[1]),'Test attempts':fmt(s.positions||0),'Live verified':x.verified==null?'Refreshing':String(x.verified)+' / '+String(x.target41)})
 const controls=links(['Live provider setup','/api-setup'],['News & weather','/news-weather'],['Validation & spend','/validation'],['Feed monitoring','/feeds'])
 const alerts=(x.alerts||[]).map(t=>'<p class="alert40">'+E(t)+'</p>').join('')
 const overview=metrics({'Worker heartbeat':at(d.master?.at),'Jobs running':workers.filter(w=>w.status==='Running').length,'Workers checked':workers.filter(w=>w.last_ok).length+' / 18','Queue backlog':x.backlog,'Last archive sync':at(x.relay?.last_sync),'Storage free':x.free+' GiB'})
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
  const pulse=x.pulse38||{}, report=pulse.audit, snap=pulse.latest||{};
  const pulsePanel=P('MatchPulse · Match ka rukh',N((pulse.version||'Waiting')+' · '+(pulse.status||'Unavailable'))+
    metrics({'Last calculation':at(snap.built),'Inference ms':snap.ms,'State':snap.state?.slice(0,12),
    'Status':snap.held||snap.reason||'Waiting for a supported live prefix','Training matches checked':report?.origins?.done,
    'Replay origins':report?.n,'After earlier veto':report?.after,'Timing':'Feed clock · independent settlement required'})+
    N((pulse.basis||'')+' '+(pulse.hold||''))+
    more('24 definitions · observed trajectory',N('T20 · opening 36, late after 90, window 12 legal balls. ODI · opening 60, late after 240, window 30. Baselines use the 2010–2023 median and quartiles by format, gender and category. Labels overlap.')+
      table(['ID','Family','Definition','Sample'],(pulse.registry||[]).map(r=>[r.id,r.label,r.definition,report?.patterns?.[r.id]??'—'])))+
    more('As-of features · shadow only',N('Latest twelve player appearances and forty team games. Pair dismissals use shrinkage. Exact IDs only. Missing values contribute no residual.')+
      table(['Input','Transformed value'],[...(pulse.features||[]),...(pulse.patterns||[])].map((v,i)=>[v,num([...(snap.features?.profile||[]),...(snap.features?.pattern||[])][i])]))+
      N('Reference '+num(snap.features?.q)+' · Sixth Sense '+num(snap.features?.sense)+' · zero production weight.'))+
    (report?more('Replay validation · existing selection overlaps this period',table(['Wicket model','Attempts','Brier','Log loss','ECE'],Object.entries(report.metrics).map(([k,r])=>[k,r.n,num(r.brier),num(r.logLoss),num(r.ece)]))+
      table(['Horizon','N','MAE','Range coverage'],Object.entries(report.windows).map(([k,r])=>[k,r.n,num(r.mae),num(r.coverage)]))+
      table(['Event','Origins','Brier','False alerts / match'],Object.entries(report.alerts).flatMap(([fmt,r])=>Object.entries(r.events).map(([k,v])=>[fmt+' '+k,v.n,num(v.brier),num(v.falsePerMatch)])))):''))
  const auto=x.auto38||{},run=auto.run||{},catalog=auto.catalog||{},group=auto.queue||[],rewards=x.badges38||{}
  const ist=t=>t?new Date(t*1000).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',hour12:false}):'—'
  const policyChange=cost.cap>9000||cost.alert_inr>7200
  const cv=auto.coverage39||{},ss=auto.settled39||[]
  const profiles39=rows=>table(['Prior player','Bat · last 5 runs','Year runs','Bowl · last 5 wickets','Year wickets','Last appearance'],Object.values(rows||{}).map(p=>[p.label,p.bat.recent.games?p.bat.recent.runs:'—',p.bat.year.games?p.bat.year.runs:'—',p.bowl.recent.games?p.bowl.recent.wickets:'—',p.bowl.year.games?p.bowl.year.wickets:'—',[p.bat.lastFive[0]?.day,p.bowl.lastFive[0]?.day].filter(Boolean).sort().pop()||'—']))
  const dossier=group.map(v=>{
   const f=v.fixture,w=v.weather||{},a=v.archive||{},hour=(w.hours||[]).find(t=>t.valid>=v.effective)||w.hours?.[0]
   const grid=hour?Object.entries(hour).filter(([k,z])=>k!=='valid'&&typeof z==='number').map(([k,z])=>k+' '+z+' '+(w.units?.[k]||'')).join(' · '):w.hold
   return more((f.teams||[]).join(' vs ')+' · '+ist(f.start)+' IST · '+f.status+(v.stale?' · stale':''),
    N([f.league,f.season,f.format,f.gender,f.venue,f.city,v.stadiumTime].filter(Boolean).join(' · '))+
    N(v.source+' '+v.reference+' · received '+ist(v.received)+' · first seen '+ist(v.first)+' · next check '+ist(v.due)+' IST')+
    N('Toss · '+(f.toss||'awaiting confirmation')+' · XI '+(v.marks?.xi?'confirmed '+ist(v.marks.xi):'awaiting 22 players')+' · '+(v.lastCause||[]).join(', '))+
      (Object.keys(a.form39||{}).length?more('Resolved players · date-exclusive',profiles39(a.form39)):'')+
      Object.entries(a.prior39||{}).map(([division,p])=>more('Previous '+division+' sides · historical only',N(p.status+' '+(p.ground||''))+N(p.games.map(r=>r.team+' '+r.date).join(' · '))+profiles39(p.players))).join('')+
      (v.claims?.length?more('Authorized claim references',table(['Field','Claim','Status','Publisher','Published or revised IST','Received IST','Available IST','Model','Source'],v.claims.map(c=>[c.field,c.value,c.quality,c.publisher,ist(c.published),ist(c.received),ist(c.available),c.model,c.url]))):N('No matched authorized extraction.'))+
      N('Revision '+v.serial+' · '+v.revision.slice(0,16)+' · '+v.allowed+' · zero production adjustment')+
    N([a.ground||'Ground history unavailable',a.players+' prior player profiles',Object.entries(a.teamForm||{}).map(([k,z])=>k+' '+z.join('')).join(' · ')].join(' · '))+
    N(hour?'Open-Meteo · grid model received '+ist(w.received)+' · valid '+ist(hour.valid)+' IST · issue time unknown · '+grid+' · Surface and actual dew unknown':grid||'No match hours')+
    N(Object.values(v.news||{}).join(' · '))+N('Missing · '+v.missing.join(', '))+
    more('Revision history',table(['Observed IST','Version','Venue ID','Grid revision'],v.versions.map(h=>[ist(h.at),h.id.slice(0,10),h.venue,h.weather.slice(0,10)]))))
  }).join('')
  const badge=w=>{const r=rewards[w.i];return !r?'No ledger':(['Rookie Agent','Sharp Scout Agent','Reliable Specialist Agent','Match Captain Agent'][Math.min(4,r.level||1)-1])+' · '+Number(r.points||0).toFixed(1)+' pts'+(r.last?' · '+ist(r.last):' · no scored block')}
  const registry=(auto.agents||[]).map(([label,impl,where,mission,cadence,ids])=>{
   const src=workers.filter(w=>ids.includes(w.i))
   return more(label+' Agent · '+where,N(impl+' · '+mission+' · '+cadence)+
    (ids.length?N('Worker dependencies · '+ids.join(', '))+(src.length?table(['Worker','State','Last OK IST','Next IST','Missing','Referee'],src.map(w=>[w.label,w.error||w.status,ist(w.last_ok),ist(w.due),w.missing,badge(w)])):N('Worker telemetry pending')):N('Queue · '+(run.hold||ist(run.at))+' · next check '+ist(run.due))))
  }).join('')
  const autoLabel=auto.enabled?'Pause match dossiers':'Enable match dossiers'
  const autoPanel=P('Automatic Match Intelligence',metrics({'Dossiers':auto.enabled?'Enabled':'Paused','T−48h and live':group.length,'Last check IST':ist(run.at),'Due IST':ist(run.due),'Revised':run.changed,'Unchanged':run.unchanged,'Errors':run.errors,'Queue ms':run.ms})+
   (auto.coverage39?metrics({'Dossiers / eligible':cv.initialized+' / '+cv.accessible,'Post-toss / seen':cv.postToss+' / '+cv.tossSeen,'Toss due':cv.tossDue,'Awaiting toss':cv.waitingToss,'Confirmed XI':cv.xiReady,'Missing XI':cv.missingXI,'Stale dossiers':cv.stale,'Extracted reports':cv.news,'Current weather':cv.grid,'Overdue':cv.overdue,'Partial evidence':cv.missingEvidence,'Settled with context':ss[0],'Provisional scored':ss[1],'No event time':ss[2],'Late':ss[3]})+
     N('Coverage uses cached live and next 48h fixtures plus starts delayed up to 24h. Settlement counts use current episodes. '+
     (cv.held?.length?'Research only, unsupported format · '+cv.held.join(', '):'')+(cv.pending?.length?' Pending fixture IDs · '+cv.pending.join(', '):'')):'')+
   Object.entries(auto.sources43||{}).map(([name,z])=>N((name==='bbl'?'BBL':'India tour')+' · open schedule checked '+ist(z.at)+' · reports found '+z.reported+' · '+(z.error||'next review')+' '+ist(z.retry))).join('')+
   N(run.hold||'Private match research · existing feed, weather and AI permissions apply. Score verification runs separately.')+
   N('Anonymous feed responses since startup · '+(x.polls38?.ok||0)+' · latest '+ist(x.polls38?.last)+' IST')+
   (snap.dossier?N('Local context trace · '+snap.dossier.ref.slice(0,16)+' · '+Object.keys(snap.dossier.inputs).join(', ')+' · '+Object.values(snap.dossier.status39||{}).join(' ')+' · no new production adjustment'):N('No matching context on last forecast.'))+
   B('toggleAuto38',autoLabel,false,auto.enabled==null)+
   (dossier||N('Waiting for an eligible cached fixture.'))+
   more('Agent roles and measured progress',registry+N('Badges use the referee ledger. No change to spending, rights or forecast weights.'))+
   more('Connections and budget',N('Gemini catalog · '+(catalog.status||'Waiting for eligible account')+' · '+(catalog.routine||'routine ID unconfirmed')+' · stronger candidates '+(catalog.review||[]).join(', '))+
    N('URL and media analysis require tested support and permission. External grounding is excluded from training.')+
    metrics({'Monthly cap ₹':cost.cap,'Alert ₹':cost.alert_inr,'Gemini ₹':cost.gemini.cap,'Commitments ₹':cost.fixed,'Estimate ₹':cost.estimated})+
    (policyChange?N('Saved settings exceed the earlier ₹9,000 / ₹7,200 policy. No new spending authority assumed.'): '')+
    table(['Saved IST','Was ₹','Cap ₹','Alert %','Gemini ₹'],(auto.limits||[]).map(([t,...v])=>[ist(t),...v]))))
  render('AI & Learning',headlines+autoPanel+pulsePanel+N('Switches affect experimental selection only. Keep at least two engines available. The production champion is unchanged.')+cards+N(x.reason41)+P('Wicket risk · chronological replay',engines)+P('Worker contributions',N('Numbers are changes in test Brier when adding a feature group. Negative is better. Fit means the design contained active cells but no isolated effect was measured. A dash means no demonstrated fit in this study. Groups overlap and cannot be added. Autonomous Research is the joint final block with disagreement, contact, weather and pitch.  All candidate production weights are zero.')+matrix)+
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
  on('toggleAuto38',()=>confirmAction(autoLabel,current=>desk({op:'auto38',enabled:!auto.enabled,current,confirm:true})))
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
  const relay=x.relay||{}, peer=relay.peer||{}, ack=relay.last_backup_ack,pc=x.pcFollow||{},live=x.pcDelivery||{}
  root.querySelector('.desk40').insertAdjacentHTML('afterbegin','<div id="connector50"></div>'+P('Connector',
   metrics({'Local key':m.paired?'Configured':'Unpaired','Peer contact':peer.at?at(peer.at):'Unconfirmed',
     'Other transfers':relay.last_sync?at(relay.last_sync):'None','Other rows waiting':relay.pending||0,
     'Other rows acknowledged':relay.acknowledged||0,'Over 72 hours':relay.overdue||0,'Two-way check':at(relay.roundtrip),'Laptop worker check':at(peer.check),'Latest archive':at(peer.archived),'Completed memory fits':peer.fits??'Unknown','Latest fit':at(peer.fit),'Last evaluation':at(peer.evaluation)})+
   (live.accepted!==undefined?metrics({'Roanuz received by laptop':fmt(live.accepted),'Roanuz waiting for receipt':fmt(live.pending),'Roanuz last receipt':at(live.at),'Eligible matches':live.eligible??'Checking','Laptop research':live.state||'Waiting'})+N(live.why||'Confirmed archive receipts are separate from completed training.'):'')+
   N(ack?'Archive and backup verified · '+ack.rows+' staging records cleared · '+at(ack.at)+' · '+ack.batch.slice(0,12):'No other backed-up batches acknowledged yet.')+
   (relay.overdue||relay.held&&Object.keys(relay.held).length?N('Queue needs attention · '+Object.entries(relay.held||{}).map(([name,error])=>name+' · '+error).join(', ')+' · Unconfirmed rows stay queued within source retention limits.'):'')+
   (m.paired?B('probe50','Check connection'):'')+
   (m.paired&&pc.server?N('Signed laptop updates · '+(pc.enabled?'Automatic':'Off')+' · Server '+pc.server+' · Laptop '+(pc.laptop||'unconfirmed'))+
    N(pc.status+(pc.at?' · '+at(pc.at):'')+(pc.last?' · '+pc.last+' '+at(pc.lastAt):''))+
    B('followPC',pc.enabled?'Pause laptop updates':'Update laptop automatically'):'')+
   more('Connect another server or move files manually',N('On the laptop open Connector. Use your existing unsaved key or generate a separate key for a new server. Keep the form open until the same key is entered on both devices. Open Home → Add connector on that server. Use matching signed versions and one active server at a time.')+N('Link only the two private Exchange folders. For a manual check copy disk38-Server.cg35 to the laptop, run Sync now, return disk38-Laptop.cg35, then check again. Copy authorized move38 packets and return ack38 receipts the same way. Never copy keys, applications or databases. A folder alone is not a link.'))+
   N(Object.entries(x.relaySources||{}).map(([k,v])=>k+' · '+(v?'scope present':'no transfer grant')).join(' / '))+
   (x.separate49&&!m.paired?B('pair49','Add connector'):'')+N('Only authenticated messages are counted. Local configuration alone cannot confirm delivery.')))
  if(m.paired&&pc.server)on('followPC',()=>confirmAction(pc.enabled?'Pause automatic laptop updates':'Keep the paired laptop on this server version',
   current=>desk({op:'followPC',current,confirm:true,enabled:!pc.enabled}),
   N('Only after a healthy server install and current signed contact. The laptop checks the publisher and backs up before a compatible update. No firewall or data permissions change.')))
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
