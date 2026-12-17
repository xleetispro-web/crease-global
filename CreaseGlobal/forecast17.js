// Shared rendering for issued single-source research and explicitly marked reconstructions.
const num=(n,d=1)=>Number.isFinite(n)?n.toFixed(d):'—'
const pct=(n,d=1)=>Number.isFinite(n)?num(100*n,d)+'%':'—'
const clock=n=>Number.isFinite(n)?new Date(n*1000).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})+' IST':'—'
const list=x=>Array.isArray(x)?x:[]
const labels={ball:'Next delivery',current:'This over · remaining',current_total:'This over · total',next:'Next complete over',innings:'Final innings',chase:'Reach target'}
const span=k=>labels[k]||'Next '+k+' overs'
const tabs=[['ball','Ball'],['current','This over'],['next','Next over'],['five','Next 5 overs'],['windows','Rolling windows'],['check','Checkpoints'],['innings','Innings'],['engines','Engines']]
const range=v=>Number.isFinite(v?.low)&&Number.isFinite(v?.high)?num(v.low,0)+'–'+num(v.high,0):'Range withheld'
const held=(ui,msg)=>'<div class="held17">'+ui.esc(msg)+'</div>'
function nav(){
 return '<div class="jump17">'+tabs.map(([k,t])=>'<button type="button" data-jump17="'+k+'">'+t+'</button>').join('')+'</div>'
}
export function wire(root){
 root.addEventListener('click',e=>{
  const k=e.target.closest('button[data-jump17]')?.dataset.jump17
  if(k&&tabs.some(([id])=>id===k)){
   const dest=root.querySelector('#fc17-'+k)
   if(dest?.tagName==='DETAILS')dest.open=true
   dest?.scrollIntoView({block:'start'})
  }
 })
}
function unavailable(ui,msg){
 return '<section class="review17">'+ui.title('Forecasts',ui.chip('Not reviewed'))+ui.note(msg)+
 '<div class="cards17">'+['Next delivery','This over · remaining & total','Next complete over','Next 2 / 3 / 5 overs','Next 6 / 10 / 12 / 15 overs','Checkpoints · 6 / 10 / 12 / 15 / final','Innings total','Match & chase'].map(k=>'<div class="box17"><b>'+ui.esc(k)+'</b>'+held(ui,msg)+'</div>').join('')+'</div></section>'
}
export function matchReview(ui,d,f,r){
 const now=Date.now()/1000, fresh=x=>Number.isFinite(x)&&now-x>=-2&&now-x<90
 if(f.status!=='Live'){
  const msg=f.status==='Completed'?'Match ended. No new predictions.':'Waiting for the first eligible delivery.'
  return (ui.admin?'':sense35(ui,f,null))+'<details class="future17" data-fold="forecast"><summary>Forecasts · '+ui.esc(msg)+'</summary>'+
  unavailable(ui,f.status==='Completed'?'This is a result. Only original publications can be scored.':'No confirmed live innings for this fixture.')+'</details>'
 }
 const doc=r.forecast?.review
 const why=d.status!=='Connected'?d.last_error||d.status:!d.enabled?'Feed paused':
  list(f.diagnostics).join(' · ')||(!fresh(f.received)||!fresh(f.stamp)?'Stale fixture or delivery update.':
  !f.eligible||!f.consistent?'Incomplete or unsupported regulation state.':
  !fresh(r.issued)||!(now<r.expires)||r.independent!==false||r.credit!==0||!r.forecast?.checked||!doc||!(now<doc.expires)?
   r.reason||'Waiting for a checked publication.':doc.state?.id!==f.situation?.state?.id||doc.state?.fixture!==f.id?
   'Current state has changed. Waiting for recomputation.':'')
 if(why||doc?.review_status==='BLOCKED')return unavailable(ui,why||'Reviewer blocked this forecast.')
 return (ui.admin?'':sense35(ui,f,doc))+render(ui,doc)
}
function validation30({note,stat,table,esc},d){
 const v=d.results30
 if(!v?.n)return ''
 const rows=['next','2','3','5','innings'].flatMap(k=>{
  const r=v.errors?.[k]
  if(!r||!d.rows?.[k])return []
  return [[k==='next'?'Next over':k==='innings'?'Innings':'Next '+k+' overs',num(r[0],2),pct(r[2]),r[1]]]
 })
 const top=d.rows?.ball?stat('Top run category correct',pct(v.hit))+stat('Calibration gap',num(100*v.ece,2)+' pp'):''
 if(!top&&!rows.length)return ''
 const sample=v.group.replace('/male',' · Men').replace('/female',' · Women')
 return '<article class="box17" data-panel="validation30"><h3>Historical results · '+esc(sample)+'</h3>'+top+
  (rows.length?stat('Within 5 runs · '+rows[0][0].toLowerCase(),rows[0][2]):'')+
  '<details data-fold="checks30"><summary>How close were the forecasts?</summary>'+
  note('2026 replay through '+v.through+'. Four fixed points per innings when available. '+v.n+' next-attempt estimates. The top category is the single most likely team-run total. Calibration compares expected and observed success across probability bands.')+
  (rows.length?table(['Window','Mean miss · runs','Within 5 runs','Forecasts'],rows):'')+
  note('Displayed estimates only. Separate from the six-engine research comparison. Independent live accuracy is pending.')+'</details></article>'
}
function conditionPanel29({note,stat,table},g){
 if(!g?.estimates||g.weight!==0)return ''
 const [n,r,w]=g.prior,h=g.support
 return note('Ground pehle · '+n+' purani attempts mein '+num(r/n,2)+' runs per attempt, '+w+' team wickets. '+(g.tag?'Is format ki average scoring se comparison · '+g.tag+'.':'Sample chhota hai.')+' Aaj ki strip aur weather ka numerical effect verify hona baaki hai.')+
  '<details data-fold="condition29"><summary>Conditions → players → matchup</summary>'+
  note('Earlier dates only. Similar scoring grounds · batter '+h[0]+' attempts, bowler '+h[1]+'. Direct pair across grounds · '+h[4]+'. '+(!h[2]||!h[3]?'One or both roles lack verified prior data. No direct advantage inferred.':''))+
  table(['Cumulative research inputs','Wicket risk'],g.labels.map((v,i)=>[v,pct(g.estimates[i],3)]))+
  stat('Selected on calibration data',g.labels[g.selected]+' · '+pct(g.tuned,3))+
  note('These are separate research comparisons. No change to the main prediction.')+'</details>'
}
function research29(ui,z){
 if(!z?.probabilities||z.weight!==0||z.independent!==false)return ''
 const {esc,stat,note,table,chip}=ui
 const above=z.probabilities.filter(x=>x>=z.reference).length,majority=Math.max(above,6-above)
 const m=z.evaluation,span=z.observed_interval,over=z.over
 const align=majority+'/6 '+(above>=3?'at or above':'below')+' phase rate'
 const pair=z.matchup,role=list(z.form).flatMap((xs,i)=>list(xs).map(([n,r,b,w])=>[i?'Bowler':'Batter',n,b,r,w]))
 return '<article class="box17" data-panel="six29"><div class="row"><h3>Sixth Sense AI</h3>'+chip('Research only · 0% live weight')+'</div>'+
  conditionPanel29(ui,z.surface)+note(z.reasons.join(' '))+stat('Six-engine wicket estimate',pct(z.blend,2))+stat('Direction agreement',pct(majority/6,0)+' · '+align)+
  stat('Spread · highest minus lowest',num(100*z.spread,2)+' pp')+
  note('Agreement measures direction. It does not measure confidence. '+(span?'Similar states · '+z.similar+' attempts, observed wicket-rate range '+span.map(x=>pct(x,2)).join('–')+' (95% Wilson, descriptive).':'Too few exact states for a stable interval.'))+
  '<details data-fold="six29"><summary>Six probabilities, context and evidence</summary>'+
  table(['Wicket model','Next attempt','Research weight'],z.names.map((name,i)=>[name,pct(z.probabilities[i],3),pct(z.weights[i],2)]))+
  stat('Phase reference',pct(z.reference,2))+stat('Zero runs without a wicket',pct(z.dot))+stat('Bat boundary',pct(z.boundary))+
  table(['Team runs','Probability'],Object.entries(z.runs).map(([k,v])=>[k,pct(v)]))+
  (over?stat('Next over · runs / ≥1 wicket',num(over[0])+' / '+pct(over[1]))+note('Includes early finishes. Remaining unplayed balls add zero runs and wickets.'):'')+
  (pair?note('Historical pair · '+pair[0]+' deliveries and '+pair[1]+' team wickets, including non-bowler dismissals.'):note('No supported direct matchup at this prefix.'))+
  (role.length?table(['Projected role','Prior games','Balls','Runs / conceded','Outs / wickets'],role):'')+
  note('Role totals are descriptive. The conditions comparison uses eligible prior match windows. No measured strip, weather or dew adjustment in the published forecast.')+
  note('Calibration through '+z.through+' · later historical comparison '+m.n+' attempts, Brier '+num(m.brier,6)+', log loss '+num(m.logloss,5)+'. Sixth vote removal changed Brier by '+num(z.sensitivity,7)+'.')+
  note('Live accuracy pending independent evidence. '+z.scope+' · calculated '+clock(z.built))+'</details></article>'
}
function render(ui,d){
 const {esc,note,chip,stat,table}=ui
 if(!d?.state||d.review_status==='BLOCKED')return unavailable(ui,d?.hold||d?.limitations?.join(' ')||'Not reviewed')
 const s=d.state,r=d.rows,proof=d.proof,eng=ui.admin?proof.engines:d.engines,j=d.joint,o=d.outlook
 const unit=s.unit,stop=s.legal+unit-s.legal%unit
 const number=unit===5?'set':'over'
 const why=k=>s.remaining<Number(k)*unit?'Needs '+Number(k)*unit+' legal balls. Only '+s.remaining+' remain.':
  k==='next'&&s.limit<stop+unit?'No complete '+number+' follows this one.':
  d.withheld[k]||'No eligible model for this position.'
 const section=(id,k,body)=>'<section class="box17" id="fc17-'+id+'"><h3>'+esc(k)+'</h3>'+body+'</section>'
 const tag=(k,v)=>'<div class="item17"><span>'+esc(k)+'</span><strong>'+esc(v)+'</strong></div>'
 const point=(k,label)=>r[k]?tag(label,num(r[k].value))+note(range(r[k])+(r[k].low!=null?' runs · target 80% interval':''))+(r[k].warning?note(r[k].warning):''):held(ui,why(k))
 const slots=(start,end)=>{
  const sl=d.slots.filter(q=>q.legal>start&&q.legal<=end)
  return sl.length?'<details data-fold="s'+start+'"><summary>By legal position · simulation</summary>'+
   table(['Ball','Reached','Avg runs'],sl.map(x=>[(x.legal-1)%unit+1,pct(x.reach),num(x.runs,2)]))+
   note('Conditional on reaching the legal ball. Includes preceding extras. Uncalibrated scenario paths.')+'</details>':''
 }
 const pair=ui.admin?eng[1]?.support?.pair:{attempts:d.pair_attempts}
 const source=d.language||{},warnings=d.limitations
 const status='<div class="flags17">'+chip(d.review_status)+chip(d.replay?'Replay only':'Single source')+'</div>'
 const explain='<article class="explain17"><div class="row"><h3>AI Review &amp; Explanation</h3>'+status+'</div><ul>'+
  (source.summary||d.summary).map(line=>'<li>'+esc(line)+'</li>').join('')+'</ul>'+
  note((source.method||d.method)+(ui.admin?' · '+(source.status||'No Gemini request'):'')+' · Checks cover consistency only.')+
  (warnings.length?'<div class="warnings17">'+esc(warnings.join(' '))+'</div>':'')+
  '<details data-fold="evidence17"><summary>Evidence references</summary>'+
  Object.entries(d.evidence_refs).map(([k,v])=>stat(k,v)).join('')+
  stat('Review generated',clock(d.generated_at))+stat('Forecast publication',d.replay?'Recalculated, no new publication':clock(d.published))+
  (ui.admin?stat('Gemini input / output tokens',source.usage?.input_tokens!=null?source.usage.input_tokens+' / '+source.usage.output_tokens:'Not charged to this forecast')+
  stat('Local review',num(d.review_ms,2)+' ms'):stat('Forecast reference',d.forecast_id))+'</details></article>'
 const legal=unit===5?s.legal+' balls':Math.floor(s.legal/unit)+'.'+s.legal%unit+' ov'
 const facts='<div class="state17"><div><small>'+esc(s.competition+' · '+s.format+' · '+s.category+' · '+s.date)+'</small>'+
 '<h2>'+esc(s.batting)+' &nbsp; '+s.score+'/'+s.wickets+' <span>'+esc(legal)+'</span></h2>'+
 note(escText(s.venue)+' · Innings '+s.innings+' · '+s.remaining+' legal balls left'+(s.required!=null?' · Need '+s.required+' at '+num(s.required*unit/s.remaining,2)+' per '+unit:''))+'</div>'+
 '<div><small>At the crease · inferred from last attempt</small><b>'+esc((o.striker||'Striker unconfirmed')+' vs '+(o.bowler||'Bowler unconfirmed'))+'</b>'+(o.non_striker?note('Non-striker · '+o.non_striker):'')+'</div></div>'
 function escText(x){return String(x||'Venue unknown')}
 const bins=r.ball?.value
 const delivery=section('ball','Next delivery · attempt',tag('Team wicket',pct(j.wicket,2))+
   (bins?'<div class="bins17">'+Object.entries(bins).map(([k,v])=>'<div><b>'+esc(k)+'</b><span>'+pct(v)+'</span></div>').join('')+'</div>':held(ui,why('ball')))+
   stat('Boundary',pct(j.boundary,2))+stat('Any extras',pct(j.extras,2))+stat('Legal delivery',pct(j.legal,2))+note('Team runs include extras. A wicket and runs can overlap. Boundaries, extras and legality use the joint event model.')+
   '<details data-fold="extras"><summary>Delivery details</summary>'+stat('Wide',pct(j.wide,2))+stat('No-ball',pct(j.noball,2))+stat('Runs and wicket',pct(j.wicket_and_runs,3))+'</details>')
 const current=section('current','This '+number+' · '+(stop-s.legal)+' legal left',point('current','Additional runs')+
   (r.current_total?stat('Total including '+s.current+' scored',num(r.current_total.value)+' · '+range(r.current_total)):held(ui,why('current_total')))+
   note('Legal positions '+(s.legal%unit+1)+'–'+unit+'. Wides and no-balls do not consume a position.')+slots(s.legal,stop))
 const next=section('next','Next complete '+number,point('next','Runs in '+number+' '+(stop/unit+1))+
   (r.next?note('Starts after the current '+number+'. A chase or dismissal can end the innings sooner.')+slots(stop,stop+unit):''))
 const five=section('five','Next 5 '+number+'s · from now',point('5','Additional team runs')+
   (r['5']&&o.five_dismissals?stat('Wickets · path p10–p90',o.five_dismissals.join('–'))+note(d.trials+' simulations. Wicket ranges are experimental.'):'')+
   (o.observed_attempts?stat('Batter · last '+o.observed_attempts+' attempts',o.observed_bat_runs+' off the bat'):note('Next striker history unresolved.'))+
   stat('Direct matchup',pair?.attempts?pair.attempts+' prior attempts':'Pooled prior')+
   stat('Hand / style',[o.hand||'Unknown',o.known_style||'Unknown'].join(' / '))+note(o.individual)+
   (o.possible?.length?'<details data-fold="options"><summary>Possible rotation · scenario</summary>'+table(['Observed bowler','Legal quota left'],o.possible.map(q=>[q.name,q.left]))+note('Observed XI options only. No assignment to future overs.')+'</details>':note(o.bowling)))
 const interval=x=>x.low==null&&x.warning?x.warning:range(x)
 const windows=section('windows','Rolling additions',table(['From now','Runs','Range / reason'],[2,3,5,6,10,12,15].map(n=>['Next '+n+' '+number+'s',r[n]?num(r[n].value):'—',r[n]?interval(r[n]):why(n)]))+note('Additional runs over the next N × '+unit+' legal balls, or until innings end.'))
 const marks=section('check','Cumulative checkpoints',table(['After','Team total','Basis'],Object.entries(d.checkpoints).map(([k,x])=>[k+' '+number+'s',
  x.kind==='actual'?x.value:x.kind==='reviewed'?num(x.value):x.simulation?num(x.simulation.mean):'—',x.kind==='actual'?'Observed':x.kind==='reviewed'?interval({...x,warning:r[x.anchor]?.warning}):x.simulation?'Simulation · '+range(x.simulation):x.reason]))+
  note('Totals include the current score. Simulation indicates an uncalibrated path estimate where no screened window aligns.'))
 const match=d.match||{}
 const innings=section('innings','Innings & regulation result',point('innings','Final team score')+
   (s.target?(r.chase?stat('Reach '+s.target,pct(r.chase.value,2)):held(ui,why('chase')))+note('No approved split of a failed chase into tie and loss.'):
   match.status==='Enabled'?stat(match.team1,pct(match.win1))+stat(match.team2,pct(match.win2))+stat('Tie',pct(match.tie))+note(match.warning||match.reason):held(ui,match.reason||'Regulation winner withheld.'))+
   note('No deciding-stage or no-result forecast.'))
 const cards='<div class="review17">'+facts+nav()+'<div class="cards17 first17">'+delivery+current+next+'</div>'+explain+validation30(ui,d)+research29(ui,d.six29)+
   '<div class="cards17">'+five+windows+marks+'</div><div class="pair">'+innings
 const extras=(d.replay?playerPanel(ui,d.behaviour)+pitchPanel(ui,d.pitch):'')+
   note('Research only. Forecasts are conditional on the observed state. No independent outcome verification.')+'</div>'
 if(!ui.admin){
  const choice=d.selection
  return cards+'<article class="box17"><h3>Evidence summary</h3>'+note(d.history_summary)+
    note('Weather and news are context only. Separate experimental estimates have zero weight in this forecast.')+'</article></div>'+
    '<details id="fc17-engines" class="box17 engines17" data-fold="engines17"><summary>Five wicket engines · '+esc(choice.method)+' selected</summary>'+
    table(['Engine','Wicket','Weight'],eng.map(e=>[e.name,pct(e.wicket,2),pct(e.weight,2)]))+
    stat('Final wicket estimate',pct(choice.wicket,2))+stat('Engine spread',num(choice.spread*100,2)+' percentage points')+
    note('These weights apply to wicket risk. Run and match estimates use separate models.')+'</details>'+extras
 }
 const pr=proof.selected,scope=proof.model,hist=proof.historical
 const experiment=d.experiment, test=experiment?.result
 const comparison=!experiment?'':!test?note('Experimental context withheld · '+experiment.hold):'<details class="box17 engines17" data-fold="comparison"><summary>Experimental context · '+pct(test.baseline,4)+' → '+pct(test.wicket,4)+' wicket risk</summary>'+
   note('Same prefix · '+test.version+' · No production weight or prospective credit. Each row removes one term group with the other inputs held fixed.')+
   table(['Feature group','Log odds added','Wicket without group'],Object.entries(test.effects).map(([k,v])=>[k.replaceAll('_',' '),num(v,5),pct(experiment.without[k],4)]))+
   note('News, pitch reports, expert opinions and weather have no fitted contribution. Effects describe this model only.')+
   '<details data-fold="factors"><summary>Feature values, evidence gaps and exclusions</summary><pre>'+esc(JSON.stringify(experiment,null,2))+'</pre></details></details>'
 const engines='<details id="fc17-engines" class="box17 engines17" data-fold="engines17" open><summary>Five wicket engines · '+esc(pr.method)+' selected</summary>'+
  table(['Engine','Wicket','Effective weight','Elapsed','Support'],eng.map(e=>[e.name,pct(e.wicket,3),pct(e.weight,3),num(e.us,1)+' µs',e.fallback.join(' · ')||e.status]))+
  note('Raw blend '+pct(pr.raw_blend,4)+' · Calibrated '+pct(pr.calibrated,4)+' · Selected before cricket rules '+pct(pr.pre_rules,4)+' · Final '+pct(pr.wicket,4))+note(pr.reason)+
  '<details data-fold="weights"><summary>Run models · estimates and effective weights</summary>'+note('These models differ from the five wicket engines. Probabilities are listed by team runs for the next attempt.')+
  Object.entries(d.votes).map(([k,x])=>'<h4>'+esc(span(k)+' · '+x.source)+'</h4>'+table(['Model','Output','Weight'],x.names.map((n,i)=>[n,k==='ball'?Object.entries(x.values[i]).map(([v,p])=>v+' '+pct(p)).join(' · '):k==='chase'?pct(x.values[i],2):num(x.values[i],3),pct(x.effective[i],2)]))+
   note('Population prior weight '+pct(x.prior,2)+' · '+(x.matches??'Unknown')+' review matches · '+x.review)).join('')+'</details></details>'
 const records='<article class="box17 records17"><h3>Records used</h3>'+note(proof.summary)+note(hist.retrieved)+
   '<details data-fold="witness"><summary>Historical examples and feature trace</summary>'+
    stat('Forecast',d.forecast_id.slice(0,20))+stat('State',s.id.slice(0,20))+stat('Model',scope.version+' · '+scope.partition)+
    stat('Input cutoff',clock(d.cutoff))+stat('Rule scope',s.rules.scope)+
    (d.replay?.provider?stat('Sportmonks fixture',d.replay.provider)+stat('Original receipt',clock(s.source))+stat('Prior publication',clock(d.replay.issued))+stat('Roster links',d.replay.linked)+note(d.replay.caution):'')+
    stat('Calculation hash',d.calculation_sha256.slice(0,20))+
    note(hist.examples_policy)+table(['Lookup','Match ID','Date','Innings','Attempt'],list(hist.examples).map(e=>[e.role,e.match_id,e.date,e.innings,e.attempt]))+
    note(hist.display_only)+note(hist.missing)+
    table(['Input masked','Wicket without','Change in points'],Object.entries(proof.sensitivity?.tests||{}).map(([k,x])=>[k.replaceAll('_',' '),pct(x.without_final,4),num(100*x.delta,4)]))+
    note('Full estimate minus estimate without that input. This is model sensitivity, not causality.')+
    '<details data-fold="json"><summary>Owner diagnostics · exact keys, model hashes and inputs</summary><pre>'+esc(JSON.stringify({model:scope,participant_ids:hist.active_ids,engines:eng,models:d.historical,review:hist.separate_models,examples:hist.examples,source:d.replay,seal:d.seal},null,2))+'</pre></details></details></article>'
 return cards+records+'</div>'+engines+comparison+extras
}
export async function replays(root,ui){
 const {title,note,chip,guard,login,empty}=ui
 const cases={early:'IPL · early innings',late:'IPL · 49 balls left',odi:'Sportmonks · Women’s ODI',pitch:'T20 · pitch pilot'}
 root.innerHTML='<section id="rv17">'+title(ui.admin?'Records used · replay audit':'Historical replays',ui.admin?'':'<div class="actions wrap"><button data-page="Match centre">Replay controls</button><button data-page="Matches">Browse archive</button></div>')+
  note('Recorded prefixes only · Recomputed locally · No live validation credit')+
  '<div class="tabs sectiontabs cases17">'+Object.entries(cases).map(([k,t])=>'<button data-case17="'+k+'">'+t+'</button>').join('')+'</div><div id="rvbody17"></div></section>'
 const box=root.firstElementChild, body=box.querySelector('#rvbody17')
 wire(box)
 let version=0
 async function load(sample){
  const id=++version
  for(const item of box.querySelectorAll('[data-case17]'))item.classList.toggle('active',item.dataset.case17===sample)
  body.innerHTML=empty('Reconstructing the delivery prefix…')
  const res=await fetch(ui.admin?'/api/activation':'/api/matches',{method:'POST',credentials:'same-origin',cache:'no-store',
    headers:{'X-Crease-Client':'web','Content-Type':'application/json'},body:JSON.stringify({action:'reviewCase',sample})})
  if(id!==version||box.isConnected===false)return
  if(res.status===401)return login()
  if(!res.ok){body.innerHTML=empty('Replay unavailable. No live forecast was substituted.');return}
  const d=(await res.json()).review
  if(id===version)body.innerHTML=render(ui,d)
 }
 box.addEventListener('click',e=>{
  const sample=e.target.closest('[data-case17]')?.dataset.case17
  if(sample)guard(()=>load(sample))
 })
 await load('early')
}


