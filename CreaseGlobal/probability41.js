const num=(n,d=1)=>Number.isFinite(n)?n.toFixed(d):'—'
const pct=(n,d=1)=>Number.isFinite(n)?num(100*n,d)+'%':'—'
const clock=n=>Number.isFinite(n)?new Date(n*1000).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})+' IST':'—'
const list=x=>Array.isArray(x)?x:[]
const range=v=>Number.isFinite(v?.low)&&Number.isFinite(v?.high)?num(v.low,0)+'–'+num(v.high,0):'Range withheld'
// Customer match centre. Every number comes from the scoped match response.
const paths40={
 light:'M12 1l2 8 8 2-8 2-2 8-2-8-8-2 8-2zM20 1v5M17.5 3.5h5',
 ball:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M4 6q10 4 14 14M6 4q10 4 14 14',
 pitch:'M8 2h8l4 20H4L8 2zM8 6h8M7 18h10M10 4h4M10 20h4',
 weather:'M7 10a5 5 0 1 1 10-2M6 5 4 3M12 2V1M18 5l2-2M5 19a4 4 0 1 1 2-7 6 6 0 0 1 11 1 3 3 0 0 1 2 6z',
 lines:'M3 3h18v14H9l-6 5zM8 8h8M8 12h4',
 target:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
 chart:'M4 20v-6m5 6V9m5 11V5m5 15V3',
 clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2',
 lock:'M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3M12 15v2'
}
export const glyph40=k=>'<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="'+paths40[k]+'"/></svg>'
const heading40=(k,t)=>'<h3>'+glyph40(k)+t+'</h3>'
const caption40=s=>'<p class="mx-note">'+s+'</p>'
const metric40=(label,value,detail='')=>'<div class="mx-figure"><span>'+label+'</span><strong>'+value+'</strong>'+(detail?'<small>'+detail+'</small>':'')+'</div>'
const strip40=html=>'<div class="mx-strip">'+html+'</div>'
const card40=(k,title,html,cls='')=>'<section class="mx-card '+cls+'">'+heading40(k,title)+html+'</section>'
const row40=(label,right)=>'<div class="mx-pair"><span>'+label+'</span><b>'+right+'</b></div>'
const fold40=(id,title,html)=>'<details data-preserve="'+id+'"><summary>'+title+'</summary>'+html+'</details>'
const valid40=n=>Number.isFinite(n)&&n>=0&&n<=1
// Largest-remainder rounding keeps tenths of a percent consistent without repairing bad input.
export function shares40(values){
 if(!values.length||!values.every(valid40)||Math.abs(values.reduce((a,b)=>a+b,0)-1)>0.00001)return null
 const points=values.map(n=>Math.floor(n*1000))
 const rest=1000-points.reduce((a,b)=>a+b,0)
 if(rest<0||rest>values.length)return null
 const order=values.map((n,i)=>[n*1000-points[i],i]).sort((a,b)=>b[0]-a[0])
 for(const [,i] of order.slice(0,rest))points[i]++
 return points.map(n=>n/10)
}
const bars40=(labels,values)=>{
 const shares=shares40(values)
 if(!shares||labels.length!==shares.length)return caption40('Probability split unavailable.')
 return '<div class="mx-bars">'+shares.map((v,i)=>'<div><span>'+labels[i]+'</span><i aria-hidden="true"><i style="width:'+v+'%"></i></i><b>'+num(v)+'%</b></div>').join('')+'</div>'
}
export function outlook41(ui,d,f=null){
 const {esc}=ui
 if(!d?.state||!d.rows||d.replay!==false)return sense35(ui,f,null)
 const s=d.state,o=d.outlook||{},r=d.rows,j=d.joint||{},u=s.unit,left=u-s.legal%u
 const unit=u===5?'set':'over'
 const slots=(start,end)=>{
  const values=list(d.slots).filter(v=>v.legal>start&&v.legal<=end&&Number.isFinite(v.runs)&&valid40(v.reach))
  return values.length?fold40('slot'+start,'Conditional ball estimates',caption40('Experimental. Average runs if this legal ball is reached, including earlier extras. The immediate delivery can be a wide or no-ball.')+values.map(v=>row40('Ball '+((v.legal-1)%u+1),pct(v.reach)+' reached · '+num(v.runs,2)+' runs')).join('')):''
 }
 const amount=(x,label)=>Number.isFinite(x?.value)?metric40(label,num(x.value),range(x)+(x.warning?' · Caution':'')):''
 const bins=r.ball?.value
 const ball=card40('ball','Next delivery',
   (bins?bars40(['Dot','One','Two','Three','Four','Six','Other'],['0','1','2','3','4','6','other'].map(k=>bins[k])):caption40('Run probabilities unavailable.'))+
   strip40([['Wicket',j.wicket],['Boundary',j.boundary],['Extra',j.extras]].filter(([,v])=>valid40(v)).map(([k,v])=>metric40(k,pct(v))).join(''))+
   caption40('Team runs include extras. Wickets can overlap with runs.'),'mx-next')
 const current=!r.current&&!r.current_total?'':card40('clock','This '+unit+' · '+left+' legal left',
   strip40(amount(r.current,'Runs to add')+amount(r.current_total,'Total incl. '+s.current+' scored'))+slots(s.legal,s.legal+left))
 const next=s.remaining<left+u||!Number.isFinite(r.next?.value)?'':card40('target','Next complete '+unit,strip40(amount(r.next,'Runs in '+unit+' '+(Math.floor(s.legal/u)+2)))+slots(s.legal+left,s.legal+left+u))
 const rolling=[2,3,5,6,10,12,15].filter(n=>n*u<=s.remaining&&Number.isFinite(r[n]?.value))
 const roll=rolling.length?card40('chart','Rolling forecasts',strip40(rolling.map(n=>amount(r[n],'Next '+n+' '+unit+'s')).join(''))+
  caption40('Additional runs from now, stopping if the innings ends.')+(Number.isFinite(r[5]?.value)?row40('Projected score after '+u*5+' more legal balls',num(s.score+r[5].value)):''),
  'mx-full mx-rolling'):''
 const permitted=Object.entries(d.checkpoints||{}).filter(([k,x])=>/^\d+$/.test(k)&&+k*u<=s.legal+s.remaining&&Number.isFinite(x.value)&&(x.kind==='actual'?+k*u<=s.legal:x.kind==='reviewed'&&+k*u>s.legal))
 const marks=!permitted.length?'':card40('chart','Sessions & checkpoints',caption40('Cumulative score at a fixed '+unit+'.')+
  permitted.map(([k,x])=>row40((unit==='set'?'Set ':'Over ')+k,
   x.kind==='actual'&&Number.isFinite(x.value)?x.value+' · observed':
   num(x.value)+' · '+range(x))).join(''))
 const m=d.match||{}
 const innings=!r.innings&&!(s.target&&valid40(r.chase?.value))?'':card40('target','Innings projection',strip40(amount(r.innings,'Final team score')+(s.target&&valid40(r.chase?.value)?metric40('Reach target',pct(r.chase.value)):''))+
  caption40('Ranges show uncertainty where supported. An early finish can change the total.'))
 const winner=m.status==='Enabled'&&m.team1&&m.team2?card40('target','Match winner',
  bars40([esc(m.team1),esc(m.team2),'Tie'],[m.win1,m.win2,m.tie])+caption40('Regulation play only. No separate estimate for a no-result.')):''
 return sense35(ui,f,d)+'<div class="mx-board">'+ball+'<div class="mx-stack">'+current+next+'</div>'+roll+marks+'<div class="mx-stack">'+innings+winner+'</div></div>'
}
export function conditions41(ui,f){
 const {esc}=ui,now=Date.now()/1000
 const grids=list(f?.weather).filter(w=>Number.isFinite(w.valid)&&Number.isFinite(w.received)&&w.received<=now&&w.received>now-1800&&Math.abs(w.valid-now)<3600)
 const w=grids.sort((a,b)=>Math.abs(a.valid-now)-Math.abs(b.valid-now))[0]
 const v=w?.values||{},unit=(n,s)=>Number.isFinite(n)?num(n)+s:'—'
 const h=f?.venue_record||f?.pitch?.history||{},g=f?.ground||h.ground||{},chase=h.chasing||{},games=chase.won+chase.first_won
 const seasons=list(h.seasons).filter(x=>x.season&&x.matches&&Number.isFinite(x.rpo))
 const season=seasons.find(x=>x.season===f?.season)
 const measure=x=>num(x.rpo,2)+' · '+x.matches+' matches'
 const locked=f?.access&&!f.access.unlocked
 const prior=(!g.matches?'':strip40(metric40('Runs per six',num(g.rpo,2),g.matches+' matches')+
  [['1','1st innings'],['2','2nd innings']].filter(([k])=>h.innings?.[k]?.matches&&Number.isFinite(h.innings[k].mean)).map(([k,label])=>metric40(label,num(h.innings[k].mean),'Mean runs')).join(''))+
  caption40('Historical '+esc([f?.format,{male:'men’s',female:'women’s'}[f?.gender]].filter(Boolean).join(' '))+' games through '+esc(g.last||'the previous fixture')+'.'+(g.matches<10?' Small sample.':''))+
  (locked?'':fold40('venue','Venue trends',
    row40('Same competition · runs per six',h.competition?.matches?measure(h.competition):'No exact match')+
    row40('Current season at venue',season?measure(season):'Unconfirmed')+
    (games>0?row40('Chases won · decisive games',chase.won+' of '+games):'')+
    seasons.filter(x=>x!==season).slice(0,3).map(x=>row40(esc(x.season)+' · runs per six',measure(x))).join('')+
    caption40('Seasons cover this format at the venue. A verified pace versus spin split is unavailable.')))+
  '<a class="mx-link" href="https://cricsheet.org/" target="_blank" rel="noopener noreferrer">Cricsheet history ↗</a>')
 const surface=card40('pitch','Pitch & ground','<b>'+esc(f?.venue||'Venue pending')+'</b>'+caption40('No confirmed match-day strip report.')+(prior||caption40('No comparable venue history available.')))
 const weather=card40('weather','Weather',w?
  strip40(metric40('Air',unit(v.air_c,'°C'))+metric40('Humidity',unit(v.humidity,'%'))+metric40('Dew point',unit(v.dew_c,'°C')))+
  row40('Wind',unit(v.wind_kmh,' km/h'))+row40('Rain',unit(v.liquid_rain_mm??v.rain_mm,' mm'))+
  caption40('Grid estimate for '+clock(w.valid)+' · updated '+clock(w.received)+'. Dew on the ground and a wet ball are unconfirmed.')+
  '<a class="mx-link" href="https://open-meteo.com/" rel="noopener noreferrer" target="_blank">Open-Meteo ↗</a>':
  caption40(f?.weather?.length?'Weather stale or outside its valid time.':locked?'Detailed weather is available for unlocked matches where supported.':'No current weather for this match.'))
 return '<div class="mx-board">'+surface+weather+'</div>'
}
export function sense35(ui,f,d){
 const {esc}=ui,s=d?.state,o=d?.outlook||{},j=d?.joint||{},r=d?.rows||{}
 const upcoming=f?.status==='Upcoming', done=f?.status==='Completed'
 const tag=s?'Live outlook':upcoming?'Pre-match':done?'Result':'On hold'
 let line='',details=''
 if(s){
   const k=r[5]&&s.remaining>=5*s.unit?5:r.current?'current':null
   const context=s.required!=null?'Target ke liye '+s.required+' runs chahiye, '+s.remaining+' legal balls baaki hain.':s.remaining+' legal balls baaki hain aur '+s.wickets+' wicket gir chuke hain.'
   line=(k?(k===5?'Agli '+s.unit*5+' legal balls mein':s.unit===5?'Is set mein':'Is over mein')+' lagbhag '+num(r[k].value)+' aur runs ka anuman hai. ':context+' ')+
    (valid40(j.wicket)?'Agli delivery par wicket ka anuman '+pct(j.wicket)+' hai.':'Wicket risk abhi available nahi hai.')
   details=caption40(context)+
     (o.striker&&o.observed_attempts>0&&Number.isFinite(o.observed_bat_runs)?row40(esc(o.striker)+' · last '+o.observed_attempts+' attempts',o.observed_bat_runs+' bat runs'):'')+
     (o.striker&&o.bowler?row40('Inferred matchup',esc(o.striker)+' v '+esc(o.bowler)):'')+
     (d.pair_attempts>0?row40('Prior matchup attempts',esc(d.pair_attempts)):'')+
     (k?row40(k===5?'Next '+s.unit*5+' legal balls · run range':'Remaining runs · range',range(r[k])):'')+
     (valid40(j.boundary)?row40('Next delivery · boundary',pct(j.boundary)):'')+
     caption40('Strike, wickets aur target badalne se estimate badal sakta hai. Pitch ya dew ka extra weight nahi lagaya.')+
     caption40('Single source · '+clock(d.published)+'. Before-ball timing is unverified.')
 }else if(upcoming){
   const g=f.ground?.matches?f.ground:f.pitch?.history?.ground
   line=g?.matches&&Number.isFinite(g.rpo)?'At '+(f.venue||'this venue')+', teams averaged '+num(g.rpo,2)+' runs per six balls across '+g.matches+' historical matches. Today’s strip is unconfirmed.':
      [f.format,f.venue].filter(Boolean).join(' · ')+(f.format||f.venue?'. ':'')+'A reliable pre-match scoring estimate is unavailable.'
   details=caption40(esc(f.toss?'Toss · '+f.toss:'Toss unconfirmed')+' · '+(f.xi_confirmed?'Lineups confirmed.':'Lineups are provisional.'))+caption40('Venue averages cannot establish today’s conditions. Forecasts require a checked innings.')
 }else{
   line=done?f.result||'Match completed. Forecasting has ended.':f?.reason||'Waiting for a consistent score and delivery sequence.'
   details=caption40(done?'Only forecasts issued during play can be evaluated.':'A delayed or corrected update can pause forecasts. We never fill in missing deliveries.')
 }
 return '<article class="mx-sense"><div class="mx-between">'+heading40('light','Sixth Sense AI')+'<small>'+tag+'</small></div><p>'+esc(line)+'</p>'+fold40('why35',s?'Why this prediction?':'About this outlook',details)+'</article>'
}
const tone40=e=>e.wicket?'mx-out':e.boundary?'mx-hit':''
export function recent40(ui,f){
 if(f.status==='Upcoming')return ''
 const events=list(f.commentary)
 if(!events.length)return caption40('Waiting for a consistent delivery sequence.')
 const latest=+events.at(-1).slot.split('.')[0]
 const balls=events.map(e=>'<span class="'+tone40(e)+(+e.slot.split('.')[0]!==latest?' mx-past':'')+'" title="'+ui.esc(e.result)+'" aria-label="'+ui.esc(e.slot+' '+e.result)+'">'+(e.wicket?'W':e.wide?'Wd':e.noball?'Nb':e.runs||'•')+'</span>')
 const end=events.at(-1),left=6-Number(end.slot.split('.')[1])+Number(!end.legal)
 return '<div class="mx-deliveries"><b>Recent</b>'+balls.join('')+Array.from({length:left},()=>'<span class="mx-blank" aria-hidden="true"></span>').join('')+'</div>'
}
export function timeline35(ui,f){
 const {esc}=ui,events=list(f.commentary)
 const render=a=>a.map(e=>'<li><time>'+esc(e.slot)+'</time><span>'+esc(e.bowler)+' to '+esc(e.batter)+'</span><strong class="'+tone40(e)+'">'+esc(e.result)+'</strong></li>').join('')
 return card40('lines','Live commentary',
  (events.length?caption40('Generated from scoring events · oldest to newest · innings '+esc(f.innings||'—')+' · '+clock(f.received))+
    (events.length>6?fold40('before35','Earlier in this innings','<ol>'+render(events.slice(0,-6))+'</ol>'):'')+
    '<ol>'+render(events.slice(-6))+'</ol>':caption40(f.status==='Upcoming'?'Updates begin when play starts.':'No consistent delivery sequence available.'))+
   caption40('Text commentary is currently unavailable.'),'mx-lines')
}
export function detail40(ui,f){
 const {esc}=ui
 const profiles=list(f.advanced).map(p=>{
   const metric=x=>p.role==='batter'?num(x.strike_rate)+' SR · '+esc(x.faced)+' balls':num(x.economy_per_six,2)+' per six · '+esc(x.legal)+' balls'
   const enough=x=>p.role==='batter'?x?.faced>0:x?.legal>0
   if(!enough(p.overall))return ''
   const same=enough(p.venue)?row40('At this venue',metric(p.venue)):''
   return '<h3>'+esc(p.name)+'</h3>'+row40('All prior games',metric(p.overall))+same+
      list(p.years).filter(enough).map(v=>row40(esc(v.year)+' · '+esc(v.matches)+' games',metric(v))).join('')
 }).join('')
 const history=profiles?'<section class="mx-card mx-form">'+fold40('profile40','Players from the last delivery',
    caption40('Earlier Cricsheet games in this format and division. Batter strike rate (SR) is runs per 100 balls. Bowler economy is runs conceded per six legal balls. These figures provide context.')+profiles)+'</section>':''
 const display=(arr,kind)=>list(arr).map(x=>row40(esc(x.player)+' · Inn '+esc(x.innings),
  kind==='bat'?esc(x.runs)+' ('+esc(x.balls)+' balls)':esc(x.wickets)+'/'+esc(x.runs)+' ('+esc(x.overs)+' ov)')).join('')
 const bat=display(f.batting,'bat'),bowl=display(f.bowling,'bowl')
 return history+(bat||bowl?'<section class="mx-card">'+fold40('score','Detailed scorecard',(bat?'<h3>Batting</h3>'+bat:'')+(bowl?'<h3>Bowling</h3>'+bowl:''))+'</section>':'')
}
