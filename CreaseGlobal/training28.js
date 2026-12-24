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
 const amount39=v=>Number.isFinite(v)?num(v,9):'—'
 const names39=['Gradient Boosting','Bayesian','Sequential','State Bootstrap','Context Intelligence','Sixth Sense AI','Combined']
 const api39=async q=>{
  const r=await fetch('/api/beta',{method:'POST',cache:'no-store',credentials:'same-origin',headers:{'Content-Type':'application/json','X-Crease-Client':'web'},body:JSON.stringify({op:'control39',...q})})
  if(!r.ok)throw Error()
  return r.json()
 }
 function master39(v){
  if(!v?.workers)return panel('Master Intelligence Control Room',note(v?.error||'Waiting for the laptop worker registry.'))
  const {master:w,study:t,workers}=v
  const state=!a.manager35?.automatic?'Manual':w.stale?'Heartbeat overdue':w.stage
  const effects=e=>e?amount39(e[1])+(Number.isFinite(e[2])?' ± '+amount39(e[2]):''):'No separate estimate'
  const q=v.queue,held=q.filter(x=>x.state==='Dead'||x.state==='Retry').reduce((s,r)=>s+r.n,0)
  return panel('Master Intelligence Control Room',chip(state)+
   stat('Last check',stamp(w.at))+stat('Next check · estimated',stamp(w.next))+
   stat('Active logical workers',workers.length+' on one scheduler')+stat('Retries and dead letters',fmt(held))+
   stat('Historical tests',fmt(t.positions)+' next-attempt wickets')+stat('Production weight','0% · research only')+
   note('Each row counts its own inputs. Shared operations use the same CPU time. The training columns count nonzero feature values in the new correction, with older features retained in the parent models.')+
   table(['ID','Worker','Status','Last success','New','Processed','Unit','Pending','Retries','Missing / error'],workers.map(r=>[String(r.i).padStart(2,'0'),r.label,r.status,stamp(r.last_ok),fmt(r.new),fmt(r.processed),r.units,r.pending,r.retries,r.error||r.missing||'—']))+
   details('Timing, source modules and recovery',table(['ID','Mapped checks','Next due','Received','Failures','Dead','Shared queue','Elapsed s','CPU s','Direct API calls'],workers.map(r=>[r.i,r.modules,stamp(r.due),fmt(r.received),r.rejected,r.dead,r.lanes.join(', '),num(r.wall,2),num(r.cpu,2),r.api]))+
    table(['Queue','State','Tasks','Retries','Last error'],q.map(r=>[r.lane,r.state,r.n,r.retries,r.error||'—']))+
    table(['Queue','Record','Attempts','Reason','Held'],v.dead.map(([k,id,n,r,at])=>[k,id,n,r,stamp(at)]))+
    note('Network requests come from shared collectors. See the provider counters below. Worker 16 also analyses completed prefixes. Technique proxies from scores do not prove shot type or delivery variation.'))+
   details('Permanent memory rights',table(['Source','As of','Retention','Training','Expiry'],v.permissions.map(([src,ts,ok,train,until])=>[src,stamp(ts),ok?'Yes':'Restricted',train,until?stamp(until):'Not specified'])))+
   details('Feature contributions by worker',note('Paired change in historical Brier ± approximate 95% half-width clustered by match day. Negative favours the added group. Overlapping inputs are not additive. Worker 14 compares league, ground and season against the global correction. Worker 18 includes disagreement and any supported evidence.')+
    table(['ID','New features','Fit values','Δ Brier'],workers.map(r=>[r.i,r.fields.join(', ')||'No dedicated correction',fmt(r.training),effects(r.effect)]))))+
   panel('League and venue · Worker 14',stat('Daily comparisons',fmt(v.latest[0]))+stat('Last refresh',stamp(v.latest[1]))+
    '<div id="league39"><button id="load39">Explore leagues and grounds</button></div>')+
   panel('Six-engine historical comparison',note('Same targets as 20.18. Selection uses earlier validation matches. The results below reuse the historical benchmark. Independent live evidence is still required.')+
    stat('Combined Δ Brier',effects(t.paired[0]))+
    table(['Engine','Brier 20.18','Brier 20.19','Log loss 20.18','Log loss 20.19'],t.metrics.map((r,i)=>[names39[i],...r.map(amount39)]))+
    details('Actual model fits and decisions',t.jobs.map(j=>stat(j.group+' · '+j.job,j.decision||(j.frozen?'Frozen':'Queued'))+
      (j.parts?note('Fit / calibrate / validate / test per engine · '+j.parts.map(fmt).join(' / '))+table(['Vote','Selected correction','ECE before','ECE after'],j.new.map((z,i)=>[names39[i],i===6?'Parent weights':j.mask[i]?'Yes':'Parent retained',dec(j.old[i].ece),dec(z.ece)])):'')).join(''))+
    details('Rolling horizons and interval coverage',note('League Δ is the fixed season arm minus the global correction. MAE uses runs. Interval coverage uses a nominal 90% calibration band.')+
      table(['Target','Fit','Test','Metric','20.18','20.19','Selected','Coverage','League Δ'],Object.entries(v.windows).map(([k,r])=>[k,r[0],r[1],r[2],dec(r[3]),dec(r[4]),r[5],r[6]==null?'—':pp(r[6]),dec(r[7])]))))
 }
 function league39(x){
  const selected=x.selected,choose=(k,label,rows)=>'<label>'+esc(label)+' <select id="'+k+'39">'+rows.map(([id,name])=>'<option value="'+esc(id)+'"'+(id===selected[k]?' selected':'')+'>'+esc(name)+'</option>').join('')+'</select></label>'
  const choices=a=>a.map(k=>[k,k]),run=v=>v==null?'—':num(v,2),rate=v=>v==null?'—':pp(v)
  const {counts:b}=x
  const pick='<div class="actions wrap">'+choose('format','Format',choices(x.formats))+choose('league','Competition',choices(x.leagues))+choose('season','Season',choices(x.seasons))+choose('site','Ground',[['','All grounds'],...x.sites])+'</div>'
  return pick+note(fmt(b.eligible)+' comparable scorebooks · '+fmt(b.seasons)+' format and season combinations · '+fmt(b.profiles)+' venue profiles')+
   (x.paired?note('Whole competition benchmark across test venues · '+fmt(x.paired[0])+' positions. Global correction '+amount39(x.paired[3])+' → season correction '+amount39(x.paired[4])):note('No paired holdout positions for this competition.'))+
   table(['Period','Matches','First mean','Median','P10–P90','Second mean','Winning mean','Chase wins'],x.windows.map(r=>[r.label,r.games,run(r.first.mean),r.first.median,r.first.p10==null?'—':r.first.p10+'–'+r.first.p90,run(r.second.mean),run(r.winning.mean),rate(r.chaseRate)]))+
   table(['First innings vs prior 2 years','Change','Lower','Upper','Evidence'],x.trends.map(z=>[z.metric,z.delta==null?'—':dec(z.delta),z.low==null?'—':dec(z.low),z.high==null?'—':dec(z.high),z.state]))+
   details('Phases, chasing and recorded rules',table(['Innings','Phase','Attempts','Runs / legal ball','Wickets','Boundaries','Dots'],x.phases.map(r=>[r.inning,r.phase,fmt(r.attempts),run(r.runsPerBall),rate(r.wicketRate),rate(r.boundaryRate),rate(r.dotRate)]))+
    table(['Target range','Matches','Chase wins'],x.targets.map(z=>[z.from+'–'+(z.to??'above'),z.games,rate(z.chaseRate)]))+
    table(['Recorded rules','Values'],Object.entries(x.rules).map(([k,v])=>[k,JSON.stringify(v)]))+x.notes.map(z=>note(z)).join(''))
 }
 function bind39(root){
  const box=root.querySelector('#league39')
  if(!box)return
  let seq=0
  const show=async q=>{
   const request=++seq
   box.setAttribute('aria-busy','true')
   try{
    const data=await api39(q)
    if(request!==seq)return
    box.innerHTML=league39(data)
    for(const id of ['format','league','season','site']){
     const field=root.querySelector('#'+id+'39')
     field.onchange=()=>{
      const next={...data.selected,[id]:field.value}
      if(id==='format')next.league=''
      if(id==='league'||id==='format'){next.season='';next.site=''}
      show(next)
     }
    }
   }catch{if(request===seq)box.innerHTML=note('League evidence unavailable. Refresh to retry.')}
   finally{if(request===seq)box.removeAttribute('aria-busy')}
  }
  root.querySelector('#load39').onclick=()=>show({})
 }

 function summary(){
  let s=title('Automatic learning','<div class="actions wrap"><button data-page="EngineHealth">AI engine health</button><button data-refresh28>Refresh</button></div>')
  s+=master39(a.control39)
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
  const mgr=a.manager35,full=a.training35,updates=a.util35,err=a.evolution35,access=a.sources35
  if(mgr?.role)s+=panel('Training Manager',chip(mgr.role)+stat('Job',mgr.state)+stat('Automatic',mgr.automatic?'On':'Off')+stat('Encrypted sync',mgr.paired?'Paired':'Unpaired')+stat('Last check',stamp(mgr.sync))+note('Start Training.cmd opens the Windows console. The web application processes eligible local jobs in the background.'))
  const tm=a.owner38,relay=a.relay38,safe=a.offsite38
  const mib=n=>Number.isFinite(n)?num(n/1048576,1)+' MiB':'—'
  if(relay?.role)s+=panel('Storage and synchronization',chip(relay.status)+
    stat(relay.role+' · free space',mib(relay.free))+stat('72-hour buffer',mib(relay.bytes))+
    stat('Pending / past 72 hours',[relay.pending,relay.overdue].join(' / '))+stat('Received / acknowledged',[relay.received,relay.acknowledged].join(' / '))+
    stat('Last synchronization',stamp(relay.last_sync))+(relay.peer?stat(relay.peer.role+' · last reported free',mib(relay.peer.free))+stat('Peer check',stamp(relay.peer.at)):note('No remote storage reading. Pair both devices through the Windows manager.'))+
    details('Encrypted recovery',note(safe?.state||'No backup check yet')+stat('Latest backup',stamp(safe?.at))+
    stat('Snapshot / new bytes',mib(safe?.stored_bytes)+' / '+mib(safe?.bytes))+stat('Latest restore check',stamp(safe?.recovery?.at))+
    note(safe?.location||safe?.folder||'Select a dedicated synchronized directory in Training Manager → Recovery. Remote replication remains unverified.')))
  if(tm?.formats?.length){
    const eng=['Gradient boosting','Bayesian','Sequential','State bootstrap','Context','Sixth Sense AI','Combined']
    const sample=tm.trends?.counts
    s+=panel('Time-aware intelligence',stat('Next check · estimate',stamp(tm.next_check))+stat('Next 72-hour review',stamp(tm.next_review))+
     stat('Memory file',mib(tm.size))+stat('Pinned engine',a.engine||'See engine health')+
     note('Historical shadow estimates only. No replacement has customer weight. Player changes describe dismissal rates by role, with a minimum sample and an uncertainty check.')+
     (sample?details('Player trends by format and role',table(['Trend','Player roles'],Object.entries(sample))):'')+
     details('Growth and review',table(['Review','Attempts','Games','Role histories','Observations','Features','Jobs'],(tm.growth||[]).map(([t,...v])=>[stamp(t),...v]))+
      note('Protected forward evaluation · '+(tm.due?.pending??0)+' / 75. Independent live validation is tracked separately.'))+
     details('Paired wicket tests',table(['Format','Engine','Rows','20.17 Brier','Candidate','Log loss','ECE'],tm.groups.flatMap(x=>x.new.map((v,i)=>[x.g,eng[i],v.n,dec(x.old[i].brier),dec(v.brier),dec(v.loss),dec(v.ece)]))))+
     details('Feature contribution · lower Brier is better',note('Same test rows and reference mixture. Each column adds features to the preceding model. The final comparison above also includes validation selection and learned phase weights.')+
     table(['Format','Reference','Career','Form','Duels','Ground','Interactions'],tm.groups.filter(x=>x.compare.length).map(x=>[x.g,...x.compare.map(dec)])))+
     details('Other horizons',note('Probability rows use Brier. Totals use mean absolute error in runs.')+table(['Horizon','Rows','Arm','Before','After'],Object.entries(tm.horizons||{}).map(([k,v])=>[k,v[0],v[1],dec(v[2]),dec(v[3])]))))
    s+=panel('Player and matchup timeline',note('Choose a batter, optional opposing bowler and format. The date excludes that day. For a strict reconstruction, enter a UTC knowledge cutoff. Otherwise the view uses corrected archival scorecards.')+
     '<div class="actions wrap"><label>Find a player <input id="term38" maxlength="70" placeholder="Name or registry ID"></label><button id="find38">Search</button></div><div id="matches38"></div>'+
     '<div class="actions wrap"><label>Player ID <input id="a38" maxlength="8"></label><label>Bowler ID <input id="b38" maxlength="8"></label><label>Format <select id="g38">'+tm.formats.map(s=>'<option'+(s==='T20/male'?' selected':'')+'>'+esc(s)+'</option>').join('')+'</select></label><label>Before <input id="day38" type="date" value="'+new Date().toISOString().slice(0,10)+'"></label><label>Known by · UTC <input type="datetime-local" id="clock38"></label><button id="go38">Compare</button></div><div id="result38" aria-live="polite"></div>')
  }

  const memory=a.auto37
  if(memory?.archive){
   const names=['Gradient boosting','Bayesian','Sequential','State bootstrap','Context','Sixth Sense AI','Combined']
   const display=v=>Number.isFinite(v)?v.toFixed(7):'—'
   s+=panel('Permanent cricket memory',chip(memory.heartbeat?.state||'Waiting')+
    stat('Last worker check',stamp(memory.heartbeat?.at))+stat('Versioned games',fmt(memory.archive[0]))+
    stat('Retained attempts',fmt(memory.archive[1]))+stat('Forecast scorebooks',fmt(memory.windows))+
    note('The laptop service checks for new evidence every three minutes. Customer weights stay unchanged during research.')+
    table(['Source observations','Saved'],memory.facts)+
    (memory.held.length?table(['Held','Count'],memory.held):'')+
    table(['Format','Stage','Train','Test','Decision','Updated'],memory.cycles.map(x=>[x.group,x.phase,x.fit??'—',x.n??'—',x.decision||'Collecting',stamp(x.stamp)]))+
    details('Engine results by cycle',table(['Format','Cycle','Engine','Reference Brier','Selected Brier','Log loss','ECE'],
      memory.cycles.flatMap(x=>x.scores.map((z,i)=>[x.group,x.id,names[i],display(z[0].brier),display(z[2].brier),display(z[2].loss),display(z[2].ece)]))))+
    details('Recent processing',table(['Time','Event','Reference'],memory.recent.map(x=>[stamp(x[0]),x[1],x[2]]))))
  }
  if(updates?.providers){
   const u=updates.summary
   s+=panel('API utilization',chip(updates.state)+note(updates.note)+
    table(['Service','Recorded','Today','Limit or guard','Usable estimate','Reset','Estimate','Basis'],updates.providers.map(v=>[v.name,v.calls,v.today,v.allowance,v.remaining??'Unknown',v.reset?when(v.reset):'Unknown',inr(v.estimated),v.note]))+
    stat('Completed / fixtures',u.completed+' / '+u.fixtures)+stat('Gaps / withheld',u.gaps+' / '+u.withheld)+stat('Competitions / grounds / players',[u.competition_count,u.venue_count,u.player_count].join(' / '))+stat('Training candidates / granted IDs',u.training_candidates+' / '+u.granted)+
    stat('Live fixtures / empty live pages',u.active_cards+' / '+u.empty_sweeps)+stat('Consistent cards / recorded forecasts',u.usable_cards+' / '+u.publications)+
    details('Sportmonks resources',table(['Resource','Calls','Recent hour','Items incl. repeats','Items per call','Errors','Last remaining','Seen','Reset'],updates.endpoints.map(v=>[v.resource,v.calls,v.hour,v.objects,(v.objects/Math.max(1,v.calls)).toFixed(2),v.errors,v.remaining??'Unknown',v.reported_at?when(v.reported_at):'—',v.reset?when(v.reset):'—']))+
    table(['Feed','Requests','First seen','Changed','Unchanged','Held','Nonempty fields'],updates.activity.map(v=>[v.resource,v.requests,v.new,v.changed,v.same,v.held,Object.entries(v.fields||{}).map(([k,n])=>k+' '+n).join(' · ')]))+
    table(['Job','State','Attempts','Checked','Next retry'],updates.jobs.map(v=>[v.kind,v.status,v.attempts,stamp(v.at),v.due?stamp(v.due):'—']))))
  }
  if(access?.rows)s+=panel('Source permissions',details('Use and retention by source',table(['Source','Evaluation','Storage','Features','Training or scope','Commercial','Text display'],access.rows))+details('Historical eligibility',table(['Decision','Games','Attempts'],access.archive.map(([k,...v])=>[k||'Eligible',...v]))))
  if(full?.groups?.length)s+=panel('All-date training · future evaluation only',stat('Identified players',fmt(full.players[0]))+stat('Format and role states',fmt(full.players[1]))+note('The last-date models include benchmark data. They are isolated from all accuracy tests and customer forecasts.')+details('Fit counts and player learning',table(['Group','Through','Every engine','Version'],full.groups.map(v=>[v.group,v.through,fmt(v.n),v.version.slice(0,12)]))+table(['Group','Role','Players','Half-life','2026 balls','Career Brier','Adaptive Brier'],full.groups.flatMap(v=>Object.entries(v.player).map(([name,p])=>[v.group,name,p.players,p.half??'Career',p.test[0],dec(p.control[1]),dec(p.test[1])])))))
  if(err?.groups?.length){
   const names=['Gradient boosting','Bayesian','Sequential','State bootstrap','Context','Sixth Sense AI','Blend']
   s+=panel('Prediction error intelligence',stat('Replay positions',fmt(err.stored))+stat('Held-out residuals',fmt(err.receipts))+note('Chronological replay with a frozen control. Corrections and phase weights are experimental. Production weight is zero.')+
    table(['Group','Last check','Queue'],err.progress.map(([g,t,x])=>[g,stamp(t),x]))+
    err.groups.map(v=>details(v.group+' · '+v.version.slice(0,12),note([v.fit,v.calibration,v.weight_rows,v.selection,v.test].join(' / ')+' fit, calibration, weights, selection and test positions. End dates '+v.split.join(' · '))+
      table(['Engine','Control Brier','Correction','Selected','Control loss','Selected loss','Control ECE','Selected ECE'],v.scores.map(([x,y,z],j)=>[names[j],dec(x.brier),dec(y.brier),dec(z.brier),dec(x.loss),dec(z.loss),dec(x.ece),dec(z.ece)]))+
      table(['Effective regime',...names.slice(0,6)],['all',...v.regimes].map(k=>[k,...v.weights[k].map(pp)]))+
      table(['Diagnostic mask','Brier change'],Object.entries(v.masked).map(([k,m])=>[k,dec(m.brier-v.scores[6][2].brier)]))+
      table(['Review slice','Key','N','Bias','Selected','Control'],v.review.map(([k,n,t,x,y,z])=>[k,n,t,dec(x),dec(y),dec(z)])))).join(''))
  }
  if(Array.isArray(a.context35))s+=panel('Independent contextual training',note(a.context35.length?'Only reviewed labels and pre-event evidence qualify. Weather proxies have no automatic dew interpretation.':'No approved and time-aligned independent files. This does not block the numerical archive.')+a.context35.map(r=>r.error?note(r.error):table(['Group','Eligible','Trained','Test','Reviewed labels','Matched'],Object.entries(r.groups).map(([k,v])=>[k,v.eligible,v.trained||0,v.test,r.labels,r.correct]))).join(''))
  const evo=a.evolution34
  if(evo?.groups?.length){
   const names=['Gradient boosting','Bayesian','Sequential','State bootstrap','Context','Sixth Sense AI','Combined']
   const variants=['Base','Form','Recalibration','Both']
   let body=note('Cricsheet research only. The published champion is unchanged. The worker checks each hour. Dated inputs are fingerprinted and unchanged fits are reused. Promotion still needs independent evidence.')+
    stat('Automatic outcome check',stamp(a.intake31?.worker34))+stat('Scheduler', (evo.check.status||'Starting')+' · '+stamp(evo.check.at))+
    table(['Group','State','Last transition','Version or issue'],evo.queue.map(([g,state,ts,msg])=>[g,state,stamp(ts),msg]))+
    table(['Group','Base fit','Added vs old fit','Form rows','Player IDs','Calibration','Selection','Test','Brier before','After'],evo.groups.map(r=>[r.group,r.trained,r.additional,r.n,r.players,r.cal,r.selection,r.test,dec(r.metrics[6][0].brier),dec(r.metrics[6][5].brier)]))
   for(const r of evo.groups){
    body+=details(r.group+' · '+r.version.slice(0,12),
     stat('Current research version',r.active?.slice(0,12)||'Frozen baseline')+stat('Earliest next fit',stamp(r.next))+
     note('Base fit, correction fit, calibration, selection and test end on '+r.split.join(', ')+'. The first two columns compare the earlier frozen model to the selected challenger. Lower loss and calibration error are better.')+
     table(['Engine','Before Brier','After Brier','Fit','Variant','Weight','Old log loss','New log loss','Old ECE','New ECE'],r.metrics.map((m,i)=>[names[i],dec(m[0].brier),dec(m[5].brier),r.support[i]??'—',variants[r.pick[i]]||'Blend',i===6?'—':pp(r.weights[i]),dec(m[0].loss),dec(m[5].loss),dec(m[0].ece),dec(m[5].ece)]))+
     note('95% day bootstrap interval for change in combined Brier '+r.interval.map(dec).join(' to ')+'. Test sample covers '+r.games+' matches.')+
     table(['Largest historical setbacks · match','Positions','Previous Brier','Candidate Brier'],r.errors.map(([g,n,p,q])=>[g,n,dec(p),dec(q)])))
   }
   body+=details('Historical horizons · fixed 2026 test',note('Lower is better. The category and match rows use multiclass Brier. Run rows use mean absolute error. Session boundaries unavailable.')+
    table(['Horizon','Test','Before','After','Band coverage'],Object.entries(evo.windows).map(([k,r])=>[k,r.counts[3],dec(r.before.mae??r.before.brier),dec(r.after.mae??r.after.brier),r.after.coverage==null?'—':pp(r.after.coverage)])))+
    details('Model history',table(['Date','Group','Version','Action'],evo.lifecycle.map(([ts,...v])=>[stamp(ts),...v])))
   s+=panel('Player learning and recalibration',body)
  }else if(evo?.error)s+=panel('Player learning',note('Worker report unavailable · '+evo.error))
  const v31=a.intake31
  if(v31&&!v31.error){
    const m=v31.active,groups=m.groups,checks=v31.checks
    const rows=['Sportmonks','Sportradar'].map((provider,i)=>{
      const g=groups.filter(x=>x.provider===provider),sum=k=>g.reduce((v,x)=>v+x[k],0)
      const grant=i?v31.joined.ok&&v31.sm_ready:v31.sm_ready
      return [provider,i?'Advanced · trial audit':'Primary · current cache',fmt(v31.calls[i]),fmt(i?v31.sr:v31.sm),
       grant?'Scoped':'Withheld',fmt(sum('eligible')),fmt(sum('used')),fmt(sum('test')),sum('test')?'See paired results':'Unmeasured']
    })
    s+=panel('Provider learning · private',note('Latest intake '+stamp(v31.asof)+' · '+m.status)+
      table(['Provider','Collection','Calls this month','Deliveries','Training','Eligible','Fit + blend','Test','Impact'],rows)+
      note('Collection windows differ. Sportmonks counts reconciled attempts still cached. Sportradar trial totals are field checks only. The training columns count separately licensed next-wicket examples. A paired example is never added to the primary sample twice.')+
      stat('Active fixture profiles',fmt(v31.fixtures))+stat('Batter / bowler / venue profiles',v31.roles.join(' / '))+
      stat('Licensed links',fmt(v31.joined.count))+stat('Matched publications',fmt(checks.matched))+
      note('Matches without a verified occurrence time do not earn live accuracy credit. Corrections replace earlier attempts. No commercial use or changes to the published model.')+
      table(['Research engine','Next outcome found','Timed single source','Brier ↓'],Object.entries(checks.engines).map(([k,n])=>[k,n,checks.timed[k]?.n||0,checks.timed[k]?dec(checks.timed[k].brier):'Unmeasured']))+
      details('Since service startup',table(['Response family','Parsed'],Object.entries(v31.routes))+table(['Processing','Count'],Object.entries(v31.activity)))+
      groups.map(x=>details(x.provider+' · '+x.cohort+' · '+x.version+' · '+x.decision,
       note('Eligible '+x.eligible+' · used '+x.used+' · held out '+x.test+' · '+(x.split?.join(' / ')||'Awaiting dated data'))+
       table(['Engine','Brier change ↓','Log loss change ↓','Research selection'],x.engines.map(([n,u,l,t])=>[n,dec(u),dec(l),t])))).join('')+
      note('Changes use held-out dates. Sportmonks compares recalibration and profile features with frozen engines. Sportradar compares adding prior advanced observations to the same Sportmonks rows. Negative changes are improvements.'))
  }else if(v31?.error)s+=panel('Provider learning',note('Unavailable · '+v31.error))
  const w=a.commentary32
  if(w?.study?.rows){
    const t=w.study,v=w.facts,state=w.state
    const controls=(a.intake31?.active?.groups||[]).filter(x=>x.provider==='Commentary')
    const url=(link,label)=>'<a href="'+esc(link)+'" target="_blank" rel="noopener noreferrer">'+esc(label)+'</a>'
    s+=panel('Commentary intelligence',chip('Private research')+chip(state.status||'Local archive')+
     note('Last check '+stamp(state.at||state.asof)+' · published model weight 0. Records from different sources are kept separate.')+
     stat('Written reports · matches',fmt(v.matches))+stat('Distinct described deliveries',fmt(v.deliveries))+
     stat('Player / pitch observations',v.player+' / '+v.pitch)+stat('Text with training permission and timestamps',v.eligible)+
     stat('Natural text · fitted examples',fmt(controls.reduce((n,x)=>n+x.used,0)))+
     note('Written descriptions are checked against exact identities. '+v.publish_missing+' lack exact publication time. Post-match descriptions never enter earlier forecasts. Independent live improvement remains unmeasured.')+
     details('Evidence and access',table(['Source','Scope','Limit'],w.permissions.map(x=>x.slice(0,3)))+
       '<p>'+w.permissions.filter(x=>x[3]).map(x=>url(x[3],x[0])).join(' · ')+'</p>'+
       table(['Reported feature','Unique deliveries'],Object.entries(v.tags))+
       table(['Ground','Pitch condition','Count'],v.pitch_sites)+
       note('Exact live-cache links · '+(v.joined?.matched||0)+' · available Open-Meteo pitch grids '+(v.joined?.grids||0)+'. Weather describes the current venue only. No retrospective dew assignment.')+
       table(['Role','Source ID','Format','Month','Phase','Feature','Attempts','Bat runs','Dots','Team wickets'],v.joined?.rates||[])+
       note('Selected reports adapted from Wikinews under CC BY 2.5. Delivery identities and measurements use Cricsheet under ODC-By. Dates below are publication dates.')+
       '<p>'+v.links.map(([day,link])=>url(link,day)).join(' · ')+'</p>'+
       table(['Gemini vocabulary batch','Result','Agreed','Checked'],v.ai.map(([at,k,n,m])=>[stamp(at),k,n,m]))+
       note('Gemini receives only approved generic cricket terms. Its decisions cannot add unsupported facts. Costs are included in the API totals above. Rejected source packets · '+v.errors))+
     details('Score-derived control · coverage',stat('Replayed attempts',fmt(state.attempts))+stat('Distinct players',fmt(w.players))+
       table(['Competition','Matches','Attempts'],w.coverage)+table(['Group','Scope','Matches','Attempts','Engine positions'],w.formats))+
     details('Six engines · chronological control',
       note('Narration from scores carries no independent commentary. Fit January–June, calibrate July–August, evaluate from September 2026. Rows · '+t.rows.map(fmt).join(' / ')+'. Lower is better. Control uses the same phase and innings with no text.')+
       table(['Engine','Fitted','Test','Frozen Brier','Control','Text Brier','Text log loss','Text ECE','Scale'],t.scores.map(x=>[x.name,fmt(t.rows[0]),fmt(x.after.n),dec(x.before.brier),dec(x.control.brier),dec(x.after.brier),dec(x.after.loss),dec(x.after.ece),x.scale]))+
       table(['Next run class','Top hit','Multiclass Brier','Log loss','ECE'],t.cat.map((x,i)=>[i?'Selected':'Baseline',pp(x.hit),dec(x.brier),dec(x.loss),dec(x.ece)]))+
       table(['Run MAE','Cases','Frozen','No text','Selected'],Object.entries(t.runs).map(([k,r])=>[k,r[0],num(r[1],3),num(t.run_control[k],3),num(r[2],3)]))+
       note('No Test session experiment without reliable session boundaries. A zero scale retains the original forecast.'))+
     details('Player evolution · prior records','<label>Cricsheet player ID <input id="player32" maxlength="8" pattern="[a-f0-9]{8}" value="'+esc(w.samples[0]?.[0]||'')+'"></label> <label>Role <select id="role32"><option value="bat">Batter</option><option value="bowl">Bowler</option></select></label> <label>Before <input id="before32" type="date" value="'+new Date().toISOString().slice(0,10)+'"></label> <button id="load32">Load profile</button><div id="curve32"></div>'+
       table(['Example ID','Role','Matches'],w.samples)))
  }else if(w?.error)s+=panel('Commentary intelligence',note('Local corpus unavailable · '+w.error))
  const t=a.trial31,study=a.research31
  if(t?.meter){
   const m=t.meter,v=t.totals
   s+=panel('Sportradar · trial evaluation',chip('Internal checks only')+
    stat('Additional calls',m.spent+' / '+m.limit)+stat('Estimated remaining',m.remaining)+stat('Protected reserve',m.reserve)+stat('Usable for study',m.available)+
    note('Starts at the confirmed balance of '+m.initial+'. All app channels and failed requests count. Other account activity may lower the actual provider balance. Expires '+stamp(m.expires)+'.')+
    stat('Distinct timelines with deliveries',t.unique)+stat('Delivery events',fmt(v.events))+stat('Trial eligible / used',t.accepted_for_training+' / '+Math.max(...t.training_used))+
    table(['Detail level','Matches','Events','Pitch XY','Shot type','Event time'],Object.entries(t.levels).map(([k,x])=>[k,x.games,fmt(x.events),fmt(x.counts.pitch_xy),fmt(x.counts.shot_type),fmt(x.counts.event_time)]))+
    details('Field checks and missing values',note('Only timelines parsed with the corrected event types are included. '+t.skipped+' requests did not supply a countable timeline. Edge and miss counts describe observed outcomes.')+
      table(['Field','Present','Share','Missing'],Object.entries(v.counts).map(([k,n])=>[k,n,pp(n/Math.max(1,v.events)),['edge','play_miss'].includes(k)?'—':v.events-n]))+
      table(['Pitch / conditions','Present','Missing'],Object.entries(v.conditions).map(([k,n])=>[k,n,v.games-n])))+
    note(fmt(v.scored)+' score transitions reconciled, '+fmt(v.formerly)+' potential double counts and '+fmt(v.rejected)+' conflicts. No commentary or delivery payloads enter training.'))
  }
  if(study){
   s+=panel('Player behaviour · chronological test',chip('Research only')+
    note('Trained through June 2025. Calibration and weighting use separate quarters. The 2026 test excludes free hits and the last nine runs of a chase. No Sportradar training rows.')+
    stat('Service CPU time',a.process31.cpu_seconds+' s')+stat('Peak working set',a.process31.peak+' MiB')+stat('Inference checks',fmt(study.parity))+
    table(['Group','Fit','Calibration','Weight fit','Test','Original Brier','Trial Brier','Original log loss','Trial log loss'],Object.entries(study.cohorts).map(([g,m])=>[g,fmt(m.fit),fmt(m.cal),fmt(m.blend),fmt(m.test),dec(m.existing.Champion.brier),dec(m.combined.brier),dec(m.existing.Champion.loss),dec(m.combined.loss)]))+
    Object.entries(study.cohorts).map(([g,m])=>details(g+' · components',table(['Candidate','Raw Brier','Calibrated','Log loss','Weight'],Object.entries(m.models).map(([k,v])=>[k,dec(v.before.brier),dec(v.after.brier),dec(v.after.loss),pp(m.combined.weights[k])]))+
      note('Next run class · '+pp(m.run.prior.hit)+' → '+pp(m.run.full.cal.hit)+' · calibration error '+pp(m.run.prior.ece)+' → '+pp(m.run.full.cal.ece)))).join('')+
    details('Second-half 2026 · rolling and fixed windows',table(['Window','Count','Simple MAE','Original','Calibrated','Interval coverage'],Object.entries(study.windows).filter(([k,v])=>v.n).map(([k,v])=>[k,v.n,num(v.naive,2),num(v.original,2),num(v.candidate,2),pp(v.updated_coverage)])))+
    note('Experimental T20 challenger. Effective weight in published forecasts is zero. Sixth Sense is statistical. The language reviewer does not vote.'))
   const cycleRows=Object.entries(a.cycles31||{})
   if(cycleRows.length)s+=panel('Automatic learning · archive only',note('Each recalculation freezes its weights before later dates. Live validation remains separate.')+
    cycleRows.map(([g,z])=>details(g+' · '+z.completed+' scored cycles',note(z.held||('Through '+z.through+' · '+fmt(z.n)+' attempts'))+
    table(['Fit through','Reason','Fit','Later','Before Brier','After Brier','Log loss before','After','Weights'],z.cycles.slice().reverse().map(x=>[x.cut,x.reason,x.fit,x.out[0],...x.out.slice(1).map(v=>x.out[0]?dec(v/x.out[0]):'—'),x.weights.map(x=>pp(x)).join(' / ')])))).join(''))
  }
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
  bind39(root)
  const get38=id=>root.querySelector('#'+id+'38')
  if(get38('go')){
   const ask=async q=>{
    const res=await fetch('/api/beta',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'X-Crease-Client':'web','Content-Type':'application/json'},body:JSON.stringify({op:'time38',...q})})
    if(!res.ok)throw Error()
    return res.json()
   }
   get38('find').onclick=async()=>{
    const dest=get38('matches')
    try{
     const v=await ask({term:get38('term').value.trim()})
     dest.innerHTML=v.players.length?v.players.map(([id,name])=>'<div class="actions wrap"><span>'+esc(name)+' · '+esc(id)+'</span><button data-bat38="'+esc(id)+'">Player</button><button data-arm38="'+esc(id)+'">Bowler</button></div>').join(''):note('No registry match.')
     dest.querySelectorAll('button').forEach(b=>b.onclick=()=>{get38(b.dataset.bat38?'a':'b').value=b.dataset.bat38||b.dataset.arm38})
    }catch{dest.innerHTML=note('Player register unavailable.')}
   }
   get38('go').onclick=async()=>{
    const dest=get38('result'),clock=get38('clock').value
    get38('go').disabled=true
    try{
     const v=await ask({pid:get38('a').value.trim(),bowler:get38('b').value.trim(),g:get38('g').value,day:get38('day').value,clock:clock?String(Date.parse(clock+'Z')/1000):''})
     if(v.empty){dest.innerHTML=note('No eligible player record was available at this cutoff.');return}
     const rates=(rows,ground=false)=>table(['Window',ground?'Innings':'Games',ground?'Legal balls':'Attempts','Dismissals','Runs','Runs / ball','Out / 100'],rows)
     const trend=s=>s.state+(Number.isFinite(s.z)?' · z '+num(s.z,2):'')
     dest.innerHTML=note('Last match '+v.asof.game+' · '+v.asof.end+' · version available '+stamp(v.asof.available))+
      stat('Batting',trend(v.shifts.bat))+stat('Bowling',trend(v.shifts.bowl))+
      (v.pair?stat('Direct matchup',v.pair_change.state)+stat('Older / two-year attempts',v.pair_change.old[1]+' / '+v.pair_change.new[1])+stat('Bowler trend',trend(v.opponent))+rates(v.pair)+note('Current competition · '+(v.competition||'Unknown'))+rates([v.competition_pair])+details('Recent encounters',table(['Date','Attempt ID','Bat runs','Dismissal'],v.last)):'')+
      details('Batting windows',rates(v.windows.bat))+details('Bowling windows',rates(v.windows.bowl))+
      details('Role changes by year',table(['Year','Bat attempts','Out','Bat runs','Bowled','Wickets','Conceded'],v.seasons))+
      details('Technical observations',v.technique.length?table(['Season','Role','Evidence','Count','Runs','Wickets'],v.technique):note('No eligible linked observations for this cutoff.'))+
      details('Recent sequences',table(['Day','Attempt ID','Role','Runs','Dismissal'],v.recent))+
      details('Most recent venue · '+(v.sites.find(x=>x[1]===v.site)?.[0]||'Unknown'),rates(v.ground,true)+table(['Season','Innings','Samples','Legal balls','Wickets','Runs'],v.ground_seasons))
     try{
      const g=get38('g').value
      const z=await api39({pid:get38('a').value.trim(),other:get38('b').value.trim(),format:g,day:get38('day').value,clock:clock?String(Date.parse(clock+'Z')/1000):''})
      const extra=z.formats?.[g]
      if(extra)dest.innerHTML+=details('Partnerships and playing conditions',table(['Partner','Stands','Legal balls','Runs','After wicket'],extra.partners.map(p=>[p.partner,p.stands,p.legal,p.runs,p.starts_after_wicket]))+
       Object.entries(extra.splits).map(([label,rows])=>details(label,table(z.split_columns,rows))).join('')+note(z.split_scope))
     }catch{dest.innerHTML+=note('Extended splits unavailable.')}
    }catch{dest.innerHTML=note('Check the player IDs, format and date. Knowledge time cannot be in the future.')}
    finally{get38('go').disabled=false}
   }
  }

  const load32=root.querySelector('#load32')
  if(load32&&a.commentary32?.study?.rows)load32.onclick=async()=>{
   const view=root.querySelector('#curve32')
   load32.disabled=true
   try{
    const body={op:'training',pid:root.querySelector('#player32').value,role:root.querySelector('#role32').value,day:root.querySelector('#before32').value}
    const res=await fetch('/api/beta',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'X-Crease-Client':'web','Content-Type':'application/json'},body:JSON.stringify(body)})
    if(!res.ok)throw Error()
    const doc=await res.json()
    view.innerHTML=note((doc.name||doc.id)+' · '+doc.games+' prior games. Counts are team outcomes while this player was present. Boundary rate is smoothed with a Jeffreys prior.')+
     table(['Group','Month','Situation','Attempts','Off bat','Dots','Boundaries','Wickets','Boundary rate'],doc.rows.map(x=>[...x.slice(0,-1),pp(x.at(-1))]))
   }catch{view.innerHTML=note('Check the archive ID, role and date.')}
   finally{load32.disabled=false}
  }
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