export function pitchPanel(ui,p,displayWeather=''){
 const {esc,note,table,chip}=ui
 if(!p||p.error)return '<article class="box17"><h3>Pitch Intelligence</h3>'+note('Evidence unavailable · '+(p?.error||'awaiting refresh'))+'</article>'
 const now=Date.now()/1000,stale=p.expires&&p.expires<=now
 const m=stale?{status:'Withheld',reason:'Expired · refresh the match'}:p.model||{}
 const h=p.history||{},q=m.forecasts||{},s=m.paths
 const sources=list(p.reports).filter(r=>r.received<=now&&now<r.expires)
 const current=!stale&&sources.length?p.conditions||{}:{}
 const view=Object.entries(current).map(([k,v])=>k.replaceAll('_',' ')+' · '+String(v)).join('   /   ')
 const simple=list(p.alternatives).map(a=>[a.gender+' · unconfirmed',a.ground])
 const lines=[['Ground',h.ground],['Other regional grounds',h.regional],['National pool',h.national],['Same competition',h.competition],['Recent',h.recent],['Earlier',h.older],...simple,...Object.entries(h.phases||{})].filter(([,v])=>v?.matches)
 const hist=(h.venue?note([h.venue,h.region,h.country,h.gender,h.format].filter(Boolean).join(' · ')):'')+
  (h.reason?note(h.reason+(h.fallback?' · descriptive reference '+h.fallback:'')):'')+
  (lines.length?table(['Sample','Games','Runs / 6','95% range','Dots','Boundary','Wicket'],lines.map(([k,v])=>[k,v.matches,num(v.rpo,2),v.rpo_ci95?.join('–')||'—',pct(v.dot),pct(v.boundary),pct(v.wicket,2)]))+
   note('Cricsheet · '+(h.ground?.first?[h.ground.first,h.ground.last].join(' to ')+' · '+h.ground.attempts+' attempts. ':'')+'Rates per attempt. Team strength and playing conditions can differ.'):'')
 const checks=s?.before&&s?.after?'<details data-fold="p18paths"><summary>Run scenarios · '+s.trials+' paths per branch</summary>'+
  note('Uncalibrated simulation only. The wicket marginal stays fixed. Checkpoints show mean innings runs at fixed overs.')+
  table(['Next attempt','Original simulation','Venue scenario'],['0','1','2','3','4','6','other','wicket'].map(k=>[k,pct(s.before.next_delivery[k],2),pct(s.after.next_delivery[k],2)]))+
  table(['Over','Original simulation','Venue scenario'],Object.entries(s.before.checkpoints).map(([k,v])=>[k,num(v),num(s.after.checkpoints[k])]))+'</details>':''
 const order=['current','current_total','next','2','3','5','6','10','12','15','innings']
 const estimates=!m.forecasts?note(m.reason||'No eligible estimate'):'<h4>Experimental run estimates</h4>'+
  table(['Window','Baseline','With venue','Change'],order.filter(k=>q[k]).map(k=>[span(k),num(q[k].before,2),num(q[k].after,2),num(q[k].after-q[k].before,2)]))+
  note(m.ground.matches+' ground games from '+m.ground.first+' to '+m.ground.last+' in the frozen fit. Production weight 0. No validated interval or match effect.')+checks+
  (s?.uncertainty?.status==='Experimental'?note('Persistent venue scenarios · fitted shift '+num(s.uncertainty.delta_p10)+' to '+num(s.uncertainty.delta_p90)+' runs across the middle 80% of bootstrap draws. Path spread is uncalibrated.'):'')
 const wet=stale?[]:list(p.weather).filter(w=>Number.isFinite(w.received)&&w.received<=now&&now-w.received<1800)
 const physical=Object.keys(current).filter(k=>['pace','bounce','turn','grip'].includes(k))
 const missing=['pace','bounce','turn','grip'].filter(k=>!physical.includes(k))
 const wx=wet.length?'Open-Meteo grid · '+wet.map(w=>[w.kind,clock(w.valid),'Air '+num(w.values?.air_c)+' °C','Dew point '+num(w.values?.dew_c)+' °C'].join(' · ')).join(' / ')+'. Surface dew unconfirmed.':
  displayWeather||'No current weather grid. Dew risk unquantified.'
 return '<article class="box17"><div class="row"><h3>Pitch Intelligence</h3>'+chip(m.status||'Unavailable')+'</div>'+
  note(view||'No confirmed match-specific strip report.')+
  (missing.length?note('Unconfirmed · '+missing.join(', ')):'')+
  (p.conflicts?.length?note('Conflicting reports · '+p.conflicts.join(', ')):'')+
  note(wx)+(wet.length||displayWeather?note('Weather is shown for context only. No dew or grip adjustment.'):'')+
  (!stale&&p.observed?.length?note('Observed at '+clock(p.asof)+' · '+p.observed.map(t=>'Last '+t.attempts+' attempts, '+t.runs+' runs, '+t.dots+' dots, '+t.wickets+' wickets').join(' / ')):'')+
  note(p.outlook)+(stale?'':note('Reviewer 6 · '+p.explanation))+estimates+
  '<details data-fold="history18" open><summary>Ground and regional history</summary>'+hist+
  (Object.keys(h.innings||{}).length?table(['Innings','Games','Mean','Median','10th–90th percentile'],Object.entries(h.innings).filter(([,v])=>v.matches).map(([k,v])=>[k,v.matches,num(v.mean),num(v.median),v.p10==null?'—':num(v.p10)+'–'+num(v.p90)])):'')+
  (ui.admin&&list(h.players).length?'<details data-fold="players18"><summary>Player history · Cricsheet IDs</summary>'+
    h.players.map(t=>'<h4>'+esc(t.id+' · '+t.venue.matches+' prior matches here')+'</h4>'+
      table(['Season year','Games','Faced','Runs','Strike rate','Bowled','Runs / 6'],list(t.years).map(y=>[y.year,y.matches,y.faced,y.runs,num(y.strike_rate),y.legal,num(y.economy_per_six,2)]))).join('')+'</details>':'')+'</details>'+
  (ui.admin?'<details data-fold="proof18"><summary>Evidence, changes and exclusions</summary>'+note(p.text_status)+
  (sources.length?table(['Source','Type','Item','Published','Received','Confidence','Status','Reference'],sources.map(x=>[x.source,x.kind,x.field+' · '+x.value,clock(x.published),clock(x.received),x.confidence,x.status,x.reference])):'')+
  (p.changes?.length?table(['Recalculated','Trigger'],p.changes.map(x=>[clock(x.issued),x.changes.join(' · ')])):'')+
  note('Background science only. Historical observations cannot establish today’s strip. No measured style, physical surface, news or weather effect in these estimates.')+
  list(p.science).map(x=>'<p><a href="'+esc(x.url)+'" target="_blank" rel="noopener noreferrer">'+esc(x.title+' · '+(x.date||'date unavailable'))+'</a></p>'+note(x.finding+' '+x.limits)).join('')+
  '<details data-fold="trace18"><summary>Historical inputs and individual model contributions</summary><pre>'+esc(JSON.stringify({profile:h,experiment:m},null,2))+'</pre></details></details>':'')+'</article>'
}


