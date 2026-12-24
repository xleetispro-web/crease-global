// Read snapshots only. No ranking, model promotion or resource change runs in this browser.
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const arr=v=>Array.isArray(v)?v:[]
const num=Number.isFinite
const txt=(s,f='—')=>s===undefined||s===null||s===''?f:Array.isArray(s)?s.map(x=>txt(x)).join(' · ')||f:
 typeof s==='object'?Object.entries(s).map(([k,v])=>k+' · '+txt(v)).join(' / ')||f:
 typeof s==='boolean'?(s?'Yes':'No'):String(s)
const e=(s,f)=>esc(txt(s,f))
const count=n=>num(n)?n.toLocaleString('en-GB'):'—'
const decimal=(n,d=6)=>num(n)?n.toFixed(d):'—'
const score=w=>num(w?.score)&&w.score>=0&&w.score<=100?w.score:null
const signed=(x,d=6)=>num(x)?(x>0?'+':'')+decimal(x,d):'—'
const ms=x=>num(x)&&x>=0?(x>0&&x<.001?'<0.001':x.toLocaleString('en-GB',{maximumFractionDigits:3})):'—'
function time(x){
 if(!num(x)||x<=0||x>8.64e12)return '—'
 return new Date(x*1000).toLocaleString('en-GB',{year:'numeric',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',timeZone:'Asia/Kolkata'})+' IST'
}
const icons={
 cup:'M6 3h12v6a6 6 0 0 1-12 0z M6 5H2v1q0 6 6 6m10-7h4v1q0 6-6 6M12 15v4m-5 2h10m-8-2h6',
 reset:'M21 12a9 9 0 1 1-3-6l3 3M21 3v6h-6',
 workers:'M9 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8zm-7 18v-2a7 5 0 0 1 14 0v2M16 3a4 4 0 0 1 0 8m2 3a5 5 0 0 1 4 5v2',
 advisor:'M12 2l2 8 8 2-8 2-2 8-2-8-8-2 8-2zM20 2v4m-2-2h4',
 jobs:'M4 3h16v18H4Zm4 5h8M8 12h8m-8 4h4',
 performance:'M2 13h5l3-10 4 18 3-8h5',
 controls:'M3 6h5m6 0h7M3 17h10m6 0h2M14 6a3 3 0 1 1-6 0 3 3 0 1 1 6 0zm5 11a3 3 0 1 1-6 0 3 3 0 1 1 6 0z',
 alert:'M10 4a2 2 0 0 1 4 0l8 14a2 2 0 0 1-2 3H4a2 2 0 0 1-2-3zm2 5v4m0 4v.2',
 chevron:'M6 9l6 6 6-6',
 lock:'M5 10h14v11H5ZM8 10V7a4 4 0 0 1 8 0v3m-4 4v3'
}
const icon=k=>'<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+icons[k]+'"/></svg>'
const p=s=>'<p class="a42note">'+e(s)+'</p>'
const head=(title,side='')=>'<div class="a42between"><h3>'+e(title)+'</h3>'+side+'</div>'
const pill=(s,style='')=>'<span class="a42pill '+style+'">'+e(s)+'</span>'
const card=(s,cls='')=>'<section class="a42card '+cls+'">'+s+'</section>'
const empty=s=>'<p class="a42empty">'+e(s)+'</p>'
const meter=(value,max=100)=>num(value)&&value>=0&&max>0?'<progress aria-hidden="true" max="'+max+'" value="'+Math.min(max,value)+'"></progress>':''
const pairs=rows=>'<dl class="a42pairs">'+rows.map(([k,v,f])=>'<div><dt>'+e(k)+'</dt><dd>'+e(v,f)+'</dd></div>').join('')+'</dl>'
const button=(k,v,label,style='',glyph='')=>'<button type="button" data-a42="'+k+'" data-value="'+esc(v)+'" class="'+style+'">'+(glyph?icon(glyph):'')+e(label)+'</button>'
const fold=(id,title,body)=>'<details data-fold="'+esc(id)+'"><summary>'+e(title)+'</summary>'+body+'</details>'
const table=(title,labels,rows)=>'<div class="a42scroll" tabindex="0" role="region" aria-label="'+esc(title)+'"><table><thead><tr>'+labels.map(v=>'<th scope="col">'+e(v)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map((v,i)=>i===0?'<th scope="row">'+e(v)+'</th>':'<td>'+e(v)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'
const levels=['','Developing','Specialist','Advanced','Elite','Champion']
const tabs={workers:'Workers',advisor:'AI Improvement Advisor',jobs:'Research memory',performance:'Engines & latency',controls:'Automation'}
const blankFilters=()=>({league:'',format:'',engine:'',days:''})
const languages=['en','hi','hinglish']
const labels={
 en:{details:'View details',approve:'Approve',run:'Run experiment',reject:'Reject',later:'Remind later',resolve:'Mark resolved',
     evidence:'Evidence',proposal:'Proposed improvement',benefit:'Expected benefit',risk:'Risk',confidence:'Confidence and uncertainty',cost:'Additional cost',resources:'Resources',owner:'Your involvement',status:'Execution status',result:'Measured result',pending:'No result recorded',empty:'No suggestions recorded yet.',queue:'A run request goes to the next eligible supervised cycle. Approval never authorizes purchases or changes a spending limit.'},
 hi:{details:'विवरण देखें',approve:'स्वीकृत करें',run:'प्रयोग चलाएँ',reject:'अस्वीकार करें',later:'बाद में याद दिलाएँ',resolve:'हल हुआ',
     evidence:'आधार',proposal:'सुझाया गया सुधार',benefit:'संभावित लाभ',risk:'जोखिम',confidence:'भरोसा और अनिश्चितता',cost:'अतिरिक्त खर्च',resources:'संसाधन',owner:'आपकी भूमिका',status:'स्थिति',result:'मापा गया परिणाम',pending:'अभी परिणाम दर्ज नहीं है',empty:'अभी कोई सुझाव दर्ज नहीं है।',queue:'प्रयोग अगले पात्र पर्यवेक्षित चक्र में चलेगा। स्वीकृति से खरीद या खर्च की सीमा में बदलाव नहीं होता।'},
 hinglish:{details:'Details dekhein',approve:'Approve karein',run:'Experiment chalayein',reject:'Reject karein',later:'Baad mein yaad dilayein',resolve:'Hal ho gaya',
     evidence:'Saboot',proposal:'Kya badlein',benefit:'Mumkin fayda',risk:'Risk',confidence:'Bharosa aur uncertainty',cost:'Extra kharcha',resources:'Zaroori resources',owner:'Aapka kaam',status:'Abhi ki sthiti',result:'Maapa gaya nateeja',pending:'Abhi koi nateeja darj nahi hai',empty:'Abhi koi suggestion darj nahi hai.',queue:'Experiment agli eligible supervised cycle mein queue hoga. Approval se koi kharid ya budget change nahi hoga.'}
}
const settings={
 optimization:['Autonomous optimization','Coordinate optional experiments through the Master Supervisor.'],
 rewards:['Automatic worker rewards','Evaluate eligible scores and promotion requirements at each scheduled review.'],
 research:['Automatic research','Schedule permitted experiments when useful new evidence arrives.'],
 training:['Automatic training','Allow supervised training when the evidence and compute checks pass.'],
 suggestions:['Automatic suggestions','Prepare improvement advice from new measurements.'],
 adaptive:['Adaptive resource allocation','Allow temporary research queue priority within the credit limits.'],
 deployment:['Automatic verified model deployment','Only signed, eligible approvals can proceed through deployment checks.']
}
function select(key,label,items,value,all){
 const options=(all?[['',all]]:[]).concat(items)
 return '<label>'+e(label)+'<select data-select42="'+key+'">'+options.map(([v,t])=>'<option value="'+esc(v)+'"'+(String(value??'')===String(v)?' selected':'')+'>'+e(t)+'</option>').join('')+'</select></label>'
}
function names(x){return Array.isArray(x)?x:typeof x==='string'?[x]:[]}
function hasEngine(x,key){return names(x).some(v=>String(v).toLowerCase()===key.toLowerCase())}
export function filterArena(data,f={},now=Date.now()/1000){
 const active=!!(f.league||f.format||f.days)
 const engines=new Set([...arr(data.engines).slice(0,6).map(v=>v.name),...arr(data.workers).flatMap(w=>names(w.engines))])
 const jobs=arr(data.jobs).filter(j=>(!f.league||f.league===j.league)&&(!f.format||f.format===j.format)&&
  (!f.engine||hasEngine(j.engine,f.engine)||j.engine==='All six'&&engines.has(f.engine))&&(!f.days||num(j.at)&&j.at<=now&&j.at>=now-Number(f.days)*86400))
 const ids=new Set(jobs.flatMap(j=>arr(j.workers)).map(String))
 const workers=arr(data.workers).filter(w=>active?ids.has(String(w.i)):!f.engine||hasEngine(w.engines,f.engine)||ids.has(String(w.i)))
 return {jobs,workers}
}
function filters(data,f){
 const options=values=>[...new Set(values.filter(v=>typeof v==='string'&&v.trim()))].sort((a,b)=>a.localeCompare(b)).map(k=>[k,k])
 const jobs=arr(data.jobs)
 const field=k=>options([...jobs.map(j=>j[k]),f[k]])
 const engines=options([...jobs.flatMap(j=>names(j.engine)),...arr(data.engines).map(v=>v.name),...arr(data.workers).flatMap(w=>names(w.engines)),f.engine])
 return '<div class="a42filters">'+select('league','League',field('league'),f.league,'All leagues')+
    select('format','Format',field('format'),f.format,'All formats')+
    select('engine','Engine',engines,f.engine,'All engines')+
    select('days','Assignment date',[['1','Last 24 hours'],['3','Last 72 hours'],['7','Last 7 days'],['30','Last 30 days'],['90','Last 90 days']],f.days,'All dates')+
    button('clear',0,'Clear filters','a42plain')+'</div>'
}
const byId=data=>new Map(arr(data.workers).map(w=>[String(w.i),txt(w.label,'Worker '+w.i)]))
const people=(dict,ids)=>arr(ids).map(i=>dict.get(String(i))||'Worker '+i).join(' · ')
function activity(jobs,dict){
 if(!jobs.length)return empty('No recorded assignments for this selection.')
 return jobs.map(j=>'<details class="a42job" data-fold="job-'+esc(j.id)+'"><summary><span><b>'+e(j.objective,'Assignment '+j.id)+'</b><small>'+e([time(j.at),j.league,j.format,txt(j.engine,'')].filter(Boolean).join(' · '))+'</small></span>'+pill(j.state||'Status pending')+icon('chevron')+'</summary>'+
   pairs([['Assignment ID',j.id],['Assigned workers',people(dict,j.workers)],['Supporting evidence',j.evidence],['Required data',j.dataset],['Experiment and validation',j.method],['Expected benefit',j.benefit],['Resource request',j.resources],['Actual result',j.result,'No result recorded'],['Recommended action',j.action]])+'</details>').join('')
}
function achievement(h,dict){
 if(!h||typeof h!=='object')return p(h)
 const result=h.promoted?'Promotion':h.demoted?'Demotion':h.eligible?'Eligible review':'Review'
 return '<h4>'+e(result)+' · '+time(h.at)+'</h4>'+p(h.reason)+
  pairs([['Task',h.task],['Score',decimal(h.score,2)],['Level',levels[h.level]],['Points earned',count(h.points)],
   ['Cohort',people(dict,h.workers)],['Verified matches',count(h.matches)],['Observations',count(h.n)],['Strategy',h.strategy],
   ['Baseline',h.baseline],['Score components',h.parts],['Errors',h.errors],['Stability check passed',h.stable],
   ['Wins / losses',count(h.wins)+' / '+count(h.losses)],['Paired win interval · 95%',h.paired_win_ci95],
   ['Improvement p-value',h.p],['Adjusted threshold',h.alpha],['Priority credits',h.allocation],['Verified at',time(h.verified)]])
}
function profile(w,dict,data,rank,level){
 const prior=score({score:w.previous})
 const trend=score(w)!=null&&prior!=null?signed(w.score-prior,2)+' points':w.trend
 const [n,delta,width]=arr(w.effect)
 const measured=n>0&&num(delta)
 const effect=measured?signed(delta,9)+(num(width)?' ± '+decimal(width,9):'')+' · '+count(n)+' positions':'No isolated comparison'
 const jobs=arr(data.jobs).filter(j=>!j.slice&&arr(j.workers).map(String).includes(String(w.i))).sort((a,b)=>(b.at||0)-(a.at||0))
 const reward=arr(data.reviews).find(r=>/reward|72/i.test(r.label))
 const facts=pairs([['Worker ID',w.i],['Responsibility',w.modules],['Current objective',w.objective],['Research assignment',w.assignment,'No current assignment'],['Assigned engines',w.engines,'No assignments recorded'],['Collaborators',people(dict,w.partners),'None recorded']])
 const quality=pairs([['Global rank',rank,'Insufficient evidence'],['Reward points',count(w.points)],['Promotion level',level],['Latest assessment',time(w.last)],['Previous score',prior==null?'Insufficient evidence':decimal(prior,2)],['Performance trend',trend,'No comparable scores'],['Successfully evaluated experiments',w.successes],['Failed or held experiments',w.failures],['Latest promotion',time(w.promoted)],['Next reward review',time(w.next_review||reward?.next)]])
 const training=pairs([['Last cycle input',count(w.new)],['Observed',count(w.received)],['Processed',count(w.processed)+' '+txt(w.units,'records')],['Nonzero fit cells',count(w.training)],['Training fields',w.fields,'No active fields reported'],['Historical Brier change',effect],['Latest successful run',time(w.last_ok)],['Next check',time(w.due)],['Queue / retries',count(w.pending)+' / '+count(w.retries)],['Latest acknowledgement',time(w.ack)],['Rejected',count(w.rejected)],['Missing evidence',w.missing,'None reported'],['Last error',w.error,'None reported']])
 const assign=num(w.allocation)?count(w.allocation)+' of 3 credits per cycle':'No allocation reported'
 return '<div class="a42profile"><h4>Permanent mission</h4>'+p(w.mission||'Mission unavailable.')+facts+
  '<h4>Reward assessment</h4>'+p(w.reason||'Independent assessment is pending.')+quality+
  pairs([['Promotion requirements',w.requirement,'Awaiting the next independent assessment'],['Research queue priority',assign],['Priority boost expires',time(w.expires)]])+
  '<h4>Measured contribution</h4>'+training+
  p('Fit cells show feature use. '+(measured?'Negative Brier change favours the added feature group. The ± figure, when present, is an approximate 95% half-width by day. Overlapping groups cannot be added.':'The model impact remains unmeasured.'))+
  fold('history-'+w.i,'Achievements, setbacks and promotions',arr(w.history).length?w.history.map(h=>achievement(h,dict)).join(''):empty('No changes recorded yet.'))+
  (jobs.length?fold('linked-'+w.i,'Recent assignments · '+Math.min(8,jobs.length)+' of '+jobs.length,activity(jobs.slice(0,8),dict)):'')+'</div>'
}
function leaderboard(data,f){
 const dict=byId(data),all=arr(data.workers)
 const scoped=filterArena(data,f)
 const rows=scoped.workers.slice().sort((a,b)=>(score(b)??-1)-(score(a)??-1)||a.i-b.i)
 const scored=all.filter(w=>score(w)!=null)
 const rule=fold('rules','How scoring and promotion work',
  p('Verified accuracy gains count for 50%, calibration 20%, speed 15%, useful research 10% and reliability 5%. Cost savings receive zero weight.')+
  p('Developing below 60 · Specialist 60–79 · Advanced 80–89 · Elite 90–94 · Champion 95–100.')+
  p('Promotion requires repeated independent evidence, stability and cooldown checks. Missing evidence earns no rank. Priority credits only affect research scheduling. Production model weights have separate validation gates.'))
 const header=head('Worker leaderboard',pill(rows.length+' of '+all.length+' workers'))+
   p('Filter by assignment and engine. Scores, promotions and worker profiles remain global. Open any worker to see its evidence.')+filters(data,f)+rule
 if(!rows.length)return card(header+empty('No workers linked to these assignments. Try another filter.'))
 const message=!scored.length?'<div class="a42notice">'+icon('cup')+'<span><b>Insufficient evidence for a ranking</b> · Workers are listed by permanent ID until independent evaluations are available.</span></div>':''
 const columns='<div class="a42line a42columns"><span>Rank</span><span>Worker</span><span>Status</span><span>Level</span><span>Score / 100</span><span>Points</span><span></span></div>'
 const render=w=>{
   const n=score(w),rank=n==null?null:1+scored.filter(v=>v.score>n).length
   const level=levels[w.level]?'L'+w.level+' · '+levels[w.level]:'Pending'
   const tone=w.error?'a42bad':n==null?'':'a42good'
   return '<details class="a42worker" data-fold="worker-'+esc(w.i)+'"><summary class="a42line">'+
     '<span class="a42rank" aria-label="'+(rank?'Rank '+rank:'Unranked')+'">'+(rank===1?icon('cup'):'')+(rank||'—')+'</span>'+
     '<span class="a42name"><b>'+e(w.label,'Worker '+w.i)+'</b><small>'+e(w.assignment||w.objective,'Awaiting assignment')+'</small></span>'+
     pill(w.status||'Awaiting status',tone)+
     '<span class="a42level">'+e(level)+'</span>'+
     '<span class="a42score">'+(n==null?'<small>Insufficient evidence</small>':'<b>'+decimal(n,2)+'</b>'+meter(n))+'</span>'+
     '<span class="a42points">'+count(w.points)+'<small> pts</small></span>'+icon('chevron')+'</summary>'+
     profile(w,dict,data,rank,level)+'</details>'
 }
 return card(header+message+columns+rows.map(render).join(''))
}
const suggestionActions=['approve','run','reject','later','resolve']
function available(s,k){return suggestionActions.includes(k)&&arr(s?.availableActions).includes(k)}
function advisor(data,lang){
 const l=labels[lang],suggestions=arr(data.suggestions)
 const choice=select('lang','Language',[['en','English'],['hi','हिन्दी'],['hinglish','Hinglish']],lang)
 const intro=card(head('AI Improvement Advisor',choice)+p(l.queue))
 return intro+'<div lang="'+(lang==='hi'?'hi':lang==='hinglish'?'hi-Latn':'en')+'" class="a42list">'+(suggestions.map((s,i)=>{
   const job=s.job==null?null:arr(data.jobs).find(j=>j.id===s.job)
   const actions=suggestionActions.filter(k=>available(s,k)).map(k=>
    '<button type="button" data-a42="suggest" data-index="'+i+'" data-value="'+k+'" class="'+(k==='run'?'primary':'')+'">'+e(l[k])+'</button>').join('')
   const cost=num(s.cost)?'₹'+count(s.cost):s.cost
   const summary='<div class="a42between">'+pill(s.status||'—')+'<small>'+time(s.at)+'</small></div>'+
     '<h3>'+e(s.problem)+'</h3>'+p(s.proposal)
   return card(summary+fold('advice-'+s.id,l.details,
    pairs([[l.evidence,s.evidence],[l.proposal,s.proposal],[l.benefit,s.benefit],[l.confidence,s.confidence],[l.risk,s.risk],[l.cost,cost],[l.resources,s.resources],[l.owner,s.owner],[l.status,s.status],[l.result,s.result||job?.result,l.pending]])+
    (job?activity([job],byId(data)):'')+(actions?'<div class="a42actions">'+actions+'</div>':'')),'a42advice')
 }).join('')||empty(l.empty))+'</div>'
}
function reviews(data){
 const rows=arr(data.reviews)
 return card(head('Review schedule')+p('Last recorded review and next scheduled time, independent of this page.')+(rows.length?
  rows.map(r=>'<div class="a42review"><span><b>'+e(r.label)+'</b><small>'+e(r.summary,'Awaiting first review')+'</small></span>'+
   '<span><small>Last review</small>'+time(r.last)+'</span><span><small>Next review</small>'+time(r.next)+'</span></div>').join(''):
  empty('No review schedule returned.')))
}
function research(data,state){
 const rows=filterArena(data,state.filters).jobs.slice().sort((a,b)=>(b.at||0)-(a.at||0))
 const pages=Math.max(1,Math.ceil(rows.length/8)),page=Math.min(state.page,pages)
 const bar=pages>1?'<div class="a42actions a42pagination">'+(page>1?button('page',page-1,'Previous'):'')+
   '<small>Page '+page+' of '+pages+'</small>'+(page<pages?button('page',page+1,'Next'):'')+'</div>':''
 const slices=rows.filter(j=>j.slice).length,total=rows.length-slices
 return card(head('Research memory',pill(count(total)+(total===1?' assignment':' assignments')+' · '+count(slices)+(slices===1?' league slice':' league slices')))+
  p('League slices describe subsets of a shared study. The engine on each slice had the lowest observed Brier score there. Open a row for its evidence and decision.')+filters(data,state.filters)+
  activity(rows.slice((page-1)*8,page*8),byId(data))+bar)+reviews(data)
}
function measurements(data){
 const engineRows=arr(data.engines).map(v=>[v.name,count(v.n),decimal(v.previous,8),decimal(v.brier,8),
  num(v.previous)&&num(v.brier)?signed(v.brier-v.previous,8):'—',decimal(v.loss)])
 const timings=arr(data.latency)
 const timeRows=timings.map(v=>[v.stage,v.scope,count(v.n),...['p50','p95','p99'].map(k=>v.n>0?ms(v[k]):'—')])
 const summary=stage=>{
  const x=timings.find(v=>v.stage===stage)
  return metric(stage,x?.n>0&&num(x.p50)?ms(x.p50)+' ms':'—',x?.n>0?'Median · '+count(x.n)+' samples':'No measured samples')
 }
 return card(head('Historical engine evaluation')+
   p('Lower Brier score and log loss are better. A negative change favours the candidate. Compare identical test samples only.')+
   (engineRows.length?table('Engine evaluations',['Engine','Samples','Prior Brier','Latest Brier','Change','Log loss'],engineRows):empty('No historical evaluation reported.'))+
   p('Research results alone do not change production weights. Independent live progress is shown separately.'))+
  card(head('Prediction latency',pill('Milliseconds'))+
   '<div class="a42stats">'+['Provider feed delay','Internal inference','Customer delivery','End to end'].map(summary).join('')+'</div>'+
   p('The 100–200 ms target is for internal generation. Browser times include the return trip of an optional post-render acknowledgement. End to end requires a reliable delivery clock. Percentiles across stages cannot be added.')+
   (timeRows.length?table('Stage latency in milliseconds',['Stage','Scope','Samples','Median','p95','p99'],timeRows):empty('Waiting for timing samples.'))+
   p('These timing windows are local to this process. A dash means a measurement is unavailable.'))
}
const metric=(label,value,note,progress='')=>'<div class="a42metric"><small>'+e(label)+'</small><strong>'+e(value)+'</strong>'+progress+'<small>'+e(note)+'</small></div>'
const status=(ctrl,key)=>typeof ctrl[key]==='boolean'?(ctrl[key]?'On':'Off'):'Unknown'
function controls(data){
 const c=data.controls||{}
 const mode=c.emergency?'Emergency stop active':c.paused?'Discretionary research paused':c.optimization?'Optimization enabled':'Optimization '+status(c,'optimization').toLowerCase()
 const active=c.paused||c.emergency||!c.optimization
 const toggles=Object.entries(settings).map(([k,[title,explain]])=>{
  const checked=c[k]===true
  return '<div class="a42control"><div><b>'+e(title)+'</b><small>'+e(explain)+'</small></div>'+
    '<button type="button" role="switch" data-a42="control" data-value="'+k+'" aria-label="'+e(title)+'" aria-checked="'+checked+'"'+(typeof c[k]!=='boolean'?' disabled':'')+'><span></span>'+status(c,k)+'</button></div>'
 }).join('')
 return card(head('Owner automation controls',pill(mode,active?'a42warn':'a42good'))+
  p('Switches show saved preferences. Pauses, evidence requirements and resource limits still apply. Changes require password confirmation.')+toggles)+
  card(head('Research and recovery')+p('Pausing optional work preserves essential customer services. Restoring allocations removes temporary queue priority. A rollback request is subject to the Training Manager’s recovery checks.')+
  '<div class="a42actions">'+(typeof c.paused==='boolean'?button('control','paused',c.paused?'Resume discretionary research':'Pause discretionary research'):'')+
   button('control','reset','Restore standard allocations')+
   button('control','rollback','Request model rollback')+
   (typeof c.emergency==='boolean'?button('control','emergency',c.emergency?'Clear emergency stop':'Emergency optimization stop','a42danger'):'')+'</div>')+reviews(data)
}
function hero(data,when){
 const all=arr(data.workers),n=all.filter(w=>score(w)!=null).length
 const supervisor=data.master||{},live=num(data.verified)&&data.verified>=0&&data.target>0
 const state=supervisor.stale?'Heartbeat overdue':supervisor.stage||'Awaiting heartbeat'
 const jobs=arr(data.jobs)
 const alerts=arr(data.alerts)
 const top='<div class="a42hero"><div class="a42between"><div><div class="a42brand">'+icon('cup')+' CREASE META INTELLIGENCE</div><h2>AI Performance Arena</h2>'+
  '<p>Autonomous Cricket Intelligence &amp; Performance Optimization System</p></div>'+
  '<div class="a42supervisor"><small>Master Supervisor</small><b>'+e(state)+'</b><small>Last heartbeat · '+time(supervisor.at)+'</small></div></div></div>'
 const blocks=metric('Workers with history',all.filter(w=>w.processed>0).length+' / '+all.length,supervisor.received?'Laptop report · '+time(supervisor.received):'No credit for idle checks')+metric('Independent scores',n+' / '+all.length,n?'With evidence':'Insufficient evidence',meter(n,all.length))+
   metric('Independent live matches',live?count(data.verified)+' / '+count(data.target):'—',live?'Verified progress':'No verified count',live?meter(data.verified,data.target):'')+
   metric('Research assignments',count(jobs.filter(j=>!j.slice).length),'In this snapshot')+
   metric('Advisor suggestions',count(arr(data.suggestions).length),'In this snapshot')
 const info='<div class="a42between a42toolbar"><span>All workers · Loaded '+time(when)+'</span>'+button('refresh',0,'Refresh','a42plain','reset')+'</div>'
 return top+'<div class="a42stats">'+blocks+'</div>'+info+
  (alerts.length?'<div class="a42notice a42alert" role="status">'+icon('alert')+'<div>'+alerts.map(v=>'<p>'+e(v)+'</p>').join('')+'</div></div>':'')
}
export function renderArena(data,options={}){
 const state={tab:'workers',filters:blankFilters(),lang:'en',page:1,...options}
 const content=state.tab==='advisor'?advisor(data,state.lang):state.tab==='jobs'?research(data,state):
  state.tab==='performance'?measurements(data):state.tab==='controls'?controls(data):leaderboard(data,state.filters)
 return hero(data,state.at)+'<div class="a42tabs" role="group" aria-label="Arena views">'+Object.entries(tabs).map(([id,label])=>
   '<button type="button" data-a42="view" aria-pressed="'+(id===state.tab)+'" data-value="'+id+'">'+icon(id)+e(label)+'</button>').join('')+
  '</div><output class="a42message" role="status">'+(state.message?e(state.message):'')+'</output><div class="a42body">'+content+'</div>'
}
// Only fixed operation names and the server's current actionable suggestions can be submitted.
export function changeRequest(data,kind,key,index,lang='en'){
 if(!languages.includes(lang))return null
 if(kind==='suggest'){
   const s=arr(data.suggestions)[index]
   if(!s||s.id==null||!available(s,key))return null
   const l=labels[lang]
   return {title:l[key],detail:txt(s.problem)+' · '+txt(s.proposal)+(key==='run'||key==='approve'?' '+l.queue:''),
     query:{op:'suggest',action:key,id:s.id,lang}}
 }
 if(kind!=='control')return null
 const c=data.controls||{}
 const special={
  paused:['Discretionary research pause','This changes optional research scheduling. Essential match services remain separate.'],
  emergency:['Emergency optimization stop','This changes the emergency hold on discretionary optimization.'],
  reset:['Restore standard allocations','Clear all temporary research priority boosts.'],
  rollback:['Request model rollback','Queue a recovery request for the Training Manager if an eligible previous version is available.']
 }
 const fixed=key==='reset'||key==='rollback'
 if(!(Object.hasOwn(settings,key)||Object.hasOwn(special,key))||!fixed&&typeof c[key]!=='boolean')return null
 const [title,detail]=settings[key]||special[key]
 const value=fixed||!c[key]
 return {title:fixed?title:title+' · turn '+(value?'on':'off'),detail,query:{op:'control',name:key,value,lang}}
}
export async function mount(root,send){
 const container=document.createElement('section')
 container.className='arena42'
 container.setAttribute('aria-label','AI Performance Arena')
 root.replaceChildren(container)
 const state={tab:'workers',filters:blankFilters(),lang:'en',page:1,at:null,message:''}
 let data,busy=false,disposed=false,timer
 const connected=()=>!disposed&&container.isConnected
 const end=()=>{disposed=true;clearTimeout(timer);data=null;container.querySelector('dialog')?.remove()}
 const notice=message=>{const el=container.querySelector('output');if(el)el.textContent=message}
 function paint(preserve=true){
   const open=preserve?[...container.querySelectorAll('details[open]')].map(el=>el.dataset.fold):[]
   const current=document.activeElement
   const focus=current&&container.contains(current)?current.dataset:null
   container.innerHTML=renderArena(data,state)
   for(const el of container.querySelectorAll('details[data-fold]'))if(open.includes(el.dataset.fold))el.open=true
   if(focus){
    const item=[...container.querySelectorAll('button,select')].find(el=>focus.select42?
     el.dataset.select42===focus.select42:focus.a42&&el.dataset.a42===focus.a42&&el.dataset.value===focus.value&&el.dataset.index===focus.index)
    item?.focus({preventScroll:true})
   }
 }
 function schedule(){
   clearTimeout(timer)
   if(!connected())return
   timer=setTimeout(()=>{
    if(!connected()){end();return}
    if(document.hidden||busy||container.querySelector('dialog,select:focus,summary:focus')){schedule();return}
    refresh()
   },90000)
 }
 async function refresh(change,lang=state.lang){
  if(busy||!connected())return
  clearTimeout(timer)
  busy=true
  container.setAttribute('aria-busy','true')
  notice(change?'Sending request…':'Updating measurements…')
  try{
    const next=await send(change||{op:'status',lang})
    if(!connected())return
    if(!next||!Array.isArray(next.workers)||!next.controls)throw Error()
    data=next;state.lang=lang;state.at=Date.now()/1000
    state.message=change?txt(next.message,'Saved state returned. Check the current status below.'):''
    paint()
  }catch{
    if(!connected())return
    data=null
    container.innerHTML=card(head('AI Performance Arena')+p(change?'The change could not be confirmed. Refresh before trying again.':'Measurements are unavailable. Check your session and retry.')+button('refresh',0,'Refresh'))
  }finally{
    if(change)change.current=''
    busy=false;container.removeAttribute('aria-busy')
    schedule()
  }
 }
 function confirmChange(request){
  if(!request||container.querySelector('dialog'))return
  const dialog=document.createElement('dialog')
  dialog.setAttribute('aria-label',request.title)
  dialog.innerHTML='<form method="dialog" class="a42confirm"><h3>'+icon('lock')+e(request.title)+'</h3>'+p(request.detail)+
   '<label>Current owner password<input type="password" maxlength="128" required name="current" autocomplete="current-password"></label>'+
   '<label class="a42check"><input type="checkbox" required name="confirmed"> I confirm this action.</label>'+
   '<div class="a42actions"><button type="button" data-cancel42>Cancel</button><button type="submit" class="primary">Confirm</button></div></form>'
  container.append(dialog)
  const form=dialog.querySelector('form')
  const close=()=>{form.reset();dialog.close();dialog.remove();schedule()}
  dialog.querySelector('button[data-cancel42]').onclick=close
  dialog.oncancel=ev=>{ev.preventDefault();close()}
  form.onsubmit=ev=>{
    ev.preventDefault();ev.stopPropagation()
    if(!form.reportValidity()||busy)return
    const change={...request.query,current:form.elements.current.value,confirm:true}
    close()
    refresh(change)
  }
  dialog.showModal()
 }
 container.addEventListener('click',event=>{
   const b=event.target.closest('button[data-a42]')
   if(!b||b.disabled||!container.contains(b))return
   event.stopPropagation()
   if(busy||disposed)return
   const {a42:k,value:v,index}=b.dataset
   if(k==='refresh')return refresh()
   if(!data)return
   state.message=''
   if(k==='view'&&Object.hasOwn(tabs,v)){state.tab=v;paint(false)}
   if(k==='page'){state.page=Number(v);paint(false)}
   if(k==='clear'){state.filters=blankFilters();state.page=1;paint(false)}
   if(k==='control'||k==='suggest')confirmChange(changeRequest(data,k,v,Number(index),state.lang))
 })
 container.addEventListener('change',event=>{
   const {select42:k}=event.target.dataset
   if(!k||!data||busy||disposed)return
   const value=event.target.value
   if(k==='lang'&&languages.includes(value))return refresh(null,value)
   if(!Object.hasOwn(state.filters,k))return
   state.filters[k]=value;state.page=1;paint(false)
 })
 container.innerHTML=card(head('AI Performance Arena')+'<p class="a42note" role="status">Loading worker evidence, research and latency…</p>')
 await refresh()
 return {dispose:end}
}
