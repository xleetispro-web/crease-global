// Private page. Every read uses the local cache. No provider calls, keys or cross-session state here.
const filters=['All','Live','Upcoming','Completed']
const list=a=>Array.isArray(a)?a:[]
const clock=t=>Number.isFinite(t)&&t>0?(globalThis.CG50?.time?.(t)||new Date(t*1000).toLocaleString()):'—'
const show=v=>v==null||v===''?'—':v
const ms=v=>Number.isFinite(v)&&v>=0?v.toFixed(1)+' ms':'Unavailable'
const stale=t=>!Number.isFinite(t)||Date.now()/1000-t>90||Date.now()/1000-t< -2
const updateAge54=t=>Number.isFinite(t)&&t>0&&Date.now()/1000>=t?
 'Last delivery update '+clock(t)+' · '+Math.floor(Date.now()/1000-t)+' s old':'Delivery update time unavailable'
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

export async function openMajor({esc,note,chip,panel,stat,title,table,guard,login,icon,empty,pct,num,home=false,simple=false}){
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
 const trial=d=>note('Private access ends '+(d.access_end||d.trial_end||'Review required')+' · €29/month after trial. Automatic renewal '+(d.renewal||'unconfirmed')+'. The trial worker stops at midnight IST as 30 December begins. Review renewal with Sportmonks. Pausing this feed leaves billing unchanged.')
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
   (r.score&&r.status==='Live'&&!current?'<small>Last provider report · unconfirmed · '+esc(updateAge54(r.stamp))+'</small>':'')+
   '<span>'+esc(r.venue||'Venue pending')+'</span>'+
   (r.provider_status&&r.status==='Live'?'<small>'+esc(r.provider_status)+' · '+esc(clock(r.received))+'</small>':'')+
   (r.result?'<small>'+esc(r.result)+'</small>':'')+
   (person?'<span>'+esc(person)+'</span>':'')+(need?'<small>'+esc(need)+'</small>':'')+
   (eligible&&r.outlook.matchup?'<small>'+esc(r.outlook.matchup+' prior pair attempts')+'</small>':'')+
   (r.status==='Live'?'<small class="estimate34">'+esc(eligible?'Research · wicket '+pct(r.outlook.wicket,2):(w.reason||w.state||'Forecast pending'))+'</small>':'')+
   (eligible&&r.outlook.review?'<small class="estimate34">'+esc('AI review · '+r.outlook.review)+'</small>':'')+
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
  const noLive=(home||simple)&&query.filter==='Live'&&!counts.Live&&!Object.values(query.criteria||{}).some(Boolean)
  const quietOK=d.status==='Connected'&&!d.last_error&&d.feed?.quiet===true&&!d.feed?.in_progress
  const quiet=noLive?'<article class="quiet17"><div>'+icon('ball',26)+'</div><div><h3>'+esc(quietOK?'No live matches returned':'Live status unavailable')+'</h3>'+
    note(quietOK?'Sportmonks returned no live fixtures for this account. Other competitions may be playing. Live checks continue automatically.':'The feed cannot confirm which matches are in progress.')+'</div></article>'+
    (simple&&quietOK?note('Next check · '+clock(d.feed.next_attempt)+(missing.length?' · Not seen in this feed · '+missing.slice(0,3).join(', '):'')):'')+
    (list(d.soon).length?'<div class="row up17"><h2>Up next</h2>'+button('All upcoming','major-filter','Upcoming')+'</div><div class="grid">'+d.soon.map(fixtureCard).join('')+'</div>':''):''
  const waiting54=d.feed?.between_checks===true&&d.feed.next_attempt>Date.now()/1000
  const summary=simple?title('Matches',button('Refresh','major','refresh'))+
   note((d.status==='Connected'&&!d.feed?.stale?'Last live check · '+clock(d.last_ok):
    waiting54?'Between scheduled checks · Last empty sweep '+clock(d.last_ok)+' · Next check '+clock(d.feed.next_attempt)+'. Live status unconfirmed. Showing saved fixtures.':
    'Feed delayed · '+(d.last_error||d.status||'No successful live check yet')+'. Review the connection in APIs. Displaying the last known schedule.')+
    ' · Times use your selected time zone.'):''
  return (simple?summary:home?mast(d):controls(d))+
   (home?'':button('Audit latest forecasts','audit56',0)+button('Saved matches','fixtures57',1))+
   '<div class="tabs sectiontabs majorNav" aria-label="Filter by fixture status">'+
   (home?filters.slice(1):filters).map(k=>button((k==='Completed'?'Results':k)+(counts[k]!=null?' ('+counts[k]+')':''),'major-filter',k,query.filter===k?'active':'')).join('')+'</div>'+
   (home||simple?fold('search','Search and filters · IST',filter):filter)+(!simple&&(!home||counts.Live)?count:'')+
   (noLive?quiet:(simple&&!total?'':pager)+'<div class="grid">'+list(d.rows).map(fixtureCard).join('')+'</div>')+
   (!noLive&&!list(d.rows).length?empty('No '+(query.filter==='All'?'':query.filter.toLowerCase()+' ')+'fixtures in the local cache for this view.'):'')+
   (pages>1?pager:'')+(simple?'<details data-fold="technical"><summary>Advanced · feed, coverage and validation</summary>'+count+controls(d):'')+
   (home?note('Times in IST · Access limited to the licensed feed. API round trip is not stadium delay. Historical matches are under Replays.') :
   '<div class="majorSource">'+panel('Competition coverage',
    note('The cache records competitions returned during discovery. An absent fixture does not establish a plan restriction.')+
    fold('coverage','Competitions returned ('+coverage.length+')',coverage.length?
     '<div class="majorScroll">'+table(['Competition','Fixtures'],coverage.map(r=>[r.name??r,show(r.count)]))+'</div>':note('No coverage records yet.'))+
    fold('missing','Priority competitions yet to be seen ('+missing.length+')',note(missing.join(' · ')||'No outstanding names reported.')),'grid')+'</div>')+
   (simple?'</details>':'')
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
  // A disputed prefix temporarily clears the provisional metrics, not the issue history.
  const reviewHold=f.status==='Live'&&(f.consistent===false||f.recovery?.since||
   !Number.isSafeInteger(metrics.forecasts)||(metrics.observations===0&&metrics.forecasts===0&&r.status==='Withheld'))
  const knownCount=k=>Number.isSafeInteger(metrics[k])&&metrics[k]>=0?show(metrics[k]):'—'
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
   (f.toss||f.xi_confirmed?note([f.toss?'Toss · '+f.toss:'',f.xi_confirmed?'Playing XI confirmed':'Playing XI not announced','Received '+clock(f.received)].filter(Boolean).join(' · ')):'')+
   (home?'':button('Forecast audit','audit56',f.id))+
   (!home&&f.status==='Live'&&Number.isSafeInteger(f.published)&&f.published>=0?
    note('Whole match · '+f.published+' private publications retained'+(Number.isSafeInteger(f.publication_sequences)&&f.publication_sequences>1?' across '+f.publication_sequences+' sequences':'')+'. Includes earlier issues, even when ineligible for scoring.'):'')+
   (!home&&f.status==='Live'?note(reviewHold?'Private feed · Checking the delivery sequence. Forecast counts unavailable until the next consistent update.':
    'Private feed · '+knownCount('forecasts')+' published · '+knownCount('scored')+' timed outcomes · '+knownCount('unclocked')+' without event time · '+knownCount('missed')+' missed attempts · '+knownCount('late')+' late · latest sequence only. Public visibility is set in Domains. Independent credit requires a separate verified outcome.'):'')+
   (f.score&&f.status==='Live'&&(fix.since||stale(f.received)||stale(f.stamp))?note(updateAge54(f.stamp)+' · Unconfirmed provider report received '+clock(f.received)):'')+
   (forecast?forecast.matchReview(ui,d,f,r):'')+
   (forecast?.timeline35?f.status==='Live'&&fix.good_at&&!fix.since&&stale(f.stamp)&&!list(f.commentary).length?
    note('Last score reconciled. Waiting for a fresh delivery. Provider commentary text unavailable.'):forecast.timeline35(ui,f):'')+
   (simple?'<details data-fold="analysis"><summary>Advanced · evidence and model diagnostics</summary>':'')+monitor+
   (forecast?.auditPanel?forecast.auditPanel(ui,d,f):'')+
   (forecast?.pitchPanel?forecast.pitchPanel(ui,f.pitch,
     f.status==='Live'&&d.enabled&&d.status==='Connected'&&!stale(f.received)?intelligence.find(([name,v])=>name==='Weather'&&typeof v==='string'&&v.includes('Open-Meteo'))?.[1]:''):'')+
   '<div class="pair"><div>'+scores(f)+
   panel('Source evidence',evidence,'clock')+'</div><div>'+(home?'':outlook(f,r))+
   situationView(f,r)+(home||reviewHold?'':diagnostics(metrics))+'</div></div>'+
   (forms?forms.evidenceForm(f):'')+
   (intelligence.length?panel('Match intelligence','<div class="majorText">'+table(['Module','Evidence'],intelligence)+'</div><a href="https://open-meteo.com/" rel="noopener noreferrer" target="_blank">Weather data by Open-Meteo</a>','pin'):'')+
   (simple?'</details>':'')
 }
 // Independent arithmetic over the private snapshot, never a second outcome source.
 function checkLedger58(r,f){
  const verify=b=>{if(!b)throw Error('Ledger changed or inconsistent. Refresh the list.')}
  verify(r.schema==='private-audit-57'&&/^[0-9a-f]{64}$/.test(r.snapshotId)&&r.fixture===f.fixture&&
   r.raw===f.count&&r.allIssues===r.raw&&r.entries.length===r.raw&&r.independent===null)
  let last=-1
  const first=new Map(),excluded=new Map()
  for(const row of r.entries){
   const key=row.innings+'/'+row.targetAttempt
   verify(Number.isSafeInteger(row.seq)&&row.seq>last)
   last=row.seq
   if(!first.has(key))first.set(key,last)
   verify(row.firstSeq===first.get(key))
   if(row.excluded)excluded.set(row.excluded,(excluded.get(row.excluded)||0)+1)
   else verify(row.seq===row.firstSeq&&['observed','timed'].includes(row.category)&&[0,1].includes(row.wicket))
  }
  verify(first.size===r.unique&&Object.keys(r.excluded).length===excluded.size)
  for(const [k,n] of excluded)verify(n===r.excluded[k])
  function score(rows,get,reported){
   let b=0,l=0,w=0
   for(const row of rows){
    const p=get(row),y=row.wicket
    verify(Number.isFinite(p)&&p>=0&&p<=1)
    b+=(p-y)**2;l-=Math.log(Math.max(1e-15,y?p:1-p));w+=y
   }
   const n=rows.length
   verify(n===reported.n&&w===reported.positive)
   if(n)verify(Math.abs(b/n-reported.brier)<1e-10&&Math.abs(l/n-reported.logLoss)<1e-10)
  }
  for(const group of ['observed','timed']){
   const rows=r.entries.filter(d=>d.category===group&&!d.excluded),stats=r[group]
   score(rows,d=>d.selected,stats.champion)
   const names=new Set(rows.flatMap(d=>Object.keys(d.votes)))
   verify(names.size===Object.keys(stats.engines).length)
   for(const name of names){
    const same=rows.filter(d=>Object.hasOwn(d.votes,name)),v=stats.engines[name]
    score(same,d=>d.votes[name],v);score(same,d=>d.selected,v.sameChampion)
   }
  }
  const {entries,...summary}=r
  return summary
 }
 async function compare58(el,list){
  if(home||!el.open)return
  const rows=[],start=Date.now()
  const close=button('Close','close56',1)
  el.innerHTML=close+'<p role="status"></p>'
  const status=el.querySelector('[role=status]')
  el.style.width='min(94vw, 1160px)';el.style.maxWidth='94vw'
  for(const f of list){
   if(!el.open||!el.contains(status))return
   status.textContent='Checking '+(rows.length+1)+' of '+list.length+' · #'+f.fixture
   try{
    const snapshot=await request({action:'snapshot57',fixture:f.fixture,first:0,offset:0})
    rows.push(checkLedger58(snapshot,f))
   }catch(e){
    status.textContent='Stopped at #'+f.fixture+' · '+e.message+' No combined report issued.'
    return
   }
  }
  if(!el.open||!el.contains(status))return
  const fmt=x=>Number.isFinite(x)?x.toFixed(6):'—'
  const sum=fn=>rows.reduce((v,x)=>v+fn(x),0)
  const counts=r=>[r.raw,r.unique,r.observed.champion.n,r.observed.champion.positive,r.timed.champion.n,r.receiptAfterExpiry]
  const tabs=['Issues','Sources','Wicket Brier','Wicket log loss','Run errors','Next ball','Timed','All horizons','All engines']
  const models=['Issued',...new Set(rows.flatMap(r=>Object.keys(r.observed.engines)))]
  const keys=[...new Set(rows.flatMap(r=>Object.keys(r.horizons)))]
  // A result market and a runs projection have different units, even in the same innings.
  const horizons=keys.filter(k=>rows.some(r=>Number.isFinite(r.horizons[k]?.ae)))
  function pooled(read,field){
   const cells=rows.map(read).filter(z=>z?.n>0&&Number.isFinite(z[field]))
   const n=cells.reduce((s,z)=>s+z.n,0)
   return [cells.length,n,n?fmt(cells.reduce((s,z)=>s+z.n*z[field],0)/n):'—']
  }
  function metricTable(i){
   if(i===7){
    return table(['Forecast','Matches','n','Run MAE','Brier','Log loss'],keys.map(k=>{
     const get=r=>r.horizons[k],ae=pooled(get,'ae'),br=pooled(get,'brier')
     const name=k==='match'?'Winner / tie (3 outcomes)':k==='chase'?'Target reached (binary)':horizon(k)
     return [name,ae[0]||br[0],ae[1]||br[1],ae[2],br[2],pooled(get,'logLoss')[2]]
    }))
   }
   return table(['Wicket · unknown timing','Matches','n','Brier','Log loss','Paired issued Brier','Paired issued loss'],models.map((name,j)=>{
    const get=r=>j?r.observed.engines[name]:r.observed.champion
    const same=r=>j?get(r)?.sameChampion:get(r)
    return [name,...pooled(get,'brier'),pooled(get,'logLoss')[2],pooled(same,'brier')[2],pooled(same,'logLoss')[2]]
   }))
  }
  const labels=['#','Issued','Targets','Unknown time','Wickets¹','Timed','Late¹','Excluded by reason']
  function show(i){
   let cols=labels,build=r=>[...counts(r),Object.entries(r.excluded).map(([k,n])=>k+' '+n).join(' · ')]
   if(i===1){
    cols=['#','App · model · engine · format · issued / observed / timed','Pair / records','Snapshot']
    build=r=>[r.editions.map(v=>[v.app,v.model,v.engine,v.format,v.gender,v.issued+'/'+v.observed.champion.n+'/'+v.timed.champion.n].filter(Boolean).join(' ')).join(' · '),r.roleCounts.pair+'/'+r.roleCounts.recorded,r.snapshotId.slice(0,16)]
   }
   if(i===2||i===3){
    cols=['#',...models];build=r=>models.map((m,j)=>{
     const z=j?r.observed.engines[m]:r.observed.champion
     return z?.n?fmt(i===2?z.brier:z.logLoss)+' / '+z.n:'—'
    })
   }
   if(i===4){
    cols=['#',...horizons.map(horizon)]
    build=r=>horizons.map(k=>{const z=r.horizons[k];return z?.n&&Number.isFinite(z.ae)?z.ae.toFixed(3)+' / '+z.n:'—'})
   }
   if(i===5){
    cols=['#','Observed n','Brier sum','Log loss','Timed n','Brier sum','Log loss']
    build=r=>['observed ball','timed ball'].flatMap(k=>{const z=r.horizons[k];return [z?.n||0,fmt(z?.brier),fmt(z?.logLoss)]})
   }
   if(i===6){
    cols=['#','Timed n','Wickets','Brier','Log loss','Independent']
    build=r=>{const z=r.timed.champion;return [z.n,z.positive,fmt(z.brier),fmt(z.logLoss),'Not established']}
   }
   el.innerHTML=close+' '+button('Save private summary','report58',1)+note(rows.length+' matches · '+sum(r=>r.raw)+' issued · '+sum(r=>r.observed.champion.n)+' timing unknown · '+sum(r=>r.timed.champion.n)+' timed · Sportmonks only')+
    tabs.map((t,j)=>button((i===j?'✓ ':'')+t,'tab58',j)).join(' ')+
    note('¹ Unknown event time only. Wicket scores and run MAE show descriptive value / n. First targets only. No independent verification.')+
    (i>=7?note('Weighted by eligible observations across versions. Repeated horizons within one match are dependent. This is not an accuracy certification.')+metricTable(i):table(cols,rows.map(r=>[r.fixture,...build(r)])))
   for(const b of el.querySelectorAll('[data-tab58]'))b.onclick=()=>show(Number(b.dataset.tab58))
   el.querySelector('[data-report58]').onclick=()=>{
    const a=document.createElement('a')
    a.download='Crease-private-summary-'+start+'.json'
    a.href=URL.createObjectURL(new Blob([JSON.stringify({start,rows})],{type:'application/json'}))
    a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000)
   }
   el.scrollTop=0
  }
  show(0)
 }
 async function inspect56(id,first=0,offset=0,full=false){
  if(home)return
  const report=await request(id===null?{action:'auditFixtures57'}:{action:full?'snapshot57':'audit56',fixture:id,first,offset})
  if(!box.isConnected)return
  let el=box.querySelector('dialog[data-ledger]')
  if(!el){
   el=document.createElement('dialog')
   el.dataset.ledger='1'
   el.setAttribute('aria-label','Private forecast audit')
   el.addEventListener('close',()=>el.remove())
   box.append(el)
  }
  if(id===null){
   el.innerHTML=button('Close','close56',1)+note('Saved publications · Sportmonks · newest first')+
    (report.fixtures.map(f=>button('#'+f.fixture+' · '+f.count+' issues','audit56',f.fixture)).join(' ')||note('No retained publications'))
   if(report.fixtures.length){
    el.insertAdjacentHTML('beforeend',button('Check every saved match','all58',1))
    el.querySelector('[data-all58]').onclick=()=>compare58(el,report.fixtures)
   }
   if(!el.open)el.showModal()
   el.scrollTop=0
   return
  }
  const r=report, rows=Object.entries, n=x=>Number.isFinite(x)?x.toFixed(6):'—'
  const go=(label,limit,page)=>button(label,'audit56',[r.fixture,limit,page].join(','))
  function group(label,z){
   const a=z.champion
   if(!a.n)return note(label+' · Unavailable — 0 eligible samples')
   return '<h3>'+esc(label)+'</h3>'+note(a.n+' attempts · '+a.positive+' wickets / '+(a.n-a.positive)+' non-wickets · Brier '+n(a.brier)+' · log loss '+n(a.logLoss))+
    table(['Wicket · paired','n','Brier','Log loss','Same champion'],rows(z.engines).map(([name,v])=>[name,v.n,n(v.brier),n(v.logLoss),n(v.sameChampion.brier)]))+
    fold('bins56'+label,'Calibration · dependent samples',table(['From','n','Mean forecast','Observed'],z.calibration.map(b=>[n(b.fromInclusive),b.n,n(b.expected),n(b.positive/b.n)])))
  }
  const controls=go('Whole match',0,0)+go('First 114 issues',114,0)+button('Saved matches','fixtures57',1)
  const counts=r.roleCounts
  const detail=z=>table(['Horizon','n','MAE runs','Brier','Log loss'],rows(z).map(([k,v])=>[horizon(k),v.n,n(v.ae),n(v.brier),n(v.logLoss)]))+
   (z['5']?'':note('Next 5 overs · Unavailable — 0 eligible samples'))
  const editions=(r.editions||[]).map((u,i)=>fold('version57'+i,
    [u.app||'Unknown app',u.model||'Unknown model',u.engine,u.format,u.gender,u.issued+' issued',u.observed.champion.n+' observed',u.timed.champion.n+' timed'].filter(Boolean).join(' · '),
    note('Release '+(u.release||'unrecorded')+' · '+u.chosen+' first targets. Excluded · '+JSON.stringify(u.excluded))+
    group('Timed',u.timed)+group('Observed',u.observed)+detail(u.horizons))).join('')
  if(full&&(!id||r.fixture!==id||r.raw!==r.allIssues||r.entries.length!==r.raw||
     r.entries.some((x,i)=>i&&x.seq<=r.entries[i-1].seq)||!r.snapshotId))throw Error('Incomplete snapshot. Reopen this fixture.')
  el.innerHTML='<div class="row"><b>Sportmonks · '+esc(r.fixture)+' · '+(first?'First '+first:'Whole match')+'</b>'+button('Close','close56',1)+'</div>'+
   note(r.raw+' of '+r.allIssues+' issued · '+r.unique+' unique targets · '+r.matches+' match · '+(r.scopes.map(p=>p.join(' / ')).join(' · ')||'See fixture for format'))+
   (r.raw?(full?note(r.entries.length+' issues read once · '+r.stateRows+' states · '+r.snapshotId.slice(0,16))+
    button('Save private JSON','download57',1):button('Read whole ledger','full57',r.fixture)):'')+
   (counts?note('At issue · '+counts.pair+' linked pairs · '+counts.partner+' partners · '+counts.recorded+' role records. Missing records are unknown.'):'')+
   editions+
   note('Excluded · '+(rows(r.excluded).map(([k,v])=>k+' '+v).join(' · ')||'None'))+
   note('Independent · unavailable in this single-feed ledger. No study credit.')+
   group('Single source · timed',r.timed)+group('Observed only · event time unknown',r.observed)+
   note('Compared by innings · '+rows(r.byInnings).map(([k,v])=>k+' → '+v).join(' / ')+' · '+r.receiptAfterExpiry+' untimed replies after expiry')+
   detail(r.horizons)+
   note('First published attempt, including wides and no-balls. Any team wicket. Prefix baseline = (1 + wickets lost) / (20 + attempts). Ball totals 0, 1, 2, 3, 4, 6 or other. Multiclass Brier is a sum. Other horizons are descriptive. One match cannot establish calibration or a model improvement.')+
   '<div class="majorBtns">'+controls+'</div>'+
   (full?[]:r.entries).map(v=>fold('seq'+v.seq,'#'+v.seq+' · innings '+v.innings+' · attempt '+v.targetAttempt+' · '+(v.excluded||v.category),
    '<pre style="white-space:pre-wrap;overflow-wrap:anywhere">'+esc(JSON.stringify(v,null,2))+'</pre>')).join('')+
   (offset>0?go('Previous 10',first,offset-10):'')+(!full&&offset+10<r.raw?go('Next 10',first,offset+10):'')
  if(full)el.querySelector('[data-download57]').onclick=()=>{
   const a=document.createElement('a')
   a.href=URL.createObjectURL(new Blob([JSON.stringify(r)],{type:'application/json'}))
   a.download='Crease-private-'+id+'-'+r.snapshotId.slice(0,16)+'.json'
   a.click()
   setTimeout(()=>URL.revokeObjectURL(a.href),10000)
  }
  if(!el.open)el.showModal()
  el.scrollTop=0
  el.querySelector('button')?.focus({preventScroll:true})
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
  if(simple&&!query.fixture&&box.querySelector('[data-fixture-search]:focus-within,[data-fixture-search][data-draft]')){
   // Never overwrite a search in progress. Remove short-lived estimates until refreshed.
   for(const hint of box.querySelectorAll('.match .estimate34'))hint.remove()
   return
  }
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
   if(document.hidden||document.querySelector('dialog[open]')||document.activeElement?.closest?.('[data-fixture-search],[data-whatif]')||
      (simple&&box.querySelector('form[data-draft]'))){schedule();return}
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
   delete e.target.dataset.draft
   document.activeElement?.blur?.()
   guard(()=>update({page:1,fixture:0,filter:query.filter,criteria:Object.fromEntries(new FormData(e.target))}))
  })
  box.addEventListener('click',e=>{
   const b=e.target.closest('button')
   if(!b||b.dataset.page)return
   guard(async()=>{
    if(simple){const form=box.querySelector('[data-fixture-search]');if(form)delete form.dataset.draft}
    const d=b.dataset
    if(!home&&d.close56)return b.closest('dialog')?.close()
    if(!home&&d.fixtures57)return inspect56(null)
    if(!home&&d.full57)return inspect56(Number(d.full57),0,0,true)
    if(!home&&d.audit56!==undefined)return inspect56(...d.audit56.split(',').map(Number))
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


// Separate customer projection. Opening a scorecard never spends a prediction credit.
const sections40={Home:'Match centre',Live:'Live matches',Upcoming:'Upcoming',Results:'Results',Replay:'Historical replay'}
const field40='<svg class="mx-field" aria-hidden="true" viewBox="0 0 520 400" fill="none" stroke="currentColor"><g transform="rotate(26 260 200)"><ellipse cx="260" cy="200" rx="234" ry="190" stroke-width="22" opacity=".24"/><ellipse cx="260" cy="200" rx="215" ry="174" stroke-width="2"/><ellipse cx="260" cy="200" rx="194" ry="154" stroke-dasharray="3 5"/><rect x="163" y="64" width="194" height="272" rx="97" stroke-width="2" stroke-dasharray="8 6"/><path d="M232 121h56v158h-56zM220 136h80M220 264h80M244 124h32M244 276h32" stroke-width="3"/><path d="M260 263 85 206M260 263 269 47M260 263 408 95M260 263 328 340M260 263 180 298" opacity=".66"/><g fill="currentColor"><circle cx="85" cy="206" r="5"/><circle cx="269" cy="47" r="5"/><circle cx="408" cy="95" r="5"/><circle cx="328" cy="340" r="5"/><circle cx="180" cy="298" r="5"/><circle cx="260" cy="263" r="7"/></g></g></svg>'
const now40=()=>Date.now()/1000
const start40=n=>Number.isFinite(n)&&n>0?(globalThis.CG50?.time?.(n)||new Date(n*1000).toLocaleString()):'—'
const stamp40=n=>Number.isFinite(n)&&n>0?(globalThis.CG50?.time?.(n)||new Date(n*1000).toLocaleString()):'—'
const initials40=s=>String(s).split(/\s+/).filter(w=>w&&!['women','men','the','of','and'].includes(w.toLowerCase())).slice(0,3).map(w=>w[0]).join('').toUpperCase()||'·'
const delayed40=f=>f.status==='Live'&&(stale(f.received)||stale(f.stamp)||f.paused)
const state40=f=>delayed40(f)?'Delayed':f.status==='Completed'?'Result':f.status
const label40=f=>'<span class="mx-tag '+(state40(f)==='Live'?'is-playing':delayed40(f)?'is-delay':'')+'">'+state40(f)+'</span>'
const format40=f=>[f.format,{male:'Men',female:'Women'}[f.gender]].filter(Boolean).join(' · ')
export function teams40(esc,f){
 const teams=list(f.teams).length===2?f.teams:String(f.title||'Teams pending').split(' vs ')
 return '<span class="mx-teams">'+teams.map((name,i)=>{
  const innings=list(f.periods).filter(x=>x.team===name)
  return '<span class="mx-team"><span class="mx-monogram mx-team'+i+'" aria-hidden="true">'+esc(initials40(name))+'</span><b>'+esc(name)+'</b>'+
   (innings.length?'<span class="mx-score">'+innings.map(v=>'<span>'+esc(v.runs)+'/'+esc(v.wickets)+' <small>('+esc(v.overs)+')</small></span>').join('')+'</span>':'')+'</span>'
 }).join('')+'</span>'+(!list(f.periods).length&&f.status!=='Upcoming'&&f.score?'<b>'+esc(f.score)+'</b>':'')
}
const rates40=(esc,f)=>{
 const x=f.equation||{}
 if(f.status!=='Live')return ''
 const rates=[x.target?'Target '+x.target:'',x.required!=null&&x.remaining!=null?'Need '+x.required+' from '+x.remaining:'',Number.isFinite(x.current_rate)?'CRR '+x.current_rate.toFixed(2):'',Number.isFinite(x.required_rate)?'RRR '+x.required_rate.toFixed(2):'',x.lead!=null?(x.lead<0?'Trail ':'Lead ')+Math.abs(x.lead):''].filter(Boolean)
 return rates.length?'<span class="mx-rates">'+esc(rates.join(' · '))+'</span>':''
}
const set40=f=>f.status==='Upcoming'?start40(f.start):f.result||(f.status==='Completed'?'Final score':'Received '+stamp40(f.received))
export function game40(ui,f,featured=false){
 const {esc}=ui
 return '<button type="button" class="mx-game '+(featured?'mx-feature':'')+'" data-open="'+esc(f.id)+'" data-kind="'+esc(f.status)+'">'+(featured?field40:'')+
  '<span class="mx-between">'+label40(f)+'<span>'+esc(format40(f))+'</span></span>'+
  '<span class="mx-competition">'+esc(f.league||'Competition pending')+'</span>'+teams40(esc,f)+rates40(esc,f)+
  '<span class="mx-result">'+esc(set40(f))+'</span>'+
  '<span class="mx-foot"><span>'+esc(f.venue||'Venue unconfirmed')+'</span><span class="mx-arrow" aria-hidden="true">↗</span></span></button>'
}
export function owner40(f){
 const review=f.research?.forecast?.review
 const h=f.pitch?.history
 return {...f,review,ground:h?.ground,venue_record:h,valid_until:f.research?.expires,
  roles:f.situation?.state||f.roles,
  access:{unlocked:true,eligible:!!review},reason:'Waiting for a fresh checked forecast.'}
}
export async function openBeta(ui){
 const {root,esc}=ui
 const forecast=await import('/forecast17.js')
 if(!root.isConnected)return {dispose(){}}
 let section=Object.hasOwn(sections40,ui.section)?ui.section:'Home'
 const home=()=>section==='Home'
 const filter=()=>section==='Results'?'Completed':home()?'Live':section
 let fixture=Number(ui.fixture)||0,status=filter(),sample='early',page=1,serial=0,timer,hide,pending,disposed=false
 let last='',busy=false,message='',returnY=0,deep=!!fixture
 const query=ui.competition?{league:String(ui.competition).slice(0,110)}:{}
 if(ui.competition&&home())section='Live'
 const button=(label,key,value,cls='mx-button')=>'<button type="button" data-'+key+'="'+esc(value)+'" class="'+cls+'">'+esc(label)+'</button>'
 const alert=s=>'<div class="mx-message" role="status">'+esc(s)+'</div>'
 const credit='Scores from Sportmonks · single source'
 const blank=(t,s)=>'<div class="mx-blank-card">'+forecast.glyph40('ball')+'<h3>'+esc(t)+'</h3><p>'+esc(s)+'</p></div>'
 root.innerHTML='<section id="betaCentre" data-beta><div data-content></div></section>'
 const box=root.firstElementChild,body=box.querySelector('[data-content]')
 const end=()=>{disposed=true;clearTimeout(timer);clearTimeout(hide);pending?.abort();serial++;document.removeEventListener('visibilitychange',visible)}
 const back=()=>button('← '+sections40[section],'open',0,'mx-link')
 const privateLabel=ui.owner?'<span class="mx-owner">Private view</span>':''
 const mast=(title,side='')=>'<div class="mx-between mx-mast"><h1>'+esc(title)+'</h1>'+privateLabel+side+'</div>'
 const replayLink=()=>button('Historical replay →','replay',1,'mx-link')
 const restricted=()=>mast(sections40[section])+'<div class="mx-feature mx-access">'+field40+'<small>Historical replay · IPL</small><h2>Read the next five overs</h2><p>Explore a real innings from the archive, with a ball-by-ball outlook and scoring ranges.</p>'+button('Explore a match example →','replay',1)+'</div>'+alert('Live sharing is awaiting permission. The archive is available separately.')
 function unlock(f){
   const a=f.access||{}
   if(!a.eligible||a.unlocked||f.available_until<=now40())return ''
   const action=a.remaining>0?'<details data-preserve="intent"><summary>Unlock this match</summary><p>Use 1 of your '+esc(a.remaining)+' remaining free matches. You can reopen this match at no extra cost.</p>'+button('Use 1 free match','unlock',f.id)+'</details>':button('Explore Premium','go','Premium')
   return '<section class="mx-sense"><h3>'+forecast.glyph40('lock')+'Sixth Sense AI</h3><p>Unlock the live outlook, next-ball probabilities and available scoring ranges.</p><small>'+esc(a.remaining||0)+' free matches left</small>'+action+'</section>'
 }
 function fixtureView(data){
   if(!data.detail)return back()+blank('Match unavailable','The schedule may have changed. Return to the list for the latest matches.')
   const f=ui.owner?owner40(data.detail):{...data.detail}
   f.paused=!data.enabled
   if(f.access?.premium&&Number.isFinite(f.access.expires)&&f.access.expires<=now40()){
     f.access={...f.access,premium:false,unlocked:false,eligible:false}
     delete f.weather;delete f.venue_record
   }
   const fresh=f.status==='Live'&&!delayed40(f)
   const r=fresh&&f.review&&!f.review.replay&&f.valid_until>now40()&&f.access?.unlocked===true?f.review:null
   if(!r)delete f.advanced
   const state=r?.outlook||f.roles||{}
   const players=fresh?[state.striker?'Batting · '+state.striker:'',state.non_striker?'Non-striker · '+state.non_striker:'',state.bowler?'Bowling · '+state.bowler:''].filter(Boolean).join('  /  '):''
   const names=players?'<div class="mx-players">'+esc(players)+'</div>':''
   const score='<article class="mx-game mx-feature mx-scorecard">'+field40+
    '<div class="mx-between">'+label40(f)+'<span>'+esc(league(f))+'</span></div>'+teams40(esc,f)+rates40(esc,f)+
    '<div class="mx-result">'+esc(set40(f))+'</div>'+
    '<div class="mx-foot"><span>'+esc([f.venue,f.toss?'Toss · '+f.toss:''].filter(Boolean).join(' · '))+'</span></div>'+names+'</article>'
   const why=delayed40(f)?'The last score is delayed. Forecasts will resume after a fresh update.':f.review&&!r?'Waiting for a fresh forecast.':f.reason
   const gate=fresh?unlock(f):''
   const outlook=r?forecast.betaForecast(ui,r,f):gate||forecast.sense35(ui,{...f,reason:why},null)
   return '<div class="mx-between mx-back">'+back()+privateLabel+'</div>'+score+forecast.recent40(ui,f)+
    (message?alert(message):'')+outlook+forecast.betaConditions(ui,f)+forecast.timeline35(ui,f)+forecast.detail40(ui,f)+
    '<p class="mx-note">'+credit+' · Last received '+stamp40(f.received)+'</p>'
 }
 const nav=(label,key)=>button(label,'go',key,'mx-link')
 function filters(d){
   const select=(name,title,items)=>'<select aria-label="'+esc(title)+'" data-filter="'+name+'"><option value="">'+esc(title)+'</option>'+
    [...new Set([query[name],...items].filter(Boolean))].map(v=>'<option value="'+esc(v)+'"'+(query[name]===v?' selected':'')+'>'+esc(({male:'Men',female:'Women'})[v]||v)+'</option>').join('')+'</select>'
   const all=[...list(d.rows),...list(d.soon),...list(d.recent)]
   return '<div class="mx-filters">'+select('league','All competitions',[...list(d.coverage).map(x=>x.name),...all.map(x=>x.league)].sort())+
    select('format','All formats',['T20','ODI','Test','T10','First-class','List A','Hundred',...all.map(x=>x.format)])+
    select('gender','All teams',['male','female'])+'</div>'
 }
 function listing(d){
   const live=list(d.rows),soon=list(d.soon),recent=list(d.recent)
   const card=(v,lead=false)=>game40(ui,{...v,paused:!d.enabled},lead)
   const unavailable=!d.enabled?alert('Updates paused. Saved scores may be delayed. Forecasts are on hold.'):''
   const meta=d.enabled?'<span class="mx-note">Updated '+stamp40(d.last_ok)+'</span>':''
   const groups=(k,title,items)=>!items.length?'':'<div class="mx-between mx-heading"><h2>'+title+'</h2>'+nav('View all →',k)+'</div><div class="mx-grid">'+items.slice(0,3).map(v=>card(v)).join('')+'</div>'
   const empty=blank(section==='Live'?'No live matches right now':'No matches to show',Object.values(query).some(Boolean)?'Try another competition or format.':'The list updates automatically.')
   const foot='<div class="mx-between mx-footnote"><span>'+credit+'</span>'+replayLink()+'</div>'
   if(home()){
     const lead=live[0]||soon[0]||recent[0]
     const featured=lead?'<div class="mx-lead">'+card(lead,true)+
      '<section class="mx-rail"><small>'+forecast.glyph40('light')+' On the schedule</small>'+[['Live','Live now'],['Upcoming','Upcoming'],['Completed','Results']].map(([k,t])=>'<button type="button" data-go="'+(k==='Completed'?'Results':k)+'"><b>'+esc(d.counts?.[k]||0)+'</b><span>'+t+'</span><span aria-hidden="true">↗</span></button>').join('')+'</section></div>':empty
     return mast('Match centre',meta)+unavailable+featured+groups('Live','Live now',live.filter(x=>x!==lead))+groups('Upcoming','Coming up',soon.filter(x=>x!==lead))+groups('Results','Latest results',recent.filter(x=>x!==lead))+foot
   }
   page=d.page||1
   const pages=d.pages>1?'<div class="mx-pages">'+(page>1?button('Previous','pg',page-1):'')+'<span>Page '+page+' of '+d.pages+'</span>'+(page<d.pages?button('Next','pg',page+1):'')+'</div>':''
   return mast(sections40[section],meta)+filters(d)+unavailable+(live.length?'<div class="mx-grid">'+live.map(v=>card(v)).join('')+'</div>':empty)+pages+foot
 }
 function demo(d){
   return mast('Historical replay')+'<div class="mx-controls">'+button('← Home','go','Home','mx-link')+
     ['early','late'].map(k=>button(k==='early'?'Early innings':'49 balls left','sample',k,sample===k?'mx-button':'mx-alt')).join('')+
     '</div>'+forecast.archiveCredit+forecast.betaForecast(ui,d)+forecast.betaConditions(ui,null)
 }
 function render(html,preserve){
   if(html===last)return
   last=html
   const expanded=preserve?[...body.querySelectorAll('details[open]')].map(el=>el.dataset.preserve):[]
   const focus=document.activeElement
   const keys=['filter','unlock','open','go','pg','sample']
   const k=keys.find(k=>focus?.dataset?.[k]!==undefined)
   const anchor=k?focus.dataset[k]:focus?.closest?.('[data-preserve]')?.dataset.preserve
   body.innerHTML=html
   for(const el of body.querySelectorAll('details[data-preserve]')){
    if(expanded.includes(el.dataset.preserve))el.open=true
    if(preserve&&!k&&anchor===el.dataset.preserve)el.querySelector('summary')?.focus({preventScroll:true})
   }
   if(preserve&&k)for(const el of body.querySelectorAll('[data-'+k+']'))if(el.dataset[k]===anchor){el.focus({preventScroll:true});break}
 }
 function show(data,refresh){
   clearTimeout(hide)
   const major=data.major
   render(fixture?fixtureView(major):listing(major),refresh)
   // Use a local deadline even when network updates hang or the browser resumes.
   const deadlines=[]
   const after=t=>{if(Number.isFinite(t)&&t>now40())deadlines.push(t)}
   for(const f of fixture?[major.detail]:list(major.rows)){
     if(f?.access?.premium)after(f.access.expires)
     if(f?.status!=='Live')continue
     after(f.valid_until);after(f.available_until);after(f.research?.expires)
     after(f.stamp+90);after(f.received+90)
     for(const w of list(f.weather)){after(w.received+1800);after(w.valid+3600)}
   }
   if(deadlines.length)hide=setTimeout(()=>{if(!disposed&&box.isConnected)show(data,true)},Math.max(1,(Math.min(...deadlines)-now40())*1000+2))
 }
 const request=async(path,obj,signal)=>{
   const r=await fetch(path,{method:'POST',credentials:'same-origin',cache:'no-store',signal,
     headers:{'X-Crease-Client':'web','Content-Type':'application/json'},body:JSON.stringify(obj)})
   if(r.status===401||r.status===403){
     if(!disposed&&box.isConnected&&!signal.aborted){end();body.replaceChildren();ui.login?.()}
     throw Error()
   }
   if(!r.ok)throw Error()
   return r.json()
 }
 async function load(refresh=false){
   clearTimeout(timer);pending?.abort()
   if(disposed||!box.isConnected||busy)return
   const id=++serial,saved=section==='Replay'
   if(!refresh){clearTimeout(hide);render('<p class="mx-note" role="status">Loading matches…</p>',false)}
   if(!saved&&!ui.live&&!ui.owner){render(restricted(),false);return}
   const ctrl=pending=new AbortController()
   const timeout=setTimeout(()=>ctrl.abort(),10000)
   const current=()=>!disposed&&id===serial&&box.isConnected
   try{
     if(saved){
       const data=await request('/api/matches',{action:'reviewCase',sample},ctrl.signal)
       if(current()&&data.review?.replay)render(demo(data.review),false)
       else if(current())throw Error()
     }else{
       let data
       const primary=fixture?status:filter()
       const options=fixture&&deep?[primary,...['Live','Upcoming','Completed'].filter(x=>x!==primary)]:[primary]
       for(const kind of options){
         data=await request('/api/matches',{action:'matchCentre',filter:kind,page,fixture,criteria:query},ctrl.signal)
         if(!current())return
         if(!fixture||data.major.detail){status=data.major.detail?.status||kind;break}
       }
       if(fixture&&!data.major.detail&&!deep){deep=true;return load(refresh)}
       deep=false
       show(data,refresh)
     }
   }catch{
     if(current()){clearTimeout(hide);render((fixture?back():'')+blank('Updates paused','Unable to confirm fresh match data. Forecasts are hidden.'),false)}
   }finally{
     clearTimeout(timeout)
     if(current()&&!saved)timer=setTimeout(()=>load(true),document.hidden?60000:fixture&&status==='Live'||!fixture&&filter()==='Live'?12000:60000)
   }
 }
 async function spend(b){
   if(busy||!fixture||fixture!==Number(b.dataset.unlock)||!box.contains(b)||!b.closest('details[open]'))return
   clearTimeout(timer);pending?.abort();serial++
   b.disabled=true;busy=true
   const ctrl=pending=new AbortController(),timeout=setTimeout(()=>ctrl.abort(),10000)
   try{
     const a=await request('/api/beta',{op:'unlock40',fixture},ctrl.signal)
     message=a.unlocked?'Match unlocked · '+a.remaining+' free matches left.':'Access is still pending.'
   }catch{message='Unlock could not be confirmed. Check your remaining matches in My Account.'}
   finally{clearTimeout(timeout);busy=false;if(!disposed)load()}
 }
 function visible(){
   if(section==='Replay'||disposed)return
   if(document.hidden){clearTimeout(timer);clearTimeout(hide);pending?.abort();serial++;if(fixture)render('',false)}
   else load(!fixture)
 }
 document.addEventListener('visibilitychange',visible)
 box.addEventListener('change',e=>{
   const k=e.target.dataset?.filter
   if(busy||!['league','format','gender'].includes(k))return
   query[k]=e.target.value;page=1;load(true)
 })
 box.addEventListener('click',e=>{
   const b=e.target.closest('button')
   if(!b||busy||disposed)return
   const d=b.dataset
   if(d.unlock)return spend(b)
   if(d.go)return ui.go(d.go)
   if(d.replay){section='Replay';fixture=0;sample='early'}
   else if(d.sample)sample=d.sample
   else if(d.open!==undefined){
     if(!fixture)returnY=window.scrollY
     fixture=Number(d.open);status=d.kind||filter();message=''
   }else if(d.pg)page=Number(d.pg)
   else return
   window.scrollTo({top:0})
   load().then(()=>{if(d.open==='0'&&!disposed)window.scrollTo({top:returnY})})
 })
 await load()
 return {dispose:end}
}

