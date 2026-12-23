const form=document.querySelector('form'),f=form.elements,notice=document.querySelector('output')
let mode='login'
if(document.querySelector('main').dataset.trusted==='yes' && location.origin==='https://127.0.0.1:8443' && !location.search){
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
   notice.textContent='Checking…'
   const r=await fetch(key?'/api':'/api/owner-password',{method:'POST',headers,body:JSON.stringify(q),credentials:'same-origin',redirect:'error',cache:'no-store'})
   const result=await r.json()
   if(!r.ok||!(key?result.owner:result.ok)){notice.textContent=result.error||'Check your sign-in details and second factor.';return}
   form.reset()
   location.replace(document.querySelector('main').dataset.destination)
 }catch{notice.textContent='Sign-in unavailable. Try again shortly.'}
 finally{buttons.forEach(b=>b.disabled=false)}
}
