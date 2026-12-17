// Private page. Every read uses the local cache. No provider calls, keys or cross-session state here.
const filters=['All','Live','Upcoming','Completed']
const list=a=>Array.isArray(a)?a:[]
const clock=t=>Number.isFinite(t)&&t>0?new Date(t*1000).toLocaleString('en-GB',{timeZone:'Asia/Kolkata'})+' IST':'Unavailable'
const show=v=>v==null||v===''?'—':v
const ms=v=>Number.isFinite(v)&&v>=0?v.toFixed(1)+' ms':'Unavailable'
const stale=t=>!Number.isFinite(t)||Date.now()/1000-t>90||Date.now()/1000-t< -2
const expired=r=>!Number.isFinite(r.expires)||r.expires<=Date.now()/1000
const league=r=>[r.league,r.format,{male:'Men',female:'Women'}[r.gender]].filter(Boolean).join(' · ')
const scopes={current:'Remaining in current over',current_total:'Current over total',next:'Next over',innings:'Innings total',chase:'Reach target',match:'First team wins'}
const horizon=k=>scopes[k]||(/^\d+$/.test(k)?'Next '+k+' overs':k.replace('checkpoint_','Score at over '))
const stylesheet='<style>'+
 '#majorOwner{overflow-wrap:anywhere}#majorOwner :is(.actions,.row){flex-wrap:wrap}'+
 '#majorOwner .match strong{font-size:18px;letter-spacing:-.4px}#majorOwner .chip{max-width:100%;white-space:normal}'+
 '#majorOwner .majorStatus{display:flex;align-items:center;gap:9px;flex-wrap:wrap;margin-bottom:16px}'+
 '#majorOwner .majorNav{gap:18px}#majorOwner .majorNav button{font-size:13px}#majorOwner .majorSource{margin-top:18px}'+
 '#majorOwner .majorScroll{max-height:340px;overflow:auto}#majorOwner .majorScroll .scroll{margin:0}'+
 '#majorOwner .majorText td{white-space:normal;vertical-align:top}#majorOwner .majorText td:first-child{min-width:110px}'+
 '#majorOwner .majorScore{font-weight:700;letter-spacing:-.7px;font-size:23px;margin:12px 0}'+
 '#majorOwner .majorBadge{color:var(--blue)}#majorOwner summary{font-weight:600;padding:4px 0}'+
 '#majorOwner .stat b{text-align:right}#majorOwner .metrics .stat b{text-align:left}'+
 '#majorOwner .majorWarning{color:var(--blue);font-size:13px}#majorOwner .majorBtns{gap:6px}'+
 '@media(max-width:560px){#majorOwner .stat{display:grid}#majorOwner .stat b{text-align:left}#majorOwner .metrics .stat{display:flex;flex-direction:column}#majorOwner .majorNav{gap:13px}}'+
 '</style>'

