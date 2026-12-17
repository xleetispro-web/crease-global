// Private only. All proposal and provider strings go through textContent.
const el=(tag,cls='',txt='')=>{const n=document.createElement(tag);n.className=cls;n.textContent=txt;return n}
const box=(cls,...nodes)=>{const n=el('div',cls);n.append(...nodes);return n}
const p=t=>el('p','',t), head=t=>el('h3','',t), time=t=>new Date(t*1000).toLocaleString()
const money=n=>n==null?'—':'₹'+Number(n).toLocaleString('en-IN',{maximumFractionDigits:3})
const btn=(label,fn,primary=false)=>{const n=el('button',primary?'primary':'',label);n.type='button';n.onclick=fn;return n}
const field=(type='text',value='')=>{const n=el('input');n.type=type;n.value=value;return n}
const label=(t,n)=>{const l=el('label','',t);l.append(n);return l}
const check=t=>{const n=field('checkbox');const l=el('label','a41check');l.append(n,document.createTextNode(t));return [n,l]}
const pwd=()=>{const n=field('password');n.autocomplete='current-password';n.maxLength=128;return n}
const val=v=>Array.isArray(v)?v.join(' · '):v===true?'Uploaded':v===false?'None':v===''?'Default':String(v)
const hist=t=>el('small','',t)
const info=(t,...nodes)=>{const n=el('details');n.append(el('summary','',t),...nodes);return n}
function encode(bytes){
 let out=''
 for(let i=0;i<bytes.length;i+=8192)out+=String.fromCharCode(...bytes.subarray(i,i+8192))
 return btoa(out)
}
async function raster(file,key){
 if(!file||!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>4*1024*1024)throw Error('Choose a PNG, JPEG or WebP up to 4 MB.')
 const b=await createImageBitmap(file)
 try{
  const maxW=key==='logo'?512:1440,maxH=key==='logo'?512:720
  let scale=Math.min(1,maxW/b.width,maxH/b.height)
  for(let i=0;i<6;i++,scale*=.76){
   const c=el('canvas');c.width=Math.max(1,Math.floor(b.width*scale));c.height=Math.max(1,Math.floor(b.height*scale))
   c.getContext('2d').drawImage(b,0,0,c.width,c.height)
   const blob=await new Promise(resolve=>c.toBlob(resolve,'image/png'))
   if(blob&&blob.size<=300*1024)return encode(new Uint8Array(await blob.arrayBuffer()))
  }
  throw Error('Image is too large after resizing.')
 }finally{b.close()}
}
async function imagePreview(data,c){
 const bytes=Uint8Array.from(atob(data),s=>s.charCodeAt(0))
 const img=await createImageBitmap(new Blob([bytes],{type:'image/png'}))
 try{c.width=img.width;c.height=img.height;c.getContext('2d').drawImage(img,0,0)}finally{img.close()}
}
function preview(d,media,blocked){
 const view=box('a41sample '+d.layout+' '+d.theme)
 if(d.accent)view.style.borderLeftColor=d.accent
 if(['serif','Arial','Verdana'].includes(d.font))view.style.fontFamily=d.font
 function picture(k){
  if(!d[k])return
  if(media[k]){
   const c=el('canvas',k);view.append(c);imagePreview(media[k],c).catch(blocked)
  }else{
   const img=el('img',k);img.alt='Current '+k;img.src=(k==='logo'?'/logo.png':'/banner.png')+'?v='+d.version;view.append(img)
  }
 }
 picture('logo')
 view.append(hist(d.nav.join('   ·   ')))
 if(d.banner)view.append(el('strong','',d.banner))
 picture('image')
 view.append(head(d.heading||'Crease Global'))
 if(d.intro)view.append(p(d.intro))
 if(d.announcement)view.append(p(d.announcement))
 view.append(hist('Premium '+money(d.price)+' / month · '+d.free+' free matches'))
 if(d.component==='faq')view.append(info(d.label,p(d.detail)))
 else if(d.component!=='none'){
  view.append(head(d.label),p(d.detail))
  if(d.component==='cta')view.append(el('strong','','Premium →'))
 }
 return view
}
export async function mount(root,send){
 const wrap=box('assistant41'),status=el('p','a41status'),main=box('a41main')
 status.setAttribute('role','status');wrap.append(status,main);root.replaceChildren(wrap)
 let busy=false
 async function run(q){
  if(busy)return
  busy=true;main.inert=true;status.textContent='Checking…'
  try{
   const r=await send(await q)
   if(r.error)throw Error(r.error)
   render(r)
   status.textContent=r.message||''
   if(r.draft)main.querySelector('.a41draft')?.scrollIntoView({block:'nearest'})
  }catch(e){status.textContent=e.message||'Request failed.';status.scrollIntoView({block:'nearest'})}
  finally{busy=false;main.inert=false}
 }
 function render(r){
  main.replaceChildren()
  const site=r.site,m=r.meter
  const title=box('a41row',head('Gemini assistant'),hist('Site v'+site.version+' · '+m.month),btn('Refresh',()=>run({op:'status'})))
  const cost=box('a41metrics',metric('Assistant',money(m.used)+' / '+money(m.cap)),metric('Shared Gemini',money(m.shared)+' / '+money(m.sharedCap)),
    metric('Requests',m.requests),metric('Reserved',money(m.reserved)))
  function metric(k,v){return box('',hist(k),el('strong','',v))}
  main.append(title,cost,hist(m.provider+' · Estimated usage includes unresolved reservations.'))
  if(m.reason)main.append(p(m.reason+(m.next&&m.next>Date.now()/1000?' · Next check '+time(m.next):'')))
  const ask=el('textarea');ask.maxLength=500;ask.rows=3;ask.placeholder='Homepage par navy accent aur compact layout dikhao'
  const [yes,permission]=check('Send this instruction and style choices to Gemini. Keep credentials and personal details out.')
  const chat=box('a41box',label('Ask in Hindi, Hinglish or English',ask),permission,
      btn('Generate preview',()=>run({op:'ask',prompt:ask.value.trim(),consent:yes.checked}),true))
  main.append(chat)
  if(r.draft)main.append(proposal(r.draft))
  const picks=el('select')
  for(const k of ['accent','theme','font','layout','heading','intro','announcement','banner','title','description','price','free']){
   const opt=el('option','',k);opt.value=k;picks.append(opt)
  }
  const value=field()
  picks.onchange=()=>{value.value=site[picks.value];value.maxLength=240}
  picks.onchange()
  const tools=box('a41forms',label('Field',picks),label('New value',value),
    btn('Check draft',()=>run({op:'draft',patch:{[picks.value]:['price','free'].includes(picks.value)?Number(value.value):value.value}})))
  main.append(info('Direct edit without Gemini',tools,p('Use #RRGGBB, light or dark, system, serif, Arial or Verdana. Layout accepts compact, spacious or default.')))
  const upload=field('file');upload.accept='image/png,image/jpeg,image/webp'
  const [rights,ok]=check('I have rights to publish this image and have checked it for sensitive information.')
  function put(name){
   if(!rights.checked){status.textContent='Confirm image rights before staging.';return}
   run(raster(upload.files[0],name).then(png=>({op:'upload',name,rights:true,png})))
  }
  const imageActions=box('a41row',btn('Preview logo',()=>put('logo')),btn('Preview banner image',()=>put('image')))
  for(const key of ['logo','image'])if(site[key])imageActions.append(btn('Remove '+key,()=>run({op:'draft',patch:{[key]:''}})))
  main.append(info('Logo and image upload',p('Choose PNG, JPEG or WebP up to 4 MB. The image is resized locally and stays out of Gemini.'),upload,ok,imageActions))
  const ops=box('a41row')
  for(const [name,v]of Object.entries(r.actions))ops.append(btn(v,()=>run({op:'task',name})))
  main.append(info('Reports and authorized operations',p('Review an action before it runs. Reports stay on this host.'),ops))
  const limit=field('number',m.cap);limit.min=0;limit.max=500;limit.step=1
  const cp=pwd()
  const receipts=box('a41entry',hist('Latest requests this month · local planning estimates'))
  for(const t of m.receipts)receipts.append(p(time(t.at)+' · '+t.code+' · '+money(t.amount)+(t.settled?'':' reserved')))
  main.append(info('Monthly assistant budget',box('a41forms',label('Limit in INR, 0 pauses requests',limit),label('Current password',cp),
    btn('Update limit',()=>{const current=cp.value;cp.value='';run({op:'cap',current,cap:Number(limit.value)})})),receipts))
  const log=box('a41box')
  log.append(box('a41row',head('Conversation and changes'),site.version?btn('Undo last publication',()=>run({op:'undo',version:site.version})):hist('No published changes')))
  if(!r.history.length)log.append(p('No requests yet.'))
  for(const row of r.history){
   const n=box('a41entry',hist(time(row.at)+' · '+row.source+' · '+row.state+(row.version?' · v'+row.version:'')),
      el('strong','',row.request),p(row.reason))
   if(row.published)n.append(info('Published settings',...Object.entries(row.published).map(([k,v])=>p(k+' → '+val(v)))))
   else if(row.fields.length)n.append(hist(row.fields.join(' · ')))
   if(row.result)n.append(el('p','a41result',row.result))
   if(row.state==='Review')n.append(btn('Review',()=>run({op:'preview',id:row.id})))
   log.append(n)
  }
  const pager=box('a41row')
  if(r.page>0)pager.append(btn('Newer',()=>run({op:'status',page:r.page-1})))
  if(r.more)pager.append(btn('Older',()=>run({op:'status',page:r.page+1})))
  log.append(pager);main.append(log)
 }
 function proposal(d){
  const panel=box('a41box a41draft',head(d.task?d.action:'Review changes'),p(d.reason))
  const pw=pwd(),[pricing,ack]=check('I approve these new terms. Existing paid orders and open payment links keep their original prices.')
  const publish=btn(d.task?'Approve and run':'Approve and publish',()=>{
    const current=pw.value;pw.value=''
    run({op:'approve',id:d.id,seal:d.seal,current,pricing:pricing.checked,pending:d.pending})
  },true)
  if(!d.task){
   panel.append(hist('Layout preview · verify the exact changes below'),
      preview(d.after,d.media,()=>{publish.disabled=true;status.textContent='Preview image unavailable. Refresh before publishing.'}))
   for(const k of d.fields)panel.append(box('a41change',el('strong','',k),p(val(d.before[k])+' → '+val(d.after[k]))))
   panel.append(hist('Checks passed · '+d.tests.join(' · ')))
   if(d.pricing)panel.append(p(d.pending+' pending payment links. New terms apply to future purchases and free access checks.'),ack)
  }
  panel.append(hist('Draft expires '+time(d.expires)))
  if(d.sensitive)panel.append(label('Current password',pw))
  panel.append(box('a41row',publish,btn('Reject changes',()=>run({op:'reject',id:d.id}))))
  return panel
 }
 await run({op:'status'})
}
