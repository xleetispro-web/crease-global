// Owner-only provider management. No provider SDK, persistent browser state or model output as HTML.
const node=(tag,text='',cls='')=>{const n=document.createElement(tag);n.textContent=text;n.className=cls;return n}
const group=(cls,...children)=>{const n=node('div','',cls);n.append(...children);return n}
const p=v=>node('p',v)
const h=v=>node('h3',v)
const hint=v=>node('small',v)
const card=(...kids)=>group('pr43card',...kids)
const row=(...kids)=>group('pr43row',...kids)
const stack=(...kids)=>group('pr43stack',...kids)
const grid=(...kids)=>group('pr43grid',...kids)
const fold=(title,...kids)=>{const n=node('details');n.append(node('summary',title),...kids);return n}
const cash=n=>n==null?'—':'₹'+n.toLocaleString('en-IN',{maximumFractionDigits:3})
const when=v=>new Date(v*1000).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',hour12:false})+' IST'
const field=(v,n)=>{const l=node('label',v);l.append(n);return l}
const select=(entries,value)=>{const n=node('select');for(const [k,v] of entries){const o=node('option',v);o.value=k;o.selected=k===value;n.append(o)}return n}
const amount=(v,min=0,max=100000000)=>{const x=node('input');x.type='number';x.min=min;x.max=max;x.step='1';x.value=v;x.required=true;return x}
const secret=()=>{const x=node('input');x.type='password';x.autocomplete='off';x.maxLength=500;x.spellcheck=false;return x}
const check=(text,checked=false)=>{
 const x=node('input'),l=node('label','','pr43check')
 x.type='checkbox';x.checked=checked;l.append(x,document.createTextNode(text));return [x,l]
}
const button=(v,fn,main=false)=>{
 const n=node('button',v,main?'primary':'')
 n.type='button';if(fn)n.onclick=fn;return n
}
const go=(v,page)=>{const n=button(v);n.dataset.page=page;return n}
const metric=(a,b)=>stack(hint(a),node('strong',b))
const label={report:'Reported claim',denial:'Denial',forecast:'Forecast',opinion:'Opinion',uncertain:'Uncertain'}
const vendors={sportmonks:'Sportmonks',sportradar:'Sportradar',opencricket:'OpenCricket'}
export async function mount(root,send){
 const area=node('section','','providers43')
 root.replaceChildren(area)
 let busy=false,disposed=false,focus=''
 const connected=()=>area.isConnected&&!disposed
 function say(v){
   const message=area.querySelector('output')
   if(message){message.textContent=v;message.scrollIntoView({block:'nearest'})}
 }
 async function load(q){
  if(!connected()||busy)return
  busy=true;area.setAttribute('aria-busy','true')
  try{
   say(q.op==='status'?'Checking protected configuration…':'Checking permission and current limits…')
   const data=await send(q)
   if(connected())paint(data)
  }catch{
   if(connected()){
    const msg='Could not confirm this request. Review authorization, current limits and the latest receipt before retrying.'
    if(area.querySelector('output'))say(msg)
    else area.replaceChildren(card(h('Research providers'),p(msg),button('Refresh',refresh)))
   }
  }finally{
   delete q.current;delete q.secret;delete q.text
   busy=false;area.removeAttribute('aria-busy')
  }
 }
 const refresh=()=>load({op:'status'})
 function confirm(title,message,build,raising=false){
   if(busy||!connected()||area.querySelector('dialog'))return
   const box=node('dialog');box.setAttribute('aria-label',title)
   const form=node('form');form.method='dialog'
   const pw=secret();pw.required=true;pw.autocomplete='current-password';pw.maxLength=128
   const [agree,consent]=check(raising?'I explicitly authorize the increased local limit or alert threshold.':'I confirm this request.')
   agree.required=true
   const cancel=button('Cancel',close),ok=node('button','Confirm','primary');ok.type='submit'
   function close(){pw.value='';box.close();box.remove()}
   form.append(h(title),p(message),field('Current owner password',pw),consent,row(cancel,ok))
   form.onsubmit=ev=>{
     ev.preventDefault();ev.stopPropagation()
     if(!agree.checked||!pw.value||busy)return
     const query={...build(),current:pw.value,confirm:true}
     close()
     load(query)
   }
   box.oncancel=ev=>{ev.preventDefault();close()}
   box.append(form);area.append(box);box.showModal()
 }
 function limits(b){
   const cap=amount(b.cap),gem=amount(b.gemini),alert=amount(b.alert,1,100)
   const submit=button('Review changes',()=>{
     if(![cap,gem,alert].every(n=>n.reportValidity()))return
     const values=[+cap.value,+gem.value,+alert.value],prev=[b.cap,b.gemini,b.alert,b.ceiling]
     const raise=values.some((n,i)=>n>prev[i])
     confirm('Monthly spending controls','Set total API use to '+cash(values[0])+', Gemini to '+cash(values[1])+' and the alert to '+values[2]+'%. Changing a limit can resume previously approved services. Existing invoices and billing stay unchanged.',
       ()=>({op:'limits',cap:values[0],gemini:values[1],alert:values[2],prior:prev,raiseApproved:raise}),raise)
   })
   return fold('Change spending controls',grid(field('Total ceiling · INR',cap),field('Gemini · INR',gem),field('Alert · %',alert)),
     p('Applies to all services from now on. A lower ceiling may pause polling. A higher ceiling needs separate confirmation.'),submit)
 }
 function provider(d,tasks){
   const name=d.provider,isGem=name==='gemini',scope=[]
   const head=row(h(d.label),node('span',d.reason||'Enabled','pr43pill'))
   const info=hint([d.saved?'Protected key saved':'No saved key',d.usage.calls+' calls in 24h',cash(d.usage.used)+' counted this month',d.usage.next?'Retry after '+when(d.usage.next):''].filter(Boolean).join(' · '))
   const model=select(d.options.map(x=>[x,x]),d.model)
   const token=secret();token.placeholder=d.saved?'Leave blank to keep the saved key':'Paste API key'
   const monthly=amount(d.monthly||'',1),daily=amount(d.daily||'',1,1000000),per=amount(d.per||'',1)
   const base={provider:name,version:d.version}
   const config=stack(field('Model',model))
   if(isGem)config.append(p('Uses the verified Gemini project, assistant allowance and existing quota. News extraction and the assistant keep their original permissions.'),go('Gemini key and quota','NewsWeather'))
   else config.append(field('Provider key',token),grid(field('Monthly maximum · INR',monthly),field('Requests in 24h',daily),field('Upper estimate per call · paise',per)),
      p('Use a conservative maximum for a text request up to 5,000 bytes and 1,024 output tokens, with fees, exchange rates and taxes. 100 paise = ₹1. The full estimate counts even on failure. Check your own plan first.'))
   const options=row()
   for(const [t,v]of Object.entries(tasks)){const [x,l]=check(v,d.tasks.includes(t));scope.push([t,x]);options.append(l)}
   const save=button('Review provider',()=>{
      const selected=scope.filter(([,x])=>x.checked).map(([t])=>t)
      if(!selected.length){say('Choose a research task or disable the route.');return}
      if(!isGem&&![monthly,daily,per].every(n=>n.reportValidity()))return
      if(!isGem&&!d.saved&&!token.value.trim()){say('Enter the provider key.');return}
      focus=name
      const price=isGem?'Existing Gemini allowance and project quota apply.':cash(+monthly.value)+' a month, '+daily.value+' requests per 24h, '+cash(+per.value/100)+' reserved per request.'
      confirm('Approve '+d.label,'I have existing authorized access to '+model.value+' for '+selected.map(t=>tasks[t]).join(', ')+'. '+price+' Saving resets capability checks. This does not make a request or start billing.',()=>{
        const q={op:'save',...base,model:model.value,tasks:selected,authorized:true}
        if(!isGem)Object.assign(q,{monthly:+monthly.value,daily:+daily.value,per:+per.value,secret:token.value.trim()})
        token.value='';return q
      })
   },true)
   const actions=row(save)
   function disable(forget){
    focus=name
    confirm(forget?'Remove protected key':'Disable this route',forget?'Remove the local protected key for '+d.label+' and stop this research route. Usage records will remain.':'Only the claim review route is disabled. Existing services are unchanged.',
         ()=>({op:'disable',...base,forget}))
   }
   if(d.tasks.length)actions.append(button('Disable',()=>disable(false)))
   if(!isGem&&d.saved)actions.append(button('Remove key',()=>disable(true)))
   config.append(node('b','Authorized research tasks'),options,actions)
   const summary=stack()
   for(const [t,v]of Object.entries(tasks)){
     const r=d.benchmarks[t],allowed=d.tasks.includes(t)
     const status=!allowed?'Disabled':!r?'No test':r.code!=='ok'?r.code:
       r.hits+'/'+r.total+' · '+r.ms+' ms · '+(r.eligible?'Passed':'Expired or below threshold')
     const line=group('pr43between',stack(node('b',v),hint(status),...(r?[hint(when(r.at)+(r.unsafe==null?'':' · '+r.unsafe+' unsafe reports'))]:[])))
     if(allowed){
       const b=button('Test once',()=>{
         focus=name
         confirm('Run one capability check',v+' on the saved '+d.model+'. Sends one batch of synthetic examples to '+d.label+'. '+(isGem?'Uses the existing assistant allowance.':'Counts '+cash(d.per/100)+' against the current budget.'),
          ()=>({op:'bench',...base,task:t}))
       })
       b.disabled=!!d.reason;line.append(b)
     }
     summary.append(line)
   }
   const settings=fold('Key, model and task permissions',config)
   const section=fold(d.model,settings,summary)
   section.open=focus===name
   return card(head,info,section)
 }
 function triage(d){
    const area=node('textarea');area.rows=2;area.placeholder='The pitch is expected to be slow.';area.maxLength=300
    const pick=select(Object.entries(d.tasks),'pitch')
    const [hosted,opt]=check('Allow passing hosted models and one fallback request')
    const review=button('Review claim',()=>{
      if(!area.value.trim()){say('Enter one short permitted claim.');return}
      const list=d.providers.filter(x=>x.tasks.includes(pick.value)&&x.benchmarks[pick.value]?.eligible&&!x.reason)
      const approved=Object.fromEntries(list.map(v=>[v.provider,v.version]))
      const plans=list.map(v=>v.label+' · '+v.model+' · '+(v.provider==='gemini'?'existing allowance':cash(v.per/100))).join(', ')
      confirm('Classify one claim','I have permission to process this note. '+(hosted.checked&&list.length?
        'Only coded grammar and a cue can leave this machine. At most two requests in total. Approved options include '+plans+'.':'Local rules only. No provider requests.'),()=>{
          const q={op:'review',task:pick.value,permitted:true,text:area.value.trim(),hosted:hosted.checked,approved}
          area.value='';return q
        })
    },true)
    return fold('Review an authorized claim',p('Use one short English pitch, weather or fitness note without names, links or personal details. Classification describes the statement. You still need independent source verification.'),
      field('Task',pick),field('Permitted note',area),opt,p('Hosted mode uses the highest passing task score first, then lower measured latency. If both routes fail, local rules remain available.'),review)
 }
 function paint(d){
   const b=d.budget
   const msg=node('output',d.message||'')
   msg.setAttribute('role','status')
   const nodes=[card(group('pr43between',h('Research providers'),button('Refresh',refresh)),
     p('Claim review is separate from numerical forecasts. Settings here never publish a claim or change a production model.'),
     msg)]
   if(d.result){
     const r=d.result
     nodes.push(card(h('Review only · '+label[r.label]),p(d.tasks[r.task]+' · '+r.cue+' · '+r.provider),
       hint(r.trace.map(v=>v.provider+' · '+v.code).join(' → ')||'No external requests')))
   }
   nodes.push(card(row(h('Monthly API spend'),node('span',b.level,'pr43pill')),
      grid(metric('All estimates',cash(b.estimated)+' / '+cash(b.cap)),metric('Alert at '+b.alert+'%',cash(b.threshold)),
        metric('Gemini',cash(b.geminiUsed)+' / '+cash(b.gemini)),metric('Uncommitted',cash(b.remaining))),
      p(b.month+' · India time. Local estimates include authorized subscriptions and outstanding reservations. Confirm actual charges with each supplier.'),limits(b)))
   nodes.push(card(h('Research routing'),p('Each task uses ten fixed synthetic claims. Hosted checks expire after 30 days. Passing requires nine correct and zero false reports. This tests classification only.'),
      grid(...Object.entries(d.local).map(([t,v])=>metric('Local · '+d.tasks[t],v.hits+'/'+v.total+' · '+v.ms+' ms'))),triage(d)))
   nodes.push(grid(...d.providers.map(p=>provider(p,d.tasks))))
   const feeds=card(h('Cricket data'),p('The live pair and schedule feeds keep their separate permissions. A saved key alone does not establish access.'))
   for(const v of d.cricket)feeds.append(group('pr43between',node('b',vendors[v.name]||v.name),
     hint([v.key?'Key saved':'No key',v.live?'Live pair selected':'',v.schedule?'Schedule selected':'',v.name==='opencricket'?'Schedule only':''].filter(Boolean).join(' · '))))
   feeds.append(row(go('Keys and authorized feeds','Activation'),go('Live feed status','Major')))
   nodes.push(feeds,fold('Latest research requests · '+d.recent.length,...d.recent.map(r=>stack(node('b',r.provider+' · '+r.model+' · '+d.tasks[r.task]),
     hint([when(r.started),r.kind,r.status,r.ms==null?'':r.ms+' ms',cash(r.milli/1000),r.tin==null?'':'Tokens '+r.tin+' in / '+r.tout+' out'].filter(Boolean).join(' · '))))))
   area.replaceChildren(...nodes)
 }
 area.append(p('Checking protected provider settings…'))
 await refresh()
 return {dispose(){disposed=true;area.replaceChildren()}}
}
