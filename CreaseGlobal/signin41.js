const form=document.querySelector('form'),f=form.elements,notice=document.querySelector('output')
let mode='login'
const reveal=document.querySelector('#reveal50')
function visibility(show){
 const a=f.password.selectionStart,b=f.password.selectionEnd
 f.password.type=show?'text':'password'
 reveal.textContent=show?'Hide password':'Show password'
 reveal.setAttribute('aria-pressed',String(show))
 f.password.setSelectionRange(a,b)
}
reveal.onmousedown=e=>e.preventDefault()
reveal.onclick=()=>{visibility(f.password.type==='password');f.password.focus({preventScroll:true})}
form.addEventListener('reset',()=>visibility(false))
document.addEventListener('visibilitychange',()=>{if(document.hidden)visibility(false)})
if(location.port==='9443')form.querySelector('p').textContent='Use your authenticator, recovery code or the Windows code from the private server setup when required.'

const setup=document.querySelector('main').dataset.fresh==='yes'
if(document.querySelector('main').dataset.trusted==='yes' && location.protocol==='https:' && !location.search){
 import('/browser48.js').then(m=>m.show(document.querySelector('#trustedBrowser'),notice,
  document.querySelector('main').dataset.destination)).catch(()=>{})
}
function select(next){
 mode=mode===next?'login':next
 form.reset();notice.textContent=''
 for(const name of ['code','confirm']){
   f[name].disabled=f[name].parentNode.hidden=mode!=='reset'
   f[name].required=mode==='reset'
 }
 document.querySelector('#resetNote').hidden=mode!=='reset'
 document.querySelector('b').textContent=mode==='key'?'Owner access key':mode==='reset'?'New password':'Password'
 f.password.autocomplete=mode==='login'?'current-password':mode==='key'?'off':'new-password'
 document.querySelector('#key').textContent=mode==='key'?'Use password':'Use access key'
 document.querySelector('#reset').textContent=mode==='reset'?'Back to sign-in':'Set or reset password'
 f.password.focus()
}
for(const btn of document.querySelectorAll('nav button'))btn.onclick=()=>select(btn.id)
if(location.search==='?setup=owner')select('reset')
if(setup){
 mode='first'
 document.querySelector('h1').textContent='Set up this new server'
 document.querySelector('nav').hidden=true
 document.querySelector('nav').remove()
 document.querySelector('b').textContent='Create a new owner passphrase · 15–128 characters'
 f.password.autocomplete='new-password'
 f.password.minLength=15
 f.confirm.disabled=f.confirm.parentNode.hidden=false
 f.confirm.required=true
 f.code.disabled=f.code.parentNode.hidden=true
 f.factor.required=true
 f.factor.parentNode.firstChild.textContent='Windows setup code · 8 digits'
 form.querySelector('p').textContent='Use the one-time code from the new server setup. Keep your new passphrase for sensitive changes and recovery. Anyone with this unlocked browser can open admin. Change the trust period or revoke access in Security.'
 document.querySelector('#resetNote').hidden=true
 form.querySelector('[type=submit]').textContent='Create owner and trust this browser for 30 days'
}
form.onsubmit=async e=>{
 e.preventDefault()
 const buttons=document.querySelectorAll('button')
 buttons.forEach(b=>b.disabled=true)
 const key=mode==='key'
 const headers={'X-Crease-Client':'web','Content-Type':'application/json','X-Crease-Factor':f.factor.value.replace(/[\s-]/g,'').toUpperCase()}
 const q={op:key?'home':mode}
 if(key)headers.Authorization='Bearer '+f.password.value.trim()
 else q.password=f.password.value
 if(mode==='reset'){q.code=f.code.value;q.confirm=f.confirm.value}
 try{
   if(setup){
    if(f.password.value!==f.confirm.value){notice.textContent='Passphrases must match.';return}
    notice.textContent='Verifying Windows setup…'
    await (await import('/browser48.js')).first({current:f.password.value,factor:f.factor.value.trim(),days:30,confirm:true})
    form.reset()
    location.replace(document.querySelector('main').dataset.destination)
    return
   }
   notice.textContent='Checking…'
   const r=await fetch(key?'/api':'/api/owner-password',{method:'POST',headers,body:JSON.stringify(q),credentials:'same-origin',redirect:'error',cache:'no-store'})
   const result=await r.json()
   if(!r.ok||!(key?result.owner:result.ok)){notice.textContent=result.error||'Check your sign-in details and second factor.';return}
   form.reset()
   location.replace(document.querySelector('main').dataset.destination)
 }catch{notice.textContent=setup?'Check the setup code and browser support. Refresh before retrying.':'Sign-in unavailable. Try again shortly.'}
 finally{buttons.forEach(b=>b.disabled=false)}
}
