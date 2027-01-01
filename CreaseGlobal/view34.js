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
  for (const k of [...query.keys()]) if (!Object.hasOwn(stages,k) && !['team','format','division','league','scope','days','zone'].includes(k)) query.delete(k);
  let data, syncAt, request, timer, filterTimer, stream, dirty=false, disconnected=false, last='', epoch=0;
  const now = () => data.now + (performance.now()-syncAt)/1000;
  const age53=at=>Number.isFinite(at)&&at>0?'<span data-age53="'+at+'">—</span>':'time unknown';
  function updateAges53(root){
    for(const node of root.querySelectorAll('[data-age53]')){
      const t=+node.dataset.age53,n=Math.floor(now()-t);
      const value=n<0?'time unconfirmed':n<120?n+'s ago':n<3600?Math.floor(n/60)+'m ago':n<86400?Math.floor(n/3600)+'h ago':Math.floor(n/86400)+'d ago';
      if(node.textContent!==value)node.textContent=value
    }
  }
  function retryAfter(response){
    const hint=response.headers.get('Retry-After');
    const ms=/^\d+$/.test(hint)?Number(hint)*1000:Date.parse(hint)-Date.now();
    return Number.isFinite(ms)&&ms>0?ms:60000
  }
  function alertText(message='') {
    notice.hidden=!message;
    if (notice.textContent!==message) notice.textContent=message;
  }
  function delayed(f) {
    return f.status==='Live' && (disconnected || !Number.isFinite(f.received) || now()-f.received>=90 || f.received>now()+2 || now()>=f.freshUntil ||
      (f.stamp && (now()-f.stamp>=90||f.stamp>now()+2)) || f.reason?.startsWith('Feed delayed'));
  }
  const matchDate = f=>f.dateOnly ? escape(new Intl.DateTimeFormat(undefined,{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'}).format(new Date(f.dateOnly+'T00:00:00Z'))) : when(f.start);
  const rights40=()=>'<div class="source40"><strong>Sources</strong> · Results adapted from <a href="https://cricsheet.org/">Cricsheet</a> under <a href="https://opendatacommons.org/licenses/by/1-0/">ODC-By 1.0</a>. '+
    'Selected fixtures adapted from Wikipedia contributors, <a href="https://en.wikipedia.org/wiki/2026%E2%80%9327_Big_Bash_League_season">Big Bash League</a> and <a href="https://en.wikipedia.org/wiki/Sri_Lankan_cricket_team_in_India_in_2026%E2%80%9327">India tour</a>, '+
    '<a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>. Schedules and reported results adapted from the linked articles. Times normalised. The original calendar was reviewed on 24 Dec 2026. Check the organiser for changes.</div>';
  // Only animate a real change. Use stable keys for decorative DOM across redraws.
  function role62(role){
    const r=String(role||'').toLowerCase();
    const k=r.includes('allround')||r.includes('all-round')||r.includes('all round')?'both':r.includes('bowl')?'ball':r.includes('bat')?'bat':'';
    return k?'<span class="role62" aria-hidden="true">'+(k==='both'?icon('bat')+icon('ball'):icon(k))+'</span>':''
  }
  const dew62=r=>'<svg class="drop62" data-risk="'+(['Moderate','High','Low'].includes(r)?r:'unknown')+'" viewBox="0 0 20 24" aria-hidden="true"><path d="M10 2C8 7 3 11 3 15a7 7 0 0 0 14 0c0-4-5-8-7-13Z"/><path d="M6 15q0 3 3 3"/></svg>';
  function pill(f) {
    const label = delayed(f)?(f.pause||'Feed delayed'):f.displayStatus || (f.status==='Completed'?'Final':f.pause || (f.status==='Live'?'LIVE':f.status));
    return '<span class="tag '+(f.pause || delayed(f) ? 'hold' : f.status)+'">'+(f.status==='Live'&&!delayed(f)&&!f.pause&&!f.displayStatus?'<i class="pulse62" aria-hidden="true"></i>':'')+escape(label)+'</span>';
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
  let innings53=1,point=id==='c1545498'?64:33,horizon='5',mark='',language=CG50.settings.language,active=archiveView?'Archive':({Upcoming:'Upcoming',Results:'Completed',Live:'Live'}[location.hash.slice(1)]||'Featured');
  function crest(name){
    const clean=String(name||'TBC').trim(),words=clean.split(/\s+/);
    const short=words.length>1?words.slice(0,3).map(t=>t[0]).join(''):clean.slice(0,3);
    return '<span class="crest c'+([...clean].reduce((a,c)=>a+c.charCodeAt(0),0)%7)+'" aria-hidden="true">'+escape(short.toUpperCase())+'</span>';
  }
  function score(f){
    return (f.teams||[]).length?f.teams.map(name=>{
      const scores=(f.periods||[]).filter(p=>p.team===name);
      return '<div class="side">'+crest(name)+'<strong>'+escape(name||'TBC')+'</strong><div>'+
        scores.map(p=>'<b class="runs62">'+escape(p.runs??'–')+'/'+escape(p.wickets??'–')+(p.declared?'d':'')+'</b> <small>'+escape(f.format==='Hundred'&&p.balls!=null?p.balls+' balls':p.overs!=null?p.overs+' ov':'')+'</small>').join('<br>')+'</div></div>'
    }).join(''):'<strong>'+escape(f.title)+'</strong>';
  }
  function card(f){
    return '<a class="fixture" href="'+href87(f)+'"><div class="pair"><small>'+media(f)+'</small>'+pill(f)+'</div>'+
      '<small class="meta87">'+(f.title?escape(f.title)+' · ':'')+matchDate(f)+'</small><div class="teams">'+score(f)+'</div>'+
      win69(f,null,true)+(f.status==='Live'||f.status==='Upcoming'?'<small class="time69">'+minute69(f)+'</small>':'')+
      (f.toss&&!f.scheduleOnly?'<small class="toss87">'+escape(f.toss)+'</small>':'')+
      '<div class="bottom"><b>'+escape(f.result||f.venue||'Venue pending')+'</b><div>'+(f.result&&f.venue?escape(f.venue)+' · ':'')+
      (f.received?'Received '+age53(f.received):'Update time unavailable')+'</div>'+icon('next')+'</div></a>';
  }
  function filters47(){
    if(!el('team')){
      filters.innerHTML='<div class="status87" aria-label="Match status">'+[['Live','Live'],['Upcoming','Upcoming'],['Completed','Recent']].map(([k,label])=>'<button data-tab="'+k+'">'+label+'</button>').join('')+'</div>'+
        '<div class="scope87">'+['','International','Leagues','Domestic'].map(k=>'<button data-scope87="'+k+'">'+(k||'All')+'</button>').join('')+'</div>'+
        '<div class="fields"><label>'+icon('search')+'<input type="search" id="team" maxlength="80" placeholder="Team, match, series or XI" autocomplete="off" aria-label="Search teams, competitions, matches or confirmed players"></label>'+
      ['league','format','division'].map(k=>'<select id="'+k+'" aria-label="'+k+'"></select>').join('')+'<button id="clear">Reset</button></div>';
      el('team').value=query.get('team')||'';
      el('team').oninput=()=>{clearTimeout(filterTimer);filterTimer=setTimeout(updateFilters,340)};
      filters.onchange=e=>{if(e.target.matches('select'))updateFilters()};
      el('clear').onclick=()=>{query.delete('scope');query.delete('days');query.delete('zone');for(const node of filters.querySelectorAll('input,select'))node.value='';updateFilters()};
      filters.querySelector('.status87').onclick=e=>{if(e.target.dataset.tab)location.hash=e.target.dataset.tab==='Completed'?'Results':e.target.dataset.tab};
    }
    filters.hidden=!list87()&&!archiveView;
    filters.querySelector('.status87').hidden=archiveView;
    filters.querySelector('.scope87').hidden=archiveView||!!data.openData;
    filters.querySelectorAll('[data-tab]').forEach(b=>b.setAttribute('aria-pressed',String(active===b.dataset.tab)));
    filters.querySelectorAll('[data-scope87]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.scope87===(query.get('scope')||''))));
    for (const [k,label,options] of [['league','All competitions',active==='Archive'?data.archiveLeagues:data.leagues],['format','All formats',[...new Set([...(data.formats||[]),'T20','ODI','Test','T10'])]],['division','Gender',['male','female']]]){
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
    history.replaceState(null,'','/'+(archiveView?'?archive=1'+(query.size?'&'+query:''):query.size?'?'+query:'')+(active==='Completed'?'#Results':active==='Upcoming'?'#Upcoming':active==='Live'?'#Live':''));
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
  function filterPage54(items){
    return items.filter(f=>{
      return visible87(f);
    });
  }
  function section(name,s,limit){
    if(!s)return '';
    const move=(label,n)=>'<button data-group="'+name+'" data-step="'+n+'" aria-label="'+label+' '+stages[name]+'">'+label+'</button>';
    const pages=!limit&&s.pages>1?'<div class="pages">'+(s.page>1?move('Previous',s.page-1):'')+
      '<span>'+s.page+' / '+s.pages+'</span>'+(s.page<s.pages?move('Next',s.page+1):'')+'</div>':'';
    const list=filterPage54(s.items);
    const archive=name==='Completed'&&active==='Archive';
    const heading=archive?'Cricsheet archive':name==='Reported'?'Reported results':name==='Scheduled'?'Scheduled now':stages[name];
    return '<section><div class="heading"><h2 id="'+name+'" tabindex="-1">'+heading+' <small>'+((day50||kind50!=='All on page')?list.length+' on page':s.count)+'</small></h2>'+pages+
       (limit&&s.count>limit?'<button data-tab="'+(name==='Reported'?'Completed':name)+'" class="text">View all '+icon('next')+'</button>':'')+'</div>'+
       (list.length?(limit?'<div class="grid">'+list.slice(0,limit).map(card).join('')+'</div>':groups87(list)):'<div class="none87">'+icon('calendar')+'<h3>No published matches here</h3>'+hint('Try another format or check the upcoming schedule.')+'<a href="/#Upcoming">Upcoming fixtures →</a></div>')+'</section>';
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
  // Editorial defaults only. Starred teams and the actual start time break ties.
  const featurePolicy54={limit:6,soon:6*3600,priority:/international|world cup|premier league|big bash|\b(?:ipl|wpl|bbl|wbbl|psl|cpl|t20i|odi|test)\b/i};
  let picks54=[],all54=false;
  const summaries54=new Map();
  let pauseDetail54=0;
  function select54(items){
    const at=now(),seen=new Set(),sortKey=f=>{
      const t=f.start||Date.parse(f.dateOnly+'T00:00:00Z')/1000||0;
      const short=['T20','T20I','ODI','T10'].includes(f.format);
      const tier=Number.isInteger(f.priority78)?f.priority78:4;
      const rank=f.status==='Completed'?6:f.status==='Live'?(tier<4?tier:5):
        (tier<4&&t>at&&t-at<=86400)?4:5;
      const favorite=f.teams?.some(t=>CG50.settings.favorites.some(x=>x.toLowerCase()===t.toLowerCase()));
      const imminent=f.status==='Upcoming'&&t>=at-3*3600&&t<=at+featurePolicy54.soon;
      return [imminent?4:rank,f.status==='Live'?0:1,imminent?0:1,imminent?Math.abs(t-at):0,favorite?0:1,tier,short?0:1,rank===6?-t:t]
    };
    return filterPage54(items).filter(f=>f.id&&!seen.has(f.id)&&seen.add(f.id)).map(f=>[f,sortKey(f)])
      .sort(([,a],[,b])=>{for(let i=0;i<a.length;i++)if(a[i]!==b[i])return a[i]-b[i];return 0}).map(([f])=>f)
  }
  const mark54=f=>JSON.stringify([f.id,f.received,f.stamp,f.revision52,f.last52,f.currentRoles66,f.teams,f.status,f.innings,f.periods,f.pause,f.displayStatus,f.result,f.start,f.venue,f.toss,f.xi_confirmed,f.sheet69?.confirmed,f.ground69?.n,f.pattern76?.before,f.pattern76?.home?.[0],f.history71?.before,f.coverage71?.issued]);
  function highlight54(f){
    const key=escape(f.id);
    return '<article class="pick54" data-pick="'+key+'">'+card(f)+
      '<div class="peek54"></div><button class="open54" type="button" data-insight="'+key+'" aria-haspopup="dialog" aria-label="Open Sixth Sense match insight" aria-description="'+escape(f.teams?.join(' v ')||f.title)+'">'+CG50.spark('Sixth Sense',24)+'Sixth Sense '+icon('next')+'</button></article>'
  }
  function homeGrid54(s,up,reported,live){
    const pool=select54([...(s.Live?.items||[]),...(data.scheduled||[]),...(up?.items||[]),...(reported?.items||[])]);
    const featured=pool.filter(f=>centre.featured?.includes(String(f.id))||f.status==='Live'&&['T20','T20I','ODI','T10'].includes(f.format));
    const soon=pool.filter(f=>f.status==='Upcoming').slice(0,3);
    const long=pool.filter(f=>f.status==='Live'&&!featured.includes(f)).slice(0,2);
    const result=pool.filter(f=>f.status==='Completed').slice(0,2);
    picks54=all54?pool:[...new Set([...featured,...long,...(centre.upcoming===false?[]:soon),...(centre.recent===false?[]:result)])].slice(0,featurePolicy54.limit);
    if(!picks54.length)picks54=pool.filter(f=>f.status==='Live'||f.status==='Upcoming'&&centre.upcoming!==false||f.status==='Completed'&&centre.recent!==false).slice(0,featurePolicy54.limit);
    const info=live?'':data.openData?'No live scores available · Calendar only':query.size?'No live matches for this selection':'No live matches right now';
    return '<section class="features54"><div class="heading"><h2>'+(all54?'All matches on this page':'Featured matches')+'</h2>'+
      ((all54||pool.length>picks54.length)?'<button class="text" data-all54="more" aria-expanded="'+all54+'">'+(all54?'Show fewer':'All matches')+' '+icon('next')+'</button>':'')+'</div>'+
      (info?'<p class="gap54">'+icon('radio')+escape(info)+'</p>':'')+
      (picks54.length?'<div class="grid">'+picks54.map(highlight54).join('')+'</div>':hint('No published fixtures for this selection.'))+
      (all54?hint('Use the Live, Upcoming or Results tabs for each full list and its pages.'):'')+'</section>'
  }
  const openButton54=key=>[...board.querySelectorAll('[data-insight]')].find(b=>b.dataset.insight===key);
  function summary54(f){
    const r=summaries54.get(f.id);
    return r?.mark===mark54(f)&&r.until>now()&&r.match?r.match:f
  }
  function meeting60(f){
    const h=f.brief60?.meetings;
    if(!h?.n||!f.teams?.length)return '';
    return 'Last '+h.n+' meeting'+(h.n===1?'':'s')+' · '+f.teams.map((t,i)=>t+' '+h.wins[i]).join(' – ')+' wins'
  }
  function xi60(f){
    const players=f.team60?.players||f.lineup||[];
    if(f.team60?.confirmed!==true||f.teams?.length!==2||new Set(f.teams).size!==2)return false;
    return f.teams.every(t=>{
      const xi=players.filter(p=>p.team===t&&p.substitute===false);
      return xi.length===11&&new Set(xi.map(p=>p.player?.trim().toLowerCase()).filter(Boolean)).size===11
    })
  }
  function notes60(f){
    const v=f.brief60,w=f.weather49,g=f.ground,t=now(),items=[];
    if(f.toss)items.push('Toss · '+f.toss);
    else if(f.status==='Upcoming')items.push(f.scheduleOnly?'Toss unavailable':'Toss pending');
    if(v?.meetings?.n)items.push(meeting60(f)+' through '+v.meetings.through);
    if(g?.n&&f.format==='T20')items.push('Venue · median '+g.median+' in '+g.n+' first innings through '+g.latest+' · historical, not a pitch report');
    const start=w?.hours?.find(h=>h.slot===0&&Math.abs(h.valid-f.start)<=1800&&t<h.valid+3600&&h.fetched<=t);
    if(w?.until>t&&w.start===f.start&&start&&Number.isFinite(start.air)){
      items.push('Start · '+start.air+'°C'+(Number.isFinite(start.humidity)?' · '+start.humidity+'% humidity':'')+
        ' · dew '+(start.rain>0?'unclear during rain':start.dew||'unknown')+' (estimate)')
    }else if(f.status==='Upcoming')items.push('Match-hour weather and dew unknown');
    return items
  }
  function key60(f){
    return (f.brief60?.teams||[]).map(t=>{
      const current=xi60(f)&&t.current.length>0, p=(current?t.current:t.previous)[0];
      return [t.team,t.recent.length?t.recent.join(' ')+' (latest first)':'',p?(current?'In XI · ':'Previous appearance · ')+p.name+' · '+p.last.runs+' runs / '+p.last.wickets+' wkts in '+p.last.n+' games through '+p.through:''].filter(Boolean).join(' · ')
    })
  }
  function teams60(f){
    const b=f.brief60, roster=f.team60||{}, named=roster.players||f.lineup||[], checked=xi60(f);
    if(!f.teams?.length)return zone('people','Teams &amp; Players',hint('Team list unavailable.'),'teams60');
    const nameLink=(p,text)=>p?.token&&/^[a-f0-9]{18}$/.test(p.token)?
      '<a class="link54" href="/#player='+p.token+'&amp;'+escape(new URLSearchParams({cohort:b.cohort,before:b.asOf}).toString())+'">'+escape(text)+'</a>':escape(text);
    const stats=p=>p.last.runs+' runs · '+p.last.wickets+' wkts / '+p.last.n+' games';
    const more=p=>'<details><summary>'+escape(stats(p))+'</summary>'+hint('Through '+escape(p.through))+
      [...Object.entries(p.windows||{}).map(([k,z])=>['Last '+k,z]),[b.asOf.slice(0,4),p.year],['24 months',p.month24],['At this venue',p.venue]].map(([k,z])=>hint(escape(k)+' · '+(z.n?escape(z.runs+' runs · '+z.wickets+' wkts / '+z.n+' games'):'No sample'))).join('')+'</details>';
    const field=(f.teams||[]).map((team,i)=>{
      const list=named.filter(p=>p.team===team),t=b?.teams?.[i],form=t?.recent||[];
      const title=checked?'Confirmed playing XI':roster.squad?'Squad':list.length?'Reported players · provisional':f.status==='Completed'?'Team list unavailable':'';
      const names=list.map(p=>{
        const verified=checked&&!p.substitute&&t?.current.find(v=>v.listed===p.player);
        return '<li><b>'+role62(p.role)+nameLink(verified,p.player)+'</b><small>'+join(p.role,p.captain?'Captain':'',p.keeper&&p.role!=='Wicketkeeper'?'WK':'',p.substitute?'Substitute':'',verified?.icc||'')+'</small>'+(verified?more(verified):'')+'</li>'
      }).join('');
      const past=!list.length&&(t?.previous||[]).length>0?'<h4>Players to watch</h4><small>'+escape(t.through)+' · Previous match, subject to selection</small><ul>'+
        t.previous.slice(0,3).map(p=>'<li><b>'+nameLink(p,p.name)+'</b>'+more(p)+'</li>').join('')+'</ul>':'';
      return '<section><h3 class="team62">'+crest(team)+escape(team)+'</h3>'+(form.length?'<div class="strip60">'+form.map(v=>'<span class="'+(v==='W'?'win':'')+'">'+escape(v)+'</span>').join('')+'</div><small>Latest first · '+escape(t.through)+'</small>':'')+
        (title?'<p>'+escape(title)+'</p>':'')+(names?'<ul>'+names+'</ul>':'')+past+'</section>'
    }).join('');
    const duel=b?.duels?.map(d=>hint(escape(d.batter+' v '+d.bowler+' · '+d.runs+' runs off '+d.balls+' · '+d.outs+' dismissals · 24m'))).join('');
    const pairing=duel||(f.status==='Completed'?'No current pair after play.':checked?'Awaiting a verified active pair or direct history.':'Matchup follows confirmed players and verified history.');
    return zone('people','Teams &amp; Players','<div class="xi62" data-confirmed="'+checked+'">'+(checked?'✓ Playing XI confirmed':f.status==='Completed'?'Match complete':'Playing XI not announced')+'</div>'+(meeting60(f)?hint(escape(meeting60(f))+' · through '+escape(b.meetings.through)):'')+
      '<div class="roster60">'+field+'</div>'+(roster.at?hint('Team list checked '+when(roster.at)):'')+
      (b?hint(escape(b.cohort)+' · Last five covered games · updated '+when(b.preparedAt)+' · context only'):'')+
      (member?'<a class="players54 link54" href="/#players">Players &amp; rankings →</a>':'<a href="/#players">Sign in for player profiles →</a>')+
      (!(f.forecast?.pulse?.roles?.striker&&f.forecast?.pulse?.roles?.bowler)?'<div class="duels60"><h3>Matchup</h3>'+(duel||hint(pairing))+'</div>':''),'teams60')
  }
  function review61(f){
    const v=f.editor61, t=now();
    if(replay||!v||v.weight!==0||!v.facts?.length||!(v.cutoff<=v.generated&&v.generated<=t&&t<v.expires)||
       f.status==='Live'&&(delayed(f)||f.pause||!f.freshUntil||f.freshUntil<=t))return null;
    return v
  }
  function evidence61(f){
    const v=review61(f),a=projected53(f);
    if(replay)return '';
    const lines=[...facts64(f,a),...(v?v.facts.filter(r=>!r.token).map(r=>r.text):[...notes60(f),...key60(f)])].filter(Boolean);
    const watch=v?.facts.filter(r=>r.token).slice(0,2)||[];
    if(!lines.length&&!watch.length)return '';
    const lead=line64(f,a)||(a&&a.pulse?.id===a.id?angleLine54(f,a):lines[0])||brief54(f,a);
    const reasons=[...new Set([...(pair64(f)&&a?.pulse?.id===a?.id?a?.pulse?.facts||[]:[]),...lines,...(a?.pulse?.id===a?.id?a?.pulse?.facts||[]:[])])].filter(t=>t&&t!==lead).slice(0,3);
    const stamp=pair64(f)?when(a?.published||f.received):v?when(v.generated):f.brief60?.preparedAt?when(f.brief60.preparedAt):'';
    return '<section class="editor61"><div><b>'+(pair64(f)&&a?'Current estimate':v?'Match insight':'Match context')+'</b><small>'+stamp+'</small></div><p>'+escape(lead)+'</p>'+
      (reasons.length?'<details class="why61"><summary>Why?</summary><ol>'+reasons.map(t=>'<li>'+escape(t)+'</li>').join('')+'</ol></details>':'')+
      (watch.length?'<h3>Players to watch · if selected</h3>'+watch.map(r=>'<p>'+escape(r.text.replace(' · previous team only',''))+'</p>').join(''):'')+
      hint('Form and conditions are context. No extra adjustment to the forecast.')+'</section>'
  }
  function brief54(f,a){
    if(f.status==='Completed')return f.awaiting50?'Awaiting verification':f.result||'Result unavailable';
    const w=a?.win;
    if(w?.chaser&&prob(w.reach))return w.chaser+' · '+pct47(w.reach).replace('&lt;','<').replace('&gt;','>')+' to reach the target in regulation';
    const rates=w&&!w.chaser&&w.team1&&w.team2&&rounded47([w.win1,w.win2,w.tie]);
    if(rates){for(const [k,v] of rates.entries())rates[k]=v.replace('&lt;','<').replace('&gt;','>');return w.team1+' '+rates[0]+' · '+w.team2+' '+rates[1]+' · Tie '+rates[2]}
    if(['Upcoming','Scheduled'].includes(f.status))return meeting60(f)||'Team outlook awaits comparable evidence.'
    return 'Not enough evidence'
  }
  function key54(a){
    const x=a?.pulse;if(!a||x?.id!==a.id)return [];
    const m=x.matrix53?.weight===0&&x.matrix53.status==='Descriptive'?x.matrix53:null;
    const list=[];
    for(const [role,key,name,stat,value] of [['Striker','batter',x.roles?.striker,m?.striker24,'runs'],['Non-striker','partner',x.roles?.non_striker,null,'runs'],['Bowler','bowler',x.roles?.bowler,m?.bowler24,'wickets']]){
      if(!name)continue;
      const profile=x.profiles?.find(p=>p.name===name&&p.role===key);
      const reason=stat?.games>0&&Number.isFinite(stat[value])?stat[value]+' '+value+' in '+stat.games+' games · 24m':profile?.summary;
      list.push(role+' · '+name+' — '+(reason||'Profile evidence unavailable'))
    }
    return list
  }
  // A bounded, same-origin read of the same public match projection. Never poll a provider.
  async function detail54(f){
    if(replay||!data||document.hidden||disconnected||performance.now()<pauseDetail54||!['Live','Upcoming'].includes(f.status)||delayed(f))return;
    if((data.openData||f.scheduleOnly)&&(!/^w[a-f0-9]{12}$/.test(f.id)||opened54!==String(f.id)))return;
    const rec=summaries54.get(f.id),mark=mark54(f);
    if(rec?.mark===mark&&(rec.pending||rec.retry>now()))return;
    rec?.control.abort();
    const r={mark,pending:true,control:new AbortController(),retry:now()+15};
    summaries54.set(f.id,r);
    const abort=setTimeout(()=>r.control.abort(),6000),sent=performance.now();
    try{
      const res=await fetch('/guest/feed/'+encodeURIComponent(f.id),{credentials:'omit',cache:'no-store',signal:r.control.signal});
      if(res.status===429)pauseDetail54=performance.now()+retryAfter(res);
      if(res.status===403||res.status===401){r.retry=now()+60;r.denied=true}
      if(!res.ok)return;
      const d=await res.json(),m=d.match;
      if(!data||summaries54.get(f.id)!==r||!Number.isFinite(d.until)||!Number.isFinite(d.now)||!m||String(m.id)!==String(f.id)||m.status!==f.status||d.until<=d.now+(performance.now()-sent)/1000)return;
      if(f.status==='Live'&&((f.revision52&&m.revision52!==f.revision52)||m.received!==f.received||f.innings!==m.innings||JSON.stringify(m.periods)!==JSON.stringify(f.periods)))return;
      if(f.teams?.join('|')!==m.teams?.join('|')||f.start!==m.start||f.venue!==m.venue||f.toss!==m.toss)return;
      r.until=Math.min(d.until,data.until,m.forecast?.expires||Infinity,now()+(m.status==='Live'?90:300));
      r.match=m;r.retry=m.status==='Live'&&!m.forecast?now()+10:r.until
    }catch{}finally{
      r.pending=false;clearTimeout(abort);
      if(data&&summaries54.get(f.id)===r)syncInsights54(false)
    }
  }
  function syncInsights54(load=true){
    const cards=!id&&['Featured','Intelligence','News'].includes(active)&&data&&!data.unavailable?picks54:[];
    for(const [key,r] of summaries54)if(!cards.some(f=>f.id===key)){r.control.abort();summaries54.delete(key)}
    for(const [i,f] of cards.entries()){
      const n=openButton54(String(f.id))?.previousElementSibling;if(!n)continue;
      if(load&&((i<3&&f.status==='Live')||opened54===String(f.id)))detail54(f);
      const m=summary54(f),a=projected53(m);
      const txt=focusLine54(m,a);
      if(n.last54!==txt){n.last54=txt;n.innerHTML=txt}
    }
    if(!opened54)return;
    const source=id?data?.match:cards.find(f=>String(f.id)===opened54);
    if(!source||String(source.id)!==opened54||now()>=data.until){dismiss54();return}
    fillInsight54(id?personal64(source):summary54(source))
  }
  const insight54=document.createElement('dialog');
  insight54.className='read54';insight54.setAttribute('aria-labelledby','insight-title54');
  document.body.append(insight54);
  let opened54='',deadline54=0,closing54,serial54=0,trigger54;
  const motion54=()=>!document.hidden&&!matchMedia('(prefers-reduced-motion: reduce)').matches&&!CG50.settings.saveData&&!navigator.connection?.saveData&&document.documentElement.dataset.motion!=='off';
  function position54(){
    if(!opened54)return;
    const t=openButton54(opened54)||trigger54;
    if(!t||innerWidth<720){insight54.style.removeProperty('left');insight54.style.removeProperty('top');return}
    const {left,right,top,bottom}=t.getBoundingClientRect(),w=insight54.offsetWidth,h=insight54.offsetHeight;
    insight54.style.left=Math.max(12,Math.min(innerWidth-w-12,right+w+18<=innerWidth?right+12:left-w-12>0?left-w-12:(left+right-w)/2))+'px';
    insight54.style.top=Math.max(12,Math.min(innerHeight-h-12,(top+bottom-h)/2))+'px'
  }
  function dismiss54(focus=true){
    if(!opened54)return;
    const back=openButton54(opened54)||trigger54;
    clearTimeout(closing54);++serial54;opened54='';deadline54=0;
    insight54.close();insight54.replaceChildren();
    if(focus)(back?.isConnected?back:el('matches')).focus({preventScroll:true});
    trigger54=null
  }
  function timed54(version){
    if(!opened54||version!==serial54||!deadline54)return;
    clearTimeout(closing54);
    const ms=deadline54-performance.now();
    if(ms<=0)dismiss54();
    else closing54=setTimeout(()=>timed54(version),Math.ceil(ms))
  }
  for(const event of ['pointerdown','wheel','keydown','touchmove']){
    insight54?.addEventListener(event,e=>{
      if(!e.isTrusted||!opened54||!deadline54)return;
      deadline54=performance.now()+45000;
    },{passive:true});
  }
  function show54(t){
    const f=id?data?.match:picks54.find(m=>String(m.id)===t.dataset.insight);
    if(!f||!data||now()>=data.until)return;
    dismiss54(false);trigger54=t;opened54=t.dataset.insight;
    insight54.innerHTML='<div class="cap54">'+CG50.spark('Sixth Sense',30)+'<strong id="insight-title54">Sixth Sense</strong><button type="button" aria-label="Close Sixth Sense" data-dismiss54 autofocus>×</button></div>'+
       '<div class="readBody54"></div><div class="foot54"><small id="timer54">Closes after 45 seconds</small><button type="button" data-extend54 aria-pressed="false" aria-describedby="timer54">Keep open</button><a class="cta" href="/guest/match/'+encodeURIComponent(f.id)+'">View match '+icon('next')+'</a></div>';
    syncInsights54();if(!opened54)return;
    insight54.classList.toggle('sparkIn54',motion54());
    insight54.showModal();position54();
    deadline54=performance.now()+45000;timed54(++serial54)
  }
  function check54(a){
    const c=a?.insight50;
    return CG50.active&&c?.role==='Reviewer'&&c.forecast===a.id&&c.count===5&&c.weight===0&&['CHECKS PASSED','WARNING'].includes(c.status)&&Array.isArray(c.limits)&&c.limits.length===2&&Number.isFinite(c.spread)&&c.spread>=0
  }
  function fillInsight54(f){
    const body=insight54.querySelector('.readBody54');if(!body)return;
    const a=projected53(f),x=a&&a.pulse?.id===a.id?a.pulse:null;
    const experimental=a&&prob(a.wicket)?'Next attempt wicket · '+(a.wicket*100).toFixed(2)+'%':'';
    const live=f.status==='Live',pre=['Scheduled','Upcoming'].includes(f.status),final=f.status==='Completed';
    const xi=xi60(f)?'Playing XIs confirmed':'Playing XI not announced';
    const state=final?(f.awaiting50?'Verification pending':f.result||'Match completed'):pre?
      (f.status==='Scheduled'?'Start unconfirmed':'Pre-match')+' · '+xi:
      delayed(f)?'Forecast paused.':f.pause||(pair64(f)?
        [f.crease64.striker||'Next batter pending',f.crease64.bowler||'Next bowler pending'].join(' v '):'')||f.reason||[x?.roles?.striker&&x.roles.striker+' on strike',x?.roles?.bowler&&x.roles.bowler+' bowling'].filter(Boolean).join(' · ')||'Awaiting a confirmed pair';
    const check=check54(a);
    const notes=[...(x?.facts||[]),...(f.source66==='Roanuz'?reasons69(f,a):[])].filter(v=>typeof v==='string').slice(0,3);
    if(a&&a.windows?.['5']&&!notes.includes(angleLine54(f,a)))notes.unshift(angleLine54(f,a));
    if(check)notes.push('Reviewer · '+a.insight50.status+' · '+joinSafe50(a.insight50,language==='hi'));
    if(!notes.length){
      if(f.venue)notes.push('Ground · '+f.venue);
      if(pre&&f.teams?.length&&!xi60(f))notes.push('Playing XI not announced');
      if(!a)notes.push(final?'No forecast after play.':pre?'A checked pre-match model outlook is not available for this fixture.':'No eligible forecast at this revision.')
    }
    const keys=key54(a),context=notes60(f),who=x?.roles,hasPair=who?.striker&&who?.bowler;
    if(!keys.length&&pre)keys.push(...key60(f));
    const block=(k,v)=>'<section><h3>'+k+'</h3>'+v+'</section>';
    const date=live&&!replay?(f.periods?.length?'Score received '+age53(f.received):'Live score unavailable'):matchDate(f);
    const pending=summaries54.get(f.id);
    const next64=a?.windows?.next;
    const read=read81(f);
    const verdict=read?escape(read.next||'Next delivery pending.'):live&&a&&pair64(f)?(next64&&Number.isFinite(next64.runs)?'Next '+(a.unit===5?'set':'over')+' · '+decimal(next64.runs)+' runs expected':
      Number.isFinite(a.inningsTotal?.runs)?'Innings estimate · '+decimal(a.inningsTotal.runs)+' runs':'Next delivery'):
      pending?.pending&&!a?'Checking this score…':pending?.denied?'Public match details unavailable.':!a&&live?escape(f.reason||'No current forecast.'):escape(brief54(f,a));
    const short=read?'':evidence61(f);
    const rows='<div class="pair">'+(replay?tag('Historical replay'):pill(f))+'<small>'+date+'</small></div><div class="teams">'+score(f)+'</div>'+hint(media(f))+
       block('Abhi · Now',escape(read?read.lead:f.source66==='Roanuz'?glance69(f,a):state)+(read?.what&&read.what!==read.lead?hint(escape(read.what)):''))+win69(f,a)+
       short+
       block('Aage · Outlook',final?'Match ended':verdict+(experimental?hint(experimental):'')+(a?hint((replay?'Replay · Cricsheet':'Experimental · single source · issued '+age53(a.published))+
       (a.win?.chaser?' · Tie and no-result not estimated.':a.win?' · Regulation only, no result excluded.':'')):'') )+
       (!short&&context.length?block('Conditions',context.filter(n=>!n.startsWith('Last ')||a?.win).map(escape).join('<br>')+hint('No extra model weight.')):'')+
       (pre&&keys.length&&!review61(f)?.facts.some(r=>r.token)?block('Players to watch',keys.map(escape).join('<br>')):'')+
       (read?block('Why?',[...new Set([...read.proof,...read.lines,...reasons69(f,a)])].filter(z=>z!==read.lead&&z!==read.what&&z!==read.next).slice(0,6).map(escape).join('<br>')):short?'':block('Why?',notes.slice(0,3).map(escape).join('<br>')))+
       '<details class="insightRecords54"><summary>Players &amp; matchup</summary>'+
       (pre&&keys.length?'':block('Key players',keys.length?keys.map(t=>'<div>'+escape(t)+'</div>').join(''):'No measured lineup evidence yet.'))+
       block('Matchup',pair64(f)?duel64(f,true):hasPair?escape(who.striker+' v '+who.bowler)+'<div data-pair54></div>':f.brief60?.duels?.length?f.brief60.duels.map(d=>escape(d.batter+' v '+d.bowler+' · '+d.runs+'/'+d.balls+' balls, '+d.outs+' dismissals · 24m')).join('<br>'):'Waiting for a confirmed striker and bowler.')+
       hint('Player history, weather and news are context only. These cards add no model weight.')+'</details>';
    if(rows!==body.snapshot54){
      const open=body.querySelector('.insightRecords54')?.open;
      const whyOpen=body.querySelector('.why61')?.open;
      const wasWhy=document.activeElement===body.querySelector('.why61 summary');const focused=body.contains(document.activeElement);
      body.snapshot54=rows;body.innerHTML=rows;
      if(whyOpen&&body.querySelector('.why61'))body.querySelector('.why61').open=true;
      const records=body.querySelector('.insightRecords54');
      if(open)records.open=true;
      records.ontoggle=position54;
      if(focused)(wasWhy&&body.querySelector('.why61 summary')||records.querySelector('summary')).focus({preventScroll:true});
      position54()
    }
    updateAges53(body);
    if(hasPair&&!pair64(f))attachPair54(body,f,a,true)
  }
  insight54.addEventListener('cancel',e=>{e.preventDefault();dismiss54()});
  insight54.addEventListener('click',e=>{
    if(e.target.closest('[data-dismiss54]'))return dismiss54();
    if(e.target.closest('a'))return dismiss54();
    if(e.target===insight54){
      const b=insight54.getBoundingClientRect();
      if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)return dismiss54()
    }
    const keep=e.target.closest('[data-extend54]');
    if(keep){
      clearTimeout(closing54);deadline54=deadline54?0:performance.now()+45000;
      keep.textContent=deadline54?'Keep open':'Restart timer';
      el('timer54').textContent=deadline54?'Closes after 45 seconds':'Timer paused';
      keep.setAttribute('aria-pressed',String(!deadline54));timed54(++serial54)
    }
  });
  for(const event of ['hashchange','pagehide','popstate'])window.addEventListener(event,()=>dismiss54());
  window.addEventListener('resize',position54);
  // A replacement scorecard may arrive while the visitor is reading.
  // Keep the dialog anchor current and invalidate old attempts on a new revision.
  insight54.addEventListener('close',()=>{if(!insight54.open&&opened54)dismiss54()});
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)timed54(serial54)});
  const pairReads54=new Map();
  let priorEdge54='',selected54='overall',pairWait54=0;
 // A confirmed 401 from appearance50 saves unauthenticated lookups. Access
 // decisions still belong to /api/matches, including every authorized read.
 const guestConfirmed54=()=>document.documentElement.dataset.viewerSession==='guest';
 document.addEventListener('crease-session-closed',()=>{
    pairReads54.clear();priorEdge54='';selected54='overall';
    for(const n of document.querySelectorAll('[data-pair54]'))n.textContent='Sign in to view this matchup.';
 });
  const pairStatus54=code=>code===429?'Matchup request limit reached. Retry after the cooldown.':
    code===401?'Sign in to see cross-league history.':code===403?'The archive is unavailable for this account.':'Cross-league evidence unavailable.';
  function rank54(rank,role=''){
    if(!rank)return 'ICC ranking unavailable · no dated record';
    const tags=(rank.categories||[]).filter(s=>!role||s.category.toLowerCase().startsWith(role));
    const stamp=tags.map(s=>join(s.category,s.rank>0?(s.status==='Stale'?'Stale · last known ':'')+'#'+s.rank:s.status==='Not eligible'?'Not applicable':s.status,
      Number.isFinite(s.rating)?'Rating '+s.rating:'',s.day,s.change!=null?'Change '+(s.change>0?'+':'')+s.change:'')).join(' / ');
    return join(rank.label,rank.counterpart?'International context':'')+' · '+(stamp||escape(rank.status))
  }
  const small54=t=>'<div class="sub54">'+t+'</div>';
  function quality54(t,bat,edge,full=false){
    if(!t||t.weight!==0)return '';
    const metric=bat?'SR':'R/6';
    const badges={Strong:['up','M3 15l6-6 4 4 8-9m-7 0h7v7'],Average:['even','M3 9h18M3 15h18'],Poor:['low','M3 6l6 6 4-4 8 10m-7 0h7v-7'],Mixed:['muted','M3 15l6-6 6 6 6-6'],Limited:['muted','M5 12h14']};
    function cell(label,s){
      const grade=Object.hasOwn(badges,s?.grade)?s.grade:'Limited', [theme,path]=badges[grade];
      const evidence=s?.balls?s.balls+' balls · '+metric+' '+s.rate:s?.note||'No sample';
      const meaning=grade==='Limited'?'Insufficient evidence':grade==='Poor'?'Less favorable':grade;
      const reference=s?.comparison;
      const context=reference?join(s.games+' matches',reference.comparisonGames+' comparison matches','Gap '+reference.gap+' runs per 100','Interval '+reference.low+' to '+reference.high):
        label==='Matchup'?join(edge.reason,edge.criteria):join(s?.note||'No clear comparison in this sample.');
      return '<details class="pace54 '+theme+'"><summary><small>'+escape(label)+'</small><b><svg viewBox="0 0 24 22" aria-hidden="true"><path d="'+path+'"/></svg>'+meaning+'</b><small>'+escape(evidence)+'</small></summary>'+
        small54((bat?'Batting':'Bowling')+' · '+escape(label)+' only. '+context)+'</details>'
    }
    const matchup=edge?({'Batter edge':bat?'Strong':'Poor','Bowler edge':bat?'Poor':'Strong',Balanced:'Average'}[edge.label]||'Limited'):null;
    const tab=Object.entries(t.phase||{}).map(([k,v])=>[k,v]);
    const panels=tab.map(([k,v])=>'<div><span>'+escape(({opening:'Opening',middle:'Middle',closing:'Closing'})[k]||k)+'</span><b>'+escape(metric+' '+v.rate)+'</b><small>'+escape(v.balls)+' balls</small></div>').join('');
    const style=Object.entries(t.style||{}).map(([k,v])=>cell('vs '+k,v)).join('');
    const controls=Object.entries({Form:t.form,Venue:t.venue,Pressure:t.pressure,...t.style}).map(([k,v])=>{
      const c=v?.comparison;
      return c?small54(join(k,v.games+' matches vs '+c.comparisonGames,'Δ '+c.gap+' runs/100','interval '+c.low+' to '+c.high)):''}).join('');
    return '<div class="quality54"><div class="grades54">'+cell('Form',t.form)+cell('Venue',t.venue)+cell('Pressure',t.pressure)+
      (edge?cell('Matchup',{grade:matchup,note:edge.legal+' legal · 24m'}):'')+'</div>'+
      '<details class="scope54"'+(full?' open':'')+'><summary>'+escape(bat?'Phases & bowling type':'Phase usage')+'</summary>'+
      (panels?'<div class="phase54">'+panels+'</div>':small54('No phase breakdown for this format.'))+
      (style?'<div class="grades54">'+style+'</div>'+small54('Wikidata · CC0 · listed styles as of '+escape(t.seen)+'. Only identified opponents.'):small54(bat?'No dated pace or spin split.':'No verified batting-hand split.'))+
      small54('24 months · phase by innings length, not fielding restrictions.')+'</details>'+
      '<details class="scope54"><summary>How to read these labels</summary>'+
      small54('Scoring tempo only · same format and division. Form uses up to 10 matches in 12 months vs earlier games in 24 months. Venue compares this ground with others. Pressure compares chases above 9 required per six balls with the prior year in that band.')+
      small54('At least 36 balls in 6 matches vs 120 in 10. Strong or less favorable needs a phase-matched interval beyond ±10 runs per 100 and supporting dismissal direction. Lower cost favours bowlers. Average requires the whole interval within ±10 and similar dismissal rates. Mixed means uncertain. Insufficient evidence means too few comparisons.')+
      small54('A dated style split compares pace with spin. Matchup uses its separate two-player rule. No change to model probabilities.')+controls+'</details></div>'
  }
  function contenders54(d){
    if(!d.batter?.tempo||!d.bowler?.tempo)return '';
    const card=(p,bat)=>{
      const metric=s=>!s||!(bat?s.balls:s.legal)?'—':bat?s.runs+' / '+s.balls:s.wickets+'w · '+s.economy6;
      const lines=[['Last 5',p.form5],['Last 10',p.form10],[d.before.slice(0,4),p.year]];
      return '<section class="star54"><header>'+icon(bat?'bat':'ball')+'<span>'+escape(bat?'Batter':p.styleEvidence?.style||'Bowler')+'</span></header><h3>'+escape(p.name)+'</h3>'+
        '<small>'+escape(d.format+' · '+d.scope+' · '+(bat?'runs / balls':'wkts · runs per 6'))+'</small>'+
        '<div class="phase54">'+lines.map(([k,s])=>'<div><small>'+escape(k)+'</small><b>'+escape(metric(s))+'</b><small>'+escape(s?.games||0)+' matches</small></div>').join('')+'</div>'+
        quality54(p.tempo,bat,d.edge)+'</section>'
    };
    const line=d.edge.label==='Batter edge'?'Batter ahead on scoring rate in comparable phases.':d.edge.label==='Bowler edge'?'Bowler has restricted scoring in comparable phases.':d.edge.label==='Balanced'?'Both matched comparisons are close.':'No clear edge in recent comparable meetings.';
    return '<div class="clash54"><svg viewBox="0 0 32 32" aria-hidden="true"><path d="M4 4l24 24M28 4L4 28M3 21l8 8M21 29l8-8M4 4l6 2M28 4l-6 2"/></svg><div><b>'+escape(line)+'</b>'+small54(join(d.selected24.attempts+' recent attempts in this division',d.overall.attempts+' across '+d.format))+'</div></div><div class="stars54">'+card(d.batter,true)+card(d.bowler,false)+'</div>'
  }
  function badge54(d,changed=false){
    const e=d.edge,side={'Batter edge':'↗','Bowler edge':'↘',Balanced:'=','Limited evidence':'?'};
    const label=Object.hasOwn(side,e?.label)?e.label:'Limited evidence';
    return '<details class="edge54'+(changed&&motion54()?' shift54':'')+'"><summary><i aria-hidden="true">'+side[label]+'</i>'+escape(label==='Limited evidence'?'Limited data':label.replace(' edge',' advantage'))+' <small>Why?</small></summary>'+
      small54(join(d.scope,'24m',Number.isInteger(e?.legal)?e.legal+' legal balls':'Sample unavailable',Number.isInteger(e?.games)?e.games+' matches':''))+small54(escape(e?.reason||'More verified meetings are needed.'))+
      small54(escape(e?.criteria))+'</details>'
  }
  function pairTable54(d){
    const groups=[...d.leagues.map(x=>[x.league+' · '+x.season+' · '+x.scope,x]),
      ...d.phases.map(x=>['Phase · '+x.phase,x]),...d.innings.map(x=>['Innings '+x.innings,x])];
    if(!groups.length)return '';
    return '<details class="cuts54"><summary>Competition, season &amp; innings</summary>'+
      groups.map(([k,x])=>small54(join(k,x.games+' matches',x.runs+' off '+x.balls,x.attempts+' attempts',x.dismissals+' dismissals'))).join('')+'</details>'
  }
  function pairStat54(s){
    if(!s?.attempts)return small54('No covered meetings in this sample.');
    const pct=x=>Number.isFinite(x)?decimal(x)+'%':'—';
    return '<div class="counts54">'+[['Runs',s.runs],['Faced',s.balls],['Outs',s.dismissals],['Dots',pct(s.dotRate)],['Boundary',pct(s.boundaryRate)]].map(([k,v])=>'<div><small>'+k+'</small><b>'+escape(v)+'</b></div>').join('')+'</div>'+
      small54(join(s.attempts+' attempts',s.legal+' legal',s.games+' matches',s.grounds+' grounds',s.first,s.last!==s.first?'to '+s.last:''))+
      small54(join('Off bat',s.dots+' dots / legal balls',s.boundaries+' boundaries / faced',s.dismissals+' credited outs',s.bowlerExtras+' bowler extras',s.allExtras+' total extras'))
  }
  function pairView54(d,compact=false,change=false,team=[]){
    const both=[d.batter,d.bowler];
    const ranks=both.map((s,i)=>small54('<b>'+join(s.name,team[i])+'</b> · '+rank54(s.icc54,i?'bowl':'bat'))).join('');
    const foot=small54(join('Before '+d.before,'Historical only','No forecast adjustment'));
    const label=badge54(d,change);
    if(compact)return label+small54(join(d.format,d.scope,'24m',d.selected24.attempts+' attempts',d.selected24.runs+' runs'))+ranks+foot;
    const tabs=[['overall','Overall '+d.format],['domestic','Domestic'],['international','International'],['currentLeague',d.currentLeague?.league],['atGround','Venue'],['year12','12m'],['year24','24m'],['older','Earlier']];
    const explain=both.map((s,i)=>{
      const f=s.form12,v=s.atGround;
      return small54('<b>'+escape(s.name)+'</b> · '+join(f?.games?'12m · '+(i?f.wickets+' wickets · '+f.legal+' legal':f.runs+' off '+f.balls)+' in '+f.games+' matches':'No covered form',i?s.styleEvidence?.style:'',
       v?.attempts?'Other opponents here · '+v.runs+' off '+v.balls+' · '+v.dismissals+' credited outs':''))
    }).join('');
    return '<div class="cross54'+(change&&motion54()?' sparkOn54':'')+'">'+contenders54(d)+'<div class="pair">'+label+'<small>'+join(d.scope,'24m')+'</small></div>'+ranks+
      '<div class="split54" role="group" aria-label="Direct meetings">'+tabs.filter(([k])=>d[k]).map(([k,t])=>'<button data-split54="'+k+'" aria-pressed="'+(k===selected54)+'">'+escape(t)+'</button>').join('')+'</div>'+
      '<div class="sample54" aria-live="polite">'+pairStat54(d[selected54])+'</div>'+foot+pairTable54(d)+
      '<details class="cuts54"><summary>Form &amp; comparable evidence</summary>'+explain+
       (d.sameStyle?small54(join(d.sameStyle.style,'Other bowlers · '+d.sameStyle.bowlers,d.sameStyle.runs+' off '+d.sameStyle.balls,'Recorded '+d.sameStyle.seen)):small54('No comparable style verified at cutoff.'))+'</details></div>'
  }
  function attachPair54(parent,f,a,compact=false){
    const node=parent.querySelector('[data-pair54]');if(!node||node.bound54)return;
    if(guestConfirmed54()){node.textContent='Sign in to view this matchup.';return}
    const m=a?.pulse?.matrix53||a?.pulse?.localPair54,p=m?.people54;
    if(!member||!p?.batter||!p.bowler||!p.cohort||!p.before||m.weight!==0||m.status!=='Descriptive'||a.pulse.id!==a.id){
      node.textContent='Cross-league evidence unavailable.';return
    }
    const body={action:'profile54',player:p.batter,other:p.bowler,cohort:p.cohort,role:'B',before:p.before,ground:p.ground||'',currentLeague:f.league||''};
    const key=JSON.stringify(body);
    if(performance.now()<pairWait54){node.textContent=pairStatus54(429);return}
    node.bound54=true;node.textContent='Loading verified records…';
    const apply=d=>{
      if(guestConfirmed54())return;
      if(!node.isConnected||!data||!projected53(f)||!parent.contains(node)||!replay&&disconnected)return;
      if(!d){node.textContent=pairStatus54(rec.status);return}
      if(d?.weight!==0||d.batter?.player!==p.batter||d.bowler?.player!==p.bowler||d.before!==p.before||!d.edge){
        node.textContent='Cross-league evidence unavailable.';return
      }
      const token=key+d.edge.label;
      if(!d[selected54]||priorEdge54!==token)selected54='overall';
      const batting=f.batting_team;
      const teams=batting&&f.teams?.includes(batting)?[batting,f.teams.find(t=>t!==batting)]:[];
      node.innerHTML=pairView54(d,compact,priorEdge54!==token,teams);
      if(!compact)priorEdge54=token;
      node.onclick=e=>{
        const btn=e.target.closest('[data-split54]');if(!btn)return;
        selected54=btn.dataset.split54;
        node.querySelectorAll('[data-split54]').forEach(b=>b.setAttribute('aria-pressed',String(btn===b)));
        node.querySelector('.sample54').innerHTML=pairStat54(d[selected54])
      }
    };
    // One read per distinct authorized pair, shared across re-renders and revisions.
    let rec=pairReads54.get(key);
    if(replay&&data?.duel54?.forecast===a.id&&data.duel54.cross54){
      apply(data.duel54.cross54);return
    }
    if(!rec||rec.until<performance.now()){
      rec={until:performance.now()+60000};
      rec.task=fetch('/api/matches',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'X-Crease-Client':'web','Content-Type':'application/json'},body:key})
        .then(r=>{
          rec.status=r.status;
          if(r.status===429){
            pairWait54=performance.now()+retryAfter(r);
            rec.until=pairWait54
          }
          return r.ok?r.json():null
        }).then(v=>v?.cross54).catch(()=>null);
      pairReads54.set(key,rec);
      if(pairReads54.size>12)pairReads54.delete(pairReads54.keys().next().value);
    }
    rec.task.then(apply)
  }

  // All screens use the existing guest publication and expiry clock.
  const centre=CG50.centre87||{};
  const screens87={Live:'Live',Upcoming:'Upcoming',Results:'Completed',More:'More',AI:'Intelligence',
    News:'News',Series:'Series',Teams:'Teams',Venues:'Venues',Men:'Men',Women:'Women',
    Players:'Players',Saved:'Saved',Settings:'Settings',History:'History'};
  const route87=()=>archiveView?'Archive':Object.hasOwn(screens87,location.hash.slice(1))?screens87[location.hash.slice(1)]:'Featured';
  const visible87=f=>!centre.hideMatches?.includes(String(f.id))&&!centre.hideLeagues?.includes(f.league);
  const star87=()=>{try{return JSON.parse(localStorage.getItem('cg.fixture.ids')||'[]').filter(x=>typeof x==='string').slice(0,32)}catch{return []}};
  const features87=[['Home','Home','home'],['Live','Matches','live'],['AI','AI Intelligence','phase'],['News','News','bars'],['More','More','globe']];
  const list87=()=>['Live','Upcoming','Completed'].includes(active);
  const href87=(f,tab='')=>'/guest/match/'+encodeURIComponent(f.id)+(tab?'#'+tab:'');
  function setup87(){
    const bar=document.querySelector('.top');
    if(!bar)return;
    document.body.classList.add('centre87');
    const nav=document.createElement('nav');
    nav.className='dock87';nav.setAttribute('aria-label','Main');
    nav.innerHTML=features87.filter(([k])=>k!=='News'||centre.news!==false).map(([key,label,glyph])=>
      '<a href="/#'+key+'" data-main87="'+key+'">'+icon(glyph)+'<span>'+label+'</span></a>').join('');
    bar.after(nav);
    bar.insertAdjacentHTML('beforeend','<button class="find87" aria-label="Find a match">'+icon('search')+'<span>Find a match</span></button><button class="zone87" data-zone50>'+escape(CG50.zone)+'</button>');
    bar.querySelector('.zone87').onclick=()=>CG50.open();
    bar.querySelector('.find87').onclick=()=>{
      if(id||archiveView){location.href='/#Live';return}
      if(!list87()){location.hash='Live';active='Live';paint()}
      el('team')?.focus();
    };
    const lines=[centre.maintenance,centre.banner].filter(Boolean);
    const ver=app87();
    if(ver&&centre.minimum&&compare87(ver,centre.minimum)<0)lines.unshift('Update required · Minimum supported app version '+centre.minimum);
    if(lines.length)notice.insertAdjacentHTML('beforebegin','<div class="service87">'+lines.map(escape).join('<br>')+'</div>');
    filters.addEventListener('click',e=>{
      const b=e.target.closest('[data-scope87]');if(!b)return;
      const scope=b.dataset.scope87;
      if(scope)query.set('scope',scope);else query.delete('scope');
      for(const k of Object.keys(stages))query.delete(k);
      go()
    });
    active=route87();
    if(id&&Object.hasOwn(views87,location.hash.slice(1)))tab69=location.hash.slice(1);
    let lastPull=0;
    document.addEventListener('crease-refresh',()=>{
      if(!request&&Date.now()-lastPull>=1500){lastPull=Date.now();refresh()}
    });
  }
  const app87=()=>navigator.userAgent.match(/\bCreaseGlobal\/([0-9.]+)/)?.[1];
  function compare87(a,b){
    const parts=b.split('.');
    return a.split('.').reduce((v,n,i)=>v||Number(n)-Number(parts[i]),0);
  }
  function nav87(){
    const dest=id||list87()||active==='Archive'?'Live':active==='Featured'?'Home':active==='Intelligence'?'AI':active==='News'?'News':'More';
    document.querySelectorAll('.dock87 a').forEach(a=>{
      if(a.dataset.main87===dest)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');
      if(!id&&!archiveView&&a.dataset.main87==='Live')a.href='/'+location.search+'#'+(list87()?active==='Completed'?'Results':active:'Live')
    });
  }
  const pageTitle87=(label,sub)=>'<div class="heading87"><div><small>'+escape(sub)+'</small><h1>'+escape(label)+'</h1></div></div>';
  function groups87(rows){
    const groups=new Map();
    for(const f of rows){
      const key=join(f.league||'Competition pending',f.gender==='female'?'Women':f.gender==='male'?'Men':'');
      if(!groups.has(key))groups.set(key,[]);
      groups.get(key).push(f);
    }
    return [...groups].map(([name,items])=>'<div class="competition87"><h3>'+icon('cup')+name+'</h3><div class="grid">'+items.map(card).join('')+'</div></div>').join('');
  }
  function menu87(){
    const links=[['My Account',member?'/account':'#Settings','home'],['Saved matches','#Saved','rank'],
      ['Browse series','#Series','cup'],['Browse teams','#Teams','globe'],['Browse players',member?'#players':'#Players','bars'],
      ['Schedule','/#Upcoming','calendar'],['Match archives','/?archive=1','clock'],
      ['ICC Rankings · Men','#Men','rank'],['ICC Rankings · Women','#Women','rank'],
      ['Player career history','#Players','phase'],['Team history','#History','win'],['Venue intelligence','#Venues','pitch'],
      ['Settings & privacy','#Settings','globe']];
    return pageTitle87('More','Cricket directory')+'<div class="directory87">'+links.map(([label,url,g])=>
      '<a href="'+url+'">'+icon(g)+'<b>'+label+'</b>'+icon('next')+'</a>').join('')+'</div>'
  }
  function browse87(rows){
    if(active==='More')return menu87();
    const back='<a class="back87" href="#More">'+icon('back')+' More</a>';
    const items=(list,tab)=>list.map(f=>'<a class="row87" href="'+href87(f,tab)+'"><div><b>'+escape(f.teams?.join(' v ')||f.title)+'</b><small>'+join(f.league,f.format,f.result||f.displayStatus||f.pause||(delayed(f)?'Delayed':f.status))+'</small></div>'+icon('next')+'</a>').join('');
    const none=hint('No published fixtures in this selection.');
    if(active==='Settings')return back+pageTitle87('Settings & privacy',app87()?'Android · '+app87():'Web edition')+
      zone('home','My Account',member?'<a href="/account">Open my account →</a>':hint('Guest viewing · account access is not enabled on this site.'))+
      zone('globe','Your preferences','<button data-prefs87>Time zone & appearance</button>'+hint('Match favourites use this device. Alerts only run while this page is open. Licensed scores expire automatically.')+
      '<button data-clear87>Clear saved matches</button><p role="status" id="cleared87"></p>'+(member?'<a href="/privacy">Privacy notice</a>':'')+
      (app87()&&centre.version?hint('Published version '+escape(centre.version)+' · Minimum supported '+escape(centre.minimum)):''));
    if(active==='Saved'){
      const ids=star87();
      return back+pageTitle87('Saved matches','On this device')+(ids.length?ids.map(key=>{
        const f=rows.find(m=>String(m.id)===key);
        return f?items([f],''):'<a class="row87" href="'+href87({id:key})+'">Check fixture '+escape(key)+icon('next')+'</a>'
      }).join(''):hint('Use the star on a match to save it here.'))
    }
    if(['Men','Women','Players'].includes(active)){
      const ranking=active!=='Players',team=ranking?rows.filter(f=>f.gender===(active==='Men'?'male':'female')):rows;
      return back+pageTitle87(ranking?'ICC Rankings · '+active:'Player history','Squads & records')+
        (ranking?hint('A complete licensed ICC table is unavailable. Check player profiles for dated discipline and format rankings.'):hint('Choose a squad, then open a player for covered formats and history.'))+(items(team,'Squads')||none)
    }
    if(active==='News'){
      const source=rows.map(summary54).filter(x=>x.news71?.length);
      return pageTitle87('Cricket news','Team updates')+(centre.news===false?hint('Team news is disabled.'):
        (source.map(spotlight71).join('')||hint('No verified headlines in this snapshot. Open a match to check its team updates.'))+items(rows,'Overview'))
    }
    const key={Series:'league',Teams:'teams',History:'teams',Venues:'venue'}[active],groups=new Map();
    for(const f of rows)for(const name of [f[key]].flat().filter(Boolean)){
      if(active==='History'&&f.status!=='Completed')continue;
      const label=join(name,f.gender==='female'?'Women':f.gender==='male'?'Men':'');
      if(!groups.has(label))groups.set(label,[]);
      groups.get(label).push(f)
    }
    return back+pageTitle87(active==='History'?'Team history':active,'In the current fixture list')+
      ([...groups].sort(([a],[b])=>a.localeCompare(b)).map(([name,v],i)=>'<details class="group87" data-keep="group'+i+'"><summary>'+name+' · '+v.length+'</summary>'+items(v,key==='league'?'Series':key==='teams'&&active!=='History'?'Squads':'Overview')+'</details>').join('')||none)
  }
  // Original stitched ball, drawn once. No external artwork or unlicensed team marks.
  const emblem87='<svg class="emblem87" viewBox="0 0 410 210" fill="none" aria-hidden="true"><defs>'+
    '<radialGradient id="leather87" cx=".3" cy=".16" r=".81"><stop stop-color="#6f5632"/><stop offset=".29" stop-color="#382c1b"/><stop offset=".77" stop-color="#161512"/><stop offset="1" stop-color="#090a0b"/></radialGradient>'+
    '<linearGradient id="stitch87" x2=".7" y2="1"><stop stop-color="#fff0bd"/><stop offset=".5" stop-color="#c69e59"/><stop offset="1" stop-color="#584324"/></linearGradient></defs>'+
    '<g transform="translate(248 106) rotate(-32)" stroke="url(#stitch87)">'+
    [104,126,161,195].map(r=>'<circle r="'+r+'" opacity=".22"/>').join('')+
    '<circle r="81" fill="url(#leather87)" stroke-width="1.5"/><path d="M-80 0 Q-16 -49 80 0" stroke-width="2.5"/>'+
    [-12,-8,-4,4,8,12].map(y=>'<path d="M-79 '+y+' Q-16 '+(y-49)+' 79 '+y+'" stroke-dasharray="4 3" stroke-linecap="round" stroke-width="1.4"/>').join('')+
    '<path d="M-64 -39Q-3 -98 59 -46" opacity=".36"/><ellipse rx="210" ry="55" stroke-dasharray="360 330" opacity=".64"/><circle cx="105" cy="48" r="3" fill="#f3d58b"/></g></svg>';
  function home47(){
    const s=data.sections,live=s.Live?.count||0,up=s.Upcoming,reported=data.openData?itemList(data.reported):s.Completed;
    const rows=[...(s.Live?.items||[]),...(up?.items||[]),...(reported?.items||[])].filter(visible87);
    if(active==='Archive')return pageTitle87('Match archive','Historical records')+(data.archiveHeld?hint('Archive temporarily unavailable.'):section('Completed',s.Completed));
    if(list87()){
      if(active==='Live')return (section('Live',s.Live)||hint('Live coverage is unavailable.'))+(data.scheduled?.length?section('Scheduled',itemList(data.scheduled)):'');
      if(active==='Completed')return section(data.openData?'Reported':'Completed',reported)||hint('No confirmed results available.');
      return '<div class="local50"><label>Schedule <select id="span52">'+[['','All dates'],['today','Today'],['tomorrow','Tomorrow'],['7','Next 7 days'],['30','Next 30 days']].map(([key,label])=>'<option value="'+key+'" '+((query.get('days')||'')===key?'selected':'')+'>'+label+'</option>').join('')+'</select></label></div>'+(section('Upcoming',up)||hint('No upcoming fixtures published.'))
    }
    if(!['Featured','Intelligence'].includes(active))return browse87(rows);
    const ai=active==='Intelligence';
    const head='<section class="mast87">'+emblem87+'<div><small>'+icon('live')+' CREASE GLOBAL</small><h1>'+(ai?'AI intelligence':'Match centre')+'</h1><p>'+(ai?'Open Sixth Sense for the evidence behind each forecast.':'Cricket intelligence · '+escape(CG50.zone.replaceAll('_',' ')))+'</p>'+
      '<a href="#Live">Explore matches '+icon('next')+'</a><a href="#Series">Series</a></div></section>';
    const focus=homeGrid54(s,up,reported,live);
    const news=picks54.map(summary54).filter(x=>x.news71?.length).slice(0,2);
    return head+focus+(ai?'':(centre.upcoming===false?'':section('Upcoming',up,3))+
      (centre.recent===false?'':section(data.openData?'Reported':'Completed',reported,3))+
      (centre.news===false?'':news.map(spotlight71).join('')+'<a href="#News" class="row87">Team news '+icon('next')+'</a>'))+
      (member&&(data.openData||data.archiveAvailable)?'<a class="row87" href="/guest/match/c1545498#replay">'+icon('play')+' BBL replay</a>':'')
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
  const band=x=>(Number.isFinite(x?.low)&&Number.isFinite(x?.high)?hint('80% target range · '+decimal(x.low)+'–'+decimal(x.high)+' runs'):'')+(x?.caution?hint('Estimates diverge. Use caution.'):'');
  const explain=(key,heading,body)=>'<details data-keep="'+key+'"><summary>'+heading+'</summary>'+body+'</details>';
  let slot49=null,start49,clock53=false;
  function weather49(f,prior){
    const g=f.weather49,at=now();
    const current=g?.current53,personal=g?.source==='Open-Meteo'&&g?.personal53===true;
    const source=personal?'Open-Meteo · private':'MET Norway';
    const valid=h=>h&&Number.isFinite(h.valid)&&(personal?h.issued==null&&h.fetched>0:h.issued>0&&h.issued<=h.fetched)&&h.fetched<=at&&h.valid+3600>at;
    const active=valid(current)&&current.valid<=at&&at<current.end&&current.slot===-1?current:null;
    const slots=(g?.hours||[]).filter(valid);
    // The current observation and a scheduled hour can refer to the same instant.
    // Keep one selectable hour and preserve its match-relative meaning.
    const coincident=active&&slots.find(h=>h.valid===active.valid);
    const available=slots.filter(h=>!active||h.valid!==active.valid);
    if(active)available.unshift(active);
    const panel=body=>zone('weather','Match weather',body,'sky49');
    if(!g||replay||f.status==='Completed'||g.start!==f.start||(!personal&&g.source!=='MET Norway')||!(at<g.until)||!available.length){
      const message=f.status==='Completed'||replay?'No archived match-hour forecast.':!f.start||f.dateOnly?'Awaiting a confirmed start time.':
        f.start>now()+172800?'Forecasts open within 48 hours of play, where available.':g?'Forecast out of date. Waiting for the next update.':'No fresh stadium forecast yet.';
      return panel((prior||hint(message))+'<div class="skyDew49 dew53"><span>'+dew62()+' Dew risk</span><b>Unknown</b></div>');
    }
    const signature=[f.id,g.start,f.status].join('|');
    if(start49!==signature){start49=signature;slot49=null}
    const s=available.find(h=>h.slot===slot49)||((f.status==='Live'||coincident?.slot===slot49||coincident?.slot===0)&&active)||available.find(h=>h.slot===0)||available[0];
    if(!s||(!personal&&s.valid+3600<=s.issued))return panel(hint('Forecast pending.'));
    let time,full;
    try{
      const opts={timeZone:clock53?CG50.zone:g.zone,hour:'2-digit',minute:'2-digit',hourCycle:'h23'};
      const short=new Intl.DateTimeFormat('en-GB',opts);
      const long=new Intl.DateTimeFormat('en-GB',{...opts,month:'short',day:'numeric',timeZoneName:'short'});
      time=t=>escape(short.format(t*1000));full=t=>escape(long.format(t*1000));
    }catch{return panel(hint('Stadium local time unavailable.'))}
    const val=(n,u)=>Number.isFinite(n)?(u==='%'&&Number.isInteger(n)?String(n):decimal(n))+u:'—';
    const label=s.rain>0?'Rain':s.cloud>=75?'Cloudy':s.cloud>=35?'Partly cloudy':Number.isFinite(s.cloud)?(s.day===false?'Clear night':'Clear'):'Forecast';
    const glyph=s.rain>0?'🌧️':s.cloud>=75?'☁️':s.cloud>=35?'🌤️':!Number.isFinite(s.cloud)||typeof s.day!=='boolean'?'🌡️':s.day?'☀️':'🌙';
    const titleHour=h=>h.slot===-1?(coincident?.slot===0?'Now · Start':'Now'):h.slot?'+'+h.slot+'h':'Start';
    const rainLabel=Number.isFinite(s.chance)?val(s.chance,'%'):'Unavailable';
    const level=({'High':'High','Moderate':'Moderate','Low':'Low'})[s.dew]||'Unknown';
    const sig=g.signal53;
    const hour=(label,h)=>'<div><small>'+label+'</small><b>'+(h?val(h.air,'°C'):'—')+'</b><small>'+(h?time(h.valid)+' · '+(h.day===true?'Day':h.day===false?'Night':'Grid'):'No sample')+'</small></div>';
    const atStart=slots.find(h=>h.slot===0);
    const following=available.find(h=>h.valid===(active?.valid??atStart?.valid)+3600);
    const bands='<div class="weatherLine54">'+hour('Now',active)+hour('Start',atStart)+hour(active?'Next hour':'Start +1h',following)+'</div>';
    const share=sig&&Number.isInteger(sig.elevated)&&Number.isInteger(sig.total)&&sig.total>=sig.elevated&&sig.elevated>0?
      hint('🌿 Moderate or high risk in '+sig.elevated+'/'+sig.total+' match hours ('+Math.round(100*sig.elevated/sig.total)+'% of hours). Dew probability unknown.'):'';
    const credit=personal?'<a href="https://open-meteo.com/" rel="noreferrer">Open-Meteo</a>':
      '<a href="https://api.met.no/weatherapi/locationforecast/2.0/documentation" rel="noreferrer">MET Norway</a>';
    const caption=s.slot===-1?'Current hour · grid estimate':(s.slot?'Match +'+s.slot+'h':'Match start')+' · forecast';
    const block=(k,v)=>'<div><small><span class="'+(k==='Wind'&&s.wind>0?'breeze62':'')+'" aria-hidden="true">'+({'Humidity':'💧','Wind':'💨','Rain chance':'🌧️'})[k]+'</span> '+k+'</small><b>'+v+'</b></div>';
    const tz=clock53?CG50.zone:g.zone;
    const switchClock=CG50.zone!==g.zone?'<button type="button" class="clock53" data-clock53="1" aria-pressed="'+clock53+'">'+(clock53?'Show stadium time':'Show my time')+'</button>':'';
    const hours=available.map(h=>'<button type="button" data-hour49="'+h.slot+'" aria-pressed="'+(h.slot===s.slot)+'" aria-label="'+
       (h.slot===-1?'Current hour':h.slot?'Plus '+h.slot+' hours':'Match start')+' · forecast valid '+full(h.valid)+'"><b>'+titleHour(h)+'</b><span>'+time(h.valid)+'</span></button>').join('');
    return panel('<div class="skyPlace49">'+switchClock+escape(f.venue)+'<span>Start · '+full(g.start)+'</span></div>'+
      bands+'<div class="skyScroll49" role="group" aria-label="Forecast hours at the ground">'+hours+'</div>'+
      '<div class="skyRead49" aria-live="polite"><span class="skyFace53 wx62" data-sky="'+(s.rain>0?'rain':s.cloud>=35?'cloud':Number.isFinite(s.cloud)&&s.day?'sun':'still')+'" aria-hidden="true">'+glyph+'</span><strong>'+val(s.air,'°C')+'</strong><div><b>'+label+'</b><small>'+caption+'<br>'+full(s.valid)+'</small></div></div>'+
      '<div class="skyCells49">'+block('Humidity',val(s.humidity,'%'))+block('Wind',val(s.wind,' km/h')+(Number.isFinite(s.gust)?' · gust '+val(s.gust,' km/h'):''))+block('Rain chance',rainLabel)+'</div>'+
      '<div class="skyDew49 dew53"><span>'+dew62(s.rain>0?null:s.dew)+' Dew risk · estimate</span><b>'+(s.rain>0?'Rain · dew unclear':level)+'</b></div>'+share+
      hint((s.why?escape(s.why)+'. ':'')+(Number.isFinite(s.chance)?'':'Rain chance unavailable. ')+(Number.isFinite(s.rain)?'Forecast precipitation '+val(s.rain,' mm')+' · '+time(s.fromTime??s.valid)+'–'+time(s.end??(s.valid+3600))+'.':Number.isFinite(s.chance)?'Precipitation window '+time(s.fromTime??s.valid)+'–'+time(s.end??(s.valid+3600))+'.':''))+
      hint((disconnected?'Offline · saved forecast. ':'')+'Forecast checked '+age53(g.checked)+'. '+(g.checkInterval===3600?'Hourly checks during play. ':'')+'No verified ground observation. Dew risk is qualitative.')+
      explain('weather49','Dew point & sources',hint('Fetched '+full(s.fetched)+' · '+escape(tz))+hint('Dew point '+val(s.point,'°C')+' · cloud '+val(s.cloud,'%')+
      ' · '+(s.dawn?'near sunrise':s.day===true?'daylight':s.day===false?'night':'light unknown')+(personal&&s.slot===-1?' · recent precipitation ':' · previous 2h forecast precipitation ')+val(s.recentRain,' mm'))+
      hint('This estimate uses the temperature gap, wind, cloud and sunlight. It cannot confirm moisture on the grass or ball. No adjustment to the official prediction.')+
      hint('Ground observation · No verified public report.')+
      hint((personal?'Model issue time unavailable':'Model updated '+full(s.issued))+'. Checked '+full(g.checked)+'. '+(s.slot===-1||s.valid===g.start+3600*s.slot?'':'The nearest hourly grid time is shown. ')+
       (g.hours[0]?.slot?'Earlier intervals were unavailable. ':'')+'Times at '+escape(tz)+'.')+
      '<p class="skyCredit49">Forecast adapted from '+credit+' · <a href="https://creativecommons.org/licenses/by/4.0/" rel="noreferrer">CC BY 4.0</a>. Wind shown in km/h. Crease estimates the dew risk.</p>')+
      '<small>'+(clock53?'My time · ':'Ground time · ')+escape(tz)+'</small>');
  }
  const stamp=f=>f.origin==='cricsheet'?(replay?'Historical replay':'Archived result')+' · '+matchDate(f):
    f.origin?(f.scheduleOnly?'Calendar only':'Reported result')+' · '+(f.received?'Checked '+when(f.received):'Selected schedule'):
    (delayed(f)?'Last known score · ':'Updated ')+when(f.received,!delayed(f)&&f.status==='Live');
  const outcome=v=>(v.wicket?'W':'')+(v.wide?'Wd':v.noball?'Nb':'')+(v.runs||(!v.wicket?'0':''));
  // Check both the HTTP snapshot and stream against the currently accepted score.
  function projected53(f){
    const a=f.forecast;
    if(!a?.id||!a.basis?.snapshot||a.innings!==f.innings)return null;
    if(replay)return data.kind==='historical'&&data.point===point&&f.innings===innings53?a:null;
    if(f.status!=='Live'||f.pause||f.revised||delayed(f)||disconnected)return null;
    if(!Number.isFinite(a.published)||!Number.isFinite(a.expires)||a.published>now()||a.expires<=now())return null;
    if((f.lane52||f.revision52)&&(!f.revision52||a.reference52!==f.revision52))return null;
    return a
  }
  function live52(f){
    if(replay||f.status!=='Live')return '';
    const b=f.last52,a=projected53(f);
    const pair=b?.bowler&&b.batter?b.bowler+' to '+b.batter:'';
    const description=b?join(pair,b.wicket?'Wicket':'',Number.isFinite(b.runs)?b.runs+' run'+(b.runs===1?'':'s'):'',b.extras?b.extras+' extras':'',b.wide?'Wide':b.noball?'No ball':''):'';
    // Age text updates in place. Do not rebuild a match DOM every second.
    const message=a?'Forecast issued '+age53(a.published):delayed(f)||disconnected?'Predictions paused':'';
    const status=disconnected?'Reconnecting':delayed(f)?'Last score':stream?.readyState===1?'Live updates':'Auto-refresh';
    return (description?'<div class="delivery53"><b>Last ball</b><span>'+description+'</span></div>':'')+
      '<div class="fresh">'+icon('clock')+status+(f.source66==='Roanuz'?' · Roanuz':'')+' · '+(f.periods?.length?(delayed(f)?when(f.received)+' · ':'Received ')+age53(f.received):'Live score unavailable')+
      ' <span class="inference53 '+(a?'ready53':'')+'">'+message+'</span></div>'
  }
  // The provider's current roles and the last ball describe different points in play.
  function roles54(a,f={}){
    if(!f.source66&&a?.pulse?.id!==a?.id)return '';
    const current=f.source66==='Roanuz'&&f.status==='Live'&&!delayed(f)&&!f.pause&&!f.revised&&!disconnected?f.currentRoles66:null;
    const roles=current||(a?.pulse?.id===a?.id?a?.pulse?.roles:null);
    const cells=[['striker','Striker'],['non_striker','Non-striker'],['bowler','Bowler']];
    return '<dl class="roles54" aria-label="Next delivery roles">'+cells.map(([key,label])=>{
      const name=roles?.[key];
      return '<div><dt>'+label+'</dt><dd>'+(name?escape(name):'<span>Unconfirmed</span>')+'</dd></div>'
    }).join('')+'</dl>'
  }
  function scoreboard(f){
    const eq=f.equation||{};
    const chase=eq.target?join((f.revised?'Revised target ':'Target ')+eq.target,eq.required==null?'':eq.required+' needed'+(eq.remaining==null?'':' off '+eq.remaining+' balls')):f.revised?'Revised conditions':eq.lead!=null?Math.abs(eq.lead)+(eq.lead<0?' behind':' ahead'):'';
    const lane=live52(f);
    return '<section class="scoreboard'+(delayed(f)?' delayed53':'')+'" aria-label="Score"><div class="pair">'+(replay?tag('Historical replay','Replay'):pill(f))+'<small>'+media(f)+'</small></div>'+
       '<h1 class="sr">'+escape(f.title)+'</h1><div class="teams" aria-live="polite" aria-atomic="true">'+score(f)+'</div>'+
       (chase||f.innings?'<div class="equation">'+(f.innings?'Innings '+escape(f.innings)+'  ':'')+chase+'</div>':'')+
       (f.result?'<div class="verdict">'+escape(f.result)+'</div>':'')+
       (lane||'<div class="fresh">'+icon('clock')+stamp(f)+'</div>')+'</section>';
  }
  function numbers47(a,why){
    const valid=a?.runs&&Object.keys(a.runs).length===7&&rounded47(bins.map(k=>a.runs[k]));
    const high=valid?Math.max(...bins.map(k=>a.runs[k])):null;
    const graph=valid?bins.map((k,i)=>segment(k==='other'?'Other':k==='0'?'0 runs':k+(k==='1'?' run':' runs'),a.runs[k],valid[i],a.runs[k]===high)).join(''):hint(escape(a?.reasons?.ball||why));
    return zone('ball','Next delivery'+(a?'<small>#'+escape(a.attempt)+'</small>':''),
      (prob(a?.wicket)?'<div class="risk">'+icon('wicket')+'Team wicket <strong>'+pct47(a.wicket)+'</strong></div>':a?hint('Wicket risk unavailable.'):'')+
      (valid?'<div class="eyebrow">Team runs · including extras</div><div class="bins53">'+graph+'</div>'+hint('A wicket can fall on a scoring delivery. Read its chance separately.') :graph)+
      (a?explain('rules53','How to read the chances',hint('Next attempt, including extras. Four team runs need not be a boundary. A wicket can coincide with runs. Ranges target historical 80% coverage where supported.')):'')+
      (a?.basis&&!a.basis.reviewed?tag('Model or timing warning','hold'):''),
      'primary47');
  }
  function over47(f,a){
    const o=f.lastOver,b=a?.over;
    const strip=o?'<div class="balls">'+o.attempts.map(t=>'<span class="'+(t.wicket?'out':!t.legal?'extra':'')+'">'+escape(outcome(t))+'</span>').join('')+
       Array.from({length:o.unit-o.legal},(_,i)=>'<span class="future" aria-label="Legal position '+(o.legal+i+1)+' pending">–</span>').join('')+'</div>'+hint('Observed · dashes are pending legal balls.'):'';
    return zone('runs',a?.unit===5||f.format==='Hundred'?'Current set':'Current over',strip+'<div class="statrow">'+
      [['Scored',o?.banked??b?.banked],['Remaining',b?.runs],['Projected total',b?.total]].map(([l,v],i)=>'<div><small>'+l+'</small><strong>'+(Number.isFinite(v)?(i?decimal(v):v):'—')+'</strong></div>').join('')+'</div>'+
      (b?hint('Estimate for '+b.balls+' remaining legal balls.')+band(b):hint(escape(a?.reasons?.over||'Forecast paused.'))));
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
      return zone('sense','Sixth Sense · '+(CG50.active?'Waiting':'Paused'),hint(escape(show&&hi?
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
    const check=a.insight50;
    const verified=check54(a);
    const warning=check?.status==='WARNING';
    const review=verified?'<section class="panel review50'+(warning?' caution53':'')+'">'+CG50.spark('Sixth Sense · Reviewer · '+check.status,42,true,replay?0:a.expires)+
      '<div><h2>Sixth Sense Insight</h2>'+tag(warning?'Review warning':'Review complete',warning?'hold':'Completed')+
      '<p>'+escape(facts[0]||'')+'</p><p>'+escape(joinSafe50(check,hi))+'</p>'+
      explain('sense-proof','Review evidence',hint(join(check.version,check.status,check.ms+' ms',check.count+' engines'))+
      hint('Reviewer · '+(replay?'Historical replay':'Single source')+' · '+when(check.asOf,true))+
      hint('No probability override. '+(replay?'Recalculation time, not match time.':'Live publication · '+when(a.published)))+
      hint('Score, wickets and legal deliveries checked. No verified numerical adjustment from news or weather.'))+'</div></section>':
      zone('sense','Sixth Sense',hint(CG50.active?'No eligible review for this forecast.':'Review display paused by owner.'));
    const pulse=zone('pulse','MatchPulse <button class="lang" data-lang="yes">'+(hi?'English':'Hinglish')+'</button>',
      [['Abhi','Now',recent&&recent.at===a.legal?escape(recent.windowRuns+' runs · '+recent.windowWickets+' wickets'):escape(ev.score+'/'+ev.wickets+' · '+a.legal+' legal balls')],['Aage','Ahead',r+'<small>'+span+'</small>'],['Kyun','Why',escape(facts.slice(1,3).join(' ')||facts[0]||why)]].map(([h,en,t])=>'<div class="line"><b>'+(hi?h:en)+'</b><div>'+t+'</div></div>').join('')+
      explain('why',hi?'Kyun? · Why?':'Why?',rate+extra+
       hint(hi?'Probability model se hai. Form, pitch, news aur weather cards ka koi extra adjustment nahi. Aage ka bowler aur batting order badal sakte hain.':'Model probability. Supporting cards add no numerical adjustment. Future bowlers and batting order are uncertain.')+
       hint('Computed '+when(a.generated)+(a.published?' · Published '+when(a.published)+' · Event time unverified.':' · Recalculated from the archive.'))),'sense47');
    return pulse+review;
  }
  function checkpoint53(f,a){
    const target=a?.marks||{},unit=a?.unit||6;
    const fmt=String(f.format||'').toLowerCase();
    const allowed=/^t10(?:i)?$/.test(fmt)?10:/^t20(?:i)?$/.test(fmt)?20:/^(odi|list a)$/.test(fmt)?50:0;
    if(!allowed||unit!==6)return '';
    const marks=['6','10','12','15','20','50'].filter(k=>+k<=allowed&&(+k!==50||Object.hasOwn(target,k)));
    const state=k=>{
      const m=target[k],passed=a.legal>=+k*unit;
      if(!m||!Number.isFinite(m.value)||m.value<0)return 'held';
      if(m.kind==='actual'&&passed)return 'actual';
      if(!passed&&m.kind==='reviewed'&&a.legal+a.remaining>=+k*unit&&m.value>=a.basis.score)return 'reviewed';
      return 'held'
    };
    if(!marks.includes(mark))mark=marks.find(k=>state(k)==='reviewed')||marks.find(k=>state(k)==='actual')||marks[0];
    const current=target[mark],kind=state(mark);
    const labels={held:'Held',actual:'Actual',reviewed:'Estimate'};
    const buttons=marks.map(k=>{
      const t=state(k),v=target[k]?.value;
      return '<button type="button" data-choice="at" data-key="'+k+'" data-mark53="'+t+'" aria-pressed="'+(k===mark)+'">'+
        '<span>At '+k+'</span><b>'+(t==='held'?'—':t==='actual'?escape(v):decimal(v))+'</b><small>'+labels[t]+'</small></button>';
    }).join('');
    const reason=current?.kind==='held'&&current.reason?current.reason:a.legal>=+mark*unit?'No confirmed total for this point.':'No validated estimate at this stage.';
    const detail=kind==='held'?hint('At '+mark+' overs · '+escape(reason)):kind==='actual'?hint('Recorded total after '+mark+' overs.'):band(current)||hint('Projected total at '+mark+' overs · range unavailable.');
    return zone('checkpoint','Innings checkpoints',hint('Cumulative runs at the end of each over.')+'<div class="marks53" role="group" aria-label="Cumulative score">'+buttons+'</div><div aria-live="polite">'+detail+'</div>','sessions53');
  }
  function ahead47(f,a){
    const label=a?.unit===5?'sets':'overs';
    const keys=['2','3','5','6','10','12','15','20'].filter(k=>Number(k)*(a.unit||6)<=a.legal+a.remaining&&(k!=='20'||Number.isFinite(a.windows?.[k]?.runs)));
    if(!keys.includes(horizon))horizon=keys.includes('5')?'5':keys[0]||'';
    const estimate=(k,t)=>{
      const v=a?.windows?.[k];
      return '<article><h3>'+t+'</h3>'+(Number.isFinite(v?.runs)?number(v.runs,'additional runs')+band(v)+(v.score!=null?hint('Projected score '+decimal(v.score)):''):hint(escape(a?.reasons?.[k]||(k!=='next'&&a.remaining<Number(k)*a.unit?'Too few balls remain.':'No supported forecast at this stage.'))))+'</article>';
    };
    const inn=a?.inningsTotal,w=a?.win;
    const odds=w&&!w.chaser&&rounded47([w.win1,w.win2,w.tie]);
    const roll=keys.length?'<div class="choices" role="group" aria-label="Rolling '+label+'">'+keys.map(k=>choice('rolling',k,k,horizon)).join('')+'</div>':'';
    const ahead=zone('runs','Over outlook',roll+'<div class="twins">'+estimate('next',label==='sets'?'Next set':'Next over')+(horizon?estimate(horizon,'Next '+horizon+' '+label):'')+'</div>'+hint('Rolling runs start now. The next full '+label.slice(0,-1)+' starts after this one.'),'rolling53');
    return ahead+checkpoint53(f,a)+
      zone('stadium','Innings & result',(inn?number(inn.runs,'projected final runs')+band(inn):hint('Final score estimate unavailable.'))+
       (w?.chaser&&prob(w.reach)?segment(w.chaser,w.reach,pct47(w.reach),true)+hint('Chance of reaching the target in regulation. No separate tie or no-result estimate.'):
        odds?[w.team1,w.team2,'Tie'].map((s,i)=>segment(s,[w.win1,w.win2,w.tie][i],odds[i])).join('')+hint('Regulation play only. No-result matches excluded.'):hint('No supported match outcome estimate.')));
  }
  function circuit53(c,bat,bowl){
    if(c?.version!=='circuit-53.1')return '';
    const identity=name=>({'Indian Premier League':'IPL','Big Bash League':'BBL',
      'Women’s Big Bash League':'WBBL','Women’s Premier League':'WPL'})[name]||name;
    const person=(v,isBowl)=>{
      if(!v?.games)return 'No history';
      const desc=isBowl?(v.legal?v.wickets+' wkts / '+v.legal+' balls':'No bowling sample'):
         (v.balls?v.runs+' runs / '+v.balls+' faced':'No batting sample');
      const ratio=isBowl?v.economy6:v.strikeRate;
      return join(v.games+(v.games===1?' game':' games'),desc,Number.isFinite(ratio)?(isBowl?'Econ ':'SR ')+decimal(ratio):'');
    };
    const inGround=(items,isBowl)=>items.filter(r=>r.ground?.games).map(r=>
      hint('<b>'+escape(identity(r.league))+'</b> · '+person(r.ground,isBowl))).join('');
    const local=(items,isBowl,name)=>hint('<b>'+escape(name)+'</b>')+
      (inGround(items,isBowl)||hint('No eligible prior appearance here.'));
    const ground=c.groundMatched?local(c.batter,false,bat)+local(c.bowler,true,bowl):hint('Ground identity unconfirmed.');
    const series=(rows,name,style,role)=>'<h3>'+escape(name)+' · '+role+'</h3>'+
       (rows.map(r=>hint('<b>'+escape(identity(r.league))+'</b> · '+person(r.total,style))).join('')||hint('No eligible appearances.'));
    const direct=c.duels.map(r=>hint('<b>'+escape(identity(r.league))+'</b> · '+join(r.total.attempts+' attempts',
      r.total.runs+' runs',r.total.dismissals+' dismissals',r.recent?r.recent.attempts+' in 24 months':'',r.ground?r.ground.attempts+' at this ground':''))).join('');
    return '<div class="circuit53"><h3>'+icon('stadium')+' At this ground</h3>'+ground+
     '<h3>'+icon('matchup')+' Direct meetings by competition</h3>'+(direct||hint('No earlier meetings found.'))+
     series(c.batter,bat,false,'Batting')+series(c.bowler,bowl,true,'Bowling')+
     hint('Eligible '+escape(c.division)+' '+escape(c.format)+' history before this match. Same player across teams. Domestic and international records stay separate.')+'</div>';
  }
  function matchup53(a){
    const x=a?.pulse;if(!x||x.id!==a.id)return '';
    const profiles=x.profiles||[],m=x.matrix53?.weight===0&&x.matrix53?.status==='Descriptive'?x.matrix53:null;
    const batter=x.roles?.striker,bowler=x.roles?.bowler,pair=m||x.matchup;
    if(!(batter&&bowler)&&!pair){
      if(!x.roles)return '';
      return zone('matchup','Matchup Intelligence',hint(join(batter?'On strike · '+batter:'Waiting for the new striker',bowler?'Bowling · '+bowler:'Next bowler unconfirmed'))+
        hint('Pair statistics resume when both players are known.'),'matchup53');
    }
    const local=!m&&x.localPair54?.weight===0&&x.localPair54?.status==='Descriptive'?x.localPair54:null;
    const p54=m?.people54||local?.people54;
    const playerName54=(name,role)=>member&&p54?.[role]?'<a class="link54" data-actor="'+role+'" href="/#player='+p54[role]+'&amp;'+escape(new URLSearchParams({before:p54.before,cohort:p54.cohort,role:role==='batter'?'B':'O',other:role==='batter'?p54.bowler:p54.batter,ground:p54.ground||''}).toString())+'">'+escape(name)+'</a>':'<strong>'+escape(name)+'</strong>';
    const names=batter&&bowler?'<div class="versus53">'+icon('bat')+playerName54(batter,'batter')+'<small>vs</small>'+playerName54(bowler,'bowler')+icon('ball')+'</div>':'';
    const edge=m?.edge||m?.status||'Insufficient evidence';
    const recent=pair&&Number.isInteger(pair.attempts)&&pair.attempts>0?
       hint('Last 24 months · '+[(pair.attempts+' attempts'),Number.isFinite(pair.runs)?pair.runs+' runs':'',Number.isFinite(pair.dismissals)?pair.dismissals+(pair.dismissals===1?' dismissal':' dismissals'):''].filter(Boolean).join(' · ')):'';
    const cues=Array.isArray(m?.why)?m.why.slice(0,2).map(t=>hint(escape(t))).join(''):'';
    const actors=profiles.filter(p=>['batter','bowler'].includes(p.role)&&p.summary).slice(0,2).map(p=>hint('<b>'+escape(p.name)+'</b> · '+escape(p.summary))).join('');
    const uncertainty=m?.dotInterval;
    const interval=Array.isArray(uncertainty)&&uncertainty.length===2&&uncertainty.every(prob)&&uncertainty[0]<=uncertainty[1]?
       hint('Dot rate · 95% interval '+pct47(uncertainty[0])+'–'+pct47(uncertainty[1])+' · prior meetings in this phase.'):'';
    const role=(player,r)=>!player||!r?.games?'':hint('<b>'+escape(player)+'</b> · '+join(r.games+' games',
      r.balls&&Number.isFinite(r.strikeRate)?r.runs+' runs · SR '+decimal(r.strikeRate):'',
      r.legal&&Number.isFinite(r.economy6)?r.wickets+' wickets · '+decimal(r.economy6)+' per six balls':'',
      r.both?r.both+' games batting and bowling':''));
    const counts=m?hint(join(m.phase,m.cutoff?'Before '+m.cutoff:'',Number.isInteger(m.xiPairs)?m.xiPairs+' XI pairings':'',Number.isFinite(m.boundaries)?m.boundaries+' boundaries':''))+
       interval+role(batter,m.striker24)+role(bowler,m.bowler24):'';
    if(m?.card==='cgim-53.2'&&m.direct&&batter&&bowler){
      const d=m.direct,v=m.strikerForm,b=m.bowlerForm;
      const rate=(val,label)=>'<div><strong>'+(prob(val)?pct47(val):'–')+'</strong><small>'+label+'</small></div>';
      const pressure=x.chase53;
      const pace=pressure&&pressure.left>0&&pressure.need>0&&Number.isFinite(pressure.rate)&&Number.isFinite(pressure.opening)?
        hint('<b>Chase</b> · '+join(pressure.need+' off '+pressure.left,pressure.lost+' down',
         'Need '+decimal(pressure.rate)+'/over','Started at '+decimal(pressure.opening)+'/over')):'';
      const history=d.attempts?'<div class="pairRates53" aria-label="Historical rates">'+rate(d.dotRate,'Dots / legal')+
        rate(d.boundaryRate,'Boundaries')+rate(d.dismissalRate,'Dismissals')+'</div>':'';
      const row=(label,u,w)=>'<div class="recent53"><span>'+escape(label)+'</span><span>'+
        (u?.balls?join(u.runs+' off '+u.balls,u.games+'g'):'–')+'</span><span>'+
        (w?.legal?join(w.wickets+' wkts',w.legal+' legal',w.games+'g'):'–')+'</span></div>';
      const form=row('Last 5',v?.last?.['5'],b?.last?.['5']);
      const how=hint('First column is batter runs off balls faced. Second is bowler wickets and legal balls. g = games reviewed. A dash means no role sample.')+
        [3,5,10,20].map(k=>row('Last '+k,v?.last?.[k],b?.last?.[k])).join('')+
        row('This year',v?.year,b?.year)+row('Venue',v?.venue,b?.venue)+row('League',v?.league,b?.league)+
        row('Archive',v?.career,b?.career);
      const roles53=[[batter,v?.career],[bowler,b?.career]].map(([name,r])=>r?.games?
        hint(join(name+' · available archive',r.battingGames+' batting games',r.bowlingGames+' bowling games',
          Number.isInteger(r.fieldingCredits)?r.fieldingCredits+' recorded fielding credits':'Fielding coverage unavailable')):'').join('');
      const sides53=Object.entries({all:'All meetings',inLeague:'League',atVenue:'At venue',season:'Season',chase:'Chasing',defend:'Defending',same20RunBand:'Similar target'})
        .map(([key,label])=>{const q=m.rivalry?.[key];return q?.games?hint(join(label+' · '+x.team,q.games+' games',q.won+' won',q.lost+' lost',
          q.tied?q.tied+' tied':'',q.noResult?q.noResult+' no result':'',q.other?q.other+' other':'')):''}).join('');
      const notes=hint(join(m.phase+' phase',m.attempts+' attempts in this phase',m.xiPairs?m.xiPairs+' XI pairings':'',
         Number.isInteger(m.teamGames)?m.teamGames+' prior team meetings in 24 months':''))+
         (d.attempts?hint(join(d.attempts+' attempts',d.legal+' legal',d.balls!=null?d.balls+' faced':'',
          Number.isFinite(d.strikeRate)?'SR '+decimal(d.strikeRate):'',Number.isFinite(d.economy6)?'Economy '+decimal(d.economy6):'')):'')+
         hint('Boundary and dismissal rates use attempts, including wides and no-balls. Wickets count bowler dismissals. Phase estimates use prior meetings only.')+interval+
         (m.first?hint('Direct meetings · '+join(m.first,m.through)):'')+
         role(batter,m.striker24)+role(bowler,m.bowler24)+how+roles53+sides53+
         (m.lateContext?hint('Historical evidence arrived after this forecast. The original probabilities are unchanged.'):'');
      const partner=Number.isInteger(m.partnerAttempts)&&x.roles.non_striker?hint('Non-striker · '+join(x.roles.non_striker,m.partnerAttempts+' prior attempts vs this bowler')):'';
      const options=(m.options||[]).map(r=>hint(join(r.name,r.attempts+' prior attempts vs '+batter))).join('');
      const source='';
      return zone('matchup','Matchup Intelligence',names+(member&&p54?'<div data-pair54></div>':'')+
        '<div class="pairLabel53">'+tag(d.attempts+' prior attempts')+tag((x.division||m.division||m.circuit?.division||'Same competition type')+' only')+'<small>24 months · '+(d.legal<24?'Limited sample':'Historical')+'</small></div>'+
        history+cues+pace+form+hint('Historical only · no forecast adjustment.')+hint('Before '+escape(m.cutoff))+
        (m.circuit?explain('cross53','At this ground & in '+escape(x.division==='International'?'international games':'domestic leagues')+'',circuit53(m.circuit,batter,bowler)):'')+
        explain('matrix53','Form, venue & bowling options',notes+partner+
        (options?'<h3>Other bowlers seen this innings</h3>'+options:'')+
        hint('Next batter and bowling changes unconfirmed.')+source+evidence47(x)),'matchup53');
    }
    return zone('matchup','Matchup Intelligence',names+(member&&local&&p54?'<div data-pair54></div>':tag(edge))+(m?hint(join(m.windowMonths===24?'24 months':'Prior history',m.phase,m.attempts+' attempts')):recent)+(cues||actors)+hint(escape(local?'Local archive · historical comparison only · no extra forecast weight.':x.matrixHold||'Historical context · no extra model weight.'))+
      explain('matrix53','Players and recent form',counts+(cues?actors:'')+evidence47(x)),'matchup53');
  }
  function facts47(f,a){
    const ground=f.format==='T20'?f.ground:null;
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
    const clocks=f.lane52?explain('times53','Score and forecast times',hint('Received '+when(f.received)+' · provider update '+(f.stamp?when(f.stamp):'unavailable'))+
       hint('Provider update time can be a correction. Delivery occurrence time is unverified.')+
       (a?hint('Innings '+escape(f.innings)+' · next attempt '+escape(a.attempt)+' · forecast published '+when(a.published)):'')+hint('Times shown in '+escape(CG50.zone))):'';
    const info=hint(escape(f.venue||'Venue unavailable')+' · '+matchDate(f))+(f.toss?hint('Toss · '+escape(f.toss)):'')+
      (ground?hint('Cricsheet · median '+escape(ground.median)+' runs in '+escape(ground.n)+' first innings through '+escape(ground.latest)+' · '+(ground.division==='female'?'women’s':'men’s')+' T20 only.'):'')+
      hint('No verified pitch report.')+clocks;
    const x=a?.pulse?.id===a?.id?a?.pulse:null;
    const log=last.length?explain('balls','Recent deliveries · '+last.length,'<ol class="log">'+[...last].reverse().map(b=>'<li><b>'+escape(b.slot)+'</b><span>'+escape(b.bowler)+' to '+escape(b.batter)+'<small>'+escape(b.result)+'</small></span><strong>'+escape(outcome(b))+'</strong></li>').join('')+'</ol>'):'';
    const roster=players(f);
    const matchup=matchup53(a);
    const details=x&&!matchup?zone('people','Match pattern',explain('deep53','Recent pattern',evidence47(x))):'';
    const sheet=log||roster?zone('news',f.status==='Upcoming'?'Playing XI':'Scorecard',log+(roster?explain('sheet53','Players & innings',roster):'')):'';
    const stories=zone('news','Team news · Last 48h',((f.news50||[]).filter(u=>u.published<=u.seen&&u.seen<=now()&&now()-u.published<172800&&/^https:\/\//.test(u.url)).map(u=>'<p><a rel="noreferrer" href="'+escape(u.url)+'">'+join(u.category,u.source)+'</a> · '+escape(u.status)+' · '+when(u.published)+' · seen '+when(u.seen)+'</p>').join('')||hint('No verified new reports in the last 48h.'))+hint('Display only · no model adjustment.')+((news||official)?explain('history50','Background',news+official):''));
    return {sheet,matchup,conditions:weather49(f,met)+zone('pitch','Pitch & ground',info),details:details+sheet+stories,hasSheet:!!sheet}
  }
  function paceLine54(f,a){
    if(!a||(!replay&&delayed(f)))return '';
    const unit=a.unit||6, target=f.equation, line=[];
    if(Number.isFinite(a.basis?.score)&&a.legal>0)line.push(['Current',(a.basis.score*unit/a.legal).toFixed(2)]);
    if(target?.remaining>0&&Number.isFinite(target.required))line.push(['Required',(target.required*unit/target.remaining).toFixed(2)]);
    return line.length?'<div class="rates54">'+line.map(([k,v])=>'<span>'+k+' <b>'+v+'</b> / '+unit+'</span>').join('')+'</div>':''
  }
  function angleLine54(f,a){
    if(pair64(f))return line64(f,a);
    const x=a?.pulse?.id&&a.pulse.id===a.id?a.pulse:null;
    const eq=f.equation,span=a?.windows?.['5'],unit=a?.unit||6;
    if(a&&Number.isFinite(span?.runs)&&a.remaining>=unit*5){
      const horizon=unit===5?'sets':'overs';
      const hi=language==='hi';
      if(eq?.remaining>0&&Number.isFinite(eq.required)){
        const need=eq.required*5*unit/eq.remaining;
        return hi?'Agle 5 '+horizon+' mein '+decimal(span.runs)+' ka estimate. Required pace par '+decimal(need)+' chahiye.':
          'Next five '+horizon+' · '+decimal(span.runs)+' projected, '+decimal(need)+' to keep pace with the target.'
      }
      if(a.legal>=unit&&Number.isFinite(a.basis?.score)){
        const rate=a.basis.score*5*unit/a.legal;
        return hi?'Agle 5 '+horizon+' mein '+decimal(span.runs)+' ka estimate. Abhi ki raftaar par '+decimal(rate)+' bante hain.':
          'Next five '+horizon+' · '+decimal(span.runs)+' projected vs '+decimal(rate)+' at the current rate.'
      }
    }
    const evidence=x?.facts?.find(v=>typeof v==='string'&&v.trim());
    if(evidence)return evidence;
    if(a&&check54(a))return joinSafe50(a.insight50,language==='hi');
    if(f.status==='Live'&&(f.pause||f.revised||delayed(f)))return 'Waiting for a fresh, consistent score.';
    if(f.status==='Upcoming')return f.toss||meeting60(f)||(xi60(f)?'Playing XIs received.':'Playing XI not announced');
    return f.status==='Completed'?f.result||'Play complete.':'Waiting for a verified reading.'
  }
  function quick54(f,a,why){
    if(!a)return zone('clock','Forecast unavailable',hint(escape(why)),'held54');
    const unit=a.unit||6, label=unit===5?'set':'over',v=a.windows||{};
    const full=v['5']||(a.window?.balls===unit*5?a.window:null);
    const items=[['This '+label,a.over?.total],['Next '+label,v.next?.runs],['Next 5 '+label+'s',a.remaining>=unit*5?full?.runs:null]];
    return '<div class="quick54" aria-label="Run projections">'+items.map(([k,r])=>'<div><small>'+k+'</small><b>'+(Number.isFinite(r)?decimal(r):'—')+'</b><small>'+(Number.isFinite(r)?(k.startsWith('This')?'total':'added'):'held')+'</small></div>').join('')+'</div>'+
     (a.inningsTotal||a.win?hint(join(Number.isFinite(a.inningsTotal?.runs)?'Innings estimate '+decimal(a.inningsTotal.runs):'',a.win?brief54(f,a):'')):'')
  }
  function focusLine54(f,a){
    const x=a?.pulse?.id&&a.pulse.id===a.id?a.pulse:null;
    const row=a?.win&&!a.win.chaser?a.win:null;
    const rates=row&&rounded47([row.win1,row.win2,row.tie]);
    let title='';
    if(rates){
      const i=row.win1>row.win2?0:1;
      title=row.win1===row.win2||row.tie>=Math.max(row.win1,row.win2)?'No clear leader':(i?row.team2:row.team1)+' · model estimate '+rates[i].replace('&lt;','<').replace('&gt;','>');
    }else if(a?.win?.chaser)title=brief54(f,a);
    else if(a&&prob(a.wicket))title='Wicket risk · '+pct47(a.wicket).replace('&lt;','<').replace('&gt;','>');
    const who=x?.roles?.striker&&key54(a).length?key54(a)[0]:'';
    const mini=f.mini54&&f.mini54.until>now()?f.mini54:null;
    const met=mini&&Number.isFinite(mini.temp)?'Start · '+decimal(mini.temp)+'°C · MET Norway':'';
    const angle=f.status==='Completed'||(f.status==='Upcoming'&&!a&&!f.toss&&!f.lineup?.length)?'':angleLine54(f,a);
    return (title?'<b>'+escape(title)+'</b><small>Experimental · issued '+age53(a.published)+'</small>':'')+(who?'<span>'+escape(who)+'</span>':'')+
      (met?'<small>'+escape(met)+'</small>':'')+(angle?'<small>'+escape(angle)+'</small>':'')
  }
  // Leave the public stream score-only for member plans. Only a user action
  // can use a free match. All brushes with the same revision share one read.
  let viewing62=false,pending62=false,note62='',unlock62=false,key62='';
  // A UI hint never grants access. All fresh projections still require a server-side account check.
  try{viewing62=member&&sessionStorage.getItem('crease.member64')==='1'}catch{}
  // Personal forecasts are overlaid at render time only. Never write one into an SSE base.
  function personal64(f){
    const m=personal62;
    if(!m||!f?.locked||m.key!==ticket64(f)||disconnected)return f;
    const copy={...f,forecast:m.value};
    return projected53(copy)?{...copy,locked:false}:f
  }
  function ticket64(f){return [f.id,f.innings,f.revision52,f.received].join('|')}
  function pair64(f){
    const x=f.crease64,p=f.periods?.at(-1);
    return !replay&&f.status==='Live'&&!delayed(f)&&!f.revised&&!f.pause&&x&&x.revision===f.revision52&&
      x.innings===f.innings&&x.score===p?.runs&&x.wickets===p?.wickets&&x.attempt===f.last52?.attempt?x:null
  }
  function line64(f,a){
    const current=read81(f);
    if(current)return [current.lead,current.next].filter(Boolean).join(' · ');
    const x=pair64(f),v=a?.windows?.['5'],hi=language==='hi';
    if(!x)return '';
    if(a){
      if(v&&Number.isFinite(v.runs)&&a.remaining>=5*a.unit)
        return (hi?'Agle 5 ':'Next 5 ')+(a.unit===5?'sets':'overs')+' · '+decimal(v.runs)+(hi?' runs ka estimate':' runs expected');
      if(a.over?.balls>0&&Number.isFinite(a.over.runs))
        return (hi?'Is over mein ':'This over · ')+decimal(a.over.runs)+(hi?' aur runs ka estimate':' more runs expected')+' · '+a.over.balls+' balls';
      if(Number.isFinite(a.inningsTotal?.runs))return 'Innings estimate · '+decimal(a.inningsTotal.runs)+' runs';
      if(prob(a.wicket))return (hi?'Agli ball par wicket · ':'Next delivery · wicket ')+(a.wicket*100).toFixed(2)+'%'
    }
    const q=f.equation;
    if(q?.required>0&&q.remaining>0)return q.required+' needed from '+q.remaining+' legal balls';
    if(f.last52?.wicket)return hi?'Wicket gira · agle batter ki pushti baaki':'Wicket · waiting for the next batter';
    if(x.freeHit)return 'Free hit due on the next delivery';
    if(!x.bowler)return hi?'Over poora · agle bowler ka intezaar':'Over complete · next bowler pending';
    return x.striker?x.striker+(hi?' strike par · ':' on strike · ')+x.bowler+(hi?' bowling kar rahe hain':' bowling'):'Awaiting the striker'
  }
  function facts64(f,a){
    const x=pair64(f);if(!x)return [];
    const notes=[],q=f.equation,hi=language==='hi',left=x.unit-x.legal%x.unit;
    if(q?.required>0&&q.remaining>0)notes.push(decimal(q.required*x.unit/q.remaining)+' required per '+(x.unit===5?'set':'over'));
    if(x.stand>0)notes.push((hi?'Sajhedari ':'Partnership ')+x.stand+' runs');
    if(Number.isFinite(x.rate))notes.push((hi?'Abhi ki raftaar ':'Current pace ')+decimal(x.rate)+' per '+(x.unit===5?'set':'over'));
    if(x.bowler&&left<x.unit)notes.push(Math.min(left,x.remaining??left)+' legal balls left this '+(x.unit===5?'set':'over'));
    if(x.remaining>0)notes.push(x.remaining+' legal balls left in the innings');
    notes.push(x.wickets+' wickets down');
    return notes.slice(0,3)
  }
  function duel64(f,small=false){
    const x=pair64(f);if(!x)return '';
    const d=f.duel64,p=f.brief60,players=p?.teams?.flatMap(t=>t.current)||[];
    const badge={'Limited data':'◌','Bowler edge':'◉','Batter edge':'↗','Closely matched':'≈'};
    const label=d?.label&&Object.hasOwn(badge,d.label)?d.label:'Limited data';
    const get=name=>players.find(r=>r.listed===name);
    function person(name,role,sub){
      const who=get(name),isBat=role==='Striker';
      const initials=name?name.trim().split(/\s+/).map(s=>s[0]).filter((_,i,v)=>!i||i===v.length-1).join(''):'…';
      const form=who?.last||d?.recent66?.[isBat?0:1],stats=form?.n?(isBat?form.runs+' runs':form.wickets+' wkts')+' · '+form.n+' games':'';
      return '<div class="person64"><span class="avatar64" aria-hidden="true">'+escape(initials)+'</span><div><small>'+role+'</small><b>'+escape(name||(isBat?'Next batter pending':'Next bowler pending'))+'</b>'+
        (sub?'<small>'+escape(sub)+'</small>':'')+(stats?'<small>'+escape(stats)+'</small>':'')+'</div></div>'
    }
    function stats(v){return v?.balls?v.runs+(v.runs===1?' run · ':' runs · ')+v.balls+(v.balls===1?' ball · ':' balls · ')+v.dismissals+' out':'No balls on record'}
    function row(k,v){return '<div class="row64"><span>'+escape(k)+'</span><b>'+escape(v)+'</b></div>'}
    function periods(name,bat){
      const r=get(name);if(!r)return '';
      return '<h4>'+escape(name)+' · '+escape(p.cohort.split(' / ').at(-1))+'</h4>'+
        [['Last 5',r.last],['Last 10',r.windows?.['10']],['Last 20',r.windows?.['20']],['Year to date',r.year],['24 months',r.month24],['Venue',r.venue],['Archive',r.career]].filter(([,v])=>v?.n).map(([k,v])=>row(k,(bat?v.runs+' runs · '+v.balls+' balls':v.wickets+' wkts · '+v.legal+' balls')+' · '+v.n+' games')).join('')+
        hint(escape(r.icc||'Ranking data unavailable'))+(r.identity64==='team archive'?hint('Matched by archive name and prior team appearances. Context only.'):'')
    }
    const why=d?.why||(!x.bowler||!x.striker?'A confirmed pair is needed for a comparison.':'No confirmed history for this pair yet.');
    const info=(d?row('All '+f.format,stats(d.overall))+row('International',stats(d.international))+row('Domestic incl. leagues',stats(d.domestic))+
        (d.franchise?row('↳ Tracked franchises',stats(d.franchise)):'')+(d.league?row('↳ This league',stats(d.league)):'')+
        row('Last 24 months',stats(d.year24))+row(d.scope+' · 24 months',stats(d.selected24))+(d.venue?row('This venue',stats(d.venue)):'')+
        (d.style?row('vs other '+d.style.style+' bowlers',stats(d.style)):'')+
        hint(escape(d.scope+' comparison · through '+d.through+'. Subsets overlap. Descriptive only.')):'')+
        periods(x.striker,true)+periods(x.bowler,false);
    if(small)return escape([x.striker,x.bowler].filter(Boolean).join(' v ')+' · '+label)+(d?hint(escape(stats(d.overall))):'')+hint(escape(why));
    return '<section class="crease64" aria-label="Current matchup"><div class="head64"><strong>At the crease</strong><small>'+escape(f.format)+' · inferred after last ball</small></div>'+
      '<div class="versus64">'+person(x.striker,'Striker',x.hand)+'<span aria-hidden="true">vs</span>'+person(x.bowler,'Bowler',x.style)+'</div>'+
      '<details data-keep="duel64"><summary><strong>'+badge[label]+' '+label+'</strong><span>'+escape(d?.overall?.balls?stats(d.overall):'Why?')+'</span></summary>'+
      hint(escape(why))+info+(info?'<small>Source · <a href="https://cricsheet.org/" rel="noreferrer" target="_blank">Cricsheet ↗</a></small>':'')+'</details>'+
      '<small>Non-striker · '+escape(x.non_striker||'Awaiting confirmation')+'</small></section>'
  }

  function panel62(f){
    if(!f.locked||f.status!=='Live'||!/^\d+$/.test(f.id)||f.pause||delayed(f))return '';
    const k=ticket64(f);
    if(viewing62&&!pending62&&k!==key62&&!document.hidden&&!disconnected)queueMicrotask(()=>access62(false,k));
    return '<div class="choices">'+(member?'<button data-access62="'+(unlock62?'unlock':'read')+'" '+(pending62?'disabled aria-busy="true"':'')+'>'+
      (pending62?'Checking access…':unlock62?'Use 1 free match':viewing62?'Refresh forecast':'View forecast')+'</button>':'')+
      '<a href="/account">My account</a><span role="status">'+escape(note62)+'</span></div>'
  }
  async function access62(use,k){
    const d=data, f=d?.match;
    if(pending62||!f?.locked||!member||!/^\d+$/.test(f.id)||!f.revision52||disconnected||document.hidden)return;
    const state=ticket64(f);
    if(k&&(k!==state||k===key62))return;
    pending62=true;key62=state;note62='';paint();
    const read=async(path,q)=>{
      const r=await fetch(path,{method:'POST',headers:{'X-Crease-Client':'web','Content-Type':'application/json'},credentials:'same-origin',
        redirect:'error',cache:'no-store',signal:AbortSignal.timeout(8000),body:JSON.stringify({...q,fixture:Number(f.id)})});
      if(!r.ok)throw Error(r.status===401?'Sign in to see your match access.':'Access unavailable. Check your account or try again.');
      return r.json()
    };
    try{
      if(use&&unlock62){unlock62=false;await read('/api/beta',{op:'unlock40'})}
      const result=await read('/api/matches',{action:'matchCentre'}), m=result.match;
      if(result.access?.allowed!==true){
        viewing62=false;unlock62=result.access?.remaining>0&&m?.locked===true;
        note62=unlock62?'Unlock this match with one free selection.':'Check your plan in My account.';return
      }
      viewing62=true;unlock62=false;
      if(!data?.match||ticket64(data.match)!==state||m?.id!==f.id||m.innings!==f.innings||m.revision52!==f.revision52||!m.forecast||
         !projected53(m)||document.hidden||disconnected){note62='Waiting for the current delivery.';return}
      // A personal projection is never written into the shared SSE delta base.
      personal62={value:m.forecast,key:state};
    }catch(e){viewing62=false;note62=e.name==='Error'?e.message:'Please try again.'}
    finally{pending62=false;if(data?.match?.id===f.id)paint()}
  }
  let personal62;
  board.addEventListener('click',e=>{const b=e.target.closest('[data-access62]');if(b)access62(b.dataset.access62==='unlock')});

  // Shared tabs keep display state in the browser. They never start provider work.
  let tab69='Overview', innings69=-1, older69=[], reading69=null, busy69=false, error69='',player69='';
  const dash69=x=>Number.isFinite(x)?x:'—';
  const minute69=f=>{
    if(f.status==='Completed')return escape(f.result||'Finished');
    if(f.pause||f.displayStatus)return escape(f.pause||f.displayStatus);
    if(f.status==='Upcoming'&&f.start&&!f.dateOnly)return '<span data-kick69="'+Number(f.start)+'"></span>';
    if(f.status!=='Live')return '';
    if(delayed(f))return 'Last known score';
    if(f.format==='Test')return join(f.matchDay69?'Day '+f.matchDay69:'',f.innings?'Innings '+f.innings:'');
    const p=f.allocation69;
    if(!p||!Number.isInteger(p.remaining))return f.innings?'Innings '+f.innings:'';
    return join(p.revised?'Revised':'',f.need69>0?f.need69+' needed':'',p.remaining+' balls available')
  };
  function win69(f,a,mini=false){
    if(!['Live','Upcoming'].includes(f.status)||delayed(f)||f.pause||f.revised||replay)return '';
    const o=f.outlook69;
    if(o&&(!o.revision||o.expires<=now()||o.issued>now()||(a&&a.reference52!==o.revision)))return '';
    const w=a?.win||((!id||f.status==='Upcoming'&&o?.revision===f.scoreRevision69)&&o?(o.kind==='regulation'?{team1:o.teams[0],team2:o.teams[1],win1:o.prob[0],win2:o.prob[1],tie:o.prob[2]}:{chaser:o.team,reach:o.reach}):null);
    if(f.format==='Test')return '';
    if(!w){
      if(mini||f.status!=='Live'||!a?.reasons?.win||a.expires<=now()||a.published>now())return '';
      if(f.revision52&&a.reference52!==f.revision52)return '';
      const chase=f.periods?.length===2;
      const target=chase&&Number.isSafeInteger(f.need69)&&f.need69>0&&Number.isSafeInteger(a.remaining)&&a.remaining>0?
        '<strong>'+((6*f.need69)/a.remaining).toFixed(2)+' runs per over needed</strong>':'';
      return '<div class="panel stack held71"><b>'+(chase?'Reach the target':'Win in regulation')+
        ' · estimate paused</b>'+target+hint(escape(a.reasons.win))+'</div>';
    }
    const chase=w.chaser&&f.teams.includes(w.chaser)&&prob(w.reach);
    const ps=chase?[w.reach]:[w.win1,w.win2,w.tie];
    const values=chase?[pct47(w.reach)]:rounded47(ps);
    if(!values||(!chase&&(!f.teams.includes(w.team1)||!f.teams.includes(w.team2)||w.team1===w.team2)))return '';
    const names=chase?[w.chaser]:[w.team1,w.team2,'Tie'];
    const title=chase?'Reach the target':f.status==='Upcoming'?'Pre-match · win in regulation':'Win in regulation';
    const sensitive=a?.sensitivity72||(!a?.win&&o?.sensitivity72), split=sensitive==='split';
    const leader=!mini&&!chase?(w.win1===w.win2?'Level':sensitive?'Sensitive to historical data':names[w.win1>w.win2?0:1]+' · model favourite'):'';
    const caution=sensitive?'<small role="note">'+(mini?'High uncertainty':split?'Score and wickets alone favour the other side. Team and ground history change this estimate.':'History shifts this estimate by over 25 percentage points. Treat it with caution.')+'</small>':'';
    const meta=mini?'':'<small>Crease · '+(chase?'chase model':'match-1')+' · '+age53(a?.published||o?.issued)+' · No result excluded'+(chase?' · Tie not estimated separately':' · Before tie-break')+'</small>';
    const rec=!mini&&prior76(f);
    const prior=rec&&rec.home[0]>=8?'<small>'+escape(rec.name)+' here · '+decimal(rec.home[1])+' first-innings average across '+rec.home[0]+' matches</small>':'';
    return '<div class="win69 '+(mini?'small69':'')+'"><b>'+title+'</b>'+(leader?'<small>'+escape(leader)+'</small>':'')+names.map((n,i)=>'<div><span class="symbol71">'+(i<2&&!mini?crest(n):'')+escape(n)+'</span><progress aria-label="'+escape(n)+'" max="1" value="'+ps[i]+'"></progress><strong>'+values[i]+'</strong></div>').join('')+caution+prior+meta+'</div>'
  }
  function prior76(f){
    const p=f.pattern76;
    if(!p||!(p.until>now())||p.gender!==f.gender||p.format!==f.format)return null;
    return [p.league,p.home,p.ground].every(x=>Array.isArray(x)&&Number.isSafeInteger(x[0])&&x[0]>=0&&Number.isSafeInteger(x[2])&&x[2]>=0&&x[2]<=x[0]&&(!x[0]||Number.isFinite(x[1])))?p:null;
  }
  function reason76(f,p){
    const b=p.band;
    if(b&&b[2]>=8&&!f.allocation69?.revised)return p.name+' · '+b[3]+' of '+b[2]+' targets of '+b[0]+'–'+b[1]+' were chased';
    if(p.home[0]>=8)return p.name+' here · '+decimal(p.home[1])+' batting first in '+p.home[0]+' prior games';
    if(p.league[0]>=8)return p.name+' · first innings averaged '+decimal(p.league[1])+' in '+p.league[0]+' prior games';
    return '';
  }
  function league76(f,a){
    const p=prior76(f);
    if(!p)return '';
    const line=(title,x)=>x[0]?'<div class="row76"><span>'+escape(title)+'<small>'+x[0]+' matches'+(x[0]<8?' · small sample':'')+'</small></span><b>'+decimal(x[1])+'</b><b>'+x[2]+'/'+x[0]+'</b></div>':'';
    const b=p.band, target=b&&b[2]&&!f.allocation69?.revised?
      '<div class="band76"><b>Targets of '+b[0]+'–'+b[1]+'</b><br>'+b[3]+' of '+b[2]+' chased in the competition'+(b[2]<8?' · small sample':'')+(b[4]?'<br>'+b[5]+' of '+b[4]+' here'+(b[4]<8?' · small sample':''):'')+'</div>':'';
    const effect=a?.win&&a.venue76&&f.teams.includes(a.venue76.team)&&Number.isFinite(a.venue76.points)?a.venue76:null;
    return '<section class="panel lg76" aria-label="Match patterns"><small>Match patterns · '+escape(p.format)+' · '+escape(p.scope)+'</small><h3>'+escape(p.name)+'</h3>'+
      '<div class="row76 cap76"><span>Earlier games</span><span>1st avg</span><span>Chased</span></div>'+
      line('Competition',p.league)+line('At this venue',p.ground)+line('Competition here',p.home)+target+
      (effect?'<div class="impact76">'+escape(effect.team)+' · venue effect '+(Math.abs(effect.points)<.05?'under 0.1':(effect.points>0?'+':'')+effect.points.toFixed(1))+' percentage points vs neutral</div>':'')+
      '<small>Historical results, not live odds. Same format and category, regulation wins before '+escape(p.before)+'. Ties and shortened matches excluded.</small></section>';
  }
  function reasons69(f,a){
    const p=f.periods?.at(-1),x=f.currentRoles66, left=f.allocation69?.remaining, g=f.ground69;
    if(f.status==='Completed')return [f.result||'Play complete.',p&&p.team+' finished on '+p.runs+'/'+p.wickets].filter(Boolean);
    if(f.pause)return [f.pause,'Estimates resume when play and the score are confirmed.'];
    if(f.status==='Live'&&delayed(f))return ['Score update pending.','Forecasts paused.'];
    const r=[];
    if(a?.sensitivity72)r.push(a.sensitivity72==='split'?'History and current score point to different favourites.':'The win estimate depends heavily on past matches.');
    if(f.need69>0&&left>0)r.push(f.need69+' from '+left+' balls · '+decimal(f.need69*6/left)+' per over needed');
    const league=prior76(f),pattern=league&&reason76(f,league);
    if(pattern)r.push(pattern);
    const stand=f.sheet69?.sheets?.at(-1)?.partnerships?.at(-1),ids=f.active69;
    if(stand&&!stand.closed74&&ids?.striker&&ids?.non_striker&&stand.ids74?.includes(ids.striker)&&stand.ids74.includes(ids.non_striker)&&
        Number.isInteger(stand.score?.runs)&&Number.isInteger(stand.score?.balls))r.push('Current stand · '+stand.score.runs+' off '+stand.score.balls);
    if(p)r.push(p.team+' '+p.runs+'/'+p.wickets+' after '+p.overs+' overs');
    const form=ids?.striker&&people69(f).find(v=>v.id===ids.striker)?.form71?.['5'];
    if(x?.striker&&form?.n)r.push(x.striker+' · '+form.runs+' runs in '+form.n+' prior '+f.format+' matches');
    if(p&&a?.win&&Number.isFinite(left))r.push((10-p.wickets)+' wickets left · '+left+' balls remaining');
    if(x?.striker)r.push(x.striker+' on strike'+(x.bowler?' against '+x.bowler:' · bowler pending'));
    if(f.toss)r.push(f.toss);
    if(f.status==='Upcoming')r.push(f.sheet69?.confirmed||xi60(f)?'Playing XIs confirmed':'Playing XI not announced');
    if(g&&g.until>now())r.push(g.n===1?'Only one previous innings here · '+g.avg+' runs':g.n+' earlier first innings here averaged '+g.avg+' runs');
    if(f.weatherNote69)r.push('Reported conditions · '+f.weatherNote69.text);
    return r.slice(0,3)
  }
  function glance69(f,a){
    const w=a?.win;
    if(!w){const read=read81(f);if(read)return read.lead}
    if(w?.chaser&&prob(w.reach))return w.chaser+' · '+pct47(w.reach).replace('&lt;','<').replace('&gt;','>')+' to reach target';
    if(w&&prob(w.win1)&&prob(w.win2)){
      const i=w.win1>=w.win2?0:1,values=rounded47([w.win1,w.win2,w.tie]);
      if(values)return (w.win1===w.win2?'Level':(i?w.team2:w.team1)+' · '+values[i]+' to win in regulation')
    }
    if(a?.windows?.['5']?.runs!=null&&a.remaining>=30)return angleLine54(f,a);
    if(a?.over?.runs!=null)return 'This over · '+decimal(a.over.runs)+' more runs projected';
    if(a&&prob(a.wicket))return 'Next delivery · '+pct47(a.wicket).replace('&lt;','<').replace('&gt;','>')+' wicket chance';
    if(a?.win)return brief54(f,a);
    const reasons=reasons69(f,a);
    if(f.status==='Live'&&f.format==='Test'&&f.innings&&!delayed(f)&&!f.pause)
      return 'Innings '+f.innings+' · '+(f.need69>0?f.need69+' runs required':reasons[0]||'Play in progress');
    return reasons[0]||angleLine54(f,a)
  }
  // The description can survive a withheld forecast, but never a stale pair.
  function read81(f){
    if(replay||f.status!=='Live'||f.pause||f.revised||delayed(f)||disconnected)return null;
    const official=f.source66==='Roanuz',legacy=official?null:pair64(f);
    if(!official&&!legacy)return null;
    const hi=language==='hi',say=(en,hn)=>hi?hn:en;
    const p=f.periods?.at(-1),ids=f.active69||{},roles=official?f.currentRoles66||{}:legacy,last=f.last52||{};
    if(!p||(official&&p.innings!==f.innings))return null;
    const bat=roles.striker||'',bowl=roles.bowler||'',s=f.sheet69?.sheets?.at(-1);
    const person=bat&&ids.striker&&people69(f).find(z=>z.id===ids.striker&&z.name===bat);
    const row=person&&s?.team===p.team&&s.bat?.find(z=>z.id===ids.striker&&z.name===bat&&!z.out);
    const stat=row&&Number.isSafeInteger(row.runs)&&Number.isSafeInteger(row.balls)?' ('+row.runs+' off '+row.balls+')':'';
    const duo=bat&&bowl?bat+stat+' vs '+bowl:bat?bat+stat+say(' on strike',' strike par'):bowl?bowl+say(' to bowl',' bowling par'):'';
    const q=f.flow81,valid=q&&q.rev&&q.rev===f.revision52&&q.innings===f.innings&&[q.dots,q.boundaries,q.wickets,q.runs,q.extras].every(z=>Number.isSafeInteger(z)&&z>=0);
    const facts=[],proof=[],left=f.allocation69?.remaining,need=f.need69;
    const chase=Number.isSafeInteger(need)&&need>0&&Number.isSafeInteger(left)&&left>0;
    let what='',watch='',evidence='';
    if(valid){
      const focus=q.wickets?say(q.wickets+' wicket'+(q.wickets===1?'':'s'),q.wickets+' wicket'):
        q.boundaries>=2?q.boundaries+' boundaries':q.dots>=3?q.dots+' dots':q.boundaries?'1 boundary':q.dots+' dots';
      what=say('Last 6 legal balls','Pichhli 6 legal balls')+' · '+q.runs+' runs, '+focus+(q.extras?' · '+q.extras+' extras':'');
      const h=f.similar81;
      if(h&&h.until>now()&&!f.allocation69?.revised&&q.key&&h.games>=8&&h.n>=h.games&&
         [h.n,h.games,h.boundary,h.wickets].every(z=>Number.isSafeInteger(z)&&z>=0)&&Math.max(h.boundary,h.wickets)<=h.n){
        const scope={home:h.scope==='International'?'same competition at this ground':'this league here',league:h.scope==='International'?'same competition across seasons':'this league',venue:'this ground',scope:'international matches'}[h.level];
        if(scope){
          const wk=q.wickets>0,hit=wk?h.wickets:h.boundary;
          evidence=say('In '+hit+' of '+h.n+' similar situations the following full over included a '+(wk?'wicket':'boundary')+'.',
            'Aisi '+h.n+' situations mein se '+hit+' baar agle poore over mein '+(wk?'wicket gira.':'boundary aayi.'))+' · '+h.games+' games · '+scope;
          proof.push(say('Cricsheet · complete overs before ','Cricsheet · poore overs, ')+h.before+' · '+f.format+' · '+h.scope+
            say('. Same innings, phase, wickets band, pressure band and last-six pattern. Several observations can come from one match. Historical frequency only.',
                '. Same innings, phase, wickets range, pressure aur pichhli 6 ka pattern. Ek match se kai overs ho sakte hain. Sirf purana record.'));
        }
      }
    }
    if(last.wicket)facts.push(say('A wicket fell on the last delivery.','Pichhli ball par wicket gira.'));
    const duel=valid&&bat&&bowl&&ids.striker&&ids.bowler&&q.pair;
    if(duel&&Number.isInteger(duel.balls)&&duel.balls>0&&duel.balls<=6&&Number.isInteger(duel.bat)&&Number.isInteger(duel.dots)){
      facts.unshift(say('In that spell, '+bat+' scored '+duel.bat+' off '+duel.balls+' legal balls from '+bowl+' ('+duel.dots+' dots).',
        'Inmein '+bat+' ne '+bowl+' ki '+duel.balls+' legal balls par '+duel.bat+' run banaye ('+duel.dots+' dot).'));
    }
    if(chase){
      const base=need+' '+say('needed off ','chahiye ')+left+(hi?' balls mein':' balls');
      if(left===1)watch=base+say(' to win.',' jeet ke liye.');
      else if(need<=4)watch=base+say('. A four would finish it.','. Chauke se chase khatam ho sakta hai.');
      else if(left<=6)watch=base+say('. A dot leaves ','. Dot hui toh ')+need+say(' off ',' chahiye ')+(left-1)+(hi?' balls mein.':'.');
      else {
        const after=(6*need/(left-1)).toFixed(2),nowRate=(6*need/left).toFixed(2);
        watch=base+(after!==nowRate?say('. A dot lifts the required rate from ','. Dot se required rate ')+nowRate+say(' to ',' se ')+after+(hi?' ho jayega.':'.'):'.');
      }
    }else if(bat&&bowl&&valid){
      if(q.wickets)watch=say('Can '+bat+' rotate the strike against '+bowl+' after that wicket?',bat+' ab '+bowl+' ke saamne strike badal paayenge?');
      else if(q.dots>=3)watch=say('Can '+bat+' break the pressure with a single?',bat+' single lekar pressure hata paayenge?');
      else if(q.boundaries>=2)watch=say('Can '+bowl+' keep '+bat+' inside the rope?',bowl+' ab '+bat+' ki boundary rok paayenge?');
      else watch=say('Watch whether '+bat+' can rotate the strike against '+bowl+'.',bat+' aur '+bowl+' ke beech strike rotation par nazar rakhein.');
    }
    const background=pair83(f),career=background?.rows?.find(v=>v[0]==='Career');
    if(career&&bat&&bowl&&career[3]>0)facts.push(bat+' vs '+bowl+' · '+career[4]+' runs / '+career[3]+' legal balls · '+career[1]+' earlier matches');
    if(bat&&bowl&&f.pattern83?.bowler===ids.bowler&&f.pattern83?.count>0)
      facts.push(say('Commentary on ','Commentary · ')+bowl+' · '+f.pattern83.term+' × '+f.pattern83.count+say(' in the last 12 deliveries or fewer (context only)',' · haal ki gendein, sirf context'));
    const note=f.comment86;
    if(bat&&bowl&&note?.revision&&note.revision===f.revision52&&note.bowler===ids.bowler&&note.attempts>=2)
      facts.push('Commentary · '+bowl+' · '+note.zeros+say(' scoreless in ',' bina run, ')+note.attempts+say(' matched deliveries (recent sample)',' recent matched balls mein'));
    const pair=bat&&bowl&&ids.striker&&ids.bowler&&f.history71&&f.comparison74?.scope;
    const direct=pair&&f.direct71?.[pair];
    if(direct&&direct.balls>0&&[direct.balls,direct.runs,direct.dismissals].every(z=>Number.isSafeInteger(z)&&z>=0))
      facts.push(bat+' vs '+bowl+' · '+direct.runs+' off '+direct.balls+' · '+direct.dismissals+' out · '+pair+' · since '+f.history71.since);
    const stand=s?.partnerships?.at(-1);
    if(bat&&roles.non_striker&&s?.team===p.team&&stand&&!stand.closed74&&ids.striker&&ids.non_striker&&stand.ids74?.includes(ids.striker)&&stand.ids74.includes(ids.non_striker)&&Number.isInteger(stand.score?.runs)&&Number.isInteger(stand.score?.balls))
      facts.push(bat+' & '+roles.non_striker+' · '+stand.score.runs+' off '+stand.score.balls+' together');
    const form=person?.form71?.['5'];
    if(form?.n&&Number.isInteger(form.runs))facts.push(bat+' · '+form.runs+' runs in '+form.n+' earlier '+f.format+' matches');
    if(!bat||!bowl)facts.push(!bat&&!bowl?say('Waiting for the confirmed pair.','Dono naam confirm hona baaki hai.'):!bat?say('Next batter pending.','Batter ka naam abhi confirm nahi hai.'):say('Next bowler pending.','Bowler ka naam abhi confirm nahi hai.'));
    if(!duo&&!what&&!watch&&!last.wicket)return null;
    const outlook=projected53(f);
    if(!chase&&outlook?.runs&&bat&&bowl&&prob(outlook.runs['0'])&&!last.wicket){
      const dot=pct47(outlook.runs['0']).replace('&lt;','<').replace('&gt;','>');
      watch=say('Next delivery · '+dot+' chance of no runs.','Agli ball par run na aane ka '+dot+' chance.');
    }
    const firstName = name=>name.trim().split(/\s+/).at(-1);
    if(duel&&duel.balls>=2&&duel.dots>=2){
      what=say(firstName(bowl)+' kept '+firstName(bat)+' scoreless on '+duel.dots+' of their last '+duel.balls+' legal balls.',
        firstName(bowl)+' ki '+duel.balls+' legal balls mein '+firstName(bat)+' ke saamne '+duel.dots+' dots.')+' '+what;
    }
    if(bat&&bowl&&watch){
      if(chase&&left>6)watch=watch.replace('A dot lifts', 'A dot from '+firstName(bowl)+' lifts').replace('Dot se',firstName(bowl)+' ki dot se');
      else if(!chase)watch=watch.replace('Next delivery · ',firstName(bowl)+' to '+firstName(bat)+' · ').replace('Agli ball par',firstName(bowl)+' ki agli ball par');
    }
    if(watch&&!chase&&!outlook?.runs&&!/next|agli/i.test(watch))watch=say('Next delivery · ','Agli ball · ')+watch;
    const lead=duo||what||watch||facts[0];
    const next=watch&&watch!==lead?watch:evidence||facts.find(x=>x!==lead)||'';
    const lines=[...new Set([what,watch,...facts,evidence].filter(z=>z&&z!==lead))];
    if(evidence)proof.unshift(evidence);
    return {lead,next,lines,proof,what};
  }
  function insight69(f,a){
    const live=f.status==='Live',p=f.periods?.at(-1);
    const paused=live&&(disconnected||delayed(f)||!!f.pause||f.revised);
    const read=read81(f);
    const first=read?read.lead:!live?glance69(f,a):paused?'Last reported situation · outlook paused':
      a?.win?glance69(f,a):a?.reasons?.win?.includes('disagree')?'Chase outlook paused · models disagree':
      f.format==='Test'?'Test match · situation only':f.locked||a?.reasons?.win?'Win estimate unavailable':'Win estimate pending';
    const score=p&&p.team&&Number.isSafeInteger(p.runs)&&Number.isSafeInteger(p.wickets)?p.team+' '+p.runs+'/'+p.wickets:'';
    const situation=score&&(p.overs!=null?score+' · '+p.overs+' ov':score);
    const span=live&&!paused&&a?.windows?.next;
    const outlook=span&&Number.isFinite(span.runs)?'Next over · about '+Math.round(span.runs)+' runs':'';
    const caution=!paused&&a?.sensitivity78?'Uncertain · the estimate rose after a dot ball. Small samples can shift the outlook.':'';
    const observed=read?.lines.find(z=>z.startsWith('Commentary'));
    const why=read?[...new Set([a?.win?glance69(f,a):read.lines[0],outlook,observed,caution|| (a?.sensitivity72?reasons69(f,a)[0]:''),...read.lines.slice(0,2)].filter(z=>z&&z!==first))].slice(0,4):
      live?[situation,outlook,caution,...(paused?[f.pause||'Waiting for a fresh, confirmed update.']:reasons69(f,a)
        .filter(x=>x!==first&&(!score||!x.startsWith(score+' after '))).slice(0,2))].filter(Boolean):
        reasons69(f,a).filter(x=>x!==first).slice(0,3);
    return '<button type="button" class="angle54 spark69" data-insight="'+escape(f.id)+'" aria-haspopup="dialog" aria-label="Open Sixth Sense match insight">'+CG50.spark('Sixth Sense',34)+'<span><b>Sixth Sense'+(live?' <i>Why?</i>':'')+'</b><strong>'+escape(first)+'</strong>'+
      (live?why.map((v,i)=>'<small class="'+(i||!situation?'fact77':'state77')+'">'+escape(v)+'</small>').join(''):
      '<small>'+escape(why.join(' · ')||'Match context')+'</small><small class="reason69">'+(a?'Forecast · '+age53(a.published):'Match facts')+(a?.win?' · Match context shown separately':'')+' · Why?</small>')+'</span>'+icon('next')+'</button>'
  }
  const people69=f=>f.sheet69?.players||[];
  function link69(p,name){
    return p?'<button type="button" class="name69" data-person69="'+escape(p)+'">'+escape(name)+'</button>':escape(name)
  }
  function pair83(f){
    const x=f.history83,a=f.active69;
    return x?.end>now()&&a?.striker&&a.bowler&&x.pair[0]===a.striker&&x.pair[1]===a.bowler?x:null
  }
  function evidence83(f){
    const v=pair83(f);
    if(!v)return '';
    const lines=v.rows.map(([label,games,attempts,balls,runs,w])=>
      hint(escape(label)+' · '+games+' matches · '+runs+' runs / '+balls+' legal balls · '+w+' out'));
    const form=Object.entries(v.form||{}).map(([k,[n,r,b]])=>hint(escape(k)+' · '+n+' matches · '+r+' runs off '+b));
    if(!form.length&&!lines.length)return '';
    return hint('Before '+escape(v.before)+' · '+escape(f.format)+' · '+escape(v.circuit))+
      (lines.length?lines.join(''):hint('Limited direct history'))+
      (form.length?hint('Striker · prior form')+form.join(''):'');
  }
  let lastPair71='';
  function matchup69(f){
    if(f.status!=='Live')return '';
    if(f.pause||delayed(f)||disconnected||f.revised)
      return '<section class="panel wait77"><b>At the crease</b>'+hint('Pair paused until the next confirmed update.')+'</section>';
    const ids=f.active69||{},x=f.currentRoles66;
    if(!x&&pair64(f))return duel64(f);
    if(!x||!ids)return '<section class="panel head69"><b>At the crease</b>'+hint('Waiting for the striker and bowler to be confirmed.')+'</section>';
    const key=[f.id,ids.striker||x.striker,ids.bowler||x.bowler].join('|'),changed=key!==lastPair71&&motion54();lastPair71=key;
    const who=(role,k)=>{
      const name=x[k],p=name&&ids[k]?people69(f).find(v=>v.id===ids[k]):null,skill=(k==='striker'?p?.hand:p?.style)||'';
      const initials=name?name.split(/\s+/).slice(0,2).map(v=>v[0]).join(''):'…';
      const s=f.sheet69?.sheets?.at(-1),bat=k==='striker',n=(bat?s?.bat:s?.bowl)?.find(z=>z.id===ids[k]);
      const form=name&&p&&(p.form71?.['5']||f.duel64?.windows69?.[bat?0:1]?.['5']);
      const recent=form?.n&&Number.isSafeInteger(bat?form.runs:form.wickets)?'Last '+form.n+' · '+(bat?form.runs+' runs':form.wickets+' wickets'):'';
      const rank=badges71(p,f.format,false,bat?'bat':'bowl');
      const line=name&&n&&Number.isInteger(n.runs)&&Number.isInteger(n.balls)?(bat?n.runs+' off '+n.balls:Number.isInteger(n.wickets)?n.wickets+'/'+n.runs+' · '+Math.floor(n.balls/6)+'.'+(n.balls%6)+' ov':''):'';
      return '<div class="person69"><span class="avatar64">'+escape(initials)+'</span><small>'+role+'</small>'+link69(p?.id,name||'Awaiting confirmation')+'<small class="skill77">'+escape(skill.replaceAll('_',' '))+'</small><strong>'+escape(line)+'</strong>'+rank+(recent?'<small>'+escape(recent)+'</small>':'')+'</div>'
    };
    const ready=x.striker&&x.bowler&&ids.striker&&ids.bowler;
    const d=ready?f.duel64:null,q=d?.overall,split=(ready&&f.direct71)||{};
    const recorded=v=>v&&Number.isSafeInteger(v.balls)&&v.balls>0&&Number.isSafeInteger(v.runs)&&v.runs>=0&&Number.isSafeInteger(v.dismissals)&&v.dismissals>=0;
    const cases=Object.entries(split).filter(([,v])=>recorded(v));
    const line=v=>v.runs+' runs / '+v.balls+' balls · '+v.dismissals+' out';
    const edge=ready&&recorded(split[f.comparison74?.scope])?f.comparison74:null;
    const current=edge?split[edge.scope]:cases.length===1?cases[0][1]:recorded(q)?q:null;
    const badge=ready?(edge?.label||(recorded(q)&&d?.label)||'Limited data'):x.striker&&x.bowler?'Limited data':'Pair pending';
    const mark={'Batter edge':'🏏','Bowler edge':'◉','Closely matched':'⇄','Limited data':'◌'}[badge]||'◌';
    const figures=(cases.length&&f.history71?hint(escape(f.format)+' · since '+escape(f.history71.since)):'')+cases.map(([k,v])=>hint(escape(k)+' · '+line(v))).join('');
    const extras=evidence83(f)+(d?[['venue','This ground'],...(!pair83(f)?[['selected24','24 months'],['league','This competition']]:[])].map(([k,l])=>recorded(d[k])?hint(l+' · '+line(d[k])):'').join(''):'');
    const note=!ready?'Waiting for both current players.':edge?.why||d?.why||(cases.length?'Recorded meetings · limited evidence for an advantage.':'No verified same-format sample for these two players.');
    const non=ids.non_striker&&people69(f).find(v=>v.id===ids.non_striker);
    const historyLine=ready&&pair83(f)?.rows?.find(z=>z[3]>0);
    const brief=historyLine&&!current?.balls?hint(escape(f.format+' · '+historyLine[0])+' · '+historyLine[4]+' runs / '+historyLine[3]+' legal balls · '+historyLine[5]+' out'):'';
    return '<section class="panel head69"><div class="face69'+(changed?' change71':'')+'">'+who('Striker','striker')+'<small>VS</small>'+who('Bowler','bowler')+'</div><div class="under69">'+(x.non_striker?'Non-striker · '+link69(non?.id,x.non_striker):'Partner pending')+'</div>'+brief+'<details data-keep="pair69"><summary><span class="edge74">'+mark+' '+escape(badge)+'</span>'+(current?.balls?' · '+escape(edge?.scope||(cases.length===1?cases[0][0]:f.format))+' · '+line(current):' · Why?')+'</summary>'+hint(escape(note))+figures+extras+'</details></section>'
  }
  function score69(f){
    const sheets=f.sheet69?.sheets||[];
    if(!sheets.length)return f.status==='Upcoming'?hint('The scorecard opens when play starts.'):hint('Innings totals above · full scorecard pending.');
    const n=innings69<0?sheets.length-1:Math.min(innings69,sheets.length-1),s=sheets[n],p=f.periods[n];
    function table(kind,rows,cols){
      if(!rows?.length)return '';
      return '<div class="table69"><table><thead><tr><th>'+kind+'</th>'+cols.map(([h])=>'<th scope="col">'+h+'</th>').join('')+'</tr></thead><tbody>'+rows.map(b=>'<tr class="'+(Object.values(f.active69||{}).includes(b.id)&&n===sheets.length-1?'active69':'')+'"><th scope="row">'+link69(b.id,b.name)+(b.out?'<small>'+escape(b.out)+'</small>':'')+'</th>'+cols.map(([h,k])=>'<td>'+(h==='O'&&Number.isInteger(b.balls)?Math.floor(b.balls/6)+'.'+b.balls%6:dash69(b[k]))+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'
    }
    const extra=Object.entries(s.extras||{}).map(([k,v])=>escape(k.replaceAll('_',' '))+' '+v).join(' · ');
    return '<section class="panel sheet69"><div class="tabs69">'+sheets.map((v,i)=>'<button type="button" data-inn69="'+i+'" aria-pressed="'+(i===n)+'">'+(i+1)+' · '+escape(v.team)+'</button>').join('')+'</div><h2>'+escape(s.team)+' · '+p.runs+'/'+p.wickets+' <small>'+p.overs+' ov</small></h2>'+
      table('Batting',s.bat,[['R','runs'],['B','balls'],['4s','fours'],['6s','sixes'],['SR','strike_rate']])+
      (extra?hint('Extras · '+extra):'')+table('Bowling',s.bowl,[['O','balls'],['M','maiden_overs'],['R','runs'],['W','wickets'],['Econ','economy']])+
      (!s.bat.length&&!s.bowl.length?hint('Detailed figures have not arrived for this innings.'):'')+
      (s.falls.length?'<h3>Fall of wickets</h3>'+hint(s.falls.map(e=>e.score+'/'+e.n+' '+escape(e.name)).join(' · ')):'')+
      (s.partnerships.length?'<h3>Partnerships</h3>'+s.partnerships.map(b=>'<p>'+escape(b.names.join(' & '))+' · <b>'+dash69(b.score.runs)+' ('+dash69(b.score.balls)+')</b></p>').join(''):'')+'</section>'
  }
  const views87={Overview:'Info',Commentary:'Live',Scorecard:'Scorecard',Squads:'Squads',Overs:'Overs',Graphs:'Graphs',Series:'Series stats',Points:'Points table',Insights:'AI predictions'};
  let over87='',metric87='Worm',chart87,alerts87=false;
  function rates87(f){
    const p=f.periods?.at(-1),eq=f.equation||{},overs=String(p?.overs??'').match(/^(\d+)(?:\.([0-5]))?$/);
    const balls=overs?6*Number(overs[1])+Number(overs[2]||0):0;
    const rate=balls&&Number.isFinite(p.runs)&&f.format!=='Hundred'?(p.runs*6/balls).toFixed(2):'';
    const required=eq.remaining>0&&Number.isInteger(eq.required)&&f.format!=='Hundred'?(6*eq.required/eq.remaining).toFixed(2):'';
    return '<div class="rates87">'+join(rate&&'CRR '+rate,required&&'RRR '+required,
      f.revised||f.allocation69?.revised?'Revised conditions':'')+
      (f.timing83?.applied?' · Applied '+when(f.timing83.applied,true):'')+'</div>'
  }
  function matchTools87(f){
    const starred=star87().includes(String(f.id));
    return '<div class="tools87"><a href="/#Live">'+icon('back')+' Matches</a>'+
      '<button data-star87 aria-pressed="'+starred+'">'+(starred?'★ Saved':'☆ Save')+'</button>'+
      (centre.alerts===false?'':'<button data-alert87 aria-pressed="'+alerts87+'">'+(alerts87?'Alerts on':'Page alerts')+'</button>')+'</div>'
  }
  function overGroups87(f){
    const base=reading69||f,groups=new Map(),seen=new Set();
    for(const row of [...(base.notes69||[]),...older69]){
      if(!row.tag||seen.has(row.tag))continue;
      seen.add(row.tag);
      const index=Number(String(row.over).split('.')[0]);
      if(!Number.isInteger(index)||index<0)continue;
      const key=(row.innings83||row.team)+'/'+index;
      if(!groups.has(key))groups.set(key,{title:row.team+' · Over '+(index+1),rows:[]});
      groups.get(key).rows.push(row);
    }
    return groups
  }
  const outcome87=b=>b.out?'W':b.wide?'Wd':b.nb?'Nb':String(b.runs);
  function strip87(v,key,chosen){
    const rows=[...v.rows].reverse();
    return '<button class="over87" data-over87="'+escape(key)+'" aria-pressed="'+chosen+'"><b>'+escape(v.title)+'</b><span>'+
      rows.map(b=>'<i class="'+(b.out?'out69':b.boundary?'rope69':'')+'">'+escape(outcome87(b))+'</i>').join('')+
      '</span><b>'+rows.reduce((n,b)=>n+b.runs,0)+' runs</b></button>'
  }
  function notes69(f,select=false){
    const frozen=reading69||f,groups=overGroups87(f);
    if(!groups.size)return zone('ball','Delivery history',hint('Verified delivery coverage is unavailable for this match.')+
      (f.lastOver?over47(f,null):''));
    const key=select&&groups.has(over87)?over87:groups.keys().next().value;
    const bars=select?[...groups]:[[key,groups.get(key)]];
    const rows=select?groups.get(key).rows:[...groups.values()].flatMap(v=>v.rows);
    const changed=frozen.scoreRevision69!==f.scoreRevision69;
    return '<section class="panel sheet69">'+(changed?'<button class="new69" data-latest69="1">Score changed · jump to latest ↑</button>':'')+
      '<div class="overs87">'+bars.map(([k,v])=>strip87(v,k,select&&key===k)).join('')+'</div>'+
      rows.map(b=>'<article class="ball69" data-ball69="'+escape(b.tag)+'"><b>'+escape(b.over)+'</b><strong class="'+(b.out?'out69':b.boundary?'rope69':'')+'">'+escape(outcome87(b))+'</strong><div><small>'+
        join(b.team,b.source87?CG50.time?.(b.source87,true):'',b.hasText?'Commentary':'Delivery')+'</small><b>'+
        join([b.bowler87,b.batter87].filter(Boolean).join(' to '),b.out&&b.dismissed87,b.kind87,b.boundary&&b.bat87===6?'Six':b.boundary&&b.bat87===4?'Four':'',
          b.extra87?b.extra87+' extras':'',b.runs+' run'+(b.runs===1?'':'s'))+'</b>'+
        (b.hasText||!b.bowler87&&!b.batter87?'<p>'+escape(b.words)+'</p>':'')+'</div></article>').join('')+
      (error69?hint(escape(error69)):'')+(frozen.older69&&!error69?'<button data-more69="1" '+(busy69?'disabled':'')+'>'+(busy69?'Loading…':'Older overs')+'</button>':'')+'</section>'
  }
  async function loadCurve87(f){
    if(centre.graphs===false||!f?.scoreRevision69||!f.notes69?.length||disconnected||chart87?.rev===f.scoreRevision69&&chart87.publication===f.publication87&&
       (chart87.busy||chart87.error||chart87.until>now()))return;
    const req=chart87={rev:f.scoreRevision69,publication:f.publication87,busy:true};
    const control=new AbortController(),timeout=setTimeout(()=>control.abort(),6500);
    try{
      const r=await fetch('/guest/feed/'+encodeURIComponent(f.id)+'?curve87=1&at='+encodeURIComponent(req.rev),{credentials:'omit',cache:'no-store',signal:control.signal});
      if(!r.ok)throw Error();
      const d=await r.json();
      if(req!==chart87||data?.match?.scoreRevision69!==req.rev)return;
      if(!Number.isFinite(d.until)||d.until<=now()||d.revision87!==req.rev||d.publication87!==req.publication)throw Error();
      if(!Array.isArray(d.curve87)||d.curve87.length!==f.periods.length)throw Error();
      for(const [i,v] of d.curve87.entries()){
        const p=f.periods[i],last=v.points.at(-1);
        if(v.team!==p.team||v.points.length>600||v.points.some(z=>z.length!==4||z.some(x=>!Number.isSafeInteger(x)||x<0))||
            (last&&(last[1]!==p.runs||last[2]!==p.wickets)))throw Error()
      }
      req.lines=d.curve87;req.until=Math.min(d.until,d.curveUntil87??d.until)
    }catch{req.error=true}
    finally{clearTimeout(timeout);req.busy=false;if(req===chart87&&data&&tab69==='Graphs')paint()}
  }
  function graph87(f){
    const wrap=v=>zone('bars','Innings comparison',v,'curve87');
    if(!f.notes69?.length||!f.scoreRevision69)return wrap(hint('No authorized delivery sequence for this match.'));
    if(chart87?.rev!==f.scoreRevision69||chart87.publication!==f.publication87||chart87.busy)return wrap(hint(disconnected?'Waiting for connection.':'Checking overs against the score…'));
    const lines=chart87.lines;
    if(!lines||chart87.until<=now()||!lines.some(x=>x.points.length))return wrap(hint('The delivery sequence is incomplete or has changed. No chart until totals reconcile.')+'<button data-recheck87>Check again</button>');
    const metrics=['Worm','Over runs','Run rate','Wickets','Stand','Momentum'];
    const series=lines.map(v=>v.points.map(([b,r,w,s],i,a)=>{
      const from=a[i-3]||[0,0],prev=a[i-1]||[0,0];
      return ({Worm:r,'Over runs':r-prev[1],'Run rate':b?6*r/b:0,Wickets:w,Stand:s,
        Momentum:6*(r-from[1])/Math.max(1,b-from[0])})[metric87]
    }));
    const max=Math.max(1,...series.flat()),width=Math.max(1,...series.map(a=>a.length));
    const X=i=>44+550*i/width,Y=v=>215-190*v/max;
    const grid=[0,.25,.5,.75,1].map(k=>'<path d="M44 '+Y(k*max)+' H594"/><text x="2" y="'+(Y(k*max)+4)+'">'+Number((k*max).toFixed(1))+'</text>').join('');
    const paths=series.map((v,i)=>'<polyline class="line87 l'+i+'" points="44,215 '+v.map((n,j)=>X(j+1)+','+Y(n)).join(' ')+'"/>').join('');
    return wrap('<div class="tabs69">'+metrics.map(k=>'<button data-plot87="'+k+'" aria-pressed="'+(metric87===k)+'">'+k+'</button>').join('')+'</div>'+
      '<svg role="img" aria-label="'+escape(metric87)+' by over" viewBox="0 0 620 244"><g class="grid87">'+grid+'<text x="44" y="239">Start</text><text x="538" y="239">Ov '+width+'</text></g>'+paths+
      '<path id="marker87" d="M594 18V215"/></svg><label>Inspect over <input type="range" min="1" max="'+width+'" value="'+width+'" data-slide87></label>'+
      '<div class="legend87">'+lines.map((v,i)=>'<b class="l'+i+'">'+escape(v.team)+' <output data-series87="'+series[i].map(x=>Number(x.toFixed(2))).join(',')+'">'+(series[i].length===width?Number(series[i].at(-1).toFixed(2)):'—')+'</output></b>').join(' · ')+'</div>'+
      hint('Over-end values include a partial final over. Stand counts runs since the last wicket. Momentum is runs per six legal balls over the latest three over segments. No verified win-probability history.') )
  }
  board.addEventListener('input',e=>{
    if(!e.target.matches('[data-slide87]'))return;
    const n=Number(e.target.value),x=44+550*n/Number(e.target.max);
    el('marker87').setAttribute('d','M'+x+' 18V215');
    board.querySelectorAll('[data-series87]').forEach(o=>o.textContent='Ov '+n+' · '+(o.dataset.series87.split(',')[n-1]||'—'))
  });
  function tabs87(f,a,toss,heading,extra,classic){
    const rz=f.source66==='Roanuz',names=Object.entries(views87).filter(([k])=>k!=='Graphs'||centre.graphs!==false);
    if(!names.some(([k])=>k===tab69))tab69='Overview';
    const tabs='<nav class="tabs69 nav69" aria-label="Match views">'+names.map(([k,v])=>'<button data-view69="'+k+'" aria-pressed="'+(k===tab69)+'">'+v+'</button>').join('')+'</nav>';
    let body;
    switch(tab69){
      case 'Scorecard':body=rz?score69(f):extra.hasSheet?extra.sheet:zone('ball','Scorecard',hint('Only innings totals are published for this fixture.'));break;
      case 'Squads':body=rz?players69(f):teams60(f)||hint('Squad not published.');break;
      case 'Commentary':body=(rz?matchup69(f):roles54(a,f))+notes69(f);break;
      case 'Overs':body=notes69(f,true);break;
      case 'Graphs':body=graph87(f);break;
      case 'Points':body=zone('rank','Points table',hint('No official standings feed is published for this competition. Match results alone do not establish points or net run rate.'));break;
      case 'Series':body=zone('cup',escape(f.league||'Series'),hint('Verified competition leaders and complete team records are unavailable.'))+(rz?league76(f,a):escape(meeting60(f)));break;
      case 'Insights':body=(rz?win69(f,a)+insight69(f,a)+matchup69(f)+league76(f,a):'')+
        (!a?zone('phase','Forecast status',hint(escape(delayed(f)?'Feed delayed · forecast paused.':f.preHold71||f.reason||(f.locked?'Eligible access required.':'No current delivery forecast published.')))):'')+
        (rz&&a?quick54(f,a,'')+numbers47(a,'')+over47(f,a)+ahead47(f,a):'')+classic;break;
      default:{
        const weather=f.weatherNote69;
        const sky=f.weather49?weather49(f,null):zone('weather','Weather',weather?escape(weather.text)+hint('Received '+age53(weather.received)+' · dew unconfirmed'):hint('Weather and dew unavailable.'));
        body=rz?'<div class="hub69"><div class="stack">'+win69(f,a)+insight69(f,a)+matchup69(f)+
          (a?quick54(f,a,'')+ahead47(f,a):'')+(centre.news===false?'':spotlight71(f))+'</div><aside class="stack">'+
          toss+venue69(f)+sky+audit71(f)+'</aside></div>'+players69(f,true):classic;
      }
    }
    return matchTools87(f)+scoreboard(f)+rates87(f)+heading+tabs+panel62(f)+'<div class="content87">'+body+'</div>'
  }
  board.addEventListener('click',e=>{
    const b=e.target.closest('button');if(!b)return;
    const k=b.dataset,f=data?.match;
    if('prefs87' in k)CG50.open();
    if('clear87' in k){
      try{localStorage.removeItem('cg.fixture.ids');el('cleared87').textContent='Saved matches cleared.'}catch{alertText('Storage unavailable.')}
    }
    if(!f)return;
    if('star87' in k){
      const list=star87(),key=String(f.id);
      try{localStorage.setItem('cg.fixture.ids',JSON.stringify(list.includes(key)?list.filter(x=>x!==key):[key,...list].slice(0,32)));paint()}
      catch{alertText('Match storage is unavailable.')}
    }
    if('alert87' in k){alerts87=!alerts87;paint();alertText(alerts87?'Score changes will appear here while this match is open.':'')}
    if(k.over87){tab69='Overs';over87=k.over87;paint()}
    if(k.plot87){metric87=k.plot87;paint()}
    if('recheck87' in k&&!chart87?.busy&&!disconnected){chart87=null;loadCurve87(f);paint()}
  });

  function badges71(p,fmt,full=false,skill=''){
    const wanted=fmt==='T20'?'T20I':fmt;
    const ranks=new Map();
    for(const z of [...(p?.icc71||[]),...(full?p?.prior86||[]:[]),...(p?.rank||[]).map(z=>({...z,fmt:wanted}))]){
      if((z.fmt!==wanted&&!full)||!Number.isSafeInteger(z.rank)||z.rank<1||!z.asof)continue;
      const key=z.fmt+'|'+z.role+(full?'|'+z.asof:'');
      if(!ranks.has(key)||ranks.get(key).asof<z.asof)ranks.set(key,z)
    }
    const list=[...ranks.values()].sort((a,b)=>Number(b.fmt===wanted)-Number(a.fmt===wanted)||a.rank-b.rank);
    const names={batsman:'Bat',batter:'Bat',bowler:'Bowl',all_rounder:'All-round',allrounder:'All-round'};
    const primary=list.find(z=>skill==='bat'?['batter','batsman'].includes(z.role):z.role==='bowler');
    const shown=skill?[primary||list.find(z=>['all_rounder','allrounder'].includes(z.role))].filter(Boolean):list;
    return shown.map(z=>'<small class="badge71">ICC '+escape(z.fmt)+' '+escape(names[z.role]||z.role.replaceAll('_',' '))+' #'+z.rank+' <time>'+escape(z.asof)+'</time></small>').join('')
  }
  function spotlight71(f){
    const news=(f.news71||[]).filter(z=>z.kind==='squad'&&z.source==='Roanuz · team update'&&!z.link||z.link?.startsWith('https://www.icc-cricket.com/'));
    return '<section class="panel sheet69"><h2>Team news</h2>'+(news.map(z=>'<article class="note71"><small>'+escape(z.at?new Date(z.at*1000).toLocaleString():z.date)+' · '+escape(z.source)+'</small><p>'+escape(z.text)+'</p>'+(z.link?'<a rel="noopener noreferrer" target="_blank" href="'+escape(z.link)+'">Read at '+escape(z.source)+' ↗</a>':'')+'</article>').join('')||hint('No verified team update for this fixture yet.'))+hint('Reports are context. Selection follows the confirmed XI.')+'</section>'
  }
  function audit71(f){
    const c=f.coverage71;
    if(!c)return '';
    return '<details class="panel audit71" data-keep="audit71"><summary>Forecast record · '+(c?c.issued+' issued':'Awaiting play')+'</summary>'+
      hint('Roanuz · '+(delayed(f)?'Last known state':'Last feed receipt')+' '+age53(f.received))+
      (c?hint('Next delivery · '+c.observed+' distinct targets with a forecast / '+c.attempts+' deliveries · '+c.pending+' pending · '+c.missed+' missed · '+c.withdrawn+' withdrawn')+
        hint('Independent settlements not available in this feed.')+
        (c.n?hint('Wicket Brier · '+c.descriptive.toFixed(5)+' on '+c.n+' comparisons · lower is better. Timing unverified, descriptive only.'):hint('No scored sample yet.')):hint('Evaluation begins with supported deliveries.'))+
      '</details>'
  }
  // The provider may reorder reserves every refresh. Preserve the official
  // XI order and sort the remaining names without mutating shared match data.
  function rosterSide71(all,side){
    const team=all.filter(v=>v.side===side);
    const rest=team.filter(v=>v.selected71!==true);
    rest.sort((a,b)=>String(a.name).localeCompare(String(b.name),'en')||
      String(a.id).localeCompare(String(b.id),'en'));
    return team.filter(v=>v.selected71===true).concat(rest);
  }
  const books82=new Map(), waiting82=new Set();
  let prior82=null,section82='Recent',filter82='',resync86=0,bookTimer86;
  const key82=(f,p)=>String(f.id)+'/'+p.id+'/'+(f.edition83||'');
  function retry86(force){
    const f=data?.match;
    if(!f||!player69||document.hidden)return;
    const key=key82(f,{id:player69}),entry=books82.get(key);
    if(force||entry?.error||entry?.miss||entry?.limited){books82.delete(key);paint()}
  }
  window.addEventListener('online',()=>retry86(false));
  document.addEventListener('visibilitychange',()=>{if(!document.hidden&&player69)paint()});
  function readBook82(f,p){
    const key=key82(f,p),cached=books82.get(key),t=now();
    const current=cached?.end>t&&cached?.row;
    if(cached&&cached.ttl>t)return cached;
    if(!waiting82.has(key)&&!document.hidden&&f.source66==='Roanuz'&&/^[0-9a-f]{18}$/.test(p.id)){
      waiting82.add(key);
      const request=fetch('/guest/feed/'+encodeURIComponent(f.id)+'?player82='+p.id,{credentials:'omit',cache:'no-store',signal:window.AbortSignal?.timeout?.(12500)});
      request.then(async res=>{
        if(res.status===404)return {miss:true};
        if(!res.ok)throw Error();
        const packet=await res.json(),row=packet.player82,report=packet.summary84;
        const end=Math.min(packet.until82,packet.until??Infinity);
        if(packet.person82!==p.id||(packet.fixture86&&String(packet.fixture86)!==String(f.id))||!Number.isFinite(end)||end<=now())throw Error();
        if((packet.edition83||'')!==(f.edition83||'')){
          if(data?.match?.id===f.id&&data.match.edition83===f.edition83&&now()>resync86){resync86=now()+12;refresh()}
          return {miss:true};
        }
        const linked=row?.blocks?.Formats?.some(a=>Array.isArray(a?.[1])&&a[1].length>=18&&a[1][0]>0);
        if(!linked&&!report?.name)throw Error();
        return {end,row:linked?row:null,report,limited:!linked};
      }).catch(()=>({error:true})).then(entry=>{
        waiting82.delete(key);
        const active=data?.match;
        if(!active||active.id!==f.id||key82(active,p)!==key)return;
        const fails=entry.row?0:Math.min(5,1+(cached?.fails||0));
        entry.fails=fails;
        entry.ttl=Math.min(entry.end??Infinity,now()+(fails?Math.min(90,4*2**(fails-1)):120));
        books82.set(key,entry);
        if(books82.size>24)books82.delete(books82.keys().next().value);
        if(player69===p.id){
          paint();clearTimeout(bookTimer86);
          bookTimer86=setTimeout(()=>{if(!document.hidden&&player69===p.id&&data?.match?.id===f.id&&books82.get(key)===entry)paint()},Math.max(1000,(entry.ttl-now()+0.3)*1000))
        }
      });
    }
    return current?cached:null;
  }
  function report84(f,p,entry){
    const src=entry?.report,book=entry?.row,league=src?.tournament;
    const bio={...league?.bio,...src?.bio};
    const unresolved=p.side<0,opponent=f.teams[unresolved?1:1-p.side],club=f.teams[unresolved?0:p.side];
    const pill=book?'Career linked':league?.stats&&Object.keys(league.stats).length?'Tournament stats':'Match profile';
    const num=(label,value)=>'<div><small>'+escape(label)+'</small><b>'+escape(String(value))+'</b></div>';
    const group=(title,v,fields)=>{
      const tiles=fields.filter(([k])=>Number.isFinite(v?.[k])).map(([k,label])=>num(label,Number(v[k].toFixed(2)))).join('');
      return tiles?'<h4>'+escape(title)+'</h4><div class="numbers82">'+tiles+'</div>':'';
    };
    const line=({role,values:v})=>{
      if(role==='batting'&&v.runs!=null)return v.runs+' runs'+(v.balls!=null?' ('+v.balls+' balls)':'');
      if(role==='bowling'&&v.wickets!=null)return v.wickets+' wkt'+(v.runs!=null?' / '+v.runs+' runs':'');
      if(role==='fielding')return ['catches','stumpings','runouts'].filter(k=>v[k]>0).map(k=>k+' '+v[k]).join(' · ');
      return '';
    };
    const card=f.sheet69?.sheets||[],rows=[];
    for(const [i,s] of card.entries()){
      for(const k of ['bat','bowl']){
        const v=s[k]?.find(a=>a.id===p.id);
        if(v)rows.push({role:k==='bat'?'batting':'bowling',values:v,label:card.length>2?' · Innings '+(i+1):''});
      }
    }
    const same=src&&src.revision===f.scoreRevision69;
    if(same)for(const v of src.score||[]){
      if(v.role==='fielding'||!rows.some(z=>z.role===v.role))rows.push(v);
    }
    const details=[bio.country,!(p.roles74?.length||p.keeper)&&bio.role,!p.hand&&bio.bat,!p.style&&bio.bowl].filter(Boolean);
    const keyName=v=>String(v||'').toLowerCase().trim().replace(/\s+/g,' ');
    const teamRow=!unresolved&&book?.format===f.format&&book.blocks?.Teams?.find(([label])=>keyName(label)===keyName(club))?.[1];
    let teamHtml='';
    if(!unresolved){
      const totals=src?.team84;
      const record=(n,inn,runs,balls)=>'<div class="numbers82">'+num('Runs',runs)+num('Innings',inn)+num('Matches',n)+(balls!=null?num('Balls faced',balls):'')+'</div>';
      const coverage=teamRow?record(teamRow[0],teamRow[1],teamRow[3],teamRow[4])+hint('Cricsheet · covered matches before '+escape(book.before)):'';
      const latest=totals?record(totals.matches,totals.innings,totals.runs,totals.balls)+hint('Roanuz · available batting cards · '+escape(totals.first)+(totals.last===totals.first?'':' – '+escape(totals.last))):'';
      const known=Number.isFinite(src?.teamTournamentRuns)?'<div class="numbers82">'+num('Tournament runs',src.teamTournamentRuns)+'</div>'+hint(escape(f.league)+' · Roanuz team record'):'';
      teamHtml='<section class="teamRuns84"><h4>'+escape(club)+' · '+escape(f.format==='ODI'&&f.scope50==='Domestic'?'One-day':f.format||'Format unconfirmed')+' · Team record</h4>'+
        (known+latest+coverage||hint(entry?'Team batting total not reported.':'Checking team records…'))+
        ([known,coverage,latest].filter(Boolean).length>1?hint('Separate samples · totals may overlap.'):'')+'</section>';
    }
    let body='<section class="report84" aria-label="Player report"><div class="head84"><h3>Match report</h3><span>'+pill+'</span></div>'+
      (details.length?hint(escape(details.join(' · '))):'')+
      '<p><b>'+escape(club)+'</b> vs '+escape(opponent)+'</p>'+
      hint(escape([f.league,f.format,f.venue].filter(Boolean).join(' · ')))+
      (f.start?hint(when(f.start)):'')+teamHtml;
    const bat=[['runs','Runs'],['balls','Balls faced'],['strike_rate','Strike rate'],['fours','Fours'],['sixes','Sixes']];
    const bowl=[['wickets','Wickets'],['runs','Conceded'],['balls','Balls bowled'],['economy','Economy']];
    const field=[['catches','Catches'],['stumpings','Stumpings'],['runouts','Run-outs'],['runout_assists','Assists']];
    const score=rows.map(v=>group(({batting:'Batting',bowling:'Bowling',fielding:'Fielding'})[v.role]+(v.label||''),v.values,v.role==='batting'?bat:v.role==='bowling'?bowl:field)).join('');
    body+='<h4>This match</h4>'+(score||hint(unresolved?'Team awaiting confirmation.':p.out74?'Ruled out of this match.':p.sub74?'Named as a substitute.':p.selected71===false?'In the squad · Outside the starting XI.':f.status==='Upcoming'?'Match yet to begin.':p.selected71?'Confirmed XI · No individual figures supplied.':'Squad listed · Individual figures unavailable.'));
    if(f.status==='Completed'&&f.result&&!f.awaiting50)body+=hint(escape(f.result));
    if(src?.recent?.length){
      body+='<h4>Earlier appearances · same tournament</h4>'+src.recent.map(a=>'<p class="earlier84">'+
        escape('vs '+a.against)+' '+when(a.start)+hint(escape(a.score.map(line).filter(Boolean).join(' · ')||'Confirmed appearance'))+'</p>').join('');
    }
    if(league?.stats){
      const v=league.stats,base=[['matches','Matches'],['innings','Innings']];
      const totals=group('Tournament batting',v.batting,[...base,...bat,['not_outs','Not out'],['high_score','Best'],['average','Average'],['fifties','Fifties'],['hundreds','Hundreds']])+
        group('Tournament bowling',v.bowling,[...base,...bowl,['average','Average'],['strike_rate','Strike rate'],['three_wickets','3 wkts'],['four_wickets','4 wkts'],['five_wickets','5 wkts']])+
        group('Tournament fielding',v.fielding,field);
      if(totals)body+='<section class="tour84"><h3>Tournament record</h3>'+hint('Current totals · Roanuz · '+when(league.asof))+totals+'</section>';
    }
    body+='<div class="origin84">'+(book?.since?hint('First in covered records · '+escape(book.since)):'')+
      hint('Official debut · Not confirmed')+
      (src?hint('Roanuz · '+(book?'Career tab · Cricsheet':'Match & player records')):'')+'</div>';
    return body+'</section>';
  }
  function profile82(f,p){
    if(f.source66!=='Roanuz')return '';
    const entry=readBook82(f,p);
    const back='<button type="button" data-return82="1">← '+escape(prior82?.tab||'Squads')+'</button>';
    const head='<div class="identity82">'+back+'<strong>Player intelligence</strong></div>';
    const report=report84(f,p,entry);
    if(!entry?.row){
      const status=!entry?'Loading career history…':entry.limited?'Limited historical coverage · match records only.':'Career temporarily unavailable · retrying automatically.';
      return head+'<div class="status86" role="status">'+hint(status)+(entry?'<button type="button" data-retry86>Retry history</button>':'')+'</div>'+report;
    }
    const v=entry.row,blocks=v.blocks,names=['Recent','Formats','Years','Seasons','Teams','Leagues','Appearances','Venues','Opponents'].filter(name=>blocks[name]?.length);
    if(v.duels?.length)names.push('Matchups');
    if(blocks.Recent?.length)names.push('Records');
    names.push('Rankings','Match');
    const part=names.includes(section82)?section82:names[0],duel=part==='Matchups';
    const sets=duel?v.duels.map(z=>[z[1]+' · '+z[0]+' · '+z[2],z]):blocks[part]||[];
    const index=Math.max(0,sets.findIndex(([label])=>label===filter82)),[label,line]=sets[index]||[];
    const metric=(title,val)=>'<div><small>'+escape(title)+'</small><b>'+escape(String(val))+'</b></div>';
    const tile=(title,values)=>'<h3>'+escape(title)+'</h3><div class="numbers82">'+values.map(z=>metric(...z)).join('')+'</div>';
    const rate=(a,b)=>b?(a/b).toFixed(1):'—';
    const bio={...entry.report?.tournament?.bio,...entry.report?.bio};
    const identity=[bio.country,!p.roles74?.length&&bio.role,!p.hand&&bio.bat,!p.style&&bio.bowl].filter(Boolean).join(' · ');
    const fmt86=s=>s.replace(/^T20 · International/i,'T20I · International');
    const years=blocks.Years||[],recent=blocks.Recent?.find(x=>x[0]==='Last 5 matches')?.[1];
    let content='';
    if(part==='Match')content=report;
    else if(part==='Rankings'){
      content='<h3>ICC · verified snapshots</h3>'+(badges71(p,f.format,true)||hint('No verified ranking for this player.'))+
        hint('Dated records only. Missing positions are not estimated.');
    }else if(part==='Records'){
      const [best,fifties,hundreds,hauls]=v.records||[],b=v.bestBowling86;
      const highs=[[3,'Most runs'],[10,'Most wickets']].flatMap(([i,k])=>{
        const top=years.reduce((n,y)=>Math.max(n,y[1][i]),0);
        return top?[[k,top+' · '+years.filter(y=>y[1][i]===top).map(y=>y[0]).join(', ')]]:[];
      });
      content=tile('Highlights in this sample',[...(best!=null?[['Highest score',best],['50–99',fifties],['100+',hundreds]]:[]),
        ...(b?[['Best bowling',b[0]+'/'+b[1]],['5+ wickets',hauls]]:[])])+
        (b?hint('Best bowling · '+escape(b[2]+' vs '+b[3])):hint('Best bowling not recorded for this sample.'))+
        (highs.length?tile('Leading years',highs):'');
    }else if(duel){
      const [side,other,period,games,tries,balls,runs,wickets]=line;
      content='<h3>'+escape(side+' · '+other)+'</h3>'+hint(escape(period+' · '+v.format+' · '+v.circuit))+
       tile('Direct history',[['Games',games],['Attempts',tries],['Legal balls',balls],['Bat runs',runs],['Bowler wickets',wickets]])+
       hint((games<3||balls<24?'Limited direct history. ':'')+'Only comparable archived deliveries. Run-outs are excluded from bowler wickets.');
    }else{
      const [games,innings,outs,runs,balls,fours,sixes,dots,legal,cost,w,dotB,bd,catches,stumps,runouts,bowled,dnb]=line;
      const hundred=label.startsWith('Hundred')||(part!=='Formats'&&v.format==='Hundred');
      content='<h3>'+escape(fmt86(label))+'</h3>'+hint(games+' matches · '+innings+' batting innings · '+dnb+' without batting')+
       (innings?tile('Batting',[['Runs',runs],['Balls',balls],['Not out',Math.max(0,innings-outs)],['Average',rate(runs,outs)],['Strike rate',rate(runs*100,balls)],['Fours / sixes',fours+' / '+sixes],['Zero bat runs',balls?rate(dots*100,balls)+'%':'—'],['Dismissals',outs]]):'')+
       (legal||cost?tile('Bowling',[['Matches',bowled],['Wickets',w],[hundred?'Balls':'Overs',hundred?legal:Math.floor(legal/6)+'.'+legal%6],['Conceded',cost],['Average',rate(cost,w)],['Strike rate',rate(legal,w)],[hundred?'Per 5 balls':'Economy',rate(cost*(hundred?5:6),legal)],['Dots',dotB],['Boundaries',bd]]):'')+
       tile('Fielding',[['Catches',catches],['Stumpings',stumps],['Run-outs',runouts]])+
       (games<5?hint('Small sample · read with care.'):'');
      if(part==='Years'&&balls>=60){
        const ref=blocks.Recent[0][1],other=ref[4]-balls;
        if(other>=120){
          const diff=runs*100/balls-(ref[3]-runs)*100/other;
          content+=hint('Strike rate '+(diff>0?'+':'')+diff.toFixed(1)+' versus other recorded years · '+other+' comparison balls. Descriptive only.');
        }
      }
      if(part==='Recent'&&!index){
        const pos=v.positions.map(x=>'No. '+x[0]+' × '+x[1]).join(' · ');
        if(pos)content+=hint('Frequent batting positions · '+escape(pos));
        if(v.records){
          const [best,fifties,hundreds,hauls]=v.records;
          content+=tile('Recorded highlights',[...(best!=null?[['Highest score',best],['50–99',fifties],['100+',hundreds]]:[]),...(legal?[['5+ wickets',hauls]]:[])]);
        }
        if(v.dismissals.length)content+=hint(escape(v.dismissals.map(x=>x[0]+' '+x[1]).join(' · ')));
      }
    }
    const labels={Recent:'Career & form',Match:'Match & team',Appearances:'Team seasons'};
    const scope=part==='Formats'?'Covered formats':fmt86(v.format+' · '+v.circuit);
    return '<div class="profile82">'+head+(identity?hint(escape(identity)):'')+
      (recent?'<div class="form86">Last '+recent[0]+' · '+escape(v.format)+' · '+recent[3]+' runs · '+recent[10]+' wickets</div>':'')+
      '<div class="switch82" role="group" aria-label="Player record sections">'+names.map(n=>'<button type="button" data-part82="'+escape(n)+'" aria-pressed="'+(part===n)+'">'+escape(labels[n]||n)+'</button>').join('')+'</div>'+
      '<div class="record86" data-panel86="'+escape(part)+'">'+
      (part==='Match'||part==='Rankings'?'':hint(escape(scope+' · Before '+v.before)))+
      (sets.length>1?'<label>View record<select data-filter82="1">'+sets.map(([z],i)=>'<option data-label86="'+escape(z)+'" value="'+i+'" '+(index===i?'selected':'')+'>'+escape(fmt86(z))+'</option>').join('')+'</select></label>':'')+
      content+(part==='Match'||part==='Rankings'?'':hint(escape('Cricsheet · '+v.since+' to '+v.last+' · covered matches only. Super overs excluded.')))+'</div></div>';
  }
  function return82(){
    if(!prior82||!data?.match||prior82.match!==data.match.id)return;
    const old=prior82;prior82=null;tab69=old.tab;innings69=old.innings;player69='';paint();
    requestAnimationFrame(()=>{const link=board.querySelector('[data-person69="'+old.person+'"]');link?.focus({preventScroll:true});scrollTo({top:old.y,behavior:'instant'})});
  }
  window.addEventListener('popstate',()=>{if(prior82&&!history.state?.career82)return82()});
  board.addEventListener('change',e=>{
    if(!e.target.matches('[data-filter82]'))return;
    filter82=e.target.selectedOptions[0]?.dataset.label86||e.target.selectedOptions[0]?.textContent||'';paint();board.querySelector('[data-filter82]')?.focus({preventScroll:true});
  });
  let query86='';
  function filterRoster86(){
    const field=board.querySelector('[data-search86]');if(!field)return;
    const term=query86.trim().toLowerCase();
    const all=board.querySelectorAll('.roster71[data-person69]');
    let n=0;
    for(const row of all){
      const group=row.closest('section')?.querySelector('.team62')?.textContent||'';
      row.hidden=!!term&&!(row.textContent+' '+group).toLowerCase().includes(term);
      if(!row.hidden)n++;
    }
    const total=board.querySelector('[data-count86]');
    if(total)total.textContent=term?n+' of '+all.length+' players':'';
  }
  board.addEventListener('input',e=>{if(e.target.matches('[data-search86]')){query86=e.target.value;filterRoster86()}});
  function players69(f,overview=false){
    const all=people69(f),p=!overview&&all.find(x=>x.id===player69),confirmed=f.sheet69?.confirmed;
    const role=v=>{
      const symbols={keeper:'🧤 Keeper',batsman:'🏏 Batter',batter:'🏏 Batter',bowler:'◉ Bowler',all_rounder:'⇄ All-rounder'};
      return [...new Set([v.captain?'Ⓒ Captain':'',v.keeper?symbols.keeper:'',...(v.roles74||[]).map(k=>symbols[k])].filter(Boolean))].join(' · ')
    };
    const chosen=v=>v.side<0?'Team unconfirmed':confirmed&&v.selected71===true?'✓ Playing XI':v.out74?'⊘ Ruled out':v.sub74?'↔ Substitute':'Squad';
    const row=v=>'<button type="button" data-person69="'+escape(v.id)+'" class="roster71'+(confirmed&&v.selected71===true?' eleven74':'')+'"><span aria-hidden="true" class="monogram74">'+
      escape(v.name.split(/\s+/).slice(0,2).map(a=>a[0]).join(''))+'</span><span><b>'+escape(v.name)+'</b><small>'+escape([chosen(v),role(v)].filter(Boolean).join(' · '))+'</small>'+badges71(v,f.format)+'</span></button>';
    let details='';
    if(p){
      const at=p.id===f.active69?.striker?0:p.id===f.active69?.bowler?1:-1,hist=f.duel64?.windows69?.[at];
      const scope=f.history71;
      details='<section class="panel sheet69 bio71" data-player86="'+escape(p.id)+'" tabindex="-1"><small>'+(p.side<0?'':escape(f.teams[p.side])+' · ')+chosen(p)+'</small><h2>'+escape(p.name)+'</h2>'+hint(escape([role(p),p.hand?.replaceAll('_',' '),p.style?.replaceAll('_',' ')].filter(Boolean).join(' · ')))+
        (badges71(p,f.format,true)?'<details data-keep="icc86-'+escape(p.id)+'"><summary>ICC rankings · dated snapshots</summary>'+badges71(p,f.format,true)+'</details>':'')+
        profile82(f,p)+(books82.get(key82(f,p))?.row&&books82.get(key82(f,p)).ttl>now()?'':p.form71&&Object.keys(p.form71).length?
        '<h3>Recent form · '+escape(f.format)+' · '+escape(scope?.scope||'Same format')+'</h3>'+
        (scope?hint('Available matches from '+escape(scope.since)+' · before '+escape(scope.before)):'')+
        Object.values(p.form71).filter((v,i,a)=>!i||v.n!==a[i-1].n).map(v=>'<p>Last '+v.n+' · <b>'+v.runs+' runs</b> / '+v.balls+' balls'+(v.legal?' · <b>'+v.wickets+' wickets</b> / '+v.legal+' legal balls':'')+'</p>').join(''):
        hist?[['5','Last 5'],['10','Last 10'],['20','Last 20'],['year','Year to date'],['24m','Last 24 months']].map(([k,l])=>hist[k]?.n?hint(l+' · '+hist[k].n+' matches · '+(at===0?hist[k].runs+' runs':hist[k].wickets+' wickets')):'').join(''):'')+'</section>'
    }
    return details+'<section class="panel sheet69 squad71"><h2>'+(confirmed?'Playing XI & squads':'Squads')+'</h2>'+hint(confirmed?'Confirmed players first':'Playing XI not announced')+
      '<label class="search86">Find a player<input type="search" data-search86 maxlength="80" placeholder="Name, team or role"><small role="status" data-count86></small></label>'+
      '<div class="teams71">'+f.teams.map((team,i)=>{
        const group=rosterSide71(all,i);
        return '<section><h3 class="team62">'+crest(team)+escape(team)+'</h3>'+(group.map((v,j)=>(v.selected71===false&&group[j-1]?.selected71===true?'<h3>Other squad members</h3>':'')+row(v)).join('')||hint('Squad awaiting confirmation.'))+'</section>'
      }).join('')+'</div>'+(all.some(v=>v.side<0)?'<h3>Team unconfirmed</h3>'+all.filter(v=>v.side<0).map(row).join(''):'')+'</section>'
  }
  function venue69(f){
    const g=f.ground69;
    if(!f.venue&&!g)return '';
    return zone('venue',escape(f.venue||'Ground'),g&&g.until>now()?'<div class="avg69"><strong>'+g.avg+'</strong><div>Average first-innings score · previous 24 months<small>'+escape(g.format)+' · '+(g.gender==='female'?'Women':'Men')+' · '+(g.international71?'internationals':g.domestic76?'domestic':'all competitions')+' · '+g.n+' innings'+(g.n<8?' · limited sample':'')+'</small></div></div>'+
      (g.typical71?hint('Middle half · '+g.typical71.join('–')+' runs · '+g.wickets71+' wickets on average'):'')+hint(escape(g.start||g.first)+' – before '+escape(g.before||g.last)+' · covered games only'+(g.archive?' · Cricsheet':'')+(g.extra?' · Roanuz':'')):hint('No matching two-year sample available.'))
  }

  board.addEventListener('click',async e=>{
    const b=e.target.closest('button');if(!b||!data?.match)return;const k=b.dataset,f=data.match;
    if(k.retry86!==undefined){retry86(true);return}
    if(k.return82){if(history.state?.career82)history.back();else return82();return}
    if(k.part82){
      section82=k.part82;filter82="";paint();
      [...board.querySelectorAll('[data-part82]')].find(el=>el.dataset.part82===section82)?.focus({preventScroll:true});return;
    }
    if(k.view69||k.person69||k.inn69!==undefined||k.latest69){
      if(k.person69){
        if(!prior82){
          prior82={match:f.id,tab:tab69,innings:innings69,person:k.person69,y:scrollY};
          history.pushState({...history.state,career82:true},'',location.href);
        }
        tab69='Squads';player69=k.person69;filter82="";section82='Recent'
      }
      if(k.view69){
        tab69=k.view69;player69='';
        if(prior82)prior82=null;
        history.replaceState(null,'',location.pathname+'#'+tab69)
      }
      if(k.inn69!==undefined)innings69=Number(k.inn69);
      if(k.latest69||k.view69&&!['Commentary','Overs'].includes(tab69)){reading69=null;older69=[];error69='';busy69=false;over87=''}
      if(k.view69==='Graphs')loadCurve87(f);
      paint();const v=board.querySelector('[data-view69="'+tab69+'"]');v?.focus({preventScroll:true});
      if(k.person69){const bio=board.querySelector('.bio71');bio?.focus({preventScroll:true});bio?.scrollIntoView({block:'start'})}else if(k.latest69)v?.scrollIntoView({block:'nearest'});return;
    }
    if(!k.more69||busy69)return;
    if(!reading69)reading69={...f,offset69:3};
    const page=reading69;busy69=true;paint();
    try{
      const res=await fetch('/guest/feed/'+encodeURIComponent(f.id)+'?notes69='+page.offset69+'&at='+encodeURIComponent(page.scoreRevision69),{credentials:'omit',cache:'no-store'});
      if(!res.ok)throw Error();
      const packet=await res.json();if(page!==reading69)return;
      if(packet.expired69){error69='The score changed. Jump to latest to continue.';return}
      if(!Array.isArray(packet.rows69))throw Error();
      older69=older69.concat(packet.rows69);page.offset69+=3;page.older69=packet.older69&&packet.rows69.length>0
    }catch{error69='Older commentary is temporarily unavailable.'}
    finally{busy69=false;paint()}
  });

  function detail(f){
    f=personal64(f);
    const live=f.status==='Live',paused=!!f.pause||f.revised,a=projected53(f);
    const why=paused?(f.reason||'Play is interrupted or conditions changed.'):live&&delayed(f)?'Waiting for the next confirmed delivery.':f.reason||'Waiting for a checked forecast.';
    const route='<div class="route"><a href="/">'+icon('back')+' Matches</a><a href="/?archive=1">Archive</a></div>';
    const selector=replay?'<div class="selector"><strong>Historical replay</strong><div class="choices">'+
      choice('innings','1','First innings',String(innings53))+choice('innings','2','Chase',String(innings53))+
      '</div><div class="choices">'+(innings53===2?[33,57,64,67]:[18,33,57,62,64,67,90]).map(n=>choice('stage',String(n),Math.floor(n/6)+'.'+n%6+' ov',String(point))).join('')+'</div></div>':'';
    const result=replay?explain('actual'+point,'Reveal actual outcome',hint('Next delivery · '+escape(data.actual.runs)+(data.actual.runs===1?' run · ':' runs · ')+(data.actual.wicket?'wicket':'no wicket')+'. Innings finished on '+escape(data.actual.innings)+'.')+'<a href="/guest/match/'+encodeURIComponent(f.id)+'">View full scorecard</a>'):'';
    const watch=member&&!replay&&catalogue.includes(f.id.slice(1))?'<a class="cta" href="#replay">'+icon('play')+'Explore model replay</a>':'';
    const note=f.status==='Scheduled'?'Start time passed. Play and scores are unconfirmed.':f.status==='Upcoming'?f.scheduleOnly?'Calendar only · toss, teams and live scores are unavailable on this page.':xi60(f)?'Teams confirmed. Awaiting play.':'Toss and team updates will appear here.':'';
    const profile=live||replay;
    const links=[['forecast','Forecast'],['session','Checkpoints'],['matchup','Matchup'],['conditions','Conditions'],['pulse','MatchPulse'],['insight','Sixth Sense'],['score','Scorecard'],['timeline','Timeline'],['players','Players'],['stories','News']];
    const extra=facts47(f,a);
    const historical=replay?hint('Historical replay · Cricsheet · no live accuracy claim.'):a?tag('Experimental · single source'):'';
    const review=review61(f);
    const livePair=pair64(f),duel=duel64(f);
    const note64=livePair?facts64(f,a).slice(0,2).join(' · '):'';
    const glance='<button type="button" class="angle54" aria-label="Open Sixth Sense match insight" data-insight="'+escape(f.id)+'" aria-haspopup="dialog">'+CG50.spark('Sixth Sense',28)+'<span><b>Sixth Sense</b><small>'+escape(line64(f,a)||(!a&&review?review.facts[0].text:angleLine54(f,a)))+'</small><small class="credit61">'+(note64?escape(note64)+' · Why?':review?when(review.generated)+' · Why?':'Explore match context')+'</small></span>'+icon('next')+'</button>';
    const lead=profile?(duel?'':roles54(a,f))+'<div class="coverage54">'+historical+paceLine54(f,a)+'</div>'+chase48(f)+(duel?'':glance)+quick54(f,a,why)+(a?numbers47(a,why):'')+
      (duel&&!a?'':extra.matchup)+(a||f.lastOver?over47(f,a):'')+(a?ahead47(f,a):'')+result:
      glance+(note?zone('calendar','Match status',hint(note)+(f.origin==='bbl'?'<a href="https://www.cricket.com.au/matches/series/CA%3A4691" target="_blank" rel="noreferrer">Cricket Australia ↗</a>':'')):'')+watch+
      (f.status==='Completed'&&!extra.hasSheet?zone('news','Scorecard',hint('No detailed scorecard in this source.')):'')+
      (f.origin&&f.origin!=='cricsheet'?hint('Wikipedia contributors · '+(f.sourceRevision?'Page revised '+when(f.sourceRevision):'Selected calendar')):'');
    const summary=profile?sixth47(f,a,why):'';
    const tossLine=f.toss&&!f.scheduleOnly&&['Upcoming','Live'].includes(f.status)?
      '<div class="toss63" role="status"><i class="coin63" aria-hidden="true">🪙</i><span><b>Toss</b> '+escape(f.toss)+'</span>'+(xi60(f)?'<span><i class="kit63" aria-hidden="true">🏏</i> Playing XI confirmed</span>':'')+'</div>':'';
    const heading=f.dateOnly?hint(matchDate(f)):f.awaiting50?hint('Result awaiting verification. Estimates are frozen.'):f.status==='Completed'?hint('Match ended · Live predictions closed.'):f.status==='Upcoming'&&f.start?hint(stage50(f)+when(f.start)+' · <span data-start50="'+Number(f.start)+'"></span>'):'';
    const front64=duel?'<div class="front64">'+duel+'<div>'+glance+hint(a?'Model estimate · single source · '+age53(a.published):'Match situation · '+(f.locked?'Forecast requires eligible access.':'No published estimate.'))+'</div></div>':'';
    if(!replay&&f.source66==='Roanuz')return tabs87(f,a,tossLine,heading,extra,summary+extra.details);
    const body87='<nav class="jump50" aria-label="Match sections">'+links.map(([k,l])=>'<button data-jump="'+k+'">'+l+'</button>').join('')+'</nav>'+
      '<div class="columns '+(profile?'live53':'facts53')+'"><div class="stack">'+lead+teams60(f)+
      (profile&&a?'':summary+extra.details)+'</div><aside class="stack">'+
      extra.conditions+(profile&&a?summary+extra.details:'')+'</aside></div>';
    if(replay)return route+selector+scoreboard(f)+win69(f,a)+front64+tossLine+heading+panel62(f)+body87;
    return tabs87(f,a,tossLine,heading,extra,win69(f,a)+front64+tossLine+body87);
  }
  board.addEventListener('click',e=>{
    const t=e.target.closest('button');if(!t)return;
    const c=t.dataset;if(c.retry50){refresh();return}
    if(c.insight){show54(t);return}
    if(c.all54){all54=!all54;paint();board.querySelector('[data-all54]')?.focus({preventScroll:true});return}
    if(c.clock53!=null){
      clock53=!clock53;paint();
      board.querySelector('[data-clock53]')?.focus({preventScroll:true});return;
    }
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
      active=c.tab;history.replaceState(null,'','/'+location.search+'#'+(active==='Completed'?'Results':active));paint();if(motion54())board.querySelector('.tabs [aria-selected=true],.tabs [aria-pressed=true]')?.animate?.([{transform:'translateY(2px)'},{transform:'none'}],{duration:160});return;
    }
    if(c.choice==='rolling')horizon=c.key;
    if(c.choice==='at')mark=c.key;
    if(c.choice==='innings'&&innings53!==Number(c.key)){
      innings53=Number(c.key);if(![33,57,64,67].includes(point))point=33;
      ++epoch;data=null;board.innerHTML=last=hint('Loading this innings…');refresh();return
    }
    if(c.choice==='stage'&&point!==Number(c.key)){point=Number(c.key);++epoch;data=null;board.innerHTML=last=hint('Loading the selected replay…');refresh();return}
    if(c.jump){
      const dest=el('target-'+c.jump);
      if(dest){
        if(dest.tagName==='DETAILS')dest.open=true;
        const score=board.querySelector('.scoreboard');
        const inset=score&&getComputedStyle(score).position==='sticky'?score.offsetHeight+14:12;
        dest.style.scrollMarginTop=inset+'px';
        dest.focus({preventScroll:true});dest.scrollIntoView({block:'start'})
      }
      return
    }
    if(c.lang)language=language==='hi'?'en':'hi';
    paint();
  });
  window.addEventListener('hashchange',()=>{if(id)location.reload();else{active=route87();paint();scrollTo(0,0)}});
  function evidence47(x){
    const tags=(x.tags||[]).filter(t=>typeof t==='string').slice(0,3);
    const rows=(x.timeline||[]).slice(-3);
    return (tags.length?hint(escape(tags.join(' · '))):'')+
      (rows.length?'<h3>Recent changes</h3><ol>'+rows.map(r=>'<li>'+escape(r.score)+'/'+escape(r.lost)+' · '+escape(r.reason)+'</li>').join('')+'</ol>':'')+
      (x.required!=null?hint('Required rate '+decimal(x.required)+' per over'):'')
  }
  function players(f) {
    const info=[];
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
    if (!data) {dismiss54();return}
    if (now()>=data.until) {
      data=null;dismiss54();
      filters.hidden=true;
      board.innerHTML=last='<p class="empty">Match information is temporarily unavailable.</p>';
      stream?.close();stream=null;
      return;
    }
    let html;
    nav87();
    if (data.unavailable) {
      dismiss54();
      filters.hidden=true;
      html=!id&&['More','Settings','Saved'].includes(active)?browse87([]):'<h1>Match centre</h1><p>Public fixture coverage is not available yet. This page checks for updates automatically.</p>'+
        '<button data-retry50="1">Check again</button>';
    } else if (id) {
      if(tab69==='Graphs'&&data.match&&centre.graphs!==false)loadCurve87(data.match);
      document.title=(data.match?.title || 'Match unavailable')+' · Crease Global';
      html=data.match ? detail(data.match) : '<p class="empty">This match is no longer listed. <a href="/">See all matches</a></p>';
    } else {
      filters47();
      html=home47();
    }
    if (data.openData || replay)html+=rights40();
    else if (data.archiveAvailable && !id)html+='<p class="scope40"><a href="/?archive=1">Open calendar and historical archive</a></p>';
    if (last===html){countdown50();if(!id||opened54)syncInsights54();return}
    const skyLeft=board.querySelector('.skyScroll49')?.scrollLeft;
    const focused=document.activeElement;
    const to=focused.closest('section')?.querySelector('h2')?.id;
    const href=focused.getAttribute('href');
    const inside=board.contains(focused),wasDuel=focused.matches?.('.crease64 summary');
    const opened=new Set([...board.querySelectorAll('details[open][data-keep]')].map(x=>x.dataset.keep));
    const activeTab=focused.dataset?.screen, activeDetail=focused.closest('details')?.dataset.keep;
    const inFilters=filters.contains(focused);
    const sel=inFilters&&focused.tagName==='INPUT'?[focused.selectionStart,focused.selectionEnd]:null;
    const prevBio=board.querySelector('.bio71'),activeBio=prevBio&&prevBio.dataset.player86===player69;
    const anchor=activeBio&&[...prevBio.querySelectorAll('.record86 h3,.numbers82,.switch82')].find(n=>n.getBoundingClientRect().bottom>0);
    const position=anchor&&[anchor.getBoundingClientRect().top,[...prevBio.querySelectorAll('.record86 h3,.numbers82,.switch82')].indexOf(anchor)];
    const hold69=!player69&&[...board.querySelectorAll(tab69==='Commentary'?'[data-ball69]':'.roster71')].find(n=>n.getBoundingClientRect().top>=0&&n.getBoundingClientRect().top<innerHeight);
    const anchor69=hold69&&hold69.getBoundingClientRect().top;
    const priorMarks=new Map([...board.querySelectorAll('[data-insight] .spark50')].map(n=>[n.closest('[data-insight]').dataset.insight,n]));
    const weatherPos=board.querySelector('.wx62');
    const find86=focused.matches('[data-search86]'),editing86=focused.matches('[data-filter82]');
    const caret86=find86?[focused.selectionStart,focused.selectionEnd]:null;
    const tree=document.createElement('template');tree.innerHTML=html;
    const nextBio=tree.content.querySelector('.bio71');
    const samePage=activeBio&&prevBio.querySelector('.record86')?.dataset.panel86===nextBio?.querySelector('.record86')?.dataset.panel86;
    const reuse=nextBio&&activeBio&&prevBio.render86===nextBio.innerHTML;
    if(reuse)nextBio.replaceWith(prevBio);
    else if(nextBio)nextBio.render86=nextBio.innerHTML;
    const scroll87=board.querySelector('.nav69')?.scrollLeft||0;
    last=html;board.replaceChildren(tree.content);
    const strip=board.querySelector('.nav69'),chosen=strip?.querySelector('[aria-pressed=true]');
    if(chosen){strip.scrollLeft=scroll87;if(chosen.offsetLeft<scroll87||chosen.offsetLeft+chosen.offsetWidth>strip.clientWidth+scroll87)
      strip.scrollLeft=chosen.offsetLeft-strip.clientWidth/2+chosen.offsetWidth/2}
    const search=board.querySelector('[data-search86]');
    if(search){search.value=query86;filterRoster86()}
    if(samePage&&position&&nextBio&&scrollY>150){
      const fresh=(reuse?prevBio:nextBio).querySelectorAll('.record86 h3,.numbers82,.switch82')[position[1]];
      if(fresh)scrollBy(0,fresh.getBoundingClientRect().top-position[0]);
    }
    if(hold69&&scrollY>210){const el=board.querySelector(hold69.dataset.ball69?'[data-ball69="'+hold69.dataset.ball69+'"]':'.roster71[data-person69="'+hold69.dataset.person69+'"]');if(el)scrollBy(0,el.getBoundingClientRect().top-anchor69)}
    if(focused.dataset?.view69)board.querySelector('[data-view69="'+focused.dataset.view69+'"]')?.focus({preventScroll:true});
    for(const mark of board.querySelectorAll('[data-insight] .spark50')){
      const old=priorMarks.get(mark.closest('[data-insight]').dataset.insight);
      if(old){old.dataset.settled62='1';mark.replaceWith(old)}
    }
    const fresh=board.querySelector('.wx62');
    if(weatherPos&&fresh&&fresh.textContent===weatherPos.textContent&&weatherPos.dataset.sky===fresh.dataset.sky){weatherPos.dataset.settled62='1';fresh.replaceWith(weatherPos);}
    if(id){
      const panels=[...board.querySelectorAll('.panel')];
      const find=r=>panels.find(el=>r.test(el.querySelector('h2')?.textContent||''));
      const targets={session:board.querySelector('.sessions53'),matchup:board.querySelector('.focus77 .head69')||board.querySelector('.crease64')||board.querySelector('.matchup53')||board.querySelector('.duels60'),insight:board.querySelector('.angle54')||find(/Sixth Sense/),pulse:find(/MatchPulse/),forecast:find(/Next (?:ball|delivery)|Forecast|Next attempt/i),score:find(/Scorecard/),timeline:board.querySelector('[data-keep="balls"]'),players:board.querySelector('.teams60')||board.querySelector('[data-keep="sheet53"]')||board.querySelector('[data-keep="matrix53"]')||find(/Match pattern/),conditions:find(/Match weather/i),stories:find(/Team news/)};
      board.querySelectorAll('[data-jump]').forEach(b=>{const t=targets[b.dataset.jump];if(!t){b.remove();return}t.id='target-'+b.dataset.jump;t.tabIndex=-1;t.style.scrollMarginTop='12px'})
    }
    if(id&&data.match)attachPair54(board,data.match,projected53(data.match));
    if(!id||opened54)syncInsights54();
    CG50.adorn(board);CG50.observe();countdown50();
    const skyBar=board.querySelector('.skyScroll49');
    if(skyBar&&skyLeft)skyBar.scrollLeft=skyLeft;
    if(!id&&el('filterSpace')){
      el('filterSpace').replaceWith(filters);
      if(inFilters){focused.focus({preventScroll:true});if(sel)focused.setSelectionRange(...sel)}
    }
    board.querySelectorAll('details[data-keep]').forEach(x=>{x.open=opened.has(x.dataset.keep)});
    if(find86&&search){search.focus({preventScroll:true});search.setSelectionRange(...caret86)}
    else if(editing86&&board.querySelector('[data-filter82]'))board.querySelector('[data-filter82]').focus({preventScroll:true});
    else if(activeBio&&inside&&focused===prevBio)board.querySelector('.bio71')?.focus({preventScroll:true});
    else if(wasDuel&&board.querySelector('.crease64 summary'))board.querySelector('.crease64 summary').focus({preventScroll:true});
    else if (inside) {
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
    if(!data)return;
    updateAges53(board);
    for(const node of board.querySelectorAll('[data-kick69]')){
      const d=Math.max(0,Math.ceil(Number(node.dataset.kick69)-now()));
      node.textContent=d?(d>=86400?Math.floor(d/86400)+'d ':'')+Math.floor(d%86400/3600)+'h '+Math.floor(d%3600/60)+'m '+d%60+'s to start':'Start awaiting confirmation';
    }
    const label=board.querySelector('[data-start50]');if(!label||!data)return;
    const n=Number(label.dataset.start50)-now();
    label.textContent=n<=0?'Awaiting provider confirmation':Math.floor(n/3600)+'h '+Math.floor(n%3600/60)+'m to scheduled start';
    if(Math.abs(Date.now()/1000-now())>120)label.textContent+=' · Device clock differs from server'
  }
  let currentZone53=CG50.zone;
  document.addEventListener('appearance50',()=>{
    const changed=CG50.zone!==currentZone53;
    currentZone53=CG50.zone;language=CG50.settings.language;
    if(changed&&!id&&query.has('days')){
      query.delete('Upcoming');query.set('zone',bounds52(query.get('days')));go()
    }else paint()
  });
  let retryStream=0,retryFeed=0;
  function events(enabled) {
    if (!enabled || document.hidden) {
      stream?.close();stream=null;
    } else if (!stream && window.EventSource && Date.now()>=retryStream) {
      const topic=/^[1-9]\d{0,14}$/.test(id)&&data?.match?.lane52;
      const src=stream=new EventSource('/guest/events'+(topic?'?match='+id:''));
      src.onopen=()=>{if(src===stream&&data)paint()};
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
        if(data?.match?.status==='Live'||data?.sections?.Live?.count){disconnected=true;paint()}
        clearTimeout(timer);timer=setTimeout(refresh,600+Math.random()*1100);
      };
    }
  }
  function signal50(previous,next){
    if(replay||document.hidden||disconnected)return;
    if(!previous&&next?.match?.toss&&!next.match.scheduleOnly&&document.documentElement.dataset.motion!=='off'&&!board.dataset.firstToss63){
      board.dataset.firstToss63='1';
      board.querySelector('.coin63')?.classList.add('arrive63')
    }
    if(!previous)return;
    const latest87=next?.match?.periods?.at(-1),old87=previous?.match?.periods?.at(-1);
    if(alerts87&&latest87&&old87&&(latest87.runs!==old87.runs||latest87.wickets!==old87.wickets)&&!delayed(next.match))
      alertText('Score update · '+latest87.team+' '+latest87.runs+'/'+latest87.wickets);
    const flash=(selector,event)=>{
      const node=board.querySelector(selector);
      if(!node||document.documentElement.dataset.motion==='off')return;
      node.dataset.fx50=event;node.classList.add('fx50');
      setTimeout(()=>{if(node.dataset.fx50===event){node.classList.remove('fx50');delete node.dataset.fx50}},700)
    };
    if(previous.sections?.Live?.count!==next.sections?.Live?.count)flash('.tabs','status');
    const f=next.match,p=previous.match;
    if(!f||p?.id!==f.id||delayed(f))return;
    if(f.toss&&f.toss!==p.toss)flash('.toss63','status');
    if(!xi60(p)&&xi60(f)&&f.status!=='Completed'){flash('.xi62','lineup');flash('.kit63','lineup')}
    if(p.status!==f.status||p.pause!==f.pause)flash('.scoreboard','status');
    if(f.source66==='Roanuz'&&f.status==='Live'&&f.received>=p.received&&f.scoreRevision69!==p.scoreRevision69){
      const prev=p.periods?.at(-1),curr=f.periods?.at(-1);
      if(curr&&(!prev||prev.team!==curr.team||prev.runs!==curr.runs||prev.wickets!==curr.wickets||prev.overs!==curr.overs)){
        flash('.scoreboard','delivery');
        requestAnimationFrame(()=>requestAnimationFrame(()=>{
          if(!document.hidden&&data?.match?.scoreRevision69===f.scoreRevision69){
            performance.clearMarks('crease-score74');
            performance.mark('crease-score74',{detail:{received:f.timing83?.received??f.received,applied:f.timing83?.applied,
              render:Date.now()/1000,published:f.forecast?.published,revision:f.scoreRevision69,state:f.state83}})
          }
        }))
      }
    }
    if(f.source66==='Roanuz'&&f.forecast?.id&&f.forecast.id!==p.forecast?.id&&f.forecast.reference52===f.revision52)flash('.win69','probability');
    if(f.weather49?.checked> (p.weather49?.checked||0))flash('.sky49','weather');
    if(f.news50?.[0]?.published>(p.news50?.[0]?.published||0))flash('#target-stories','news');
    if(f.status!=='Live'||f.pause||f.revised||p.innings!==f.innings||f.received<=p.received)return;
    if(pair64(f)&&(f.crease64.striker!==p.crease64?.striker||f.crease64.bowler!==p.crease64?.bowler))flash('.versus64','delivery');
    if(f.forecast&&f.revision52&&f.revision52===p.revision52&&!p.forecast){
      flash('#target-forecast','probability');
      if(f.forecast.insight50)flash('.review50','review')
    }
    const e=f.event50,b=p.event50;
    if(!e||!b||e.n!==b.n+1||e.prefix!==b.id||e.id===b.id)return;
    const changes=(f.periods||[]).filter((r,i)=>p.periods?.[i]&&(r.runs!==p.periods[i].runs||r.wickets!==p.periods[i].wickets));
    for(const change of changes){
      const team=f.teams.indexOf(change.team);
      if(team>=0)flash('.scoreboard .teams .side:nth-child('+(team+1)+') .runs62:last-of-type','runs')
    }
    flash('.scoreboard',e.kind==='boundary'?(e.bat===6?'six':e.bat===4?'four':'delivery'):e.kind);
    if(f.forecast&&p.forecast&&f.forecast.id!==p.forecast.id&&f.forecast.expires>now()){
      if(prob(f.forecast.wicket)&&f.forecast.wicket!==p.forecast.wicket)flash('#target-forecast','probability');
      if(f.forecast.pulse&&JSON.stringify(f.forecast.pulse.timeline?.at(-1))!==JSON.stringify(p.forecast.pulse?.timeline?.at(-1)))flash('.sense47','pattern');
      if(f.forecast.insight50)flash('.review50','review')
    }
  }
  async function refresh(){
    if (document.hidden) return;
    if(performance.now()<retryFeed){
      clearTimeout(timer);timer=setTimeout(refresh,Math.min(2147483647,retryFeed-performance.now()+100));return
    }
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
        headers:{'Content-Type':'application/json','X-Crease-Client':'web'},body:JSON.stringify({action:'tour47',game:id.slice(1),balls:point,innings:innings53})}):await fetch('/guest/feed'+(id ? '/'+id : archiveView ? '?archive=1'+(query.size?'&'+query:'') : query.size ? '?'+query : ''),
        {cache:'no-store',signal:request.signal,credentials:'omit'});
      if (version!==epoch) return;
      if(replay && (res.status===401||res.status===403)){
        data=null;filters.hidden=true;
        board.innerHTML=last='<section class="panel gate">'+title('play','Historical replay')+
          hint(res.status===401?'Sign in to explore free replays.':'Check account access or replay availability.')+
          '<a class="cta" href="/account">My account</a><a class="back" href="/">Back to matches</a></section>';return
      }
      if(res.status===429){
        const wait=retryAfter(res);
        retryFeed=performance.now()+wait;pauseDetail54=retryFeed;
        events(false);disconnected=true;
        if(data)paint();else board.innerHTML=last='';
        alertText('Update limit reached. Retrying in '+Math.ceil(wait/1000)+' seconds.');return
      }
      if ([401,403,404,503].includes(res.status)) {
        document.dispatchEvent(new Event('scores50'));
        data=null;dismiss54();
        filters.hidden=true;
        events(false);
        for(const r of summaries54.values())r.control.abort();
        summaries54.clear();
        const message=res.status===403?'Live coverage is not published for this match. Check the calendar for available fixtures and results.':
          res.status===401?'Sign in to check your account access.':res.status===404?'This match is no longer listed.':
          'Match information is temporarily unavailable. Retrying automatically.';
        board.innerHTML=last=zone('radio','Coverage unavailable',hint(message)+
          '<div class="choices"><button data-retry50="1">Try again</button>'+(id?'<a href="/">Match centre</a>':'')+
          (member&&res.status===401?'<a href="/account">My account</a>':'')+'</div>','gate');
        alertText();
        return;
      }
      if (!res.ok) throw Error();
      const update=await res.json();
      if (version!==epoch) return;
      if(!replay&&/^w[0-9a-f]{12}$/.test(id)&&update.mode==='provider'&&['Upcoming','Live'].includes(update.match?.status)&&
         /^\d{1,15}$/.test(update.match.id)&&!update.openData){
        location.replace('/guest/match/'+update.match.id+location.hash);return
      }
      if(replay && (update.kind!=='historical'||update.point!==point||update.match?.id!==id||update.match?.innings!==innings53))throw Error();
      if(!Number.isFinite(update.now)||!Number.isFinite(update.until)||update.until<=update.now||
         id&&update.match&&String(update.match.id)!==id)throw Error();
      attempts87=0;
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
      disconnected=true;attempts87=Math.min(attempts87+1,5);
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
      const delay=dirty ? 100 : data?.openData && !disconnected ? 60000 : disconnected || !data ? Math.min(90000,5000*2**attempts87) : stream?.readyState===1 ? (id&&data?.match?.lane52?45000:15000) :
        data.match?.status==='Live' ? (next?Math.min(15000,Math.max(1000,next*1000)):5000) : 15000;
      const retry=dirty||disconnected;dirty=false;
      if(!replay||retry||retryFeed>performance.now())timer=setTimeout(refresh,Math.min(2147483647,Math.max(delay,retryFeed-performance.now())+(delay<500?0:Math.random()*1200)));
    }
  }
  document.addEventListener('visibilitychange',()=>{
    if (document.hidden) {
      events(false);
      ++epoch;
      if(replay){dismiss54();data=null;board.innerHTML=last='';}
      disconnected=true;
      paint();
    } else {paint();refresh();}
  });
  window.addEventListener('pagehide',()=>{events(false);if(replay){++epoch;data=null;board.innerHTML=last='';}});
  window.addEventListener('pageshow',e=>{if(e.persisted){disconnected=true;paint();refresh();}});
  window.addEventListener('online',refresh);
  window.addEventListener('offline',()=>{
    // Release the stream slot. A normal snapshot is available immediately on reconnect.
    events(false);retryStream=Math.max(retryStream,Date.now()+12000);
    disconnected=true;paint()
  });
  setInterval(()=>{if(!document.hidden&&data&&!replay){if(id||data.sections?.Live?.count||now()>=data.until)paint();else countdown50()}},1000);
  // Same origin, same account ACL. One read per explicit search, filter or page.
  function players54(){
    if(!member)return;
    const nav=document.querySelector('.links47');
    if(!nav)return;
    nav.insertAdjacentHTML('beforeend','<a class="players54" href="/#players">Players</a>');
    const modal=document.createElement('dialog');
    modal.className='book54';modal.setAttribute('aria-labelledby','p54head');document.body.append(modal);
    let team60='',league60='';
    let query={},seq=0,request=null,origin,focus,tab='Overview',data,search='',result='';
    const h=escape;
    const value=n=>n==null?'–':h(n);
    const lines=s=>'<div class="sub54">'+s+'</div>';
    const cell=(k,v,w='')=>'<div><small>'+h(k)+'</small><b>'+value(v)+'</b>'+(w?'<small>'+h(w)+'</small>':'')+'</div>';
    const select=(key,label,items,current,all=true)=>'<label>'+h(label)+'<select data-filter="'+key+'">'+(all?'<option value="">All</option>':'')+items.map(v=>{
      const [id,t]=Array.isArray(v)?v:[v,v];return '<option value="'+h(id)+'"'+(id===current?' selected':'')+'>'+h(t)+'</option>'
    }).join('')+'</select></label>';
    const chip=(k,label,on)=>'<button type="button" data-view="'+k+'" aria-pressed="'+(on?'true':'false')+'">'+label+'</button>';
    const stats=(s,mode)=>'<div class="cells54">'+(mode==='O'?
      cell('Wickets',s.wickets,s.bowled+' innings')+cell('Runs / 6',s.economy6,s.legal+' legal')+cell('Average',s.bowlAverage,s.cost+' conceded')+cell('Strike rate',s.bowlSR,'Best '+(s.best||'–')):
      cell('Runs',s.runs,s.innings+' innings')+cell('Strike rate',s.sr,s.balls+' faced')+cell('Average',s.average,s.notOut+' not out')+cell('High score',s.high,s.fifties+' fifties · '+s.hundreds+' tons'))+'</div>';
    function render(body){
      const el=modal.querySelector('.content54');el.innerHTML=body;el.scrollTop=0
    }
    function show(){
      if(modal.open)return;
      focus=document.activeElement;origin=location.pathname+location.search+location.hash;
      modal.innerHTML='<div class="bar54"><strong id="p54head">'+icon('bat')+' Player intelligence</strong><button data-search>Find player</button><button aria-label="Close player profile" data-close>×</button></div><div class="content54" aria-live="polite"></div>';
      modal.showModal()
    }
    function accountHint54(){
      ++seq;request?.abort();result='';search='';team60=league60='';data=null;
      render('<div class="finder54"><small>PLAYER INTELLIGENCE</small><h2>Sign in to explore player profiles</h2>'+
        lines('Compare recent form, matchups and venue records with your Crease account.')+'<a class="cta" href="/account">My account</a></div>');
    }
    document.addEventListener('crease-session-closed',()=>{if(modal.open)accountHint54()});
    function directory(){
      if(guestConfirmed54())return accountHint54();
      ++seq;request?.abort();
      render('<div class="finder54"><small>CRICKET ARCHIVE</small><h2>Find a player</h2><form><input aria-label="Player, team or league" required maxlength="54" minlength="2" placeholder="Name, alias or public ID" value="'+h(search)+'"><button>Search</button><input name="team" aria-label="Team filter" maxlength="64" placeholder="Team · optional" value="'+h(team60)+'"><input name="league" aria-label="League filter" maxlength="64" placeholder="League · optional" value="'+h(league60)+'"></form>'+lines('Search by a recorded name, team or competition. Each profile keeps the formats separate.')+'<div id="hits54">'+result+'</div></div>');
      modal.querySelector('input').focus()
    }
    async function fetch54(body,done){
      if(guestConfirmed54())return accountHint54();
      const current=++seq;request?.abort();request=new AbortController();
      try{
        const res=await fetch('/api/matches',{method:'POST',credentials:'same-origin',cache:'no-store',signal:request.signal,headers:{'Content-Type':'application/json','X-Crease-Client':'web'},body:JSON.stringify(body)});
        const v=res.ok?await res.json():{};
        if(current!==seq||!modal.open)return;
        if(res.status===429){
          render(lines('Request limit reached. Try again in '+Math.ceil(retryAfter(res)/1000)+' seconds.'));return
        }
        if(!res.ok||v.unavailable){
          render('<div class="finder54">'+lines(h(v.unavailable||(res.status===401?'Sign in to open this profile.':'Player archive access unavailable.')))+'<a class="cta" href="/account">My account</a></div>');return
        }
        done(v)
      }catch(e){if(current===seq&&e.name!=='AbortError')render(lines('Could not load the profile. Check the connection and retry.'))}
    }
    function selectPlayer(q,where='Overview'){
      show();tab=where;query={...q};data=null;
      history.replaceState(null,'',location.pathname+location.search+'#'+new URLSearchParams(query));
      render(lines('Loading historical evidence…'));
      fetch54({...query,action:'profile54'},v=>{data=v;draw()})
    }
    function rows(s){
      return '<div class="list54">'+s.map(([key,left,right])=>'<div><small>'+h(key)+'</small><b>'+value(left)+'</b><span>'+h(right)+'</span></div>').join('')+'</div>'
    }
    function draw(){
      const d=data,s=d.totals,p=d.periods,k=query.role||'B',b=k==='B',opts=d.options;
      const letters=d.name.split(/\s+/).filter((_,i,a)=>!i||i===a.length-1).map(v=>v[0]).join('');
      let ui='<section class="bio54"><div class="avatar54" aria-label="Portrait unavailable. Initials shown.">'+h(letters)+'</div><div><small>'+h(d.cohort.toUpperCase())+'</small><h2>'+h(d.name)+'</h2>'+
      lines(h([d.latest?.team,d.latest?.season,s.games+' matches',s.fromDay&&s.fromDay+' – '+s.through].filter(Boolean).join(' · ')))+'</div></section>'+
      '<div class="filters54">'+select('cohort','Format & division',Object.entries(d.cohorts).map(([k,v])=>[k,k+' ('+v+')']),d.cohort,false)+
      select('league','Competition',opts.league,query.league)+select('season','Season',opts.season,query.season)+'</div>'+
      '<div class="rail54">'+['Overview','Form','Matchups','Grounds','History'].map(v=>chip(v,v,tab===v)).join('')+'</div>'+
      '<div class="role54">'+role62('bat')+chip('B','Batting',b)+role62('bowl')+chip('O','Bowling',!b)+'<small>Before '+h(d.cutoff)+'</small></div>';
      if(tab==='Grounds'||tab==='Matchups'||query.venue||query.opposition||query.team){
        ui+='<div class="filters54">'+select('team','Team',opts.team,query.team)+select('opposition','Opposition',opts.opposition,query.opposition)+select('venue','Venue',opts.venue,query.venue)+'</div>'
      }
      if(!s.games)ui+=lines('No covered appearances match these filters.');
      else if(tab==='Overview'||tab==='Grounds'){
        ui+=stats(s,k)+'<div class="'+(motion54()?'sparkOn54':'')+'">'+quality54(d.tempo,b,null,true)+'</div>'+'<div class="twin54"><section><h3>'+icon(b?'bat':'ball')+' Recent form</h3>'+rows(['5','10','year','12m','24m'].map(i=>{const x=p[i];return [i==='year'?d.cutoff.slice(0,4):i.endsWith('m')?i:'Last '+i,b?x.runs+' runs':x.wickets+' wkts',x.games+' games · '+(b?'SR '+value(x.sr):'R/6 '+value(x.economy6))]}))+'</section><section><h3>'+icon('ball')+' '+(b?'Batting detail':'Bowling detail')+'</h3>'+
        rows(b?[['Dismissals',s.outs,s.innings+' innings'],['Boundaries',s.boundaryCount,value(s.boundary)+'% of balls'],['Runless',s.dotCount,value(s.dots)+'% of balls'],['Position',s.positions.map(x=>x[0]).slice(0,4).join(', '),'Recorded']]:
        [['Extras',s.extras,'Wides & no-balls'],['Dots',s.dotsBowled,s.legal+' legal'],['Boundaries',s.boundariesBowled,s.attempts+' attempts'],['Spell proxy',s.spells,s.longest+' balls longest']])+'</section></div>';
        if(tab==='Grounds')ui+='<h3>Match situations</h3>'+rows(Object.entries(d.phases).filter(([_,r])=>b?r.b:r.l).map(([x,r])=>[x,b?(r.r||0)+' runs':(r.w||0)+' wkts',(b?r.b:r.l)+' balls']))+lines('Length segments describe play. Only individually confirmed reports can supply pitch and light classifications.');
        const sty=d.styleEvidence;
        if(!b&&sty&&/^Q[1-9][0-9]*$/.test(sty.entity)){
          ui+=rows([['Listed style',sty.style,'Checked '+sty.seen+' · profile only']])+
            '<a href="https://www.wikidata.org/wiki/'+sty.entity+'" rel="noopener noreferrer" target="_blank">Wikidata · CC0</a>'
        }
        if(d.tables60?.length)ui+='<h3>ICC · International context · '+(d.tables60[0].gender==='female'?'Women':d.tables60[0].gender==='male'?'Men':'Category unavailable')+'</h3>'+d.tables60.map(r=>'<section class="ranking60">'+rank54(r)+'</section>').join('');
        else if(d.icc54)ui+='<h3>International rankings</h3>'+lines(rank54(d.icc54));
        else if(d.rankings?.length){
          ui+='<h3>ICC · dated records</h3>'+rows(d.rankings.map(r=>[r.category,
            r.rank==null?'Unranked':'#'+r.rank+' · '+r.rating,r.day+(r.change==null?'':' · '+(r.change>0?'+':'')+r.change)]))
        }
        if(d.standing){
          const board=d.standing,rank=board[b?'runs':'wickets'];
          ui+='<h3>Archive leaders · '+h(board.scope)+'</h3>'+
            (rank?rows([[b?'Runs':'Wickets','#'+rank[0]+' of '+rank[1],rank[2]+(b?' runs · ':' wickets · ')+rank[3]+(b?' balls':' legal')]]):lines('Below the sample floor or no eligible record.'))+
            lines('Whole cohort before '+h(board.date)+' · '+(b?'30 balls faced':'24 legal deliveries')+' minimum. Shared ranks for ties. Team and ground filters apply to personal stats only.')
        }
        if(tab==='Grounds'){
          const splits=d.conditions.filter(v=>b?v.balls:v.legal);
          if(splits.length)ui+='<h3>Conditions & innings</h3>'+rows(splits.map(v=>[v.label,
            b?v.runs+' / '+v.balls+' balls':v.wickets+' wkts · '+v.legal+' legal',
            (b?'SR '+v.sr:'Econ '+v.economy6)+' · '+v.games+' games · to '+v.through]))+
            lines('Ground bands compare prior first innings runs per six with the same division over three years. Minimum 5 ground and 30 group innings. Higher or lower means a gap of at least 0.5. The bands describe ground history only.');
          if(d.credits?.length)ui+=lines('Scheduled local start · day before 17:00, evening to 18:59, night from 19:00. Actual light unknown. Adapted from Wikipedia contributors · CC BY-SA 4.0.')+
            '<p>'+d.credits.map((url,i)=>'<a target="_blank" rel="noopener noreferrer" href="'+h(url)+'">Schedule '+(i+1)+'</a>').join(' · ')+'</p>'
        }
        ui+=lines('Recorded fielding credits · '+s.catches+' catches · '+s.stumpings+' stumpings · '+s.runOutCredits+' run-out involvements. No verified handedness or portrait.')+
           lines(d.cohort.endsWith('International')?(d.rankings?.length?'Last eligible ranking at the shown date.':'International ranking unavailable.'):'Franchise and domestic records are separate from international rankings.')
      }else if(tab==='Form'){
        const series=d.recent.slice(0,10).reverse(),vals=series.map(g=>g.innings.reduce((t,x)=>t+(b?x.r||0:x.w||0),0)),max=Math.max(...vals,1);
        ui+='<h3>Recent '+(b?'runs':'wickets')+' by appearance</h3><div class="bars54">'+series.map((g,i)=>'<div title="'+h(g.day+' · '+g.opponent)+'"><b>'+vals[i]+'</b><svg viewBox="0 0 28 60" preserveAspectRatio="none"><rect x="1" y="'+(59-57*vals[i]/max)+'" width="26" height="'+(57*vals[i]/max+1)+'" rx="2"/></svg><small>'+h(g.day.slice(5))+'</small></div>').join('')+'</div>'+
        rows(['3','5','10','20','3i','5i','10i','20i','12m','24m','season','year','prior'].map(i=>{let x=p[i];return [({season:'Latest season',year:'Calendar year',prior:'Before 24m'})[i]|| (i.endsWith('m')?i:'Last '+i.replace('i',' inn')),b?x.runs+' · SR '+value(x.sr):x.wickets+' · R/6 '+value(x.economy6),(b?x.innings:x.bowled)+' innings / '+(b?x.balls:x.legal)+' balls']}))
      }else if(tab==='Matchups'){
        const pair=d.pairs[0];
        if(d.cross54?.weight===0){
          const x=d.cross54;
          ui+='<h3>Across competitions · '+escape(x.format)+'</h3>'+badge54(x)+pairStat54(x.overall)+
            rows([['Domestic',x.domestic],['International',x.international],['12 months',x.year12],['24 months',x.year24],['Earlier',x.older]].map(([k,s])=>[k,s.attempts+' attempts',s.attempts?s.runs+' off '+s.balls+' · '+s.dismissals+' credited outs':'No meetings']))+
            pairTable54(x)+lines('Same gender &amp; format, before '+h(x.before)+'. Edge uses '+h(x.scope)+' only. League and team filters apply to the details below.')
        }
        ui+='<div class="filters54 duel54">'+select('other',b?'Facing':'Bowling to',d.opponents.map(([p,n,t])=>[p,n+' · '+t]),query.other)+select('phase','Segment',Object.keys(d.phases).filter(a=>/^(opening|middle|closing|red|unspecified)/.test(a)),query.phase)+'</div>';
        if(!pair)ui+=lines('No direct meetings under these conditions. No style substitution.');
        else if(query.other){
          ui+='<h3>Against '+h(pair.name)+'</h3>'+lines(h(pair.first+' – '+pair.last+' · '+pair.attempts+' attempts · '+pair.legal+' legal'))+'<div class="cells54">'+cell('Runs',pair.runs,pair.balls+' faced')+cell('Dismissals',pair.dismissals,'Bowler credited')+cell('Dots',pair.dots,value(pair.dotRate)+'% legal')+cell('Boundaries',pair.boundaries,pair.allExtras+' extras')+'</div>'+
            rows(Object.entries(d.grounds).map(([name,v])=>[name,v.runs+' runs',v.legal+' legal · '+v.dismissals+' wkts']))+lines('Direct observations only. '+(pair.legal<24?'Small sample. ':'')+'Comparable styles require verified hand and bowling records.')
          if(d.pairConditions?.length)ui+='<h3>Same pair · conditions</h3>'+
            rows(d.pairConditions.map(v=>[v.label,v.runs+' runs · '+v.outs+' outs',v.legal+' legal · '+v.games+' games · to '+v.last]))+
            lines('Observed meetings only. Ground labels use earlier scoring history. Local time is scheduled. Overlapping groups cannot be added.');
        }else ui+=lines('Most frequent direct meetings · select a player for the venue split.')+d.pairs.map(x=>'<button class="hit54" data-pair="'+x.player+'"><b>'+h(x.name)+'</b><small>'+x.runs+' runs / '+x.balls+' faced · '+x.dismissals+' outs</small></button>').join('')
      }else{
        ui+='<h3>Covered appearances</h3>'+d.recent.map(r=>'<div class="game54"><b>'+h(r.team+' v '+r.opponent)+'</b><small>'+h(r.day+' · '+r.league+' · '+r.venue)+'</small><span>'+h(r.innings.map(x=>'Inns '+x.number+' · '+(x.pos?'No. '+x.pos+' · '+(x.r||0)+(x.out?'':'*')+' ('+(x.b||0)+')':'DNB')+(x.at?' · '+(x.w||0)+'/'+(x.c||0)+' from '+(x.l||0)+' legal':'')).join(' / ')||'No recorded involvement')+'</span></div>').join('')+
          '<div class="role54">'+(d.page?chip('prev','Previous',false):'')+(s.games>(d.page+1)*10?chip('next','Next 10',false):'')+'</div>'
      }
      ui+=lines('History · Covered appearances only. '+(d.fresh?'Updated ':'Stale snapshot · ')+h(d.refreshed)+'. <a href="https://cricsheet.org/licensing/" rel="noopener noreferrer" target="_blank">Cricsheet · ODC-By 1.0</a>');
      render(ui)
    }
    function search60(page=0){
      fetch54({action:'find54',search,team:team60,league:league60,page},d=>{
        const nav=(n,txt)=>'<button type="button" data-list60="'+n+'">'+txt+'</button>';
        result=d.results.map(([k,n,day,team])=>'<button class="hit54" data-player="'+h(k)+'"><b>'+h(n)+'</b><small>'+h(team+' · '+day)+'</small></button>').join('')||lines(d.more?'No joint match on this page.':'No verified match in this archive.');
        result+='<div class="role54">'+(page?nav(page-1,'Previous'):'')+(d.more?nav(page+1,'Next matches'):'')+'</div>';
        modal.querySelector('#hits54').innerHTML=result;
        modal.querySelector('.content54').scrollTop=0
      })
    }
    modal.addEventListener('submit',e=>{
      e.preventDefault();search=modal.querySelector('input').value.trim();if(search.length<2)return;
      team60=e.target.elements.team.value.trim();league60=e.target.elements.league.value.trim();
      search60()
    });
    modal.addEventListener('change',e=>{
      const filter=e.target.dataset.filter;if(!filter)return;
      let q=filter==='cohort'?{player:query.player,before:query.before||'',role:query.role||'B'}:{...query};
      q[filter]=e.target.value;delete q.page;if(filter==='league')delete q.season;
      selectPlayer(q,tab)
    });
    modal.addEventListener('click',e=>{
      const btn=e.target.closest('button');if(!btn)return;
      const a=btn.dataset,key=a.view;
      if('close' in a){modal.close();return}
      if('search' in a){++seq;request?.abort();directory();return}
      if(a.list60!=null)return search60(Number(a.list60));
      if(a.player)return selectPlayer({player:a.player});
      if(a.pair)return selectPlayer({...query,other:a.pair},'Matchups');
      if(!key||!data)return;
      if(['B','O'].includes(key))return selectPlayer({...query,role:key,other:''},tab);
      if(key==='next'||key==='prev')return selectPlayer({...query,page:data.page+(key==='next'?1:-1)},tab);
      if(query.page){delete query.page;return selectPlayer(query,key)}
      tab=key;draw();modal.querySelector('[data-view="'+key+'"]')?.focus({preventScroll:true})
    });
    modal.addEventListener('close',()=>{++seq;request?.abort();data=null;modal.replaceChildren();history.replaceState(null,'',origin.includes('#player')?'/':origin);focus?.focus?.({preventScroll:true})});
    document.addEventListener('click',e=>{
      const a=e.target.closest('a.players54,a.link54');if(!a||e.metaKey||e.ctrlKey||e.shiftKey)return;
      e.preventDefault();show();
      if(a.classList.contains('players54'))directory();
      else {const target=Object.fromEntries(new URLSearchParams(a.hash.slice(1)));selectPlayer(target,target.other?'Matchups':'Overview')}
    });
    function playerLocation(){
      if(/^#player=[a-f0-9]{18}(?:&|$)/.test(location.hash)){
        const q=Object.fromEntries(new URLSearchParams(location.hash.slice(1)));if(q.page)q.page=Number(q.page);
        selectPlayer(q,q.other?'Matchups':'Overview')
      }else if(location.hash==='#players'){show();directory()}
      else if(modal.open){origin=location.pathname+location.search+location.hash;modal.close()}
    }
    if(!id)window.addEventListener('hashchange',playerLocation);
    playerLocation();
  }
  let attempts87=0;
  setup87();
  players54();


  refresh();
})();