export async function openMajor({esc,note,chip,panel,stat,title,table,guard,login,icon,empty,pct,num,home=false}){
 let forms,forecast,reason=''
 if(typeof document.createElement==='function'){
  if(!home)forms=await import('/evidence-form.js')
  forecast=await import('/forecast17.js')
 }
 const ui={esc,note,chip,panel,stat,title,table,icon,empty,pct,num,admin:!home}
 const action=home?'matchCentre':'major'
 let box,data,query={page:1,filter:home?'Live':'All',fixture:0},tick=0,expiry=0,version=0,failed=false
 const button=(label,k,v,cls='')=>'<button type="button" data-'+k+'="'+esc(v)+'" class="'+cls+'">'+esc(label)+'</button>'
 const link=(label,page)=>button(label,'page',page)
 const warning=s=>'<p class="majorWarning">'+esc(s)+'</p>'
 const fold=(id,label,body)=>'<details data-fold="'+id+'"><summary>'+esc(label)+'</summary>'+body+'</details>'
 const trial=d=>note('Owner-reported trial ends '+(d.trial_end||'2026-12-30')+' · €29/month after trial. Automatic renewal '+(d.renewal||'unconfirmed')+'. The trial worker stops at midnight IST as 30 December begins. Review renewal with Sportmonks. Pausing this feed leaves billing unchanged.')
 function controls(d){
  const s=d.study||{}
  const polling=d.enabled===true
  const refresh=button('Refresh cache view','major','refresh')
  const toggle=button(polling?'Pause Major':'Resume Major','major',polling?'pause':'resume')
  return title('Sportmonks Major','<div class="actions">'+link('Live API setup','Activation')+link('Back to Admin','Admin')+'</div>')+
   '<div class="majorStatus">'+chip('Owner only')+chip('Single source','majorBadge')+chip(d.status||'Awaiting status')+chip(polling?'Polling enabled':'Polling off')+refresh+toggle+'</div>'+
   (d.last_error?warning('Last issue · '+d.last_error):'')+
   '<div class="pair">'+panel('Connection',stat('Last successful sync',clock(d.last_ok))+stat('Sportmonks calls today',show(d.requests_today))+
   stat('Remaining on last endpoint',show(d.remaining))+(d.reset?stat('Limit resets',clock(d.reset)):'')+
   stat('Polling interval',polling&&d.poll_seconds?d.poll_seconds+' s':'—')+stat('HTTP round trip',ms(d.http_ms))+
   (d.cost?stat('Trial weather checks today',d.cost.weather)+stat('Shared feeds today',d.cost.shared+' / '+(d.cost.limit||'Off'))+
    stat('All services · local monthly estimate','₹'+num(d.cost.estimate,3)+' / ₹'+d.cost.cap)+
    stat('Fixed fees and provisions','₹'+num(d.cost.fixed,2))+stat('Metered use','₹'+num(d.cost.metered,3))+
    stat('Budget alert at '+d.cost.alert+'%',d.cost.level)+note('INR estimates include declared commitments. Check external renewal charges separately. Server and ChatGPT are outside this budget.'):'')+
   note('All times use India Standard Time. Views share the local cache. Provider quotas, licence limits and caches apply. Pause Major stops both.'),'wave')+
   panel('Trial and validation',trial(d)+stat('Independently verified matches',show(s.verified)+' / '+(s.target||75))+
   (s.shadow!=null?stat('Single-source matches',s.shadow):'')+
   note('An internal check does not establish independent verification. Single-source results earn no credit in the prospective study.')+
   '<div class="actions">'+link('Live validation lab','Laboratory')+'</div>','shield')+'</div>'
 }
 function mast(d){
  const f=d.feed||{},ok=d.status==='Connected'&&!f.stale&&!d.last_error,rate=f.period_seconds||d.poll_seconds
  return title('Match centre')+
   '<div class="majorStatus feed17">'+chip('Sportmonks · '+d.status,ok?'on17':'majorBadge')+
   '<span>Live check · '+esc(clock(d.last_ok))+'</span>'+chip('Single source')+

   (f.http?'<span>HTTP '+esc(f.http)+' · '+esc(ms(f.http_ms))+'</span>':'')+
   (d.enabled&&rate?'<span>Checks every '+esc(rate)+' s</span>':'')+'</div>'+
   (!ok?warning(d.last_error||f.error||'The live feed is '+d.status+'. Showing last known fixtures. Forecasts paused.'):'')+
   (f.aux_error?warning('Fixture update · '+f.aux_error):'')+
   (f.warning?warning(f.warning):'')+(f.in_progress?note('Refreshing the remaining live pages…'):'')
 }
 function fixtureCard(r){
  const label=r.status==='Live'&&stale(r.received)?'Stale · last live':r.status
  const w=r.worker||{}, eligible=w.eligible&&!stale(r.stamp)&&!stale(r.received)&&r.outlook?.expires>Date.now()/1000
  const current=r.status==='Live'&&!w.stale&&!stale(r.received)&&!stale(r.stamp)
  const person=current?(r.roles?
   'Inferred · '+(r.roles.striker||'Striker unconfirmed')+' vs '+(r.roles.bowler||'Bowler unconfirmed')+(r.roles.non_striker?' · Non-striker '+r.roles.non_striker:''):
   'Feed · '+(r.scorer_batter||'Batter unavailable')+' · '+(r.scorer_bowler||'Bowler unavailable')):''
  const eq=r.equation||{}
  const need=eq.lead!=null?'Batting side lead / deficit '+eq.lead:eq.required!=null?'Need '+eq.required+(eq.remaining!=null?' from '+eq.remaining+' balls':''):''
  return '<button type="button" class="match" data-fixture="'+esc(r.id)+'">'+
   '<div class="row"><span>'+esc(clock(r.start))+'</span>'+chip(label||'Unknown','majorBadge')+'</div>'+
   '<small>'+esc(league(r))+'</small><b>'+esc(r.title)+'</b>'+
   (r.score?'<strong>'+esc(r.score)+'</strong>':'')+
   (r.score&&r.status==='Live'&&!current?'<small>Last provider report · unconfirmed</small>':'')+
   '<span>'+esc(r.venue||'Venue pending')+'</span>'+
   (r.provider_status&&r.status==='Live'?'<small>'+esc(r.provider_status)+' · '+esc(clock(r.received))+'</small>':'')+
   (r.result?'<small>'+esc(r.result)+'</small>':'')+
   (person?'<span>'+esc(person)+'</span>':'')+(need?'<small>'+esc(need)+'</small>':'')+
   (eligible&&r.outlook.matchup?'<small>'+esc(r.outlook.matchup+' prior pair attempts')+'</small>':'')+
   (r.status==='Live'?'<small>'+esc(eligible?'Research · wicket '+pct(r.outlook.wicket,2):(w.reason||w.state||'Forecast pending'))+'</small>':'')+
   (eligible&&r.outlook.review?'<small>'+esc('AI review · '+r.outlook.review)+'</small>':'')+
   '<div class="row"><span>View fixture</span>'+icon('arrow')+'</div></button>'
 }
 function catalogue(d){
  const counts=d.counts||{}, page=d.page||1, pages=Math.max(1,d.pages||1)
  const coverage=list(d.coverage), missing=list(d.missing)
  const total=d.total??list(d.rows).length
  const pager='<div class="row pager"><span>'+esc(total)+(total===1?' fixture':' fixtures')+' · Page '+esc(page)+' of '+esc(pages)+'</span><div>'+
   (page>1?button('Previous','major-page',page-1):'')+(page<pages?button('Next','major-page',page+1):'')+'</div></div>'
  const opts=(key,values,txt)=>'<label>'+esc(txt)+'<select name="'+key+'"><option value="">All</option>'+values.map(v=>'<option value="'+esc(v)+'" '+(query.criteria?.[key]===v?'selected':'')+'>'+esc(v)+'</option>').join('')+'</select></label>'
  const filter='<form data-fixture-search class="actions"><label>Search<input maxlength="110" name="text" placeholder="Team, ground or event" value="'+esc(query.criteria?.text||'')+'"></label>'+
   opts('league',coverage.map(x=>x.name).filter(Boolean),'Competition')+opts('format',['T20','ODI','Test','List A','First-class','T10','Hundred'],'Format')+
   opts('gender',['male','female','Unknown'],'Category')+'<label>Date · IST<input type="date" name="day" value="'+esc(query.criteria?.day||'')+'"></label>'+
   '<button type="submit" class="primary">Apply</button>'+button('Reset filters','major','clear')+'</form>'
  const w=d.activity||{}
  const count=w.live!=null?note(w.live+' live · '+w.updating+' updating · '+w.eligible+' eligible · '+w.partial+' partial · '+w.stale+' stale · '+w.deferred+' deferred · '+w.planned_seconds+' s planned'+
      (Object.keys(w.reasons||{}).length?' · '+Object.entries(w.reasons).map(([k,n])=>n+' × '+k).join(' · '):'')):''
  const stops=list(d.rows).map(x=>x.outlook?.expires).filter(t=>t>Date.now()/1000)
  if(stops.length)expiry=setTimeout(()=>{if(box.isConnected)draw()},Math.max(1,Math.ceil(Math.min(...stops)*1000-Date.now())+1))
  const noLive=home&&query.filter==='Live'&&!counts.Live&&!Object.values(query.criteria||{}).some(Boolean)
  const quietOK=d.status==='Connected'&&!d.last_error&&d.feed?.quiet===true&&!d.feed?.in_progress
  const quiet=noLive?'<article class="quiet17"><div>'+icon('ball',26)+'</div><div><h3>'+esc(quietOK?'No live matches returned':'Live status unavailable')+'</h3>'+
    note(quietOK?'No live fixtures in the latest Sportmonks response for this plan. The worker keeps checking.':'The feed cannot confirm which matches are in progress.')+'</div></article>'+
    (list(d.soon).length?'<div class="row up17"><h2>Up next</h2>'+button('All upcoming','major-filter','Upcoming')+'</div><div class="grid">'+d.soon.map(fixtureCard).join('')+'</div>':''):''
  return (home?mast(d):controls(d))+
   '<div class="tabs sectiontabs majorNav" aria-label="Filter by fixture status">'+
   (home?filters.slice(1):filters).map(k=>button((k==='Completed'?'Results':k)+(counts[k]!=null?' ('+counts[k]+')':''),'major-filter',k,query.filter===k?'active':'')).join('')+'</div>'+
   (home?fold('search','Search and filters · IST',filter):filter)+(!home||counts.Live?count:'')+
   (noLive?quiet:pager+'<div class="grid">'+list(d.rows).map(fixtureCard).join('')+'</div>')+
   (!noLive&&!list(d.rows).length?empty('No '+(query.filter==='All'?'':query.filter.toLowerCase()+' ')+'fixtures in the local cache for this view.'):'')+
   (pages>1?pager:'')+
   (home?note('Times in IST · Access limited to the licensed feed. API round trip is not stadium delay. Historical matches are under Replays.') :
   '<div class="majorSource">'+panel('Competition coverage',
    note('The cache records competitions returned during discovery. An absent fixture does not establish a plan restriction.')+
    fold('coverage','Competitions returned ('+coverage.length+')',coverage.length?
     '<div class="majorScroll">'+table(['Competition','Fixtures'],coverage.map(r=>[r.name??r,show(r.count)]))+'</div>':note('No coverage records yet.'))+
    fold('missing','Priority competitions yet to be seen ('+missing.length+')',note(missing.join(' · ')||'No outstanding names reported.')),'grid')+'</div>')
 }
 function timings(f,r){
  return stat('Received locally',clock(f.received))+stat('Fixture updated',clock(f.updated))+
   stat('Last delivery update',clock(f.stamp))+stat('Delivery occurred',clock(f.event_time))+
   stat('Event to receipt',f.event_time&&Number.isFinite(f.delay_seconds)&&f.delay_seconds>=0?num(f.delay_seconds,2)+' s':'Unavailable')+
   stat('Model calculation',ms(r.calculation_ms))+note('Provider delay requires an event timestamp. An edit time or request duration cannot substitute for it.')
 }
 function scores(f){
  const periods=list(f.periods),events=list(f.events),last=events.at(-1)
  const card=periods.length?table(['Innings','Team','Runs','Wickets','Overs'],periods.map(p=>[p.innings,p.team,show(p.runs),show(p.wickets),show(p.overs)])):''
  let rows=stat('Toss',show(f.toss))+stat('Batting team',show(f.batting_team))+(f.target!=null?stat('Target',f.target):'')
  if(f.extras!=null)rows+=stat('Innings extras',f.extras)
  if(f.status==='Live'&&!stale(f.received)&&!stale(f.stamp))rows+=stat('Current batter',show(f.scorer_batter))+stat('Current bowler',show(f.scorer_bowler))
  if(last)rows+=stat('Last recorded delivery',last.bowler+' to '+last.batter)
  if(f.result)rows+=stat('Result',f.result)
  const sections=[
   ['lineup',f.xi_confirmed?'Playing XI and listed substitutes':'Listed players · XI unconfirmed',['Team','Player','Role'],list(f.lineup).map(b=>[b.team,b.player,[b.substitute===true?'Substitute':'',b.captain?'Captain':'',b.keeper?'Keeper':''].filter(Boolean).join(' · ')||'—'])],
   ['batting','Batting',['Innings','Team','Player','Runs','Balls','4s','6s'],list(f.batting).map(b=>[b.innings,b.team,b.player,b.runs,b.balls,b.fours,b.sixes])],
   ['bowling','Bowling',['Innings','Team','Player','Overs','Runs','Wickets'],list(f.bowling).map(b=>[b.innings,b.team,b.player,b.overs,b.runs,b.wickets])]
  ]
  const log=events.length?fold('events','Last '+Math.min(events.length,18)+' deliveries · current innings',
   table(['Attempt','Batter','Bowler','Bat','Extras','Total','Event'],events.slice(-18).reverse().map(b=>[b.seq,b.batter,b.bowler,b.bat,b.extras,b.runs,[b.wicket?'Wicket':'',b.wide?'Wide':'',b.noball?'No ball':''].filter(Boolean).join(' · ')||'—']))):''
  return panel('Scorecard',card+rows+log+sections.filter(a=>a[3].length).map(([id,label,keys,items])=>fold(id,label,table(keys,items.map(a=>a.map(show))))).join('')+
   (!log?note('No delivery log available here.'):'')+note('Only fields supplied for this fixture are shown. A squad list alone cannot confirm a playing XI.'),'ball')
 }
 function outlook(f,r){
  const p=r.forecast||{}, engines=list(p.engines)
  const allowed=data.enabled===true&&f.status==='Live'&&f.eligible===true&&f.consistent===true&&!list(f.diagnostics).length&&
   !stale(f.received)&&!stale(f.stamp)&&!stale(r.issued)&&!expired(r)&&
   r.status==='Single-source research'&&r.independent===false&&r.credit===0&&p.checked===true&&p.independent===false
  let body=note('Single-source analysis · no independent verification. Forecasts can be withheld even if the score is current.')
  if(!allowed){
   let why=f.status!=='Live'?'Only an eligible live innings can generate a forecast.':
    !data.enabled?'Polling is paused.':stale(f.received)?'The cached live fixture has expired.':
    list(f.diagnostics).join(' · ')||(stale(f.stamp)?'A fresh delivery update is required.':
    expired(r)&&r.issued?'The research estimate has expired.':r.reason||'No current validated estimate for this position.')
   return panel('Forecast withheld',body+warning(why),'shield')
  }
  // Remove expiring estimates even if a refresh stalls or the worker stops.
  const deadline=Math.min(f.received+90,f.stamp+90,r.issued+90,r.expires)
  expiry=setTimeout(()=>{if(box.isConnected)draw()},Math.max(1,Math.ceil(deadline*1000-Date.now())+1))
  body+=stat('Internal checks','Passed')+stat('Recorded at',clock(r.issued))+stat('Valid until',clock(r.expires))+stat('After attempts',show(r.position))
  if(p.method)body+=stat('Selected wicket method',p.method)
  if(p.wicket!=null)body+=stat('Next delivery · wicket',pct(p.wicket,2))
  if(p.movement){
   const m=p.movement,signed=n=>(Math.abs(n)<0.005?'0.00':(n>0?'+':'')+n.toFixed(2))
   body+='<h4>Since the previous forecast</h4>'+note(clock(m.issued)+' · '+m.score+' runs, '+m.lost+' wickets, '+m.legal+' legal balls in '+m.attempts+' attempts.')
   if(Number.isFinite(m.innings))body+=stat('Innings estimate change',signed(m.innings)+' runs')
   if(Number.isFinite(m.wicket_pp))body+=stat('Wicket chance change',signed(m.wicket_pp)+' percentage points')
  }
  body+=note('New delivery data updates the local model. Weather and news are shown as context until their predictive value is validated.')
  if(p.ensemble_wicket!=null)body+=stat('Ensemble · wicket',pct(p.ensemble_wicket,2))
  if(p.disagreement!=null)body+=stat('Engine spread',num(p.disagreement*100,2)+' percentage points')
  if(engines.length)body+=table(['Engine','Wicket chance'],engines.map(e=>[e.name,pct(e.wicket,2)]))
  const ball=Object.entries(p.ball||{}).filter(([,v])=>Number.isFinite(v))
  if(ball.length)body+='<h4>Next delivery · total runs</h4>'+table(ball.map(([k])=>k),[ball.map(([,v])=>pct(v))])
  const models=Object.entries(p.ball_engines||{}).filter(([,v])=>!!v)
  if(ball.length&&models.length)body+=fold('ballEngines','Next delivery by engine',
   table(['Engine',...ball.map(([k])=>k)],models.map(([e,prob])=>[e,...ball.map(([k])=>pct(prob[k]))])))
  const horizons=Object.entries(p.horizons||{}).filter(([,v])=>v&&Number.isFinite(v.value)&&['runs','probability'].includes(v.unit))
  if(horizons.length)body+=table(['Horizon','Estimate','Interval','Spread','Method'],horizons.map(([k,v])=>{
   const unit=n=>v.unit==='probability'?pct(n):num(n)
   const label=k==='match'&&v.team1?v.team1+' win':horizon(k)
   return [label,unit(v.value)+(v.unit==='runs'?' runs':''),v.low!=null&&v.high!=null?unit(v.low)+'–'+unit(v.high):'—',
    Number.isFinite(v.spread)?(v.unit==='probability'?num(v.spread*100)+' pp':num(v.spread)+' runs'):'—',show(v.source)]
  }))
  const match=p.horizons?.match
  if(match?.team2&&Number.isFinite(match.win2))body+=stat(match.team2+' win',pct(match.win2))+stat('Regulation tie',pct(match.tie))
  const comparisons=horizons.flatMap(([k,v])=>Object.entries(v.candidates||{}).map(([e,n])=>[horizon(k),e,
   v.unit==='probability'?pct(n):num(n)]))
  if(comparisons.length)body+=fold('models','Horizon estimates by engine',table(['Horizon','Engine','Estimate'],comparisons))
  const warnings=horizons.filter(([,v])=>v.warning)
  if(warnings.length)body+=warning(warnings.map(([k,v])=>horizon(k)+' · '+v.warning).join(' / '))
  const withheld=Object.entries(p.withheld||{})
  if(withheld.length)body+=fold('withheld','Unavailable horizons',table(['Horizon','Reason'],withheld.map(([k,v])=>[horizon(k),v])))
  if(p.news_used===false&&p.weather_used===false)body+=note('News and weather have not adjusted this estimate.')
  return panel('Research forecast',body+note('Only eligible horizons are shown. Estimates are uncertain and cannot be promoted from this view.'),'bars',chip('Single source'))
 }
 function diagnostics(m){
  if(!Object.keys(m).length)return ''
  const byEngine=Object.entries(m.engines||{}),cal=list(m.calibration),scoreErrors=Object.entries(m.errors||{})
  const labels=[...byEngine.map(([k,v])=>['Wicket · '+k,v]),['Ball',m.ball],['Chase',m.chase],['Match',m.match],...Object.entries(m.ball_engines||{}),...Object.entries(m.chase_engines||{})].filter(([,v])=>v?.n)
  const perf=labels.length?fold('perf','Performance by engine and outcome',table(['Outcome / engine','N','Brier','Log loss'],
   labels.map(([k,v])=>[k,v.n,num(v.brier,5),num(v.log_loss,5)]))):''
  const errors=scoreErrors.length?fold('errors','Run forecast errors',table(['Horizon','N','Mean absolute error'],scoreErrors.map(([k,v])=>[horizon(k),show(m.counts?.[k]),num(v,2)]))):''
  const engineErrors=Object.entries(m.candidate_errors||{})
  const candidates=engineErrors.length?fold('candidateErrors','Run errors by engine',table(['Horizon / engine','Mean absolute error'],engineErrors.map(([k,v])=>[k,num(v,2)]))):''
  const calibration=cal.length?fold('calibration','Wicket calibration',table(['N','Mean forecast','Observed rate'],cal.map(v=>[v.n,pct(v.mean),pct(v.rate)]))):''
  return panel('Research results',stat('Recorded forecasts · latest sequence',show(m.forecasts))+stat('Scored wicket predictions',show(m.scored))+
   stat('Unclocked outcomes',show(m.unclocked))+stat('Late / missed',show(m.late)+' / '+show(m.missed))+
   stat('Wicket Brier score',num(m.brier,5))+stat('Wicket log loss',num(m.log_loss,5))+perf+errors+candidates+calibration+
   note('Metrics cover the latest uninterrupted sequence. The retained count includes earlier sequences. Only time-ordered checks are eligible. Single-source results earn no independent study credit.')+
   (m.news_ablation==null&&m.weather_ablation==null?note('News and weather comparisons are unavailable for this source.') :''),'shield')
 }
 function situationView(f,r){
  const q=f.situation||{},s=q.state,w=f.worker||{},p=f.preparation||{}
  let body=stat('Feed',w.state||f.provider_status||f.status)+stat('Lineup last seen',clock(w.lineup_at))
  const g=f.ground_history||p.ground
  if(g)body+=fold('ground-history','Ground history · '+(g.n||0)+' earlier matches',
    note(g.summary||g.reason||'No suitable history')+(g.calendar?.length?
      table(['Year','Matches','First median','Chase median'],g.calendar.map(y=>[y.year,y.games,y.first.median,y.second?.median??'—']))+
      note('Calendar years by format and category. Chases may finish early. Today’s strip can differ.'):''))
  if(w.reason||w.experiment_error)body+=note(w.reason||w.experiment_error)
  if(f.status==='Completed')body+=(!home?stat('Publications retained · whole match',f.published??'Unknown'):'')+
   note('Result from Sportmonks. Independent result verification pending.')+
   (f.results?.length?fold('results','Result history',table(['Receipt','Status','Score'],f.results.map(x=>[clock(x.received),x.status,x.score]))):'')
  if(f.status==='Upcoming')body+=note(p.note||'Awaiting advance preparation. Lineups and matchups are provisional.')+
   (p.at?stat('Prepared',clock(p.at))+stat('Earlier ground matches',p.ground?.n??'Unknown')+
    Object.entries(p.teams||{}).map(([k,v])=>stat(k,v.join(' ')||'No prior sample')).join('')+(!home?stat('Linked player profiles',Object.keys(p.players||{}).length):''):'')
  if(!s)return panel('Match context',body,'clock')
  body+=stat('Rules',s.rules.scope)+stat('Field restrictions',s.rules.restrictions)+
   (s.lead!=null?stat('Batting side · lead / deficit',s.lead):'')+
   (s.status&&s.legal!=null?stat('Legal deliveries',s.legal):'')+
   (s.required!=null&&s.remaining!=null&&!s.terminal?stat('Chase',s.required+' from '+s.remaining+' legal balls')+stat('Required per '+s.unit,num(s.required_rate,2)):'')+
   (s.rules.revised?note('Provider revision. Forecasts suspended. No local DLS calculation.'):'')+
   (s.free_hit?chip('Free hit'):'')+
   (s.stand!=null?stat('Partnership runs',s.stand):'')+
   (f.status==='Live'&&!stale(s.stamp)&&!stale(s.received)?stat('Next pair if known',[s.striker||'Unknown',s.bowler||'Unknown'].join(' · '))+
     stat('Hand and bowling style',[s.hand||'Unknown',s.style||'Unknown'].join(' · ')):'')
  const x=q.result
  if(x&&q.expires>Date.now()/1000&&data.enabled&&!expired(r)&&r.forecast?.checked&&!stale(f.stamp)&&!stale(f.received)){
   const b=x.model,h=x.features,j=x.joint?.marginals
   body+=stat('Experimental revision',q.revision+' · '+clock(q.issued))+
    stat('Archive players',x.linkage.linked+' linked')+stat('Prior direct attempts',h.pair_n??'Unknown')+
    stat('Sampled batting depth',h.depth??'Unknown')+stat('Sampled bowling options',h.bowling_options??'Unknown')+
    (b.status==='Shadow'?stat('Baseline → experimental wicket',pct(x.baseline,3)+' → '+pct(b.wicket,3))+note('Active model terms · '+b.used.join(', ')):note(b.reason))+
    (j?fold('joint','Joint delivery experiment',stat('Extras',pct(j.extras,2))+stat('Legal delivery',pct(j.legal,2))+stat('Runs and wicket together',pct(j.wicket_and_runs,3))+
      note('These overlapping events come from the same joint distribution. The main forecast uses separate reviewed run estimates.')):'')+
    (x.paths?.innings?fold('paths','Experimental innings paths',stat('Average final score',num(x.paths.innings.mean,1))+stat('10th–90th percentiles',x.paths.innings.low+' – '+x.paths.innings.high)+
     note(x.paths.trials+' simulations. Uncalibrated ranges.')):'')+
    note(x.excluded)
  }else if(!home&&f.status==='Live')body+=note(q.status||'No experimental output')
  if(q.history?.length)body+=fold('revisions','Publication history',table(['Baseline','Revision','Issued','Trigger'],q.history.map(x=>[x.base,x.revision,clock(x.issued),x.changes.join(' · ')])))
  return panel('Match context',body,'clock')
 }
 function detail(d){
  const f=d.detail,back=button('Fixture list','fixture',0)
  if(!f||f.id!==query.fixture)return title('Fixture unavailable',back)+note('This fixture has left the cache or access changed.')
  const r=f.research||{},metrics=r.metrics||{},issues=list(f.diagnostics)
  if(home&&f.status==='Live'){
   // Keep stale text and outputs out even if this tab is hidden during a poll.
   const now=Date.now()/1000
   const deadlines=[f.received+90,f.stamp+90,r.issued+90,r.expires,r.forecast?.review?.expires,
    f.comparison_until,f.pitch?.expires,...list(f.weather).map(w=>w.received+1800),
    ...list(f.pitch?.reports).map(x=>x.expires)].filter(t=>Number.isFinite(t)&&t>now)
   if(deadlines.length)expiry=setTimeout(()=>{if(box.isConnected)draw()},Math.max(1,Math.ceil((Math.min(...deadlines)-now)*1000)+1))
  }
  const label=f.status==='Live'&&stale(f.received)?'Stale · last live':f.status
  const fix=f.recovery||{}
  const monitor=f.status==='Live'&&(fix.since||fix.attempted||fix.restored)?
   panel('Delivery checks',
    (fix.since?warning('Forecast paused · '+(fix.reason||'Awaiting complete card'))+note('Latest provider score is provisional. No missing balls inferred.'):
     note('Delivery sequence reconciled. Forecasts still require fresh supported data.'))+
    stat('Latest provider response',clock(f.received)+(stale(f.received)?' · stale':''))+
    stat('Last reconciled score · historical',fix.good_score&&fix.good_at?fix.good_score+' · first received '+clock(fix.good_at):'Awaiting a timestamped complete card')+
    stat('Last recovery request',fix.attempted?clock(fix.attempted)+' · '+show(fix.result):'No separate request yet')+
    (fix.since?stat('Checking since',clock(fix.since))+stat('Next retry eligible',fix.next_try?clock(fix.next_try):'Next shared sweep'):'')+
    (fix.restored?stat('Last recovery',clock(fix.restored)):'')+
    note('Checks use one source. Times show local receipt and request times.'),'clock'):''
  let evidence=stat('Corrections',show(f.corrections))+stat('Duplicates',show(f.duplicates))+stat('Gaps',show(f.gaps))+
   stat('Updates skipped between checks',show(f.missed_updates))+
   (issues.length?warning(issues.join(' · ')):'')+timings(f,r)
  const intelligence=list(r.intelligence).filter(a=>Array.isArray(a)&&a.length===2&&
    (!home||f.status!=='Live'||!stale(f.received)||!['Weather','News','Experts','Pitch'].includes(a[0])))
  if(home)evidence=stat('Received locally',clock(f.received))+
   (f.status==='Live'?stat('Last delivery update',clock(f.stamp))+
    note('Single source. An update timestamp does not confirm when a ball was bowled.'):
    note('Sportmonks · '+label))
  return title(f.title,'<div class="actions">'+back+(home?'':button('Refresh cache view','major','refresh'))+'</div>')+
   '<div class="majorStatus">'+chip('Sportmonks · '+f.id)+chip('Single source','majorBadge')+chip(label)+
   (f.provider_status!==f.status&&f.provider_status?chip(f.provider_status):'')+chip(d.status||'Awaiting status')+'</div>'+
   (d.last_error?warning('Last issue · '+d.last_error):'')+
   note([league(f),f.venue,clock(f.start)].filter(Boolean).join(' · '))+
   (f.score?'<div class="majorScore">'+esc(f.score)+'</div>':'')+
   (f.score&&f.status==='Live'&&(fix.since||stale(f.received)||stale(f.stamp))?note('Unconfirmed provider report received '+clock(f.received)):'')+
   monitor+(forecast?forecast.matchReview(ui,d,f,r):'')+
   (forecast?.timeline35?forecast.timeline35(ui,f):'')+
   (forecast?.auditPanel?forecast.auditPanel(ui,d,f):'')+
   (forecast?.pitchPanel?forecast.pitchPanel(ui,f.pitch,
     f.status==='Live'&&d.enabled&&d.status==='Connected'&&!stale(f.received)?intelligence.find(([name,v])=>name==='Weather'&&typeof v==='string'&&v.includes('Open-Meteo'))?.[1]:''):'')+
   '<div class="pair"><div>'+scores(f)+
   panel('Source evidence',evidence,'clock')+'</div><div>'+(home?'':outlook(f,r))+
   situationView(f,r)+(home?'':diagnostics(metrics))+'</div></div>'+
   (forms?forms.evidenceForm(f):'')+
   (intelligence.length?panel('Match intelligence','<div class="majorText">'+table(['Module','Evidence'],intelligence)+'</div><a href="https://open-meteo.com/" rel="noopener noreferrer" target="_blank">Weather data by Open-Meteo</a>','pin'):'')
 }
 async function request(body){
  const requestStarted=performance.now()
  const pending=new AbortController(),timeout=setTimeout(()=>pending.abort(),10000)
  try{
   const res=await fetch(home?'/api/matches':'/api/activation',{method:'POST',credentials:'same-origin',cache:'no-store',signal:pending.signal,
    headers:{'X-Crease-Client':'web','Content-Type':'application/json'},body:JSON.stringify(body)})
   if(res.status===401){if(!box||box.isConnected)login();throw Error('Please sign in again')}
   if(!res.ok){const msg=await res.json().catch(()=>({}));throw Error('Fixture cache · HTTP '+res.status+' · '+(msg.error||'Request failed'))}
   const json=await res.json()
   const response=json.major||json
   if(response?.build||home)response.local_ms=performance.now()-requestStarted
   return response
  }finally{clearTimeout(timeout)}
 }
 function draw(){
  clearTimeout(expiry)
  const opened=[...box.querySelectorAll('details[open]')].map(t=>t.dataset.fold)
  const focus=box.contains(document.activeElement)?document.activeElement:null
  const key=focus&&Object.keys(focus.dataset)[0],value=key&&focus.dataset[key]
  const scrolls=[...box.querySelectorAll('.scroll,.majorScroll')].map(n=>[n.scrollLeft,n.scrollTop])
  box.innerHTML=stylesheet+(failed?
   title('Match centre',button('Retry','major','refresh'))+warning(reason+' · Last good poll '+clock(data?.last_ok)+'. Forecasts are hidden until a successful refresh.'):
   query.fixture?detail(data):catalogue(data))
  for(const elem of box.querySelectorAll('details'))if(opened.includes(elem.dataset.fold))elem.open=true
  box.querySelectorAll('.scroll,.majorScroll').forEach((n,i)=>{if(scrolls[i])n.scrollTo(...scrolls[i])})
  if(key)[...box.querySelectorAll('button')].find(el=>el.dataset[key]===value)?.focus({preventScroll:true})
 }
 function schedule(){
  clearTimeout(tick)
  const wait=!data?.enabled?60000:!query.fixture?20000:data.detail?.status==='Live'?10000:60000
  tick=setTimeout(()=>{
   if(!box.isConnected)return
   if(document.hidden||document.querySelector('dialog[open]')||document.activeElement?.closest?.('[data-fixture-search],[data-whatif]')){schedule();return}
   update(query,null,true)
  },wait)
 }
 async function update(next,control=null,background=false){
  clearTimeout(tick)
  const id=++version
  try{
   const payload=await request(control||{action,...next})
   if(version!==id||!box.isConnected)return
   data=payload;query=next;failed=false
   draw()
   if(!background)window.scrollTo(0,0)
  }catch(e){
   if(version!==id||!box.isConnected)return
   failed=true;reason=e.message
   draw()
   if(!background)throw e
  }finally{if(version===id&&box.isConnected)schedule()}
 }
 data=await request({action,...query})
 return root=>{
  root.innerHTML='<section id="majorOwner" aria-label="Private Sportmonks fixtures"></section>'
  box=root.firstElementChild
  if(forecast)forecast.wire(box)
  if(forms)forms.wireEvidence(box,request,()=>update(query))
  box.addEventListener('submit',e=>{
   if(!e.target.matches('form[data-fixture-search]'))return
   e.preventDefault()
   guard(()=>update({page:1,fixture:0,filter:query.filter,criteria:Object.fromEntries(new FormData(e.target))}))
  })
  box.addEventListener('click',e=>{
   const b=e.target.closest('button')
   if(!b||b.dataset.page)return
   guard(async()=>{
    const d=b.dataset
    if(d.majorFilter&&filters.includes(d.majorFilter))return update({...query,page:1,filter:d.majorFilter,fixture:0})
    if(d.major==='clear')return update({page:1,filter:query.filter,fixture:0})
    if(d.majorPage)return update({...query,page:Number(d.majorPage)})
    if(d.fixture!==undefined)return update({...query,fixture:Number(d.fixture)})
    if(d.major==='refresh')return update(query)
    if(!home&&(d.major==='resume'||d.major==='pause')){
     const enabled=d.major==='resume'
     if(!confirm(enabled?
      'Resume private owner-only Sportmonks trial polling for research? I have permission to use this data. The saved provider permissions and actual quotas apply. Requests stop before 30 December 2026. Automatic renewal and billing settings stay unchanged.':
      'Pause Sportmonks Major polling? This does not cancel the subscription or change automatic renewal.'))return
     return update({page:1,filter:'All',fixture:0},{action:'majorControl',enabled,confirm:true})
    }
   })
  })
  draw()
  schedule()
 }
}