export function playerPanel(ui,x){
 const {esc,chip,note,table}=ui
 if(!x)return ''
 const obs=x.observed||{},s=x.support||{},z=x.forecasts||{}
 const rows=Object.entries(z).map(([k,v])=>[({baseline:'Screened baseline',pitch:'Venue only',behaviour:'Behaviour only',combined:'Combined'})[k]||k,...['0','1','2','3','4','6','other'].map(n=>pct(v[n],2))])
 const desc=obs.striker||obs.identified?'Striker'+(ui.admin?' '+obs.striker:'')+' · '+obs.runs+' off '+obs.faced+' · '+obs.dots+' dots · '+obs.singles+' singles · '+obs.boundaries+' boundaries':'No confirmed archive link for the incoming striker.'
 return '<article class="box17"><div class="row"><h3>Player behaviour · next delivery</h3>'+chip(x.status)+'</div>'+
  note(desc)+(obs.remaining!=null?note([obs.phase,'Stand '+obs.stand_runs+' from '+obs.stand_balls+' legal balls',obs.required==null?'First innings':obs.required+' required from '+obs.remaining+' · '+num(obs.required_rate,2)+' per set'].join(' · ')):'')+
  (rows.length?table(['Team runs','0','1','2','3','4','6','Other'],rows)+note('Alternative distributions for one attempt. Production weight 0. Wicket estimates remain separate.'):'')+
  note(x.explain||'')+note(x.reason||'')+note(x.uncertainty||'')+
  (ui.admin?'<details data-fold="behaviour19"><summary>Records used · '+esc(x.version)+' · '+num(x.elapsed_ms,2)+' ms</summary>':'')+
  note('Recent batting balls '+(s.bat??'—')+' · recent bowling balls '+(s.bowl??'—')+' · prior pair attempts '+(s.pair??'—')+' · ground matches '+(s.ground??'—'))+
  note('Observed scoring tendencies only. A zero-run attempt cannot establish defensive intent. Unknown styles, shots, news and weather contribute no coefficient.')+
  (ui.admin?'<pre>'+esc(JSON.stringify(x,null,2))+'</pre></details>':'')+'</article>'
}
export function auditPanel(ui,d,f){
 const {esc,note,chip,table}=ui
 const a=f.audit19||{},q=f.situation||{},r=f.research||{},y=q.result?.behaviour
 const now=Date.now()/1000, fresh=u=>Number.isFinite(u)&&now-u<90&&now-u>=-2
 const active=d.enabled&&d.status==='Connected'&&f.status==='Live'&&fresh(f.stamp)&&fresh(f.received)&&
  f.eligible&&f.consistent&&r.expires>now&&q.expires>now&&r.forecast?.checked&&r.forecast?.review&&y&&
  y.forecast_id===r.forecast.review.forecast_id&&y.state_id===q.state?.id&&y.evidence===q.result?.evidence
 const history=list(a.history)
 const sources=list(a.mapped)
 const grids=d.enabled&&d.status==='Connected'&&fresh(f.received)?list(ui.admin?a.weather:f.weather).filter(w=>now>=w.received&&now-w.received<1800):[]
 const wx=grids.length?'<details data-fold="wx19"><summary>Weather evidence · '+esc(grids[0].model)+' · display only</summary>'+
   table(['Grid','Valid','Issued','Received','Age','Air °C','Humidity','Dew °C','Spread °C','Wind km/h','Rain mm'],grids.map(w=>{const v=w.values;return [w.kind,clock(w.valid),clock(w.issued),clock(w.received),Math.floor(now-w.received)+' s',num(v.air_c),num(v.humidity,0)+'%',num(v.dew_c),num(v.spread_c),num(v.wind_kmh),num(v.liquid_rain_mm??v.rain_mm,2)]}))+
   note('Grid '+grids[0].grid.join(', ')+' · exact model resolution not reported. A forecast cannot confirm wet grass, a wet ball or dew.')+
   '<a href="https://open-meteo.com/" target="_blank" rel="noopener noreferrer">Weather data by Open-Meteo</a></details>':''
 const timeline=history.length?'<details data-fold="issued19"><summary>As issued · latest '+history.length+' original forecasts</summary>'+
   table(['Forecast ID','Issued','Innings','Attempts','Wicket','Next 5 runs'],history.map(v=>[v.id?.slice(0,16)||'Legacy',clock(v.issued),v.innings,v.attempts,pct(v.wicket,2),num(v.five)]))+note('Saved publication only. Outcome timing and independent verification required for scoring.')+'</details>':''
 if(ui.admin===false){
  const show=f.comparison&&now<f.comparison_until&&d.enabled&&d.status==='Connected'&&f.status==='Live'&&
   fresh(f.stamp)&&fresh(f.received)&&fresh(r.issued)&&r.expires>now&&r.forecast?.review?.expires>now
  const saved=list(f.past_forecasts)
  return (show?playerPanel(ui,f.comparison):'')+wx+(saved.length?
   '<details class="box17" data-fold="past20"><summary>Earlier forecasts as issued</summary>'+
   table(['Issued','Innings','Attempts','Wicket','Next 5 runs'],saved.map(v=>[clock(v.issued),v.innings,v.attempts,pct(v.wicket,2),num(v.five)]))+
   note('Research only. Outcomes lack independent confirmation.')+'</details>':'')
 }
 return (a.ordered?note('Reconciled by legal ball number and extra type. No delivery was invented. Earlier scorer edit reversals · '+a.edits):'')+
   (active?playerPanel(ui,y):'')+timeline+wx+
   '<details class="box17" data-fold="mapping19"><summary>Identity evidence · '+sources.length+' linked XI players · '+esc(a.venue||'Ground unresolved')+'</summary>'+
   note('Current mapping requires two earlier dates, stable team and player IDs, and matching delivery sequences. An existing forecast keeps its original input IDs.')+
   (sources.length?table(['Provider ID','Name','Cricsheet ID'],sources.map(t=>[t.provider,t.name,t.registry])):note('No confirmed XI links for this fixture. No name-only fallback.'))+'</details>'
}


