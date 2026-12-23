// Only reachable on the private origin. The private CryptoKey stays in IndexedDB.
const hex=data=>Array.from(new Uint8Array(data),v=>v.toString(16).padStart(2,'0')).join('')
function store(pair){
 return new Promise((resolve,reject)=>{
  const open=indexedDB.open('crease-private-browser',1)
  open.onupgradeneeded=()=>open.result.createObjectStore('login')
  open.onerror=open.onblocked=()=>reject(new Error('Private browser storage unavailable.'))
  open.onsuccess=()=>{
   const db=open.result, tx=db.transaction('login',pair?'readwrite':'readonly')
   const keys=tx.objectStore('login')
   const request=pair?keys.put(pair,'key'):keys.get('key')
   tx.oncomplete=()=>{db.close();resolve(request.result)}
   tx.onabort=()=>{db.close();reject(new Error('Private browser storage unavailable.'))}
  }
 })
}
export async function register(call,data){
 const pair=await crypto.subtle.generateKey('Ed25519',false,['sign','verify'])
 const publicKey=hex(await crypto.subtle.exportKey('raw',pair.publicKey))
 // Stage a non-exportable key before committing a change on the server.
 const previous=await store()
 await store(pair.privateKey)
 let result
 try{result=await call('trustBrowser',{...data,publicKey})}
 catch(e){if(previous)await store(previous);throw e}
 return result
}
async function send(q){
 const r=await fetch('/api/browser48',{method:'POST',credentials:'same-origin',redirect:'error',cache:'no-store',
  headers:{'Content-Type':'application/json','X-Crease-Client':'web'},body:JSON.stringify(q)})
 if(!r.ok)throw Error('Browser unavailable')
 return r.json()
}
export async function show(button,notice,destination){
 const key=await store()
 if(!key || key.extractable || key.type!=='private' || key.algorithm.name!=='Ed25519')return
 button.hidden=false
 button.onclick=async()=>{
  button.disabled=true
  try{
   const {challenge}=await send({op:'challenge'})
   if(!/^[0-9a-f]{64}$/.test(challenge))throw Error()
   const message=new TextEncoder().encode('Crease Global private browser login v1\n'+location.origin+'\n'+challenge)
   const signature=hex(await crypto.subtle.sign('Ed25519',key,message))
   const result=await send({op:'prove',challenge,signature})
   if(!result.ok)throw Error()
   location.replace(destination)
  }catch{
   notice.textContent='Browser sign-in unavailable. Use your normal owner sign-in.'
   button.hidden=true
  }finally{button.disabled=false}
 }
}
export async function first(data){
 return register((_,q)=>send({...q,op:'onboard'}),data)
}
