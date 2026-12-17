// Owner workspace, all queries read local data only.
export async function openPitch({root,esc,panel,note,table,request}){
 const q={op:'pitch',query:'',gender:'male',format:'T20',vid:''}
 const n=v=>v==null?'—':Number(v).toFixed(2)
 const options=(a,key)=>a.map(x=>'<option '+(q[key]===x?'selected':'')+'>'+esc(x)+'</option>').join('')
 const rows=r=>r?.rows?note((r.mode==='grid rain scenario'?'Open-Meteo grid par baarish ka estimate, pitch geeli hone ki pushti nahi. Main weight 0':r.mode)+' · '+r.trials+' paths per branch · scale ±'+r.scale+' runs per six legal balls · '+r.matches+' earlier games · '+r.fingerprint.slice(0,12))+
   table(['Scenario','Next full over','Next 30 legal balls','Innings total'],r.rows.map(o=>[['Lower','Unshifted','Upper'][o.sign+1],n(o.next),n(o.five),n(o.total)]))+
   note(r.assumption):note(r?.reason||'No fresh issued sensitivity')
 const weather=a=>{
  if(!a)return ''
  const time=t=>new Date(t*1000).toLocaleString('en-GB',{timeZone:a.zone,hour:'2-digit',minute:'2-digit',day:'2-digit',month:'short'})
  return '<h4>Dew & wet ball</h4>'+note(a.trend+' Main weight 0. Humidity is not dew probability.')+
   note('Reports · '+(Object.entries(a.reports).map(([k,v])=>k+' '+v).join(' · ')||'None confirmed'))+
   (a.rows?.length?note('Open-Meteo grid · '+a.zone+' · start '+time(a.start)+' · innings '+a.innings+' · received '+time(a.received)+' · issue time unknown. Forecast hours can extend beyond play.')+
   note(a.sun.map(([t,k])=>k+' '+time(t)).join(' · '))+
   '<details><summary>Grid and next 12 hours</summary>'+table(['Local','Type','Air C','RH %','Dew C','Gap C','Wind km/h','From deg','Gust km/h','Rain mm','Precip mm','Rain %','Cloud %','Solar W/m2','hPa'],a.rows.map(r=>[time(r.valid),r.kind,...['air_c','humidity','dew_c','spread','wind_kmh','direction','gust_kmh','liquid_rain_mm','rain_mm','rain_probability_pct','cloud_pct','solar','pressure'].map(k=>n(r[k]))]))+'</details>':'')
 }
 let seq=0
 async function render(){
  const ticket=++seq
  const z=await request({...q})
  if(ticket!==seq)return
  const p=z.profile
  const cohorts=p.ground?[['Venue',p.ground],['Last 730 days',p.recent],['Other national grounds',p.national],['Regional',p.regional],
   ...Object.entries(p.phases),...Object.entries(p.innings).map(([k,v])=>['Innings '+k,v]),...p.seasons.map(v=>[v.season,v])]:[]
  root.innerHTML='<h1>Pitch & conditions</h1>'+note(z.count+' indexed grounds · '+z.version+' · frozen research model '+z.model+' through '+z.through+' · main forecast weight 0')+
   (z.reason?note(z.reason):'')+
   panel('Ground history','<form id="pitchLookup" class="row wrap"><label>Venue or country<input name="query" maxlength="80" value="'+esc(q.query)+'" placeholder="Chelmsford"></label><label>Format<select name="format">'+options(z.formats,'format')+'</select></label><label>Division<select name="gender">'+options(['male','female'],'gender')+'</select></label><label>Before<input required type="date" name="day" value="'+esc(z.day)+'"></label><button class="primary">Search</button></form>'+
    note('Showing '+z.grounds.length+' of '+(z.matches||0)+' matches in the directory. Refine the search to narrow results. Statistics exclude games ending on or after the cutoff.')+
    '<div class="row wrap">'+z.grounds.map(([id,v,c])=>'<button type="button" data-ground="'+esc(id)+'">'+esc(v)+' · '+esc(c)+'</button>').join('')+'</div>')+
   (cohorts.length?panel(p.venue+' · '+p.country,note(p.source+' · '+p.version+' · before '+p.cutoff_exclusive+' · fallback '+p.fallback+' · '+p.note)+
     table(['Scope','Games','Attempts','Runs / 6','Wickets','Last'],cohorts.map(([k,v])=>[k,v.matches,v.attempts,n(v.rpo),v.wickets,v.last||'—']))+
     note('Unknown from archive · '+p.unavailable.join(', '))):p.reason?note(p.reason):'')+
   panel('Pre-match weather',z.upcoming?.length?z.upcoming.map(x=>note(x.title+' · '+x.venue)+(x.atmos.rows?.length?weather(x.atmos):note('No fresh verified grid.'))).join(''):note('No eligible verified ground in the next six hours.'))+
   panel('Live strip observations',z.observations.length?z.observations.map(a=>note(a.venue+' · fixture '+a.id+' · received '+new Date(a.at*1000).toLocaleString()+' · evidence '+a.version+' · weather records '+a.weather)+
    note(Object.entries(a.fields).map(([k,v])=>k+' '+v).join(' · ')||'No direct strip observation')+
    (a.conflicts.length?note('Conflicting · '+a.conflicts.join(', ')):'')+weather(a.atmos)+rows(a.branch)).join(''):note('No fresh fixture available. Enter permitted observations in Live feeds & traces.'))+
   panel('Condition sensitivity · offline replay',note('Chelmsford T20 · 1 July 2026 · first 8 attempts. Hypothetical dry/used strip persists. Hypothetical dampness fades in three six-ball steps. Both signs tested. These assumptions do not establish weather effects. Short-run differences include sampling noise.')+
    (z.experiment?z.experiment.map(rows).join(''):'<button type="button" id="stripRun">Compare dry and drying paths</button>'))+
   (z.study26?panel('Next-delivery team runs · T20 research',note('Calibration May–Jul 2026 · test Aug–Oct · '+z.study26.test.matches+' matches, '+z.study26.test.prefixes+' comparable first-innings forecasts. Cricsheet only. No Sportradar, weather or news vote.')+
    table(['Variant','Brier','Log loss','Zero-run ECE','Brier difference · 95% interval'],Object.entries(z.study26.metrics).map(([k,v])=>[k,v.brier.toFixed(5),v.logloss.toFixed(5),v.zero_ece.toFixed(5),v.delta95.map(x=>x.toFixed(5)).join(' to ')]))+
    note('Lower is better. Match bootstrap, exploratory only. No promotion. Separate next-season evidence required.')):'')+
   panel('Evidence library',note(z.science.version+' · '+z.science.as_of+' · '+z.science.scope)+
    z.science.records.map(r=>'<details><summary>'+esc(r.title)+' · '+esc(r.country||r.kind)+'</summary>'+note(r.finding)+note('Limits · '+r.limits)+
    (/^https:\/\//.test(r.url)?'<a target="_blank" rel="noopener noreferrer" href="'+esc(r.url)+'">'+esc(r.publisher)+' · '+esc(r.date)+'</a>':'')+'</details>').join(''))
  const again=()=>render().catch(()=>root.prepend('Check the cutoff and owner session. '))
  const form=root.querySelector('#pitchLookup')
  form.onsubmit=e=>{e.preventDefault();Object.assign(q,Object.fromEntries(new FormData(form)),{vid:''});again()}
  root.querySelectorAll('[data-ground]').forEach(el=>el.onclick=()=>{Object.assign(q,Object.fromEntries(new FormData(form)),{vid:el.dataset.ground});again()})
  const run=root.querySelector('#stripRun')
  if(run)run.onclick=()=>{q.experiment=true;again()}
 }
 return render()
}
