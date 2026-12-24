(() => {
  'use strict';
  // The score feed remains readable when an appearance asset cannot load.
  const CG50=window.CG50||{zone:'UTC',settings:{favorites:[],language:'en',saveData:true},active:false,
    icon:()=>'',adorn:()=>{},observe:()=>{},spark:()=>''};
  const el = id => document.getElementById(id);
  const board = el('board'), filters = el('filters'), notice = el('notice');
  const id = location.pathname === '/' ? '' : location.pathname.split('/').at(-1);
  const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({
    '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
  })[c]);
  const join = (...parts) => parts.filter(Boolean).map(escape).join(' · ');
  const decimal = x => Number(x).toFixed(1);
  const pct = n => n > 0 && n < .0005 ? '&lt;0.1%' : decimal(n * 100) + '%';
  const clock = new Intl.DateTimeFormat(undefined, {hour:'numeric',minute:'2-digit',second:'2-digit'});
  const date = new Intl.DateTimeFormat(undefined, {weekday:'short',day:'numeric',month:'short',year:'numeric',
    hour:'numeric',minute:'2-digit',timeZoneName:'short'});
  const when = (stamp,short=false) => stamp ? '<time datetime="'+new Date(stamp*1000).toISOString()+'">'+
    escape(window.CG50?.time(stamp,short)||(short ? clock : date).format(stamp*1000))+'</time>' : 'Time to be confirmed';
  const stages = {Live:'Live matches',Upcoming:'Upcoming matches',Completed:'Recent results'};
  const empty = {Live:'No live matches right now.',Upcoming:'No upcoming fixtures to show.',Completed:'No recent results yet.'};
  const query = new URLSearchParams(location.search);
  const archiveView=query.get('archive')==='1';
  for (const k of [...query.keys()]) if (!Object.hasOwn(stages,k) && !['team','format','division','league','days','zone'].includes(k)) query.delete(k);
  let data, syncAt, request, timer, filterTimer, stream, dirty=false, disconnected=false, last='', epoch=0;
  const now = () => data.now + (performance.now()-syncAt)/1000;
  function alertText(message='') {
    notice.hidden=!message;
    if (notice.textContent!==message) notice.textContent=message;
  }
  function delayed(f) {
    return f.status==='Live' && (disconnected || !f.received || now()-f.received>=90 || now()>=f.freshUntil ||
      (f.stamp && now()-f.stamp>=90) || f.reason?.startsWith('Feed delayed'));
  }
  const matchDate = f=>f.dateOnly ? escape(new Intl.DateTimeFormat(undefined,{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'}).format(new Date(f.dateOnly+'T00:00:00Z'))) : when(f.start);
  const rights40=()=>'<div class="source40"><strong>Sources</strong> · Results adapted from <a href="https://cricsheet.org/">Cricsheet</a> under <a href="https://opendatacommons.org/licenses/by/1-0/">ODC-By 1.0</a>. '+
    'Selected fixtures adapted from Wikipedia contributors, <a href="https://en.wikipedia.org/wiki/2026%E2%80%9327_Big_Bash_League_season">Big Bash League</a> and <a href="https://en.wikipedia.org/wiki/Sri_Lankan_cricket_team_in_India_in_2026%E2%80%9327">India tour</a>, '+
    '<a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>. Schedules and reported results adapted from the linked articles. Times normalised. The original calendar was reviewed on 24 Dec 2026. Check the organiser for changes.</div>';
  function pill(f) {
    const label = delayed(f) ? 'Live updates delayed' : f.displayStatus ? f.displayStatus : f.status==='Scheduled' ? 'Scheduled' : f.status==='Completed' ? 'Final' : f.pause || (delayed(f) ? 'Feed delayed' : f.status);
    return '<span class="tag '+(f.pause || delayed(f) ? 'hold' : f.status)+'">'+escape(label)+'</span>';
  }
  function media(f) {
    return icon('ball')+' '+join(f.format, f.gender==='female' ? 'Women' : f.gender==='male' ? 'Men' : '', f.league);
  }
  const icons={
    ball:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M6 4q10 4 14 14M4 6q10 4 14 14',
    wicket:'M5 5v16m7-16v16m7-16v16M4 2h6m4 0h6',
    pitch:'M6 3h12l3 18H3ZM4 7h15M4 17h16M10 5h4M10 19h4',
    runs:'M3 19V9m6 10V4m6 15v-6m6 6V6',
    weather:'M7 18h12a4 4 0 0 0-1-8 6 6 0 0 0-11 2 3 3 0 0 0 0 6M10 3a5 5 0 0 0-7 7',
    clock:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M12 6v6l4 2',
    sense:'M12 2l2.8 7.2L22 12l-7.2 2.8L12 22l-2.8-7.2L2 12l7.2-2.8ZM19 1v5m-2.5-2.5h5',
    people:'M12 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM1 20a7 6 0 0 1 14 0M16 4q7 3 0 7m2 3q5 1 5 6',
    news:'M3 4h14v16H5a2 2 0 0 1-2-2ZM17 8h4v10q0 2-2 2h-2M7 8h6M7 12h6M7 16h3',
    search:'M16 10a6.7 6.7 0 1 1-13.4 0 6.7 6.7 0 0 1 13.4 0Zm-2 5 7 7',
    next:'M4 12h16m-6-6 6 6-6 6',back:'M20 12H4m6-6-6 6 6 6',
    stadium:'M2 10q10 7 20 0l-3 8q-7 4-14 0ZM2 10q10-6 20 0M12 7V2l5 1-5 2',
    play:'M8 5v14l11-7Z',radio:'M2 12h5l3-8 4 16 3-8h5',calendar:'M3 5h18v16H3ZM3 10h18M8 3v4m8-4v4'
  };
  const icon=k=>window.CG50?.icon(k)||'<svg class="glyph" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="'+icons[k]+'"/></svg>';
  const title=(k,t)=>'<h2>'+icon(k)+t+'</h2>';
  const hint=s=>'<p class="hint">'+s+'</p>';
  const tag=(s,c='')=>'<span class="tag '+c+'">'+escape(s)+'</span>';
  const member=!!document.querySelector('.home[href="/account"]');
  const catalogue=['1545498','1564610','1565673','1557472'];
  const replay=id.startsWith('c')&&catalogue.includes(id.slice(1))&&location.hash==='#replay'&&member;
  let point=33,horizon='5',mark='',language='hi',active=archiveView?'Archive':({Upcoming:'Upcoming',Results:'Completed',Live:'Live'}[location.hash.slice(1)]||'Live');
  function crest(name){
    const clean=String(name||'TBC').trim(),words=clean.split(/\s+/);
    const short=words.length>1?words.slice(0,3).map(t=>t[0]).join(''):clean.slice(0,3);
    return '<span class="crest c'+([...clean].reduce((a,c)=>a+c.charCodeAt(0),0)%7)+'" aria-hidden="true">'+escape(short.toUpperCase())+'</span>';
  }
  function score(f){
    return (f.teams||[]).length?f.teams.map(name=>{
      const scores=(f.periods||[]).filter(p=>p.team===name);
      return '<div class="side">'+crest(name)+'<strong>'+escape(name||'TBC')+'</strong><div>'+
        scores.map(p=>'<b>'+escape(p.runs)+'/'+escape(p.wickets)+(p.declared?'d':'')+'</b> <small>'+escape(f.format==='Hundred'?p.balls+' balls':p.overs+' ov')+'</small>').join('<br>')+'</div></div>'
    }).join(''):'<strong>'+escape(f.title)+'</strong>';
  }
  function card(f){
    return '<a class="fixture" href="/guest/match/'+encodeURIComponent(f.id)+'"><div class="pair"><small>'+media(f)+'</small>'+pill(f)+'</div><div class="teams">'+score(f)+'</div>'+
      '<div class="bottom"><b>'+(f.result?escape(f.result):f.status==='Live'?('Last update · '+when(f.received,true)):stage50(f)+matchDate(f))+'</b>'+
      '<div>'+escape(f.venue||'Venue pending')+'</div>'+icon('next')+'</div></a>';
  }
  function filters47(){
    if(filters.hidden){
      filters.hidden=false;
      filters.innerHTML='<div class="fields"><label>'+icon('search')+'<input type="search" id="team" maxlength="80" placeholder="Search teams" autocomplete="off" aria-label="Search teams"></label>'+
      ['league','format','division'].map(k=>'<select id="'+k+'" aria-label="'+k+'"></select>').join('')+'<button id="clear">Reset</button></div>';
      el('team').value=query.get('team')||'';
      el('team').oninput=()=>{clearTimeout(filterTimer);filterTimer=setTimeout(updateFilters,340)};
      filters.onchange=e=>{if(e.target.matches('select'))updateFilters()};
      el('clear').onclick=()=>{for(const node of filters.querySelectorAll('input,select'))node.value='';updateFilters()};
    }
    for (const [k,label,options] of [['league','All competitions',active==='Archive'?data.archiveLeagues:data.leagues],['format','All formats',data.formats],['division','Men & women',['male','female']]]){
      const list=[...new Set([...(options||[]),query.get(k)].filter(Boolean))];
      const node=el(k);
      if(node.dataset.opts===JSON.stringify(list))continue;
      node.dataset.opts=JSON.stringify(list);
      node.innerHTML='<option value="">'+label+'</option>'+list.map(t=>'<option value="'+escape(t)+'">'+escape(t==='male'?'Men':t==='female'?'Women':t)+'</option>').join('');
      node.value=query.get(k)||'';
    }
  }
  function updateFilters(){
    clearTimeout(filterTimer);
    for(const k of Object.keys(stages))query.delete(k);
    for(const k of ['team','league','format','division']){
      const v=el(k).value.trim();if(v)query.set(k,v);else query.delete(k);
    }
    go();
  }
  function go(){
    history.replaceState(null,'','/'+(archiveView?'?archive=1'+(query.size?'&'+query:''):query.size?'?'+query:'')+(active==='Completed'?'#Results':active==='Upcoming'?'#Upcoming':''));
    ++epoch;refresh();
  }
  let day50='',kind50='All on page',jump50='';
  const dayOf=x=>new Intl.DateTimeFormat('sv-SE',{timeZone:CG50.zone}).format(1000*x);
  function bounds52(span){
    const fmt=new Intl.DateTimeFormat('sv-SE',{timeZone:CG50.zone}),base=Date.parse(fmt.format((data?now()*1000:Date.now())))+(span==='tomorrow'?86400000:0);
    function start(day){
      const label=new Date(day).toISOString().slice(0,10);
      let lo=day/1000-90000,hi=lo+180000;
      while(hi-lo>1){const a=Math.floor((lo+hi)/2);if(fmt.format(a*1000)<label)lo=a;else hi=a}
      return hi
    }
    return start(base)+':'+start(base+(Number(span)||1)*86400000)
  }
  function stage50(f){
    if(f.dateOnly||!f.start)return '';
    const days=Math.round((Date.parse(dayOf(f.start))-Date.parse(dayOf(now())))/86400000);
    return days===0?'Today · ':days===1?'Tomorrow · ':'';
  }
  board.addEventListener('change',e=>{
    if(e.target.id==='span52'){
      const span=e.target.value;day50='';query.delete('Upcoming');
      if(span){query.set('days',span);query.set('zone',bounds52(query.get('days')))}else{query.delete('days');query.delete('zone')}
      ++epoch;history.replaceState(null,'','/'+(query.size?'?'+query:'')+'#Upcoming');refresh();return;
    }
    if(!['day50','kind50'].includes(e.target.id))return;
    if(e.target.id==='day50')day50=e.target.value;else kind50=e.target.value;
    paint();el(e.target.id)?.focus({preventScroll:true})
  });
  function section(name,s,limit){
    if(!s)return '';
    const move=(label,n)=>'<button data-group="'+name+'" data-step="'+n+'" aria-label="'+label+' '+stages[name]+'">'+label+'</button>';
    const pages=!limit&&s.pages>1?'<div class="pages">'+(s.page>1?move('Previous',s.page-1):'')+
      '<span>'+s.page+' / '+s.pages+'</span>'+(s.page<s.pages?move('Next',s.page+1):'')+'</div>':'';
    const list=s.items.filter(f=>{
      if(day50&&(f.dateOnly||f.start&&dayOf(f.start))!==day50)return false;
      if(kind50==='Favourites')return f.teams?.some(t=>CG50.settings.favorites.some(x=>x.toLowerCase()===t.toLowerCase()));
      if(kind50==='All on page')return true;
      const type=f.scope50||(/international|world cup|international cricket|tour of |T20I/i.test(f.league)?'International':/Big Bash|\bIPL\b|Premier League|Ranji|County|Sheffield|Vijay Hazare|Mushtaq|PSL/i.test(f.league)?'Domestic':'Unknown');
      return type===kind50
    });
    const archive=name==='Completed'&&active==='Archive';
    const heading=archive?'Cricsheet archive':name==='Reported'?'Reported results':name==='Scheduled'?'Scheduled now':stages[name];
    return '<section><div class="heading"><h2 id="'+name+'" tabindex="-1">'+heading+' <small>'+s.count+'</small></h2>'+pages+
       (limit&&s.count>limit?'<button data-tab="'+(name==='Reported'?'Completed':name)+'" class="text">View all '+icon('next')+'</button>':'')+'</div>'+
       (list.length?'<div class="grid">'+list.slice(0,limit||12).map(card).join('')+'</div>':hint('No published matches for this selection.'))+'</section>';
  }
  const art=()=>'<svg class="art" viewBox="0 0 580 250" aria-hidden="true"><defs><linearGradient id="b47" x2="0.8" y2="1"><stop stop-color="#f1ffb4"/><stop offset=".45" stop-color="#c0f156"/><stop offset=".85" stop-color="#89bc35"/><stop offset="1" stop-color="#50732d"/></linearGradient><pattern id="crowd" width="13" height="14" patternUnits="userSpaceOnUse"><path stroke="#6683a9" opacity=".6" d="M0 2h4m3 7h2"/></pattern></defs>'+
    '<g transform="rotate(-13 290 120)" fill="none"><ellipse cx="352" cy="185" rx="284" ry="139" stroke="url(#crowd)" stroke-width="70"/>'+
    [204,224,247,264,327,333].map((r,i)=>'<ellipse cx="352" cy="185" rx="'+r+'" ry="'+r*.48+'" stroke="'+(i===1?'#aada79':'#4f758c')+'" opacity=".48"/>').join('')+
    '<path d="M0 177h525m-500 36h540M260 167h184v35H260zM279 160v48m149-48v48M287 173v25m131-25v25" stroke="#658ba2" opacity=".72"/>'+
    '<path d="M-20 205Q200 -20 521 117M-20 217Q200 -6 521 129" stroke="#b6e77b" stroke-dasharray="8 8" opacity=".72"/>'+
    '<g transform="translate(368 117) rotate(38)"><circle r="79" fill="url(#b47)"/>'+
    [-10,-6,0,6,10].map((i,n)=>'<path d="M-77 '+i+' Q-4 '+(52+i)+' 77 '+i+'" stroke="#2b502d" stroke-width="'+(n===2?3:1.6)+'" stroke-dasharray="'+(i===0?'none':'4 3')+'"/>').join('')+
    '<path d="M-62 -30Q-17 -94 44 -54" stroke="#f4ffd2" stroke-width="3" opacity=".7"/></g></g></svg>';
  const itemList=items=>({count:items?.length||0,items:items||[],pages:1});
  function home47(){
    const s=data.sections,live=s.Live?.count||0,up=s.Upcoming,reported=data.openData?itemList(data.reported):s.Completed;
    const tabs=[['Live','Live',live],['Upcoming','Upcoming',up?.count],['Completed','Results',reported?.count]];
    const nav='<div class="tabs" role="group" aria-label="Match status">'+tabs.map(([k,label,n])=>'<button data-tab="'+k+'" aria-pressed="'+(active===k)+'">'+icon(k==='Live'?'live':k==='Upcoming'?'calendar':'cup')+label+(n!=null?' <small>'+n+'</small>':'')+'</button>').join('')+'</div>';
    const heading=active==='Archive'?'Match archive':'Match centre';
    let hero='<div class="hero">'+art()+'<div class="heroCopy"><div class="eyebrow">'+icon('stadium')+(active==='Archive'?'Historical scorecards':data.openData?'Open calendar':'Cricket worldwide')+'</div><h1>'+heading+'</h1>'+
      '<div class="lede">'+(active==='Archive'?'Explore past matches and verified scorecards.':data.openData?'Selected fixtures and reported results. Live scores are currently unavailable.':'Follow the score and explore forecasts on supported matches.')+'</div>'+
      (member&&(data.openData||data.archiveAvailable)?'<a class="cta" href="/guest/match/c1545498#replay">'+icon('play')+'Explore a BBL replay</a>':'')+'</div></div>';
    let content='';
    if(active==='Archive')content=data.archiveHeld?hint('Archive temporarily unavailable.'):section('Completed',s.Completed);
    else if(active==='Upcoming')content='<div class="local50"><label>Schedule <select id="span52">'+[['','All dates'],['today','Today'],['tomorrow','Tomorrow'],['7','Next 7 days'],['30','Next 30 days']].map(([key,label])=>'<option value="'+key+'" '+((query.get('days')||'')===key?'selected':'')+'>'+label+'</option>').join('')+'</select></label><small>Provisional · '+escape(CG50.zone)+'</small></div>'+section('Upcoming',up);
    else if(active==='Completed')content=section(data.openData?'Reported':'Completed',reported)||hint('Results are unavailable for this competition.');
    else {
      content=live?section('Live',s.Live):'<div class="noLive">'+icon('radio')+'<strong>'+(query.size?'No live matches for this selection':'No live score available')+'</strong><span>'+(data.openData?'Calendar only':'Checking for updates')+'</span></div>';
      if(data.scheduled?.length)content+=section('Scheduled',itemList(data.scheduled));
      content+=section('Upcoming',up,3);
      if(reported?.count)content+=section(data.openData?'Reported':'Completed',reported,3);
    }
    return hero+'<div class="local50">'+icon('clock')+'<span data-zone50>'+escape(CG50.zone)+'</span><label>'+icon('calendar')+'<input aria-label="Date on this page" type="date" id="day50" value="'+day50+'"></label><select id="kind50" aria-label="Competition scope on this page">'+['All on page','International','Domestic','Favourites'].map(v=>'<option '+(v===kind50?'selected':'')+'>'+v+'</option>').join('')+'</select></div>'+(active==='Archive'?'<a class="back" href="/">← Back to matches</a>':nav)+'<div id="filterSpace"></div>'+content+
      hint('Times in your time zone. Dates without times are local to the ground.'+(data.openData?' Calendar entries do not confirm play.':''));
  }


  const prob=x=>Number.isFinite(x)&&x>=0&&x<=1;
  const bins=['0','1','2','3','4','6','other'];
  const pct47=x=>x>0&&x<.0005?'&lt;0.1%':x<1&&x>.9995?'&gt;99.9%':decimal(x*100)+'%';
  function rounded47(values){
    if(!values.every(prob)||Math.abs(values.reduce((a,b)=>a+b,0)-1)>1e-6)return null;
    const tenths=values.map(v=>Math.floor(v*1000));
    const order=values.map((v,i)=>[i,v*1000-tenths[i]]).sort((a,b)=>b[1]-a[1]);
    for(const [i] of order.slice(0,1000-tenths.reduce((a,b)=>a+b,0)))tenths[i]++;
    return tenths.map((x,i)=>x===0&&values[i]>0?'&lt;0.1%':x===1000&&values[i]<1?'&gt;99.9%':decimal(x/10)+'%');
  }
  const segment=(label,p,t,best=false)=>'<div class="meter'+(best?' lead':'')+'"><span>'+escape(label)+'</span><progress aria-label="'+escape(label)+'" value="'+p+'" max="1"></progress><b>'+t+'</b></div>';
  const zone=(k,heading,body,style='')=>'<section class="panel '+style+'">'+title(k,heading)+body+'</section>';
  const number=(x,label)=>'<div class="stat"><b>'+decimal(x)+'</b> <small>'+escape(label)+'</small></div>';
  const band=x=>(Number.isFinite(x?.low)&&Number.isFinite(x?.high)?hint('80% target range · '+decimal(x.low)+'–'+decimal(x.high)+' runs · historical screen'):'')+(x?.caution?hint('Estimates diverge. Use caution.'):'');
  const explain=(key,heading,body)=>'<details data-keep="'+key+'"><summary>'+heading+'</summary>'+body+'</details>';
  let slot49=0,start49;
  function weather49(f,prior){
    const g=f.weather49;
    const panel=body=>zone('weather','Match Weather'+(g&&!CG50.settings.saveData&&!navigator.connection?.saveData?'<img class="mini50" loading="lazy" alt="" width="64" height="64" src="/guest/ui50/icon-weather-128.webp">':''),body,'sky49');
    if(!g||replay||f.status==='Completed'||g.start!==f.start||now()>=g.until||!g.hours?.length){
      const message=f.status==='Completed'||replay?'No archived match-hour forecast.':!f.start||f.dateOnly?'Awaiting a confirmed start time.':
        f.start>now()+172800?'Forecasts open within 48 hours of play, where available.':g?'Forecast out of date. Waiting for the next update.':'No fresh stadium forecast yet.';
      return panel(prior||hint(message+' Dew · Not enough evidence.'));
    }
    if(start49!==g.start){start49=g.start;slot49=0}
    const s=g.hours.find(h=>h.slot===slot49)||g.hours[0];
    if(!s||s.fetched>now()||s.valid<s.issued)return panel(hint('Forecast pending.'));
    let time,full;
    try{
      const opts={timeZone:g.zone,hour:'2-digit',minute:'2-digit',hourCycle:'h23'};
      const short=new Intl.DateTimeFormat('en-GB',opts);
      const long=new Intl.DateTimeFormat('en-GB',{...opts,month:'short',day:'numeric',timeZoneName:'short'});
      time=t=>escape(short.format(t*1000));full=t=>escape(long.format(t*1000));
    }catch{return panel(hint('Stadium local time unavailable.'))}
    const val=(n,u)=>Number.isFinite(n)?decimal(n)+u:'—';
    const label=s.rain>0?'Rain':s.cloud>=75?'Cloudy':s.cloud>=35?'Partly cloudy':Number.isFinite(s.cloud)?(s.day?'Clear':'Clear night'):'Forecast';
    const glyph=s.rain>0?'☂':s.cloud>=35?'☁':!Number.isFinite(s.cloud)?'◇':s.day?'☀':'☾';
    const block=(k,v)=>'<div><small>'+icon(({'Humidity':'humidity','Wind':'wind','Rain chance':'rain','Dew point':'dew'})[k]||'weather')+k+'</small><b>'+v+'</b></div>';
    const hours=g.hours.map(h=>'<button type="button" data-hour49="'+h.slot+'" aria-pressed="'+(h.slot===s.slot)+'" aria-label="'+
       (h.slot?'Plus '+h.slot+' hours':'Match start')+' · forecast valid '+full(h.valid)+'"><b>'+(h.slot?'+'+h.slot+'h':'Start')+'</b><span>'+time(h.valid)+'</span></button>').join('');
    return panel('<div class="skyPlace49">'+escape(f.venue)+'<span>Start · '+full(g.start)+'</span></div>'+
      '<div class="skyScroll49" role="group" aria-label="Forecast hours at the ground">'+hours+'</div>'+
      '<div class="skyRead49" aria-live="polite"><span aria-hidden="true">'+CG50.icon(s.rain>0?'rain':s.cloud>=35?'cloud':!Number.isFinite(s.cloud)?'weather':s.day?'sun':'night',32)+'</span><strong>'+val(s.air,'°C')+'</strong><div><b>'+label+'</b><small>Forecast · '+full(s.valid)+'</small></div></div>'+
      '<div class="skyCells49">'+block('Humidity',val(s.humidity,'%'))+block('Wind',val(s.wind,' km/h'))+block('Rain chance',val(s.chance,'%'))+'</div>'+
      '<div class="skyDew49"><span>Dew risk · estimate</span><b>'+escape(s.dew)+'</b></div>'+
      hint(escape(s.why)+'. '+(Number.isFinite(s.chance)?'':'Rain chance unavailable. ')+(Number.isFinite(s.rain)?'Forecast rain '+val(s.rain,' mm')+' over the next hour.':''))+
      hint('Fetched '+full(s.fetched)+' · ground time')+
      explain('weather49','Dew point & sources',hint('Dew point '+val(s.point,'°C')+' · cloud '+val(s.cloud,'%')+
      ' · '+(s.dawn?'near sunrise':s.day?'daylight':'night')+' · previous 2h forecast rain '+val(s.recentRain,' mm'))+
      hint('This estimate uses the temperature gap, wind, cloud and sunlight. It cannot confirm moisture on the grass or ball. No adjustment to the official prediction.')+
      hint('Ground observation · No verified public report.')+
      hint('Model updated '+full(s.issued)+'. Checked '+full(g.checked)+'. '+(s.valid===g.start+3600*s.slot?'':'The nearest hourly grid time is shown. ')+
       (g.hours[0].slot?'Earlier intervals were unavailable. ':'')+'Times at '+escape(g.zone)+'.')+
      '<p class="skyCredit49">Forecast adapted from <a href="https://api.met.no/weatherapi/locationforecast/2.0/documentation" rel="noreferrer">MET Norway</a> · <a href="https://creativecommons.org/licenses/by/4.0/" rel="noreferrer">CC BY 4.0</a>. Wind converted to km/h. Crease estimates the dew risk.</p>')+
      '<small>MET Norway · hourly forecast</small>');
  }
  const stamp=f=>f.origin==='cricsheet'?(replay?'Historical replay':'Archived result')+' · '+matchDate(f):
    f.origin?(f.scheduleOnly?'Calendar only':'Reported result')+' · '+(f.received?'Checked '+when(f.received):'Selected schedule'):
    (delayed(f)?'Last known score · ':'Updated ')+when(f.received,!delayed(f)&&f.status==='Live');
  const outcome=v=>(v.wicket?'W':'')+(v.wide?'Wd':v.noball?'Nb':'')+(v.runs||(!v.wicket?'0':''));
  function live52(f){
    if(replay||!f.lane52||f.status!=='Live')return '';
    const b=f.last52,a=f.forecast,valid=a&&a.reference52===f.revision52&&!delayed(f)&&a.expires>now()&&!disconnected;
    const line=b?join(b.bowler+' to '+b.batter,(b.wicket?'Wicket · ':'')+b.runs+' run'+(b.runs===1?'':'s'),b.extras?b.extras+' extras':'',b.wide?'Wide':b.noball?'No ball':''):'Awaiting delivery details';
    const age=x=>Number.isFinite(x)&&x<=now()?Math.floor(now()-x)+'s ago':'unknown';
    return '<div class="equation">'+line+'</div><div class="fresh">Sportmonks · Single source · Updated '+age(f.received)+'</div><div class="fresh">Provider update '+(f.stamp?when(f.stamp,true):'unavailable')+' · '+
       (valid?'Forecast at innings '+escape(f.innings)+' · attempt '+escape(b?.attempt)+' · '+age(a.published):delayed(f)||disconnected?'Stale · predictions held':escape(f.reason||'Forecast pending'))+'</div>'
  }
  function scoreboard(f){
    const eq=f.equation||{};
    const chase=eq.target?join((f.revised?'Revised target ':'Target ')+eq.target,eq.required==null?'':eq.required+' needed'+(eq.remaining==null?'':' off '+eq.remaining+' balls')):f.revised?'Revised conditions':eq.lead!=null?Math.abs(eq.lead)+(eq.lead<0?' behind':' ahead'):'';
    return '<section class="scoreboard"><div class="pair">'+(replay?tag('Historical replay','Replay'):pill(f))+'<small>'+media(f)+'</small></div>'+
       '<h1 class="sr">'+escape(f.title)+'</h1><div class="teams">'+score(f)+'</div>'+
       (chase||f.innings?'<div class="equation">'+(f.innings?'Innings '+escape(f.innings)+'  ':'')+chase+'</div>':'')+
       (f.result?'<div class="verdict">'+escape(f.result)+'</div>':'')+
       live52(f)+'<div class="fresh">'+icon('clock')+stamp(f)+'</div></section>';
  }
  function numbers47(a,why){
    const valid=a?.runs&&Object.keys(a.runs).length===7&&rounded47(bins.map(k=>a.runs[k]));
    const high=valid?Math.max(...bins.map(k=>a.runs[k])):null;
    const graph=valid?bins.map((k,i)=>segment(k==='other'?'Other':k==='0'?'0 runs':k+(k==='1'?' run':' runs'),a.runs[k],valid[i],a.runs[k]===high)).join(''):hint(escape(a?.reasons?.ball||why));
    return zone('ball','Next delivery'+(a?'<small>#'+escape(a.attempt)+'</small>':''),
      (prob(a?.wicket)?'<div class="risk">'+icon('wicket')+'Team wicket <strong>'+pct47(a.wicket)+'</strong></div>':a?hint('Wicket risk unavailable.'):'')+
      (valid?'<div class="eyebrow">Total team runs</div>':'')+graph+
      (a?hint('Next attempt, including extras. Four team runs need not be a boundary. A wicket can coincide with runs. These are event probabilities.'):'')+
      (a?.basis&&!a.basis.reviewed?hint('Use caution · at least one model or timing check carries a warning.'):''),
      'primary47');
  }
  function over47(f,a){
    const o=f.lastOver,b=a?.over;
    const strip=o?'<div class="balls">'+o.attempts.map(t=>'<span class="'+(t.wicket?'out':!t.legal?'extra':'')+'">'+escape(outcome(t))+'</span>').join('')+
       Array.from({length:o.unit-o.legal},(_,i)=>'<span class="future" aria-label="Legal position '+(o.legal+i+1)+' pending">–</span>').join('')+'</div>'+hint('Observed attempts · dashed slots await legal balls. No separate slot forecast.'):'';
    return zone('runs',a?.unit===5?'Current set':'Current over',strip+'<div class="statrow">'+
      [['Scored',o?.banked??b?.banked],['Remaining',b?.runs],['Projected total',b?.total]].map(([l,v],i)=>'<div><small>'+l+'</small><strong>'+(Number.isFinite(v)?(i?decimal(v):v):'—')+'</strong></div>').join('')+'</div>'+
      (b?hint('Estimate for '+b.balls+' remaining legal balls, including extras.')+band(b):hint(escape(a?.reasons?.over||'Forecast paused.'))));
  }
  const choice=(group,key,label,selected)=>'<button type="button" data-choice="'+group+'" data-key="'+escape(key)+'" aria-pressed="'+(selected===key)+'">'+escape(label)+'</button>';
  function chase48(f){
    if(!f.revised)return '';
    const eq=f.equation||{};
    if(delayed(f)||f.pause||!Number.isFinite(eq.rate))return zone('runs','Revised conditions',
      hint(escape(delayed(f)?'Last reported score. Waiting for a fresh update.':f.pause||eq.status||'Pending revised terms')));
    return zone('runs','Revised chase',number(eq.rate,'required per over')+
      hint(escape(eq.required)+' runs from '+escape(eq.remaining)+' legal balls. Official target '+escape(eq.target)+'.')+
      hint('Current equation only. No estimated DLS target or win probability.'));
  }
  function joinSafe50(c,hi){
    const [low,high]=c.limits;
    return (hi?low+' aur '+high+' mein ':low+' and '+high+' differ by ')+(c.spread*100).toFixed(2)+(hi?' percentage points ka farq hai. Agla bowler badal sakta hai.':' percentage points. The next bowler may change.');
  }
  function sixth47(f,a,why){
    const hi=language==='hi',ev=a?.basis,x=a?.windows?.[horizon];
    const r=prob(a?.wicket)?(hi?'Agli delivery par wicket ka chance ':'Wicket on the next attempt · ')+pct47(a.wicket):escape(why);
    const period=a?.unit===5?' sets':' overs';
    const span=x?(hi?'Agle '+horizon+period+' mein lagbhag '+decimal(x.runs)+' runs.':'Next '+horizon+period+' · about '+decimal(x.runs)+' runs.'):hi?'Is window ka estimate abhi available nahi hai.':'No supported estimate for this window.';
    const facts=[];
    const recent=a?.pulse?.timeline?.at(-1);
    if(!a){
      const eq=f.equation;
      const show=f.revised&&Number.isFinite(eq?.rate)&&!delayed(f)&&!f.pause;
      return zone('sense','Sixth Sense',hint(escape(show&&hi?
        'Target badla hai. Ab '+eq.required+' runs ke liye '+eq.remaining+' legal balls hain. Purana forecast rok diya hai.':why)),'sense47');
    }
    if(ev&&Number.isFinite(ev.wickets)){
      if(recent && recent.at===a.legal && Number.isInteger(recent.windowRuns)&&Number.isInteger(recent.windowWickets)){
        facts.push(hi?'Pichhli window mein '+recent.windowRuns+' runs aur '+recent.windowWickets+' wicket.':
          recent.windowRuns+' runs and '+recent.windowWickets+' wickets in the latest window.');
      } else facts.push(hi?a.legal+' legal balls par '+ev.score+' runs, '+ev.wickets+' wicket.':ev.score+'/'+ev.wickets+' after '+a.legal+' legal balls.');
      if(ev.required!=null)facts.push(hi?ev.required+' runs chahiye, '+a.remaining+' balls baaki.':ev.required+' needed from '+a.remaining+' balls.');
      else if(a.over)facts.push(hi?'Is over mein '+a.over.banked+' runs ban chuke hain.':a.over.banked+' runs already scored this over.');
    }
    const info=a?.pulse?.facts||[];
    const extra=info.slice(0,2).map(x=>hint(escape(x))).join('');
    const pace=Number.isFinite(ev?.required)&&a.remaining>0?ev.required*a.unit/a.remaining:null;
    const rate=pace!=null?hint((hi?'Har '+a.unit+' balls par chahiye ':'Required per '+a.unit+' balls · ')+decimal(pace)):'';
    const check=a?.insight50,verified=!!(CG50.active&&check&&check.role==='Reviewer'&&check.forecast===a.id&&check.count===5&&check.weight===0);
    const review=verified?'<section class="panel review50">'+CG50.spark('Sixth Sense · Reviewer',42,true,replay?0:a.expires)+
      '<div><h2>Sixth Sense Insight</h2><small>Reviewer · '+(replay?'Historical replay':'Single source')+' · '+when(check.asOf,true)+'</small>'+
      '<p>'+escape(facts[0]||'')+'</p><p>'+escape(joinSafe50(check,hi))+'</p>'+
      explain('sense-proof','Review evidence',CG50.spark('Sixth Sense · Reviewer',68)+
      hint(join(check.version,check.status,check.ms+' ms',check.count+' engines'))+
      hint('No probability override. '+(replay?'Recalculation time, not match time.':'Live publication · '+when(a.published)))+
      hint('Score, wickets and legal deliveries checked. No verified numerical adjustment from news or weather.'))+'</div></section>':
      zone('sense','Sixth Sense',hint(CG50.active?'No eligible review for this forecast.':'Review display paused by owner.'));
    return review+zone('pulse','MatchPulse <button class="lang" data-lang="yes">'+(hi?'English':'Hinglish')+'</button>',
      [['Abhi','Now',recent&&recent.at===a.legal?escape(recent.windowRuns+' runs · '+recent.windowWickets+' wickets'):escape(ev.score+'/'+ev.wickets+' · '+a.legal+' legal balls')],['Aage','Ahead',r+'<small>'+span+'</small>'],['Kyun','Why',facts.join(' ')||escape(why)]].map(([h,en,t])=>'<div class="line"><b>'+(hi?h:en)+'</b><div>'+t+'</div></div>').join('')+
      (a?explain('why',hi?'Kyun? · Why?':'Why? · Model & evidence',rate+extra+
       hint(hi?'Probability model se hai. Form, pitch, news aur weather cards ka koi extra adjustment nahi. Aage ka bowler aur batting order badal sakte hain.':'Model probability. Supporting cards add no numerical adjustment. Future bowlers and batting order are uncertain.')+
       hint(join(ev?.model,ev?.method,ev?.review,ev?.trainingThrough?'Wicket training through '+ev.trainingThrough:''))+
       hint('Forecast '+escape(a.id?.slice(0,12))+' · Match state '+escape(ev?.snapshot?.slice(0,12)))+
       hint('Computed '+when(a.generated)+(a.published?' · Published '+when(a.published)+' · Event time unverified.':' · Recalculated from the archive.'))):''),'sense47');
  }
  function ahead47(f,a){
    const keys=['2','3','5','6','10','12','15'];
    const label=a?.unit===5?'sets':'overs';
    const estimate=(k,t)=>{
      const v=a?.windows?.[k];return '<article><h3>'+t+'</h3>'+(v?number(v.runs,'additional runs')+band(v)+(v.score!=null?hint('Projected score '+decimal(v.score)):''):hint(escape(a?.reasons?.[k]||(a&&k!=='next'&&a.remaining<Number(k)*a.unit?'Too few balls remain.':'No supported forecast at this stage.'))))+'</article>';
    };
    const marks=Object.keys(a?.marks||{});
    if(!marks.includes(mark))mark=marks.find(k=>a.marks[k].kind==='reviewed')||marks[0]||'';
    const m=a?.marks?.[mark],inn=a?.inningsTotal,w=a?.win;
    const odds=w&&!w.chaser&&rounded47([w.win1,w.win2,w.tie]);
    return zone('runs','Over outlook','<div class="choices" role="group" aria-label="Rolling overs">'+keys.map(k=>choice('rolling',k,k,horizon)).join('')+'</div><div class="twins">'+estimate('next',label==='sets'?'Next set':'Next over')+estimate(horizon,'Next '+horizon+' '+label)+'</div>'+hint('Rolling estimates start now. The next complete over starts after this one.'))+
      zone('pitch','Innings checkpoints',marks.length?'<div class="choices">'+marks.map(k=>choice('at',k,'At '+k,mark)).join('')+'</div>'+
        (Number.isFinite(m?.value)?number(m.value,(m.kind==='actual'?'observed':'projected')+' total at '+mark+' overs'):hint('No reviewed projection for this checkpoint.')):hint('No supported checkpoint.'))+
      zone('stadium','Innings & result',(inn?number(inn.runs,'projected final runs')+band(inn):hint('Final score estimate unavailable.'))+
       (w?.chaser&&prob(w.reach)?segment(w.chaser,w.reach,pct47(w.reach),true)+hint('Chance of reaching the target in regulation. No separate tie or no-result estimate.'):
        odds?[w.team1,w.team2,'Tie'].map((s,i)=>segment(s,[w.win1,w.win2,w.tie][i],odds[i])).join('')+hint('Regulation play only. No-result matches excluded.'):hint('No supported match outcome estimate.')));
  }
  function facts47(f,a){
    const ground=f.ground;
    const reports=f.origin==='bbl'&&f.status==='Completed'?(f.milestones||[]):[];
    const news=reports.map(m=>hint(join('Reported milestone',m.player,m.team,m.balls+'-ball century'))+
      hint('<a href="https://en.wikipedia.org/wiki/2026%E2%80%9327_Big_Bash_League_season" rel="noreferrer">BBL season report</a> · updated '+when(m.revision)+' · checked '+when(m.checked)+' · context only.')).join('');
    const official=replay&&f.id==='c1545498'?hint('<a href="https://www.cricket.com.au/news/4622016/melbourne-renegades-v-perth-scorchers-big-bash-league-bbl16-match-preview-venue-team-news-how-to-watch-broadcast-season-opener-chennai-marsh-fraser-mcgurk-bairstow-donald" rel="noreferrer">Cricket Australia · team news</a> · 11 Dec 2026 · pre-match preview. Link only, no model weight.'):'';
    const met=(f.weather||[]).filter(w=>Number.isFinite(w.valid)&&Math.abs(w.valid-f.start)<=3600&&w.issued<=w.valid&&w.issued<=data.now&&w.values).slice(0,1).map(w=>{
      const units={air_c:'°C',humidity:'%',wind_kmh:' km/h',rain_mm:' mm',dew_c:'°C'};
      const rows=Object.entries({air_c:'Temperature',humidity:'Humidity',wind_kmh:'Wind',rain_mm:'Rain',dew_c:'Dew point'}).filter(([k])=>Number.isFinite(w.values[k])).map(([k,label])=>label+' '+decimal(w.values[k])+units[k]);
      return rows.length?hint('Forecast · '+when(w.valid)+' · '+join(...rows))+hint('Issued '+when(w.issued)+' · display only. Ground dew unknown.'):'';
    }).join('');
    const last=f.deliveries||[];
    const info=hint(escape(f.venue||'Venue unavailable')+' · '+matchDate(f))+(f.toss?hint('Toss · '+escape(f.toss)):'')+
      (ground?hint('Cricsheet · median '+escape(ground.median)+' runs in '+escape(ground.n)+' first innings through '+escape(ground.latest)+' · '+(ground.division==='female'?'women’s':'men’s')+' T20 only.'):'')+
      hint('Match-day pitch report unavailable. Ground history is descriptive.');
    const x=a?.pulse?.id===a?.id?a?.pulse:null;
    const log=last.length?explain('balls','Recent deliveries · '+last.length,'<ol class="log">'+[...last].reverse().map(b=>'<li><b>'+escape(b.slot)+'</b><span>'+escape(b.bowler)+' to '+escape(b.batter)+'<small>'+escape(b.result)+'</small></span><strong>'+escape(outcome(b))+'</strong></li>').join('')+'</ol>'):'';
    return zone('pitch','Pitch & ground',info)+
     weather49(f,met)+
     (x?zone('people','Match pattern',evidence47(x)):'')+
     (log||players(f)?zone('news','Scorecard',log+players(f)):'')+
     zone('news','Team news · Last 48h',((f.news50||[]).filter(u=>u.published<=u.seen&&u.seen<=now()&&now()-u.published<172800&&/^https:\/\//.test(u.url)).map(u=>'<p><a rel="noreferrer" href="'+escape(u.url)+'">'+join(u.category,u.source)+'</a> · '+escape(u.status)+' · '+when(u.published)+' · seen '+when(u.seen)+'</p>').join('')||hint('No verified new reports in the last 48h.'))+hint('Display only · no model adjustment.')+((news||official)?explain('history50','Background',news+official):''));
  }
  function detail(f){
    const live=f.status==='Live',paused=!!f.pause||f.revised,raw=f.forecast;
    const ok=replay?data.kind==='historical'&&data.point===point:live&&!paused&&!delayed(f)&&!disconnected&&raw&&raw.published<=now()&&raw.expires>now();
    const a=ok&&raw?.id&&raw.basis?.snapshot&&raw.innings===f.innings?raw:null;
    const why=paused?(f.reason||'Play is interrupted or conditions changed.'):live&&delayed(f)?'Feed delayed. Waiting for a fresh, confirmed delivery.':f.reason||'Waiting for a checked forecast.';
    const route='<div class="route"><a href="/">'+icon('back')+' Matches</a><a href="/?archive=1">Archive</a></div>';
    const selector=replay?'<div class="selector"><strong>Replay · first innings</strong><div class="choices">'+[18,33,57,90].map(n=>choice('stage',String(n),Math.floor(n/6)+'.'+n%6+' ov',String(point))).join('')+'</div></div>':'';
    const result=replay?explain('actual'+point,'Reveal actual outcome',hint('Next delivery · '+escape(data.actual.runs)+(data.actual.runs===1?' run · ':' runs · ')+(data.actual.wicket?'wicket':'no wicket')+'. Innings finished on '+escape(data.actual.innings)+'.')+'<a href="/guest/match/'+encodeURIComponent(f.id)+'">View full scorecard</a>'):'';
    const watch=member&&!replay&&catalogue.includes(f.id.slice(1))?'<a class="cta" href="#replay">'+icon('play')+'Explore model replay</a>':'';
    const note=f.status==='Scheduled'?'Start time passed. Play and scores are unconfirmed.':f.status==='Upcoming'?f.scheduleOnly?'Schedule only · live coverage unconfirmed.':f.lineup?.length?'Playing XI received. Awaiting play.':'Awaiting confirmed toss and playing XI.':'';
    const profile=live||replay;
    const links=[['pulse','MatchPulse'],['forecast','Forecast'],['score','Scorecard'],['timeline','Timeline'],['players','Players'],['conditions','Conditions'],['stories','News']];
    return route+selector+scoreboard(f)+
      (f.awaiting50?hint('Result awaiting verification. Estimates are frozen.'):f.status==='Completed'?hint('Match ended · Live predictions closed.'):f.status==='Upcoming'&&f.start?hint(stage50(f)+when(f.start)+' · <span data-start50="'+Number(f.start)+'"></span>'):'')+
      '<nav class="jump50" aria-label="Match sections">'+links.map(([k,l])=>'<button data-jump="'+k+'">'+l+'</button>').join('')+'</nav>'+
      '<div class="columns"><div class="stack">'+
      (profile?(replay?hint('Historical replay · Cricsheet · no live accuracy claim.'):tag(a?'Experimental · single source':'Prediction paused',a?'':'hold'))+
        chase48(f)+sixth47(f,a,why)+(a?numbers47(a,why):'')+over47(f,a)+(a?ahead47(f,a):'')+result:
        (note?zone('calendar','Match status',hint(note)+(f.origin==='bbl'?'<a href="https://www.cricket.com.au/matches/series/CA%3A4691" target="_blank" rel="noreferrer">Cricket Australia ↗</a>':'')):'')+watch+
        (f.status==='Completed'?zone('news','Scorecard',players(f)||hint('No detailed scorecard in this source.')):'')+
        (f.origin&&f.origin!=='cricsheet'?hint('Wikipedia contributors · '+(f.sourceRevision?'Page revised '+when(f.sourceRevision):'Selected calendar')):''))+
        '</div><aside class="stack">'+facts47(f.status==='Completed'?{...f,batting:[],bowling:[]}:f,a)+'</aside></div>';
  }
  board.addEventListener('click',e=>{
    const t=e.target.closest('button');if(!t)return;
    const c=t.dataset;if(c.retry50){refresh();return}
    if(c.hour49!=null){
      const left=t.closest('.skyScroll49').scrollLeft;
      slot49=Number(c.hour49);paint();
      const next=board.querySelector('.skyScroll49 [aria-pressed=true]');
      if(next){next.parentElement.scrollLeft=left;next.focus({preventScroll:true})}
      return;
    }
    if(c.step){query.set(c.group,c.step);go();return}
    if(c.tab){
      if(archiveView){location.href='/#'+(c.tab==='Completed'?'Results':c.tab);return}
      active=c.tab;history.replaceState(null,'','/'+location.search+'#'+(active==='Completed'?'Results':active));paint();return;
    }
    if(c.choice==='rolling')horizon=c.key;
    if(c.choice==='at')mark=c.key;
    if(c.choice==='stage'&&point!==Number(c.key)){point=Number(c.key);++epoch;data=null;board.innerHTML=last=hint('Loading the selected replay…');refresh();return}
    if(c.jump){
      const dest=el('target-'+c.jump);
      if(dest){if(dest.tagName==='DETAILS')dest.open=true;dest.focus({preventScroll:true});dest.scrollIntoView({block:'start'})}
      return
    }
    if(c.lang)language=language==='hi'?'en':'hi';
    paint();
  });
  window.addEventListener('hashchange',()=>{if(id)location.reload();else{active=location.hash==='#Results'?'Completed':location.hash==='#Upcoming'?'Upcoming':'Live';paint()}});
  function evidence47(x){
    const available=true;
    const cards=(x?.profiles||[]).map((c,i)=>'<details data-keep="role'+i+'"><summary>'+escape(c.name)+' · '+escape(c.role)+' <small>'+escape(c.status)+'</small></summary>'+
       '<p>'+escape(c.summary)+'</p><p>'+escape(c.trait)+' · '+(c.den ? escape(c.num)+' / '+escape(c.den)+' historical · '+escape(c.start)+' to '+escape(c.end):'No qualifying sample')+'</p>'+
       (c.split||[]).map(line=>'<p>'+escape(line)+'</p>').join('')+
       (c.year39?'<p>This year · '+escape(c.year39.games)+' appearances · '+escape(c.year39.runs)+(c.role==='bowler'?' runs conceded':' runs scored')+' · '+escape(c.year39.wickets)+(c.role==='bowler'?' wickets':' outs')+' · available history only</p>':'')+
       (c.windows||[]).filter(r=>r.count).map(r=>'<p>Last '+escape(r.count)+' of '+escape(r.window)+' '+(c.role==='bowler'?'spells':'innings')+' · '+escape(r.runs)+' runs '+(c.role==='bowler'?'conceded':'scored')+' · '+escape(r.wickets)+(c.role==='bowler'?' wickets':' outs')+' · '+escape(r.fromDate)+' to '+escape(r.to)+'</p>').join('')+
       '<p>'+escape(c.matches)+' matches reviewed'+(c.games.length?' · Cricsheet IDs '+c.games.map(escape).join(', '):'')+'</p></details>').join('');
    const comp=x?.comparables;
    const pair=x?.matchup;
    const meetings=pair?'<h3>Last 24 months · available meetings</h3><p>'+escape(pair.attempts)+' attempts · '+escape(pair.runs)+' bat runs · '+escape(pair.dismissals)+' bowler wickets'+(pair.legal!=null?' · '+escape(pair.legal)+' legal balls · '+escape(pair.dots)+' dots · '+escape(pair.boundaries)+' boundaries':'')+'</p><p>'+pair.dates.map(escape).join(' · ')+' · Limited live history may omit older meetings'+(pair.support==='small'?' · Small sample':'')+'</p>':'';
    const past=comp?'<h3>Comparable innings · '+escape(comp.n)+'</h3><p>Before '+escape(x.before)+' · '+escape(comp.rule)+'</p>'+
      comp.examples.map(e=>'<p>'+join(e.day,'vs '+e.opponent,e.r+'/'+e.w+' after '+e.over+' overs','finished '+e.runs+'/'+e.lost,'Cricsheet '+e.id)+'</p>').join(''):'';
    const evidence=available?'<h3>Match Pattern</h3><p>'+escape(x.tags.join(' · ')||'Mixed evidence')+'</p>'+
       '<p>'+escape(x.source)+' · '+escape(x.version)+' · Snapshot '+escape(x.snapshot)+'</p>'+
       (x.required!=null?'<p>Required rate '+decimal(x.required)+' per over</p>':'')+
       (x.quota!=null?'<p>Current bowler · '+escape(x.quota)+' legal balls left in standard quota</p>':'')+
       (x.timeline.length?'<h3>What changed</h3><ol>'+x.timeline.map(e=>'<li>'+Math.floor(e.at/6)+'.'+e.at%6+' · '+e.score+'/'+e.lost+' · '+escape(e.reason)+' · '+e.windowRuns+' runs, '+e.windowWickets+' wickets in window</li>').join('')+'</ol>':'')+
       (x.ref?'<p>First innings reference · '+escape(x.ref.group)+' · '+escape(x.ref.period)+' · '+x.ref.n+' games · median '+x.ref.par+'</p>':'')+
       (cards?'<h3>Player &amp; team evidence</h3>'+cards+meetings+past:'<p>Profile history unavailable for this view.</p>')+
       '<p>Past records are descriptive. Pitch and dew are unconfirmed. Pattern adjustments have zero live weight.</p>':'';
    return evidence;
  }
  function players(f) {
    const info=[];
    if (f.lineup?.length) {
      info.push('<h3>Confirmed lineups</h3>'+f.teams.map(name=>'<p><strong>'+escape(name)+'</strong> · '+
        f.lineup.filter(r=>r.team===name).map(r=>escape(r.player)).join(', ')+'</p>').join(''));
    }
    for (const type of ['batting','bowling']) {
      const batting=type==='batting', rows=f[type];
      if (!rows?.length) continue;
      const fields=batting ? ['innings','player','runs','balls','fours','sixes'] : ['innings','player','overs','runs','wickets'];
      info.push('<table><caption>'+(batting?'Batting':'Bowling')+'</caption><thead><tr>'+
        fields.map(k=>'<th scope="col">'+(k==='innings'?'Inn':k)+'</th>').join('')+'</tr></thead><tbody>'+
        rows.map(row=>'<tr>'+fields.map(k=>'<td>'+escape(row[k]??'–')+'</td>').join('')+'</tr>').join('')+'</tbody></table>');
    }
    return info.length ? '<section class="players">'+info.join('')+'</section>' : '';
  }
  function paint(){
    if (!data) return;
    if (now()>=data.until) {
      data=null;
      filters.hidden=true;
      board.innerHTML=last='<p class="empty">Match information is temporarily unavailable.</p>';
      stream?.close();stream=null;
      return;
    }
    let html;
    if (data.unavailable) {
      filters.hidden=true;
      html='<h1>Match centre</h1><p>Public fixture coverage is not available yet. This page checks for updates automatically.</p>'+
        Object.values(stages).map(name=>'<section><h2>'+name+'</h2><p class="empty">No fixtures published.</p></section>').join('');
    } else if (id) {
      document.title=(data.match?.title || 'Match unavailable')+' · Crease Global';
      html=data.match ? detail(data.match) : '<p class="empty">This match is no longer listed. <a href="/">See all matches</a></p>';
    } else {
      filters47();
      html=home47();
    }
    if (data.openData || replay)html+=rights40();
    else if (data.archiveAvailable && !id)html+='<p class="scope40"><a href="/?archive=1">Open calendar and historical archive</a></p>';
    if (last===html){countdown50();return}
    const skyLeft=board.querySelector('.skyScroll49')?.scrollLeft;
    const focused=document.activeElement;
    const to=focused.closest('section')?.querySelector('h2')?.id;
    const href=focused.getAttribute('href');
    const inside=board.contains(focused);
    const opened=new Set([...board.querySelectorAll('details[open][data-keep]')].map(x=>x.dataset.keep));
    const activeTab=focused.dataset?.screen, activeDetail=focused.closest('details')?.dataset.keep;
    const inFilters=filters.contains(focused);
    const sel=inFilters&&focused.tagName==='INPUT'?[focused.selectionStart,focused.selectionEnd]:null;
    board.innerHTML=last=html;
    if(id){
      const panels=[...board.querySelectorAll('.panel')];
      const find=r=>panels.find(el=>r.test(el.querySelector('h2')?.textContent||''));
      const targets={pulse:find(/MatchPulse/),forecast:find(/Next (?:ball|delivery)|Forecast|Next attempt/i),score:find(/Scorecard/),timeline:board.querySelector('[data-keep="balls"]'),players:board.querySelector('.players')||find(/Match pattern/),conditions:find(/Match Weather/),stories:find(/Team news/)};
      board.querySelectorAll('[data-jump]').forEach(b=>{const t=targets[b.dataset.jump];if(!t){b.remove();return}t.id='target-'+b.dataset.jump;t.tabIndex=-1;t.style.scrollMarginTop='225px'})
    }
    CG50.adorn(board);CG50.observe();countdown50();
    const skyBar=board.querySelector('.skyScroll49');
    if(skyBar&&skyLeft)skyBar.scrollLeft=skyLeft;
    if(!id&&el('filterSpace')){
      el('filterSpace').replaceWith(filters);
      if(inFilters){focused.focus({preventScroll:true});if(sel)focused.setSelectionRange(...sel)}
    }
    board.querySelectorAll('details[data-keep]').forEach(x=>{x.open=opened.has(x.dataset.keep)});
    if (inside) {
      const link=href && [...board.querySelectorAll('a')].find(a=>a.getAttribute('href')===href);
      if(inFilters)return;
      const same=[...board.querySelectorAll('button')].find(n=>n.outerHTML===focused.outerHTML ||
        (focused.dataset.choice&&n.dataset.choice===focused.dataset.choice&&n.dataset.key===focused.dataset.key)||
        (focused.dataset.tab&&n.dataset.tab===focused.dataset.tab)||(focused.dataset.lang&&n.dataset.lang)) ||
        [...board.querySelectorAll('details[data-keep]')].find(n=>n.dataset.keep===activeDetail)?.querySelector('summary');
      (same||link||el(to)||el('matches'))?.focus({preventScroll:true});
    }
  }
  function countdown50(){
    const label=board.querySelector('[data-start50]');if(!label||!data)return;
    const n=Number(label.dataset.start50)-now();
    label.textContent=n<=0?'Awaiting provider confirmation':Math.floor(n/3600)+'h '+Math.floor(n%3600/60)+'m to scheduled start';
    if(Math.abs(Date.now()/1000-now())>120)label.textContent+=' · Device clock differs from server'
  }
  document.addEventListener('appearance50',()=>{language=CG50.settings.language;paint()});
  let retryStream=0;
  function events(enabled) {
    if (!enabled || document.hidden) {
      stream?.close();stream=null;
    } else if (!stream && window.EventSource && Date.now()>=retryStream) {
      const topic=/^[1-9]\d{0,14}$/.test(id)&&data?.match?.lane52;
      const src=stream=new EventSource('/guest/events'+(topic?'?match='+id:''));
      let cursor=0;
      src.addEventListener('match52',e=>{
        if(src!==stream||!topic||replay||document.hidden)return;
        try{
          const x=JSON.parse(e.data);
          if(x.key!==id||!Number.isSafeInteger(x.cursor)||(!x.snapshot&&x.base!==cursor))throw Error();
          const m=x.snapshot||{...data.match,...x.set};
          for(const field of x.drop||[])delete m[field];
          if(m.id!==id||!Number.isFinite(x.now)||!Number.isFinite(x.until)||x.until<=x.now||
             (m.forecast&&m.forecast.reference52!==m.revision52)||m.received<data.match.received)throw Error();
          cursor=x.cursor;++epoch;
          const prior=data,clock=Math.max(now(),x.now);
          syncAt=performance.now();data={match:m,now:clock,until:x.until,stream:true,mode:'provider'};
          disconnected=false;alertText();paint();signal50(prior,data);
          document.dispatchEvent(new Event('scores50'));
        }catch{events(false);disconnected=true;paint();refresh()}
      });
      stream.onmessage=()=>{
        // Invalidate the displayed target immediately while checking which innings changed.
        if (data?.match?.forecast) {disconnected=true;paint();}
        ++epoch;
        clearTimeout(timer);
        timer=setTimeout(refresh,45+Math.random()*520);
      };
      stream.onerror=()=>{
        if(src!==stream)return;
        stream?.close();stream=null;retryStream=Date.now()+8000+Math.random()*5000;
        clearTimeout(timer);timer=setTimeout(refresh,600+Math.random()*1100);
      };
    }
  }
  function signal50(previous,next){
    if(!previous||replay||document.hidden||disconnected)return;
    const flash=(selector,event)=>{
      const node=board.querySelector(selector);
      if(!node||document.documentElement.dataset.motion==='off')return;
      node.dataset.fx50=event;node.classList.add('fx50');
      setTimeout(()=>{if(node.dataset.fx50===event){node.classList.remove('fx50');delete node.dataset.fx50}},700)
    };
    if(previous.sections?.Live?.count!==next.sections?.Live?.count)flash('.tabs','status');
    const f=next.match,p=previous.match;
    if(!f||p?.id!==f.id||delayed(f))return;
    if(p.status!==f.status||p.pause!==f.pause)flash('.scoreboard','status');
    if(f.weather49?.checked> (p.weather49?.checked||0))flash('.sky49','weather');
    if(f.news50?.[0]?.published>(p.news50?.[0]?.published||0))flash('#target-stories','news');
    if(f.status!=='Live'||f.pause||f.revised||p.innings!==f.innings||f.received<=p.received)return;
    if(f.forecast&&f.revision52&&f.revision52===p.revision52&&!p.forecast){
      flash('#target-forecast','probability');
      if(f.forecast.insight50)flash('.review50','review')
    }
    const e=f.event50,b=p.event50;
    if(!e||!b||e.n!==b.n+1||e.prefix!==b.id||e.id===b.id)return;
    flash('.scoreboard',e.kind==='boundary'?(e.bat===6?'six':e.bat===4?'four':'delivery'):e.kind);
    if(f.forecast&&p.forecast&&f.forecast.id!==p.forecast.id&&f.forecast.expires>now()){
      if(prob(f.forecast.wicket)&&f.forecast.wicket!==p.forecast.wicket)flash('#target-forecast','probability');
      if(f.forecast.pulse&&JSON.stringify(f.forecast.pulse.timeline?.at(-1))!==JSON.stringify(p.forecast.pulse?.timeline?.at(-1)))flash('.sense47','pattern');
      if(f.forecast.insight50)flash('.review50','review')
    }
  }
  async function refresh(){
    if (document.hidden) return;
    if (request) {dirty=true;return;}
    clearTimeout(timer);
    const version=epoch, sent=performance.now();
    request=new AbortController();
    const deadline=setTimeout(()=>request?.abort(),8000);
    try {
      board.setAttribute('aria-busy','true');
      if(query.has('days')&&!['today','tomorrow','7','30'].includes(query.get('days')))query.delete('days');
      if(query.has('days'))query.set('zone',bounds52(query.get('days')));
      const res=replay?await fetch('/api/matches',{method:'POST',cache:'no-store',credentials:'same-origin',signal:request.signal,
        headers:{'Content-Type':'application/json','X-Crease-Client':'web'},body:JSON.stringify({action:'tour47',game:id.slice(1),balls:point})}):await fetch('/guest/feed'+(id ? '/'+id : archiveView ? '?archive=1'+(query.size?'&'+query:'') : query.size ? '?'+query : ''),
        {cache:'no-store',signal:request.signal,credentials:'omit'});
      if (version!==epoch) return;
      if(replay && (res.status===401||res.status===403)){
        data=null;filters.hidden=true;
        board.innerHTML=last='<section class="panel gate">'+title('play','Historical replay')+
          hint(res.status===401?'Sign in to explore free replays.':'Check account access or replay availability.')+
          '<a class="cta" href="/account">My account</a><a class="back" href="/">Back to matches</a></section>';return
      }
      if (res.status===404 || res.status===403 || res.status===503) {
        document.dispatchEvent(new Event('scores50'));
        data=null;
        filters.hidden=true;
        events(false);
        board.innerHTML=last='<p class="empty">'+(res.status===404 ? 'This match is no longer listed.' :
          'Match information is temporarily unavailable. Retrying automatically.')+' <a href="/">Match centre</a></p>';
        alertText();
        return;
      }
      if (!res.ok) throw Error();
      const update=await res.json();
      if (version!==epoch) return;
      if(replay && (update.kind!=='historical'||update.point!==point||update.match?.id!==id))throw Error();
      const previous=disconnected?null:data;
      if(id&&!previous?.match?.lane52&&update.match?.lane52)events(false);
      data=update;
      // Count network transit against the validity window, independent of the visitor's wall clock.
      syncAt=sent;
      disconnected=false;
      alertText();
      events(!replay && !data.unavailable && ((data.stream && !data.openData) || data.calendarStream===true));
      paint();signal50(previous,update);document.dispatchEvent(new Event('scores50'));
    } catch {
      if(version!==epoch)return;
      document.dispatchEvent(new Event('scores50'));
      disconnected=true;
      alertText(data ? 'Connection lost. Showing the last received update while we reconnect.' :
        'Scores are unavailable right now. Retrying automatically.');
      if (!data) board.innerHTML=last='<section class="panel">'+title('radio','Score service unavailable')+hint('Your preferences are safe. Reconnecting automatically.')+'<button data-retry50="yes">Retry now</button> <a href="/">Match centre</a></section>';
      else paint();
    } finally {
      clearTimeout(deadline);
      board.removeAttribute('aria-busy');
      request=null;
      // Poll with the live collection schedule and keep local expiration independent.
      const next=data?.match?.refreshAfter;
      const delay=dirty ? 100 : data?.openData && !disconnected ? 60000 : disconnected || !data ? 15000 : stream?.readyState===1 ? (id&&data?.match?.lane52?45000:15000) :
        data.match?.status==='Live' ? (next?Math.min(15000,Math.max(1000,next*1000)):5000) : 15000;
      const retry=dirty||disconnected;dirty=false;
      if(!replay||retry)timer=setTimeout(refresh,delay+(delay<500?0:Math.random()*1200));
    }
  }
  document.addEventListener('visibilitychange',()=>{
    if (document.hidden) {
      events(false);
      ++epoch;
      if(replay){data=null;board.innerHTML=last='';}
      disconnected=true;
      paint();
    } else {paint();refresh();}
  });
  window.addEventListener('pagehide',()=>{if(replay){++epoch;data=null;board.innerHTML=last='';}});
  window.addEventListener('pageshow',e=>{if(e.persisted){disconnected=true;paint();refresh();}});
  window.addEventListener('online',refresh);
  window.addEventListener('offline',()=>{disconnected=true;paint()});
  setInterval(()=>{if(!document.hidden&&data&&!replay&&(id||data.sections?.Live?.count||now()>=data.until))paint();},1000);
  refresh();
})();
