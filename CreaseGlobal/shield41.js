// Imported only by the protected owner interface. Factors stay in the form until submission.
export function codeField(){
 return '<label>Second factor<input name="factor" type="password" autocomplete="one-time-code" autocapitalize="characters" spellcheck="false" minlength="6" maxlength="32" placeholder="One-time code" required></label>'+
  '<small>Enter an authenticator or recovery code. For a Windows code, open <b>Owner security.cmd</b> on your computer. It expires in three minutes. Password reset uses a separate code.</small>'
}
export function headers(value){
 const code=String(value||'').replace(/[\s-]/g,'').toUpperCase()
 return /^(?:[0-9]{6}|[0-9]{8}|[A-Z2-7]{20})$/.test(code)?{'X-Crease-Factor':code}:{}
}
function el(tag,text){
 const item=document.createElement(tag)
 if(text!=null)item.textContent=String(text)
 return item
}
function section(name,text){
 const item=el('section')
 item.append(el('h3',name),el('p',text))
 return item
}
function field(label,type,name,required=true){
 const input=el('input')
 input.type=type
 input.name=name
 input.required=required
 const group=el('label')
 group.append(input,document.createTextNode(label))
 if(type!=='checkbox')group.prepend(group.lastChild)
 return [group,input]
}
export async function mount(root,request){
 if(!root)return
 root.replaceChildren(el('p','Checking owner security…'))
 const call=(action,x={})=>request({op:'shield41',action,...x})
 function draw(d){
  const shell=el('section')
  shell.className='panel'
  const windows=d.method==='Windows'
  const title=el('h2','Security')
  const summary=el('p',(d.mandatory?d.method+' second factor required':'Password-only login enabled on this PC')+' · '+d.alerts+' unread notices · '+d.failed+' failed sign-ins in the last 15 minutes')
  if(d.alerts)summary.setAttribute('role','alert')
  shell.append(title,summary)
  const trustedBrowser=section('Trusted browser · '+(d.browserUntil?'Active':'Not enrolled'),d.browserUntil?
   'One private browser profile is trusted until '+new Date(d.browserUntil*1000).toLocaleString()+'. Signing out revokes access.':
   d.mandatory?'Browser trust requires local password sign-in. Changes require owner verification.':
   'You can authorize one private browser on this PC. Use only a profile that you control.')
  shell.append(trustedBrowser)
  const methods=section('Authenticator · '+(windows?'OFF':'ON'),windows?
   'Optional. Turning this on requires an app code at sign-in and revokes existing browser trust. You will need to sign in again.':
   'You have '+d.remaining+' one-use recovery codes left. Turning this off removes them. A Windows code will be required at the next sign-in.')
  methods.append(el('p',location.port==='9443'?'For recovery use a fresh Windows code from button 3 in the private server setup on this RDP. Confirm with the owner password.':'Use Owner security.cmd on this Windows profile to obtain a Windows code.'))
  if(windows){
   const open=el('button','Turn ON')
   open.type='button'
   open.onclick=()=>{
    const code=n=>Array.from(crypto.getRandomValues(new Uint8Array(n)),b=>'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'[b&31]).join('')
    const seed=code(32),kit=Array.from({length:10},()=>code(20))
    const f=el('form'),message=el('output'),enable=el('button','Confirm and enable'),cancel=el('button','Cancel')
    message.setAttribute('role','alert')
    f.autocomplete='off'
    f.append(el('p','Private setup on this computer. Add the key in your authenticator as time-based, 6 digits, SHA-1, 30 seconds. Never share it.'),el('code',seed),el('p','Save these ten one-use recovery codes offline before confirming.'),el('pre',kit.join('\n')))
    const read={}
    for(const [name,label] of [['current','Owner password'],['factor','Windows sign-in code'],['digits','New six-digit authenticator code'],['confirm','I saved my recovery codes. Require a code on this computer.']]){
     const [row,item]=field(label,name==='confirm'?'checkbox':'password',name)
     item.required=true;item.autocomplete=name==='current'?'current-password':name==='confirm'?'off':'one-time-code'
     read[name]=item;f.append(row)
    }
    cancel.type='button';cancel.onclick=()=>draw(d)
    f.onsubmit=async e=>{
     e.preventDefault();e.stopPropagation()
     if(enable.disabled||!read.confirm.checked)return
     enable.disabled=true;cancel.disabled=true
     try{draw(await call('pair',{seed,kit,current:read.current.value,factor:read.factor.value,digits:read.digits.value,confirm:true}))}
     catch(e){message.textContent=e.message+' Verify the owner password and both fresh codes on this server.'}
     finally{for(const k of ['current','factor','digits'])read[k].value='';enable.disabled=false;cancel.disabled=false}
    }
    f.append(enable,cancel,message);open.replaceWith(f)
   }
   methods.append(open)
  }
  if(!windows){
   const remove=el('details')
   remove.append(el('summary','Turn OFF'))
   controls(remove,'unlink','Remove authenticator')
   methods.append(remove)
  }
  shell.append(methods)
  const log=section('Security notices','This private log includes masked addresses and unusual activity. Notices stay on this device for up to '+d.retention+' days. No email or Telegram alerts are sent.')
  const refresh=el('button','Refresh')
  refresh.type='button'
  refresh.addEventListener('click',()=>mount(root,request))
  log.append(refresh)
  const details=el('details')
  details.open=d.alerts>0
  details.append(el('summary','Recent security events'))
  const list=el('ol')
  for(const event of d.events){
   const item=el('li')
   item.append(el('strong',(event.warning&&!event.seen?'Unread · ':'')+event.event),
    el('p',[new Date(event.at*1000).toLocaleString(),event.scope,event.network].join(' · ')))
   list.append(item)
  }
  details.append(d.events.length?list:el('p','No recent events.'))
  log.append(details)

  function controls(panel,action,label,textarea){
   const form=el('form')
   const [pwd,secret]=field('Current owner password','password','current')
   secret.autocomplete='current-password'
   secret.maxLength=128
   const [confirm,yes]=field('I confirm this action','checkbox','confirm')
   const [factorLabel,factor]=field('Current authenticator, Windows or recovery code','password','factor')
   factor.autocomplete='one-time-code'
   if(['localFactor','unlink','idle','trustBrowser'].includes(action)){factor.required=true;factor.maxLength=32;form.append(factorLabel)}
   const button=el('button',label)
   let duration
   if(action==='trustBrowser'){
    duration=el('select')
    for(const n of [7,30,90])duration.append(new Option(n+' days',n,n===30,n===30))
    const period=el('label','Trust period')
    period.append(duration)
    form.append(period)
   }
   button.type='submit'
   const message=el('output')
   message.setAttribute('role','alert')
   if(textarea){
    const networks=el('label','Allowed IP addresses or CIDR networks')
    networks.append(textarea)
    form.append(networks)
   }
   form.append(pwd,confirm,button,message)
   form.addEventListener('submit',async evt=>{
    evt.preventDefault();evt.stopPropagation()
    if(!yes.checked||!secret.value||button.disabled)return
    const data={current:secret.value,confirm:true}
    if(action==='localFactor'){data.mandatory=!d.mandatory;data.factor=factor.value;factor.value=''}
    if(action==='idle'){data.locked=!d.idleLock;data.factor=factor.value;factor.value=''}
    if(action==='unlink'){
     // The explicit form confirmation covers the removal.
     data.factor=factor.value;factor.value=''
    }
    if(textarea)data.networks=textarea.value
    secret.value=''
    button.disabled=true
    yes.checked=false
    try{
     if(action==='trustBrowser'){
      data.days=Number(duration.value)
      data.factor=factor.value;factor.value=''
      draw(await (await import('/browser48.js')).register(call,data))
     }else draw(await call(action,data))
    }
    catch(e){message.textContent=e.message+' Use the private server connection and verify your owner password and code.'}
    finally{data.current='';data.factor='';button.disabled=false}
   })
   if(action==='unlink')panel.append(form)
   else{
    const block=el('details')
    block.append(el('summary',label),form)
    panel.append(block)
   }
  }
  if(d.alerts)controls(log,'ack','Mark notices reviewed')
  if(windows)methods.append(el('p','Local password sign-in applies only on this PC. Access keys, resets and remote connections still require a second factor. Changing this setting revokes browser trust.'))
  const change=el('details')
  change.append(el('summary',d.mandatory?'Allow password-only sign-in on this PC':'Restore two-factor sign-in on this PC'))
  change.append(el('p','Confirm with your current second factor and owner password. This does not change your Windows account.'))
  controls(change,'localFactor',d.mandatory?'Allow local password sign-in':'Require local two-factor authentication')
  change.open=false
  if(!windows)change.hidden=true
  methods.append(change)
  if(location.protocol==='https:' && location.hostname==='127.0.0.1' && !d.mandatory){
   const browser=trustedBrowser
   browser.append(el('p','Anyone with this unlocked browser profile can open admin. Use only on your own device. Owner sign-out revokes access. Sensitive changes still require verification.'))
   if(d.browserUntil)controls(browser,'forgetBrowser','Revoke browser access')
   controls(browser,'trustBrowser',d.browserUntil?'Renew or replace with this browser':'Trust this browser')
   if(location.port==='9443')browser.append(el('p','Use Windows code in the new setup utility. A new enrollment replaces the previous browser. Authenticator setup is optional.'))
  }
  const idle=section('Admin lock',d.idleLock?'This browser locks after 30 idle minutes.':'This browser can remain signed in for up to four hours.')
  controls(idle,'idle',d.idleLock?'Turn off local idle lock':'Turn on local idle lock')
  const advanced=el('details')
  advanced.append(el('summary','Advanced security'),idle)
  const trusted=section('Trusted owner networks',d.networks.length?'Restricted to the following addresses. Keep your current address included.':'No additional network restriction. Remote access still requires a second factor.')
  const allowed=el('textarea')
  allowed.name='networks'
  allowed.rows=4
  allowed.maxLength=1600
  allowed.spellcheck=false
  allowed.value=d.networks.join('\n')
  trusted.append(el('p','Enter one address or network per line. Leave empty to remove the optional restriction. This does not change visitor IP blocks.'))
  controls(trusted,'allowlist','Save trusted networks',allowed)
  const restrictions=el('details')
  restrictions.append(el('summary','Trusted networks · '+(d.networks.length?d.networks.length+' allowed':'Optional')),trusted)
  advanced.append(restrictions,log)
  advanced.open=d.alerts>0
  shell.append(advanced)
  root.replaceChildren(shell)
 }
 try{draw(await call('status'))}
 catch{root.replaceChildren(el('p','Could not load private security notices. Sign in again and retry.'))}
}