export async function updates31(root,{esc,note,chip,panel,stat,title,login,when,fmt}){
 async function ask(body){
  const r=await fetch('/api/beta',{method:'POST',credentials:'same-origin',cache:'no-store',
    headers:{'X-Crease-Client':'web','Content-Type':'application/json'},body:JSON.stringify(body)})
  if(r.status===401)login()
  if(!r.ok)throw Error('Update unavailable. Check the owner session and approved manifest.')
  return r.json()
 }
 const u=await ask({op:'updates31'})
 root.innerHTML=title('Private updates')+
  panel('Installed release',chip(u.ok?'File checks passed':'Check files')+stat('Database check','Passed')+
   stat('Schema',u.schema)+stat('Free space',fmt(u.free)+' MiB')+note('SHA-256 · '+u.version))+
  panel('Local staging',chip(u.status)+stat('Changed files',u.changes)+
   (u.candidate?note('Candidate · '+u.candidate)+note('Last action · '+when(u.at)):'')+
   note('Only a locally approved, hash-matched code release can be installed here. A verified encrypted backup precedes the switch. Three health checks confirm the release. A failed startup restores the previous code.')+
   note('Data migrations and runtime changes require separate offline review. No remote downloads or browser uploads.')+
   (u.approval?'<label><input type="checkbox" id="confirm31"> I approve this release and a brief interruption of live processing.</label><button id="deploy31" disabled>Back up and install</button>':'')+
   '<button id="refresh31">Refresh status</button><p role="status" id="status31"></p>')
 root.querySelector('#refresh31').onclick=()=>location.reload()
 if(u.approval){
  const btn=root.querySelector('#deploy31'),status=root.querySelector('#status31')
  root.querySelector('#confirm31').onchange=e=>btn.disabled=!e.target.checked
  btn.onclick=async()=>{
   btn.disabled=true
   try{const v=await ask({op:'deploy31',approval:u.approval});status.textContent=v.status+' · Refresh after startup to verify the installed version.'}
   catch(e){status.textContent=e.message}
  }
 }
}

