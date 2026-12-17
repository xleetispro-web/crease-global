export async function request(q){
 const r=await fetch('/api/beta',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json','X-Crease-Client':'web'},body:JSON.stringify(q)})
 const x=await r.json()
 if(!r.ok)throw Error(x.error||'Sign in with the appropriate account.')
 return x
}
const form=(op,body,b)=>'<form class="vertical" data-beta="'+op+'" method="post">'+body+'<button class="primary">'+b+'</button><output role="status"></output></form>'
const nameField='<label>Name<input name="name" autocomplete="name" required minlength="2" maxlength="60"></label>'
const email='<label>Email<input type="email" name="email" autocomplete="username" required maxlength="200"></label>'
const pass='<label>New password<input type="password" name="password" autocomplete="new-password" minlength="15" maxlength="128" required></label><small>Use a unique phrase of 15–128 characters, including at least five distinct characters.</small>'
const current='<label>Current password<input type="password" name="current" autocomplete="current-password" required></label>'
const button=(op,t,i='')=>'<button type="button" data-b="'+op+'" data-id="'+i+'">'+t+'</button>'
const tick=(k,t,on=false)=>'<label class="approval"><input type="checkbox" name="'+k+'" '+(on?'checked':'')+'> '+t+'</label>'
function bind(root,fn){
 for(const f of root.querySelectorAll('form[data-beta]'))f.onsubmit=async e=>{
   e.preventDefault();e.stopPropagation()
   const o=f.querySelector('output'),b=f.querySelector('button')
   const q=Object.fromEntries(new FormData(f))
   b.disabled=true;o.textContent='Checking…'
   try{await fn(f.dataset.beta,q,o);f.reset()}catch(e){o.textContent=e.message}finally{b.disabled=false}
 }
}
export async function entry(ui,mode='login',msg=''){
 const {root,note}=ui,sign=mode==='signup',reset=mode==='reset'
 ui.track40?.(sign?'Sign up':'Sign in')
 let mail=false
 if(sign||reset){
   const pending=document.createElement('article')
   pending.textContent='Preparing secure access…'
   root.replaceChildren(pending)
   try{mail=(await request({op:'policy35'})).mail35===true}
   catch{if(root.firstElementChild===pending)entry(ui,'login','Account setup is temporarily unavailable. Please try again.');return}
   if(root.firstElementChild!==pending)return
 }
 const label=sign?(mail?'Sign up':'Request beta access'):reset?'Recover account':'Sign in'
 const code=mail?'Email verification code':sign?'Invitation code · optional':'Owner-issued recovery code'
 const intro=sign?(mail?'Verify your email to join.':'New members need approval or a valid invitation.'):reset?(mail?'Request a one-time code for your account.':'Ask the owner for a single-use recovery code.'):'Welcome back to Crease Global.'
 const privacy='Your profile stores your name, email, protected password, access status and sign-in times. Request deletion from your account. Anonymous access history is retained for audit.'
 root.innerHTML='<section class="gateway35"><div class="mast35"><div class="eyebrow35">CREASE GLOBAL</div><h2>Read the game. <br>See what’s next.</h2><p>Follow every over with live scores, match outlooks and scoring ranges where available.</p><div class="gatewayTags35"><span>Live matches</span><span>Upcoming</span><span>Results</span></div></div><article class="login ownerLogin"><h1>'+label+'</h1>'+note(msg||intro)+
 form(mode,(sign?nameField:'')+email+(sign||reset?pass+'<label>'+code+'<input type="password" autocomplete="one-time-code" name="code" '+(reset||mail?'required':'')+'></label>':current.replace('name="current"','name="password"')),label)+
 '<div class="actions wrap">'+(sign||reset?button('login','Back to sign in'):button('signup','Sign up')+button('reset','Forgot password?')+(location.hostname==='127.0.0.1'?button('owner','Owner sign-in')+button('key','Use access key'):''))+'</div>'+
 '<details><summary>Account privacy</summary>'+note(privacy)+'</details></article></section>'
 for(const b of root.querySelectorAll('[data-b]'))b.onclick=()=>['owner','key'].includes(b.dataset.b)?ui.login(b.dataset.b):entry(ui,b.dataset.b)
 bind(root,async(op,q)=>{await request({op,...q});if(op==='login')location.replace('/');else entry(ui,'login',sign?(mail?'Email verified. Sign in to continue.':'Request submitted. Wait for owner approval unless invited with immediate access.'):'Password reset. Sign in again.')})
 if(mail){
   const f=root.querySelector('form'),send=document.createElement('button')
   send.type='button';send.textContent='Send email code'
   f.elements.email.closest('label').after(send)
   send.onclick=async()=>{
     const address=f.elements.email
     if(!address.reportValidity())return
     send.disabled=true
     const status=f.querySelector('output')
     status.textContent='Requesting code…'
     try{
       await request({op:'mail35',purpose:mode,email:address.value.trim()})
       status.textContent='If eligible, check your inbox for a one-time code.'
     }catch(e){status.textContent=e.message}
     setTimeout(()=>{send.disabled=false},60000)
   }
 }
}
export async function account40(view,{root,esc,note,panel,chip,title,stat,table,when,show,modal},state){
 const owner=state.owner,x=owner?null:await request({op:'profile'})
 const at=t=>t?when(t):'—'
 const plan=x?.premium?'Premium':owner?'Owner':'Free'
 const top=title(view,chip(plan))
 const planCard='<div class="pass40"><small>CREASE GLOBAL   /   '+plan.toUpperCase()+'</small><h2>'+(owner?'Your private workspace':x.premium?'All supported matches':x.remaining+' free '+(x.remaining===1?'match':'matches')+' left')+'</h2>'+
  '<p>'+(owner?'Manage the site or explore historical matches.':x.premium?'Access through '+at(x.expires)+'. No automatic charge.':'Unlock three different matches. Reopen each one anytime without using another match.')+'</p>'+
  (owner?'<a href="/admin">Open dashboard ↗</a>':view==='Premium'?'<button data-page="Live">Find a match</button>':'<button data-page="Premium">View Premium</button>')+'</div>'
 const buy=panel('Premium · ₹199 per month',note('Unlimited supported match predictions, detailed Sixth Sense explanations, player matchups and conditions where available. No ads.')+
  note('Free scores and permitted commentary stay available. Forecasts are estimates. Availability depends on coverage.')+
  (x?.checkout?button('checkout',x.premium?'Renew for ₹199':'Continue to secure checkout'):note(owner?'Customer checkout requires a separate customer account.':'Checkout is not available yet.'))+note('One month per verified payment. No automatic renewals.')+'<output role="status"></output>')
 root.innerHTML='<section class="member40">'+top+planCard+(view==='Premium'?buy:owner?panel('Historical research','<div class="actions wrap">'+['Reviews','Matches','Coverage','Directory','Accuracy','Simulator'].map(k=>'<button data-page="'+k+'">'+(k==='Reviews'?'Replays':k)+'</button>').join('')+'</div>')+
   '<button data-do="logout">Sign out</button>':panel(x.name,note(x.email+' · '+(x.verified?'Verified':'Email unverified'))+
   '<details><summary>Edit profile</summary>'+form('rename',nameField,'Update name')+'</details><details><summary>Change password</summary>'+form('change',current+pass,'Save password')+'</details>'+
   '<details><summary>Request account deletion</summary>'+note('Access ends immediately. Required transaction and security records may remain.')+form('delete',current,'Request deletion')+'</details><button data-do="logout">Sign out</button>')+
   panel('Payment history',x.history.length?table(['Date','Amount','Status','Expiry'],x.history.map(a=>[at(a.at),'₹'+a.amount,a.status,at(a.expires)])):note('No payments recorded.') )+
   (x.premium&&!x.cancelled?'<details><summary>End premium at expiry</summary>'+form('cancel40',current,'Confirm cancellation')+'</details>':''))+'</section>'
 const name=root.querySelector('[name=name]');if(name)name.value=x.name
 bind(root,async(op,q)=>{
  if(op==='delete'&&!confirm('Request permanent account deletion and sign out now?'))return
  await request({op,...q});location.replace('/')
 })
 const b=root.querySelector('[data-b="checkout"]')
 if(b)b.onclick=async()=>{
  b.disabled=true
  try{const v=new URL((await request({op:'checkout40'})).url)
    if(v.protocol!=='https:'||v.host!=='rzp.io'||v.username||v.password)throw Error()
    location.assign(v.href)
  }catch{root.querySelector('output').textContent='Checkout could not start. Check payment history before trying again.';b.disabled=false}
 }
}
export async function profile({show,esc,note,modal}){
 const x=await request({op:'profile'})
 show('My account',note(x.email+(x.verified?' · verified':''))+form('rename',nameField,'Update name')+'<details><summary>Change password</summary>'+form('change',current+pass,'Change my password')+'</details><details><summary>Request deletion</summary>'+note('This immediately ends access. The owner removes your account. Audit events remain.')+form('delete',current,'Request deletion')+'</details><button data-do="logout">Sign out</button>')
 modal.querySelector('[name=name]').value=x.name
 bind(modal,async(op,q)=>{await request({op,...q});location.reload()})
}
export async function owner(page,ui){
 const {root,esc,panel,note,title,when,table,passwordFields}=ui
 if(page==='Pitch')return (await import('/pitch23.js')).openPitch({...ui,request})
 if(page==='Security'){
  const x=await request({op:'sessions'})
  root.innerHTML=title('My security')+panel('Change my password',passwordFields('change'))+panel('Owner sessions',note(x.others+' other active sessions')+button('end','Sign out other sessions'))+panel('Local recovery',note('On this Windows account open Owner password.cmd for a one-time code. Provider keys stay unchanged.'))
  root.querySelector('[data-b]').onclick=async()=>{await request({op:'sessions',end:true});await owner(page,ui)}
  return
 }
 const x=await request({op:'users'}),p=x.policy
 root.innerHTML=title('Beta users')+note('Email verification is off. Verify identity privately before approving access or sharing a recovery code.')+
 '<article id="code23" hidden></article>'+panel('Access requests',x.users.map(u=>'<section><strong>'+esc(u.name)+' · '+esc(u.state)+'</strong>'+note(u.email+' · Registered '+when(u.joined)+' · Last login '+(u.last?when(u.last):'never'))+
 '<div class="actions wrap">'+(u.state==='Pending'?button('approve','Approve',u.id)+button('decline','Decline',u.id):u.state==='Approved'?button('suspend','Suspend',u.id)+button('revoke','Revoke sessions',u.id):button('restore','Restore',u.id)+button('erase','Erase account',u.id))+button('recover','Issue reset code',u.id)+'</div><hr></section>').join('')||note('No registrations yet.'))+
 panel('Invitations',form('invite',email,'Create 24-hour invitation')+x.codes.map((c,i)=>note(c.email+' · '+c.purpose+' · expires '+when(c.expires))+button('cancel','Cancel code',i)).join(''))+
 panel('Beta limits',form('policy','<label>Approved seats<input type="number" name="capacity" value="'+p.capacity+'" min="1" max="25" required></label>'+tick('auto','Automatically approve an invited email if a seat is available',p.auto)+tick('live','I have verified multiuser Sportmonks display and derived analytics rights. Enable shared fixtures.',p.live)+tick('weather','I have verified weather redistribution rights. Include weather.',p.weather)+tick('experimental','Allow labelled experimental scenarios',p.experimental)+tick('confirm','I confirm these permissions and limits.'),'Save limits'))+
 panel('Access history',table(['Time','Account ID','Action'],x.audit.map(a=>[when(a.at),a.account||'—',a.event])))
 async function act(q){
   const y=await request(q)
   await owner(page,ui)
   if(y.token){
    const box=root.querySelector('#code23');box.hidden=false
    box.innerHTML=note('Single-use code · share privately. Recovery expires in 15 minutes, invitations in 24 hours.')+'<code style="overflow-wrap:anywhere">'+esc(y.token)+'</code>'
    box.scrollIntoView()
   }
 }
 for(const b of root.querySelectorAll('[data-b]'))b.onclick=async()=>{
   const op=b.dataset.b,id=+b.dataset.id
   if(op==='erase'&&!confirm('Permanently erase this beta account?'))return
   try{await act(op==='cancel'?{op,email:x.codes[id].email}:{op,id})}catch(e){alert(e.message)}
 }
 bind(root,(op,q)=>act(op==='policy'?{op,capacity:+q.capacity,auto:!!q.auto,weather:!!q.weather,live:!!q.live,experimental:!!q.experimental,confirm:!!q.confirm}:{op,...q}))
}