export function betaForecast(ui,d){
 const {esc,note,stat,table,chip}=ui
 if(!d)return unavailable(ui,'No supported estimate for this state.')
 const s=d.state,o=d.outlook,r=d.rows,j=d.joint,u=s.unit,left=u-s.legal%u
 const card=(id,label,body)=>'<section id="fc17-'+id+'" class="box17"><h3>'+esc(label)+'</h3>'+body+'</section>'
 const unavailableAt=n=>n*u>s.remaining?'Only '+s.remaining+' legal balls remain.':'Insufficient historical support here.'
 const amount=(x,label)=>x?stat(label,num(x.value))+note(range(x)+(x.low!=null?' runs':'')+(x.warning?' · '+x.warning:'')):held(ui,'Estimate unavailable for this position.')
 const slots=(start,end)=>{
   const values=list(d.slots).filter(v=>v.legal>start&&v.legal<=end)
   return !values.length?'':'<details data-preserve="'+start+'"><summary>Ball detail · experimental</summary>'+
     table(['Legal ball','Reached','Avg runs'],values.map(v=>[(v.legal-1)%u+1,pct(v.reach),num(v.runs,2)]))+note('Conditional on reaching this ball. Includes earlier extras.')+'</details>'
 }
 const header='<div class="state17"><div><small>'+esc([s.competition,s.format,s.date].join(' · '))+'</small><h2>'+esc(s.batting)+' '+s.score+'/'+s.wickets+' <span>'+Math.floor(s.legal/u)+'.'+s.legal%u+' ov</span></h2>'+
   note(s.venue+' · Innings '+s.innings+' · '+s.remaining+' legal balls left'+(s.target?' · Target '+s.target+' · Need '+s.required:''))+'</div>'+
   '<div><small>Inferred from the last attempt</small><b>'+esc((o.striker||'Striker unknown')+' vs '+(o.bowler||'Bowler unknown'))+'</b>'+note('Non-striker · '+(o.non_striker||'Unknown'))+'</div></div>'
 const review=sense35(ui,null,d)
 const ball=card('ball','Next delivery',stat('Wicket risk',pct(j.wicket,2))+
  (r.ball?'<div class="bins17">'+Object.entries(r.ball.value).map(([k,v])=>'<div><b>'+esc(k)+'</b><span>'+pct(v,0)+'</span></div>').join('')+'</div>':held(ui,'Run probabilities unavailable.'))+
  stat('Boundary',pct(j.boundary))+stat('Extra',pct(j.extras))+note('Team runs include extras. Wickets and runs can overlap.'))
 const current=card('current','This over · '+left+' legal left',amount(r.current,'Additional runs')+amount(r.current_total,'Total including '+s.current+' scored')+slots(s.legal,s.legal+left))
 const next=card('next','Next complete over',s.remaining<left+u?held(ui,'No complete over follows this one.'):amount(r.next,'Runs in over '+(Math.floor(s.legal/u)+2))+slots(s.legal+left,s.legal+left+u))
 const five=card('five','Next 5 overs · from now',r['5']?amount(r['5'],'Additional runs')+stat('Projected team total',num(s.score+r['5'].value))+note('Over 30 legal balls, or until the innings ends.'):held(ui,unavailableAt(5)))
 const roll=card('windows','Rolling windows',table(['Overs','Added','Range'],[2,3,5,6,10,12,15].map(n=>[n,r[n]?num(r[n].value):'—',r[n]?range(r[n]):unavailableAt(n)]))+note('From now, ending early if the innings ends.'))
 const marks=card('check','Sessions & checkpoints',table(['Over','Total','Basis'],Object.entries(d.checkpoints).map(([k,x])=>[k,x.kind==='actual'?x.value:x.kind==='reviewed'?num(x.value):x.simulation?num(x.simulation.mean):'—',x.kind==='actual'?'Observed':x.kind==='reviewed'?range(x):x.simulation?'Experimental · '+range(x.simulation):'No supported estimate']))+note('Cumulative team score. Session forecasts require time and innings rules.'))
 const m=d.match
 const innings=card('innings','Innings & result',amount(r.innings,'Final team score')+(s.target?(r.chase?stat('Reach target',pct(r.chase.value)):note('Chase probability unavailable.')):m.status==='Enabled'?stat(m.team1,pct(m.win1))+stat(m.team2,pct(m.win2))+stat('Tie',pct(m.tie)):note('No supported match estimate.'))+note('Regulation play only. No separate forecast for a no-result.'))
 return '<div class="review17">'+header+review+'<div class="jump17">'+tabs.filter(([id])=>id!=='engines').map(([k,t])=>'<button type="button" data-jump17="'+k+'">'+esc(t)+'</button>').join('')+'</div><div class="cards17">'+ball+current+next+five+marks+innings+roll+'</div></div>'
}
export function betaConditions(ui,f){
 const {note,panel,stat}=ui,now=Date.now()/1000
 const grids=list(f?.weather).filter(w=>Number.isFinite(w.valid)&&Number.isFinite(w.received)&&w.received<=now&&w.received>now-1800&&Math.abs(w.valid-now)<3600)
 const w=grids.sort((a,b)=>Math.abs(a.valid-now)-Math.abs(b.valid-now))[0]
 const v=w?.values||{},unit=(n,s)=>Number.isFinite(n)?num(n)+s:'Unknown'
 return panel('Pitch & weather',note(f?.ground?.matches?'Venue history · '+f.ground.matches+' matches · '+num(f.ground.rpo,2)+' runs per over. Strip condition unconfirmed.':'No verified strip report.')+
   (w?stat('Temperature / humidity',unit(v.air_c,' °C')+' / '+unit(v.humidity,'%'))+stat('Wind / rain',unit(v.wind_kmh,' km/h')+' / '+unit(v.liquid_rain_mm??v.rain_mm,' mm'))+stat('Dew point',unit(v.dew_c,' °C'))+stat('Air minus dew point',unit(v.spread_c,' °C'))+note('Grid ka estimate hai. Pitch par os ya geeli ball ki pushti nahi.')+note('Updated '+clock(w.received)+' · valid '+clock(w.valid))+'<a href="https://open-meteo.com/" rel="noopener noreferrer" target="_blank">Weather by Open-Meteo</a>':note(f?.weather?.length?'Weather stale or outside its valid time.':f?'Weather unavailable for this match.':'Historical weather unavailable.'))+
   note('Dew and wet-ball observations unknown. Conditions are for context only.'))
}