export function openPlayers({esc,note,panel,table,when},root){
 root.innerHTML='<h1>Player intelligence</h1><form id="find33"><input maxlength="70" placeholder="Name or Cricsheet ID" aria-label="Player"><input type="date" aria-label="Before date"><button>Search</button></form><div id="list33"></div><div id="card33"></div>'
 const form=root.querySelector('#find33'),list=root.querySelector('#list33'),card=root.querySelector('#card33')
 let seq=0
 async function load(term,fmt=''){
 const id=++seq
 card.textContent='Loading history…'
 try{
 const res=await fetch('/api/beta',{method:'POST',cache:'no-store',headers:{'X-Crease-Client':'web','Content-Type':'application/json'},body:JSON.stringify({op:'players33',term,fmt,cut:form.elements[1].value||'2099-01-01'})})
 if(!res.ok)throw Error()
 const a=await res.json()
 if(id!==seq)return
 list.innerHTML=panel('Cricsheet archive',note(a.count[0]+' IDs · '+a.count[1]+' roster entries · '+when(a.count[2]))+a.found.map(([pid,name,n])=>'<button data-player="'+esc(pid)+'">'+esc(name)+' · '+esc(pid)+' ('+n+')</button>').join(' '))
 list.querySelectorAll('button').forEach(b=>b.onclick=()=>{form.elements[0].value=b.dataset.player;load(b.dataset.player)})
 if(!a.windows){card.textContent=a.found.length?'Select a player. Up to 60 results.':'No matching ID or name';return}
 const headers=['Period','Games','Runs','Faced','Avg','SR','Boundary %','Legal','Wkts','Economy','Bowl dot %']
 card.innerHTML=a.formats.map(f=>'<button data-format="'+esc(f)+'">'+esc(f)+'</button>').join('')+
 panel(esc(a.fmt||'No eligible games'),note('See Automatic learning for 3, 5, 10 and 20-game form trials. Completed eligible games before the selected date. Small samples are uncertain. New form features have zero production weight. Live player and commentary links require verified identities and permissions.')+table(headers,a.windows))+
 panel('Recent changes',note('Latest ten appearances versus the previous ten with a recorded ball. Approximate uncertainty across match rates. Batting uses runs per ball faced, bowling uses runs conceded per legal ball. Fewer than 20 appearances are withheld.')+table(['Role','Rate','Change','Low','High'],a.shift||[])+table(['Role','Split','Rate statistic','Change','Half-life in appearances'],a.breaks35||[])+note('Half-life screen tests the last 5, 8 or 10 appearances. An exploratory change needs an absolute statistic above 3.5.'))+panel('Player estimates · research only',table(['Group','Role','Last','Matches','Weighted balls','Event %','Posterior SD in pp','Runs / ball','Boundary or dot %','Fitted half-life'],a.ability35||[])+note('Only through complete earlier cohorts. Batting uses outs and boundaries, bowling uses wickets and dots.'))+panel('Year by year',table(headers,a.years))+panel('Last 20 games · direct encounters',note('Wicket events include run-outs. Runs are off the bat.')+table(['Role','Opponent','ID','Attempts','Runs','Dots','Wicket events'],a.pairs)+table(['Role','Event','Count'],a.events))+
 panel('Ground history',table(headers,a.venues))+panel('Competitions',table(headers,a.competitions))+panel('Match history',table(['End','ID','Name','Team','Fixture','Runs','Faced','Legal','Wickets'],a.history))
 card.querySelectorAll('button').forEach(b=>b.onclick=()=>load(term,b.dataset.format))
 }catch{card.textContent='Player history unavailable. Check your owner session and date.'}
 }
 form.onsubmit=e=>{e.preventDefault();load(form.elements[0].value.trim())}
 load('')
}
