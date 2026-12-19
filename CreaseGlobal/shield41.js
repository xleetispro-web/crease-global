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
  const title=el('h2','Sign-in protection')
  const summary=el('p',(d.mandatory?d.method+' second factor required':'Password-only login enabled on this PC')+' · '+d.alerts+' unread notices · '+d.failed+' failed sign-ins in the last 15 minutes')
  if(d.alerts)summary.setAttribute('role','alert')
  shell.append(title,summary)
  const methods=section('Verification and recovery',windows?
   'Open Owner security.cmd on this Windows profile for a single-use sign-in code. You can link a separate authenticator device for stronger protection.':
   'Use the current six-digit code from the linked authenticator. '+d.remaining+' unused emergency codes remain. Each emergency code works once.')
  const help=el('details')
  help.append(el('summary','Windows setup and emergency access'))
  help.append(el('p','From the installed application directory, use the commands below while signed in to the same Windows account. Enter the current owner password only in the local console.'))
  for(const [verb,info] of [
   ['setup','Link or replace your authenticator. Save the one-time recovery list offline. Replacing it requires the previous factor.'],
   ['recover','If your authenticator is unavailable, issue a temporary Windows code. Your authenticator remains linked.'],
   ['unlock','Clear trusted networks and reset owner delays if your address has changed. Password and second factor are still required.']
  ]){
   const p=el('p',info)
   p.append(el('br'),el('code','& ".\\Owner security.cmd" '+verb))
   help.append(p)
  }
  methods.append(el('p','Authenticator · '+(windows?'Not enrolled':'Enrolled')+' · On the server, run Owner security.cmd setup to enroll or replace. Use Owner security.cmd recover for a temporary code after losing your authenticator.'))
  methods.append(help)
  if(!windows)controls(methods,'unlink','Remove authenticator and require Windows codes')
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
   if(action==='localFactor'||action==='unlink'){factor.required=true;factor.maxLength=32;form.append(factorLabel)}
   const button=el('button',label)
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
    evt.preventDefault()
    if(!yes.checked||!secret.value||button.disabled)return
    const data={current:secret.value,confirm:true}
    if(action==='localFactor'){data.mandatory=!d.mandatory;data.factor=factor.value;factor.value=''}
    if(action==='unlink'){
     if(!confirm('Delete the linked authenticator and all emergency codes? A new Windows code will be required.'))return
     data.factor=factor.value;factor.value=''
    }
    if(textarea)data.networks=textarea.value
    secret.value=''
    button.disabled=true
    yes.checked=false
    try{draw(await call(action,data))}
    catch{message.textContent='Unable to confirm this change. Check your password, code and permissions. Local sign-in changes require a private connection on the server.'}
    finally{data.current='';button.disabled=false}
   })
   panel.append(form)
  }
  if(d.alerts)controls(log,'ack','Mark notices reviewed')
  methods.append(el('p','This setting applies only to password sign-in on the server itself. Access keys, resets and remote connections still require a second factor. Your enrolled authenticator stays linked.'))
  const change=el('details')
  change.append(el('summary',d.mandatory?'Allow password-only sign-in on this PC':'Restore two-factor sign-in on this PC'))
  change.append(el('p','Confirm with your current second factor and owner password. This does not change your Windows account.'))
  controls(change,'localFactor',d.mandatory?'Allow local password sign-in':'Require local two-factor authentication')
  change.open=true
  methods.append(change)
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
  shell.append(restrictions)
  shell.append(log)
  root.replaceChildren(shell)
 }
 try{draw(await call('status'))}
 catch{root.replaceChildren(el('p','Could not load private security notices. Sign in again and retry.'))}
}