export const archiveCredit='<p class="note">Historical reconstruction · <a href="https://cricsheet.org/" target="_blank" rel="noopener noreferrer">Cricsheet</a> · <a href="https://opendatacommons.org/licenses/by/1-0/" target="_blank" rel="noopener noreferrer">ODC-By</a></p>'


export function sense35(ui,f,d){
 const {esc,note,chip,stat}=ui,s=d?.state,o=d?.outlook||{},j=d?.joint||{},r=d?.rows||{}
 const inPlay=!!s, upcoming=f?.status==='Upcoming', done=f?.status==='Completed'
 const tag=inPlay?'Local review':upcoming?'Pre-match':done?'Result':'On hold'
 let line='',details=''
 if(inPlay){
   const n=r[5]?'5':r.current?'current':''
   const w=Number.isFinite(j.wicket)?'Agli delivery par wicket ka anuman '+pct(j.wicket)+' hai.':'Wicket risk abhi available nahi hai.'
   const batsman=o.striker&&o.observed_attempts>0&&Number.isFinite(o.observed_bat_runs)?
      o.striker+' ke pichhle '+o.observed_attempts+' attempts mein '+o.observed_bat_runs+' bat runs hain. ':''
   line=(n?(n==='5'?'Agli '+s.unit*5+' legal balls mein':'Is over mein')+' lagbhag '+num(r[n].value)+' aur runs ka anuman hai. ':'')+w
   details=note(batsman+(s.required!=null?'Target ke liye '+s.required+' runs chahiye, '+s.remaining+' legal balls baaki hain.':s.remaining+' legal balls baaki hain aur '+s.wickets+' wicket gir chuke hain.'))+
     (n?stat(n==='5'?'Next 5 overs · run range':'Remaining over · run range',range(r[n])):'')+
     (j.boundary!=null?stat('Next delivery · boundary',pct(j.boundary)):'')+
     note('Strike, wickets aur target badalne se estimate badal sakta hai. Recent form aur do saal ka matchup abhi research mein hain. Pitch ya dew ka extra weight nahi lagaya.')+
     note(d.replay?'Historical replay. No live prediction.':'Based on the latest received state. Before-ball timing is unverified.')
 }else if(upcoming){
   const ground=f.ground?.matches?f.ground:f.pitch?.history?.ground
   line=ground?.matches&&Number.isFinite(ground.rpo)?'At '+(f.venue||'this venue')+', teams averaged '+num(ground.rpo,2)+' runs per over across '+ground.matches+' historical matches.':
      f.prior?.n&&f.prior?.summary?f.prior.summary:[f.format,f.venue].filter(Boolean).join(' · ')+'. A reliable pre-match scoring estimate is unavailable.'
   details=note((f.toss?'Toss · '+f.toss:'Toss not yet confirmed')+' · '+(f.xi_confirmed?'Lineups confirmed':'Lineups are provisional.'))+note('Venue averages do not establish conditions on this strip. Live forecasts require a checked innings.')
 }else{
   line=done?f.result||'Match completed. Forecasting has ended.':f?.reason||'Waiting for a consistent score and delivery sequence.'
   details=note(done?'Only forecasts issued during play can be evaluated.':'A delayed or corrected update can pause forecasts. No missing delivery is inferred.')
 }
 return '<article class="sense35"><div class="row"><h3>Sixth Sense AI</h3>'+chip(tag)+'</div><p>'+esc(line)+'</p><details data-preserve="why35" data-fold="why35"><summary>'+(inPlay?'Why this prediction?':'About this outlook')+'</summary>'+details+'</details></article>'
}
export function timeline35(ui,f){
 const {esc,note}=ui
 const events=list(f.commentary)
 const render=a=>a.map(e=>'<li><b>'+esc(e.slot)+'</b><span>'+esc(e.bowler)+' to '+esc(e.batter)+'</span><strong class="'+(e.wicket?'fall35':'')+'">'+esc(e.result)+'</strong></li>').join('')
 return '<article class="lines35"><div class="row"><h3>Live commentary</h3>'+ui.chip(f.status==='Completed'?'Final':f.status==='Upcoming'?'Upcoming':'Innings '+(f.innings||list(f.periods).at(-1)?.innings||'—'))+'</div>'+
   (events.length?note('Generated from scoring events · oldest to newest · '+clock(f.received))+
     (events.length>6?'<details data-preserve="before35" data-fold="before35"><summary>Earlier in this innings</summary><ol>'+render(events.slice(0,-6))+'</ol></details>':'')+
     '<ol>'+render(events.slice(-6))+'</ol>':note(f.status==='Upcoming'?'Updates begin when play starts.':'No consistent delivery sequence available.'))+
    note('Provider commentary text unavailable.')+'</article>'
}

