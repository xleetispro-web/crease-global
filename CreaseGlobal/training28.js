'use strict'
export async function openTraining({esc,note,chip,panel,stat,title,table,login,when,num,fmt,pct}){
 async function request(game){
  const res=await fetch('/api/beta',{method:'POST',credentials:'same-origin',cache:'no-store',
   headers:{'X-Crease-Client':'web','Content-Type':'application/json'},body:JSON.stringify({op:'training',game})})
  if(res.status===401){login();throw Error('Sign in as owner')}
  if(!res.ok)throw Error('Learning records unavailable')
  return res.json()
 }
 const a=await request(), c=a.cycle,d=a.candidate,b=a.spending
 const stamp=t=>t?when(t):'Awaiting first run',dec=v=>num(v,7),pp=v=>pct(v,2),inr=x=>'₹'+num(x,3)
 const details=(name,body)=>'<details><summary>'+esc(name)+'</summary>'+body+'</details>'
 const metrics=x=>table(['Wicket model','Scored','Brier ↓','Skill vs phase','Log loss ↓','Bias','ECE'],Object.entries(x||{}).map(([n,r])=>[n,r.n,dec(r.brier),pp(r.skill),dec(r.logloss),dec(r.bias),dec(r.ece)]))
 const ranges=x=>x.join('–'),ranks=r=>(r||[]).map(i=>i||'—').join(' / ')||'—'
 function summary(){
  let s=title('Automatic learning','<div class="actions wrap"><button data-page="EngineHealth">AI engine health</button><button data-refresh28>Refresh</button></div>')
  s+=panel('Background worker',chip(a.job?.[0]?.[0]||a.schedule.feedback?.status||'Waiting')+
   note(a.pending?'A batch is due. Refresh to check progress.':'Daily intake follows the archive. Weekly fitting needs 12 new matched games and enough dated cases. Drift can bring review forward.')+
   table(['Job','Last run','State'],Object.entries(a.schedule).map(([k,x])=>[k,stamp(x.stamp),x.error||x.status]))+
   (c?stat('Last completed fit',stamp(a.trained))+stat('Next weekly review · earliest',stamp(a.next_review))+stat('Last batch CPU / wall time',c.cpu+' / '+c.wall+' s')+
   stat('Worker peak / ledger', (c.peak??'—')+' / '+a.dbsize+' MiB')+stat('Pending / errors / withdrawn', [c.intake.waiting,c.alerts,c.disputed].join(' / '))+
   note('Drift screen · '+c.drift.matches+' matches · '+(c.drift.alarm?'review triggered':c.drift.matches<30?'needs 30 matches':'no alert')+' · mean Brier difference vs phase '+dec(c.drift.gap)):''))
  s+=panel('Private API usage',stat('Monthly estimate / ceiling',inr(b.estimated)+' / ₹'+b.cap)+stat('Alert / Gemini ceiling','₹'+b.alert_inr+' / ₹'+a.gemini)+
   table(['Provider','Monthly calls'],a.services)+note(a.radar?.limit?'Sportradar · '+a.radar.remaining_after_reserve+' trial requests available before cooldowns. Training calls from trial · 0.':'No active trial allowance.')+
   details('Permissions',table(['Source','Scope','Storage','Training','Public display'],Object.entries(a.rights).map(([k,v])=>[k,...v]))))
  s+=panel('Live validation · separate from replay',note('Sportmonks single-source research. An event time and a pre-outcome issue receipt are required for scoring.')+
   note('Stored · '+a.research.published+' issue receipts and '+a.research.observed+' situational records. Weekly study · '+(a.research.conditions??'—')+' eligible condition rows and '+(a.research.news??'—')+' enabled news groups.')+
   table(['Fixture','Published','Scored','No clock','Gaps','Late'],a.live.map(v=>[v.fixture,v.forecasts,v.scored,v.unclocked,v.missed,v.late])))
  const proof=a.checked30
  if(proof){
   s+=panel('Historical performance · through '+proof.through,
     note('Same '+fmt(proof.matched)+' later attempts for before and after. Earlier model calibrated through June 2025, updated through December 2025. Counts distinguish feature coverage from fitted rows. Log loss uses all '+fmt(proof.n)+' supported cases.')+
     table(['Engine','Rows processed','Coverage','Fit','Before Brier','After Brier','Log loss','Feature hash'],proof.engines.map(([n,x,t,a,b,l,h])=>[n,fmt(x),pp(x/proof.expected),fmt(t),num(a,9),num(b,9),dec(l),h]))+
     stat('With Sixth Sense minus without',num(proof.sixth.delta,9))+note('95% paired day interval '+proof.sixth.band.map(x=>num(x,9)).join(' to ')+'. Lower Brier is better.')+
     stat('Top run class · shadow',pp(proof.next_ball))+stat('Top-class ECE · before and after',num(100*proof.ece,3)+' → '+num(100*proof.calibrated,3)+' pp')+
     stat('Context Brier · separate trial',dec(proof.past[0])+' → '+dec(proof.candidate[0]))+
     note('Calibration and context changes are experimental. Research results have zero production weight.')+
     details('Feature differences · model with term minus model without',table(['Group','Inputs','Δ Brier','95% interval'],Object.entries(proof.terms).flatMap(([g,entries])=>Object.entries(entries).map(([k,z])=>[g,k,num(z[0],9),z.slice(1).map(x=>num(x,9)).join(' to ')]))))+
     note('Direct strip, weather and dew impacts remain unmeasured.'))
   const windows=v=>table(['Runs forecast','Scored','Mean miss','RMSE','Within 5','Interval coverage'],['current','next','2','3','5','innings'].filter(k=>v[k]?.n).map(k=>[k,fmt(v[k].n),num(v[k].mae,2),num(v[k].rmse,2),pp(v[k].within5),pp(v[k].coverage)]))
   s+=panel('Run errors · '+fmt(proof.matches)+' matches',note('Four fixed innings positions where the horizon was supported. Errors include both innings. Short chases stop at the last delivery.')+windows(proof.windows)+
    details('WPL 2026 · every attempt',windows(proof.wpl))+
    (proof.residual?details('Competition correction · historical comparison',
      note('Median error from five or more earlier games at the same innings position. Only innings is tracked prospectively. All changes have zero production weight.')+
      table(['Window','Paired','Original MAE','Trial MAE','95% change'],Object.entries(proof.residual).map(([k,r])=>[k,fmt(r.n),num(r.original,3),num(r.trial,3),r.interval.map(x=>num(x,3)).join(' to ')]))):'')+
    note('Verified learning · '+proof.live.reason)+(proof.live.groups.length?table(['Group','Verified games','Usable outcomes','Decision','New holdout','Δ blend Brier'],proof.live.groups.map(g=>[g.cohort,g.games,g.n,g.action||g.status,g.scored??0,dec(g.blend_delta)])):note('No completed independent cycle. No live accuracy estimate.')))
  }
  const r=a.six
  if(r?.progress){
   const p=r.progress,latest=r.versions.filter(v=>v.fold==='2025-12-31'),fit=r.fit,z=r.season
   const total=(fn)=>latest.reduce((acc,v)=>acc+fn(v),0)
   const weighted=(name,k)=>total(v=>v.scores[name][k]*v.test)/total(v=>v.test)
   const compare=(v)=>table(['Model','Used in fit','Raw Brier','Calibrated','Weight','Δ if removed','Version'],r.names.map((n,i)=>[
    n,fmt(v.support[i]),dec(v.raw[i].brier),dec(v.scores[n].brier),pp(v.weights[i]),dec(v.ablation[i]),v.versions[i].slice(0,10)]))
   s+=panel('Six independent wicket models · shadow',chip(r.blocked?'Review source revisions':p.complete&&fit?.complete?'Historical run complete':'Processing')+
     stat('Archive checked',fmt(p.processed)+' / '+fmt(p.total)+' · '+pp(p.processed/p.total))+
     stat('Remaining / parsed',fmt(p.remaining)+' / '+fmt(r.audit[1]))+stat('Eligible for features',fmt(r.counts['']||0))+
     stat('Competitions / venue labels',r.audit[4]+' / '+r.audit[5])+stat('Independent live matches',(a.verified??'Checking')+' / 75')+
     stat('Research store / fit peak',r.size+' / '+(fit?.peak??'—')+' MiB')+
     note('2026 historical comparison across '+latest.length+' cohorts. No change to the published model. The language reviewer is separate.')+
     (latest.length?table(['Model','Fitted rows','Cohorts done','Scored','Brier','Log loss','Brier gain vs phase'],[...r.names,'Combined','Phase'].map((n,i)=>[
       n,i<6?fmt(total(v=>v.support[i])):'—',latest.length+' / '+latest.length,fmt(total(v=>v.test)),dec(weighted(n,'brier')),dec(weighted(n,'logloss')),pp(1-weighted(n,'brier')/weighted('Phase','brier'))])):'')+
     details('Coverage and exclusions',table(['Group','Games','Attempts','Eligible'],r.coverage)+table(['Reason','Attempts'],Object.entries(r.counts).map(([k,v])=>[k||'Eligible',v])))+
     note('Last fit '+stamp(fit?.at)+' · daily check from '+stamp(a.schedule.six?.stamp+86400)+' · weekly review from '+stamp(fit?.at+604800)+'. Needs 12 new games per group. Independent validation requires authorised paired results.')+
     details('Versions, calibration and ablation',r.versions.map(v=>details(v.group+' · calibration through '+v.fold+' · '+v.id.slice(0,10),
       note('Fit through '+v.fit_end+' · '+fmt(v.cal)+' calibration attempts · '+fmt(v.test)+' later cases · '+stamp(v.at))+compare(v)+metrics(v.scores))).join(''))+
     (r.cycles.length?table(['When','Group','Version','Training history'],r.cycles.map(([t,...v])=>[stamp(t),...v])):note('No weekly six-model promotion yet.')))
   if(Object.keys(r.surface).length)s+=panel('Conditions before matchup · T20 and ODI',
     note('Ground scoring environment is a proxy for this strip. Only prior dates and the current prefix enter these estimates. Weather, dew and pitch reports need authorised observations available before prediction.')+
     Object.entries(r.surface).map(([g,x])=>details(g+' · '+fmt(x.test)+' paired deliveries · '+x.eval_games+' matches',
       note('Training '+fmt(x.fit)+' · calibration '+fmt(x.cal)+' · calibration choice '+x.labels[x.selected]+' · prior games through '+x.last+' · '+(x.held||'research only'))+
       table(['Inputs added in order','Brier','Log loss','Brier gain','95% Δ vs incumbent'],x.comparison.map((v,i)=>[x.labels[i],dec(v.brier),dec(v.logloss),pp(1-v.brier/x.comparison[0].brier),v.ci.map(dec).join(' to ')]))+(x.control?note('Ground and similar-ground terms kept vs removed, same roles and matchup · Δ Brier '+dec(x.control[0])+' · 95% interval '+x.control.slice(1).map(dec).join(' to ')+'.'):'' ))).join(''))
   if(z)s+=panel(z.season+' · full replay',note(fmt(z.attempts)+' deliveries checked · '+fmt(z.n)+' paired non-free-hit comparisons. Day bootstrap interval for Δ Brier vs incumbent '+z.intervals.map(dec).join(' to ')+'.')+
     table(['Model','Brier','Log loss'],Object.entries(z.scores).map(([n,v])=>[n,dec(v.brier),dec(v.logloss)])))
   s+=panel('Usage controls',note(a.provider_mode?'Provider limits active. Ownership, licences, cooldowns and budget checks still apply.':'Local fallback controls active.')+
      stat('Recorded charges / services with entered costs',(a.actual.reported?inr(a.actual.recorded):'Unavailable')+' / '+a.actual.reported)+note('Estimates are separate from confirmed billing.'))
  }
  if(!c)return s+note('No completed historical batch yet.')
  s+=panel('Cricsheet · learning records',note('Last archive · '+(c.archive.checked??'—')+' checked · '+(c.archive.added??'—')+' new · '+(c.archive.unchanged??'—')+' unchanged · '+(c.archive.revisions??'—')+' revisions.')+
   table(['Source','Games','Attempts','Five votes','Comparable'],c.counts.map(x=>[x.feed,x.matches,fmt(x.attempts),fmt(x.votes),fmt(x.eligible)]))+
   note('Free hits stay in the ledger. Comparison excludes raw votes before free-hit rules. Pinned games use every fifth attempt. Updates use every supported attempt.')+
   table(['Profile type','Unique by format and division'],Object.entries(c.profiles)))
  if(a.games.length)s+=panel('Form before each match',note('Last five same-format matches in each role. Direct matchups use up to 20 prior joint games for projected roles. Participants may include substitutes. Same day and future results excluded.')+
    '<label>Select a match <select id="forms28">'+a.games.map(([id,day,group,venue])=>'<option value="'+esc(id)+'">'+esc(day+' · '+group+' · '+venue+' · '+id)+'</option>').join('')+'</select></label><div id="players28"></div>')
  if(d){
   s+=panel('Champion and challengers',chip(a.engine)+note(d.decision+' · '+d.version.slice(0,12)+' · historical next-attempt wicket. No change to the live champion.')+
    table(['Block','From','Through','Games','Forecasts','From updates','Wickets'],['fit','cal','test'].map(k=>[k,d[k].start,d[k].end,d[k].games,d[k].n,d[k].updates,d[k].positives]))+
    metrics(d.scores)+note('Shadow only · '+[...d.screen,...d.form_screen].join(', ')+'. Small differences may be noise. The independent study remains separate.')+
    details('Uncertainty · exploratory only',note('Paired match resampling, 1,200 draws. A range crossing zero is inconclusive. Same-day dependence remains.')+table(['Calibrated model','Brier change','2.5%','97.5%'],Object.entries(d.uncertainty).map(([n,v])=>[n,...v.map(dec)])))+
    details('Conditional training support',table(['Candidate','Usable fit rows','Groups','Prior strength','Calibration share'],Object.entries(d.mix).map(([n,x])=>[n,x.support,x.groups,x.strength,pp(x.mix)]))))
   const extras={...d.form.candidates,...a.trees?.engines}
   s+=panel('Form, matchup and tree comparisons',note('Same test set · recent batting '+d.form.bat+' · bowling '+d.form.bowl+' · direct matchup '+d.form.pair+'. Calibration share applies only to replay.')+
    table(['Candidate','Raw Brier','After calibration','Log loss','Calibration share'],Object.entries(extras).map(([k,x])=>[k,dec(x.raw.brier),dec(x.calibrated.brier),dec(x.calibrated.logloss),pp(x.mix)])))
  }
  s+=panel('Effective weights · next-attempt wickets',note('Original training pool for each of the five engines, followed by comparable update rows scored per engine. A zero-weight engine is still evaluated.')+
   table(['Group','Selection','Fit pool','Evaluated','Boost','Bayes','Sequence','Bootstrap','Context'],c.methods.map(x=>[x.group,x.method,fmt(x.used),fmt(x.evaluated),...x.weights.map(pp)]))+
   a.proofs.map(x=>details('Replay receipt · '+x.game+' · innings '+x.inning+' · attempt '+x.position,
    note(x.version+' · selected '+pp(x.base)+' · observed team wicket '+x.outcome)+
    table(['Vote','P(wicket)','Weight','μs','Inputs','Error'],x.engines.map(e=>[e.name,pp(e.wicket),pp(e.weight),e.us,JSON.stringify(e.inputs),e.error||'—'])))).join('')+
   details('All recent update matches',metrics(c.scores))+details('Engine history by match month',a.months.map(x=>note(x.month+' · '+stamp(x.at))+metrics(x.scores)).join(''))+
   details('Daily history · rolling sample',a.history.map(x=>note(stamp(x.at))+metrics(x.scores)).join(''))+
   details('Condition comparisons',note('Descriptive only · at least two matches and 40 attempts. Player IDs refer to expected roles inferred from the prefix.')+
    table(['Slice','Group','Name / ID','Games','Rows','Lowest Brier','Loss','Highest Brier','Loss'],c.findings.map(r=>r.map((v,i)=>[6,8].includes(i)?dec(v):v)))))
  s+=panel('Supported horizons',note('Sampled every 24 attempts. Ball and chase use Brier, other rows use runs MAE. Best simple reference is selected descriptively on these same rows. Only issued bands are scored. No verified session clocks.')+
   table(['Window','Rows','Loss','Reference','Ref. loss','Brier skill','Log loss','Bands','Coverage'],Object.entries(c.windows).map(([k,r])=>[k,r.n,dec(r.loss),r.strongest,dec(r.reference),pp(r.skill),dec(r.logloss),r.bands,pp(r.coverage)])))
  s+=panel('Historical weather · 15–16 December 2026',note('Open-Meteo, CC BY 4.0 · derived hourly grid estimates, not stadium instruments. Samples from scheduled starts, 3 hours for T20 and 7 for ODI. No proof of surface dew. Zero predictive weight.')+
   table(['Teams','Ground','Scope','UTC day + hours','Air °C','RH %','Wind km/h','Precip. mm','Dew point °C','Grid km'],a.weather.map(x=>[x.teams,x.ground,x.scope,x.first+' – '+x.last,ranges(x.air),ranges(x.humidity),ranges(x.wind),x.precip,ranges(x.dew),x.km]))+
   '<a href="https://open-meteo.com/en/docs" target="_blank" rel="noopener noreferrer">Weather source</a>')
  return s+panel('Model decisions',note('Opening model · '+a.opening.action+' · changes require a separate prospective comparison. Wicket challengers have zero production weight.')+
    table(['Time','Version','Action'],a.actions.map(([t,v,z])=>[stamp(t),v.slice(0,12),z])))
 }
 return root=>{
  root.innerHTML='<style>#learn28 summary{cursor:pointer;font-weight:600;padding:12px 0}#learn28 select{max-width:100%}#learn28 .stat b{overflow-wrap:anywhere;max-width:68%;text-align:right}#learn28 details{border-top:1px solid #8994aa44}#learn28 article{margin-bottom:14px}</style><div id="learn28">'+summary()+'</div>'
  root.querySelector('[data-refresh28]').onclick=()=>location.reload()
  const select=root.querySelector('#forms28'),box=root.querySelector('#players28')
  if(!select)return
  async function show(){
   const id=select.value
   box.innerHTML=note('Loading prior results…')
   try{
    const x=await request(id)
    if(select.value!==id)return
    box.innerHTML=details('Match errors · '+x.audit.n+' forecasts',metrics(x.scores))+
     note('Next-role check · unknown striker '+x.audit.bat_missing+' · unknown bowler '+x.audit.bowl_missing+' · striker mismatches '+x.audit.bat_changed+' · bowler mismatches '+x.audit.bowl_changed+'. Only the prefix supplied the forecast. No corrections from later balls.')+
     note('Local archive ranks by runs / wickets in the prior 365 days, including domestic games in that format. These are not ICC ratings. — means unavailable.')+
     table(['Team','Player','Bat · M / balls / runs / outs','Bowl · M / balls / runs / wickets','ODI ranks','Test ranks','T20 ranks'],x.players.map(p=>[p.team,p.name,p.bat?.join(' / '),p.bowl?.join(' / '),...['ODI','Test','T20'].map(k=>ranks(p.ranks[k]))]))+
     details('Batter versus bowler · '+x.matchups.length+' pairs',table(['Batter','Bowler','Balls faced','Runs','Dismissals','Prior games'],x.matchups))
   }catch{if(select.value===id)box.innerHTML=note('No verified earlier results available.')}
  }
  select.onchange=show
  show()
 }
}