export async function openBeta(ui){
 const {root,title,esc,chip,note,panel,empty}=ui
 const forecast=await import('/forecast17.js')
 const sections={Live:'Live matches',Upcoming:'Upcoming',Completed:'Results',Replay:'Match examples'}
 let section='Live',fixture=0,page=1,sample='',serial=0,timer,hide,pending,disposed=false
 const button=(label,key,value,active=false)=>'<button type="button" data-'+key+'="'+esc(value)+'" class="'+(active?'active':'')+'">'+esc(label)+'</button>'
 root.innerHTML='<section id="betaCentre" data-beta><div class="mast35"><div class="eyebrow35">CRICKET INTELLIGENCE</div><h1>Match centre</h1><p>Scores, ball-by-ball updates and the next five overs.</p></div>'+'<div class="tabs sectiontabs cases17" data-sections></div><div data-content></div></section>'
 const box=root.firstElementChild,nav=box.querySelector('[data-sections]'),body=box.querySelector('[data-content]')
 forecast.wire(box)
 const end=()=>{disposed=true;clearTimeout(timer);clearTimeout(hide);pending?.abort();serial++}
 const age=t=>!Number.isFinite(t)?'Receipt time unavailable':clock(t)+' · '+Math.max(0,Math.floor(Date.now()/1000-t))+'s ago'
 function fixtureView(data){
   const f=data.detail
   const back=button('Back to '+sections[section],'open',0)
   if(!f)return back+empty('Match status changed. Refresh the list.')
   const r=f.review,roles=f.roles||{},eq=f.equation||{}
   const has=!!r&&f.valid_until>Date.now()/1000
   const score=panel(f.title,note([f.league,f.format,f.venue].filter(Boolean).join(' · '))+
    '<h2>'+esc(f.score||f.result||clock(f.start))+'</h2>'+note('Last received '+age(f.received)+(section==='Live'&&(stale(f.received)||stale(f.stamp))?' · Stale data':''))+
    (f.result?note(f.result):'')+(f.target?note('Target '+f.target):'')+
    (eq.lead!=null?note('Lead '+eq.lead):'')+
    (!has&&section==='Live'?note('Striker · '+(roles.striker||'Unknown')+' · Non-striker · '+(roles.non_striker||'Unknown')+' · Bowler · '+(roles.bowler||'Unknown')):''))
   const extra=()=>forecast.timeline35(ui,f)+forecast.betaConditions(ui,f)
   const pause=()=>back+score+forecast.sense35(ui,{...f,reason:r?'Waiting for a fresh forecast.':f.reason},null)+extra()
   if(!has)return pause()
   hide=setTimeout(()=>{if(box.isConnected)body.innerHTML=pause()},Math.max(0,f.valid_until*1000-Date.now()))
   return back+note('Last received '+age(f.received)+' · Single source · Sportmonks')+forecast.betaForecast(ui,r)+extra()
 }
 function listing(d){
   const offline=!d.enabled?note('Feed '+d.status+'. Scores below may be delayed. Forecasts paused.'):''
   const cards=d.rows.map(f=>panel(f.title,note([f.league,f.format,f.venue].filter(Boolean).join(' · '))+
     '<h2>'+esc(section==='Upcoming'?clock(f.start):f.score||'Score pending')+'</h2>'+note(f.result||'Received '+age(f.received)+(section==='Live'&&(stale(f.received)||stale(f.stamp))?' · Stale data':''))+button('View match','open',f.id))).join('')
   return offline+(cards?'<div class="fixtures35">'+cards+'</div>':empty(d.enabled?'No matches in this section for covered competitions.':'Feed unavailable.'))+
     '<div class="actions">'+(page>1?button('Previous','pg',page-1):'')+(page<d.pages?button('Next','pg',page+1):'')+'</div>'
 }
 async function load(refresh=false){
   clearTimeout(timer);pending?.abort()
   if(!refresh)clearTimeout(hide)
   if(disposed||!box.isConnected)return
   const id=++serial
   nav.innerHTML=Object.entries(sections).map(([k,v])=>button(v,'section',k,k===section)).join('')
   const demo=section==='Replay'
   const controls=demo?'<div class="actions wrap">'+button('IPL · early innings','sample','early',sample==='early')+button('IPL · 49 balls left','sample','late',sample==='late')+'</div>'+
    forecast.archiveCredit:''
   if(!demo&&!ui.live){body.innerHTML=panel(sections[section],note('Sharing is awaiting permission. Explore a historical match while live access is unavailable.')+button('Explore a match example','section','Replay'));return}
   if(!refresh)body.innerHTML=controls+empty('Loading…')
   pending=new AbortController()
   const deadline=setTimeout(()=>{if(id===serial)pending.abort()},7000)
   try{
     const response=await fetch('/api/matches',{method:'POST',credentials:'same-origin',cache:'no-store',signal:pending.signal,
       headers:{'X-Crease-Client':'web','Content-Type':'application/json'},body:JSON.stringify(demo?{action:'reviewCase',sample}:{action:'matchCentre',filter:section,page,fixture})})
     if(id!==serial||!box.isConnected)return
     if(response.status===401){end();body.innerHTML='';return ui.login()}
     if(!response.ok)throw Error()
     const data=await response.json()
     if(id!==serial||!box.isConnected)return
     const open=[...body.querySelectorAll('details[open]')].map(el=>el.dataset.preserve)
     clearTimeout(hide)
     body.innerHTML=demo?controls+forecast.betaForecast(ui,data.review)+forecast.betaConditions(ui,null):fixture?fixtureView(data.major):listing(data.major)
     if(refresh)for(const el of body.querySelectorAll('details[data-preserve]'))el.open=open.includes(el.dataset.preserve)
   }catch{
     if(id===serial)clearTimeout(hide)
     if(id===serial)body.innerHTML=controls+empty('Unable to confirm access or load the current match. Estimates hidden.')+button('Retry','retry',1)
   }finally{
     clearTimeout(deadline)
     if(!disposed&&id===serial&&!demo)timer=setTimeout(()=>load(true),section==='Live'?12000:60000)
   }
 }
 box.addEventListener('click',e=>{
   const d=e.target.closest('button')?.dataset
   if(!d||d.jump17)return
   if(d.section){section=d.section;page=1;fixture=0;sample='early'}
   else if(d.sample)sample=d.sample
   else if(d.open!==undefined)fixture=Number(d.open)
   else if(d.pg)page=Number(d.pg)
   else if(!d.retry)return
   if(d.open!==undefined)box.scrollIntoView({block:'start'})
   load()
 })
 await load()
 return {dispose:end}
}

