(() => {
  'use strict';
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
    escape((short ? clock : date).format(stamp*1000))+'</time>' : 'Time to be confirmed';
  const stages = {Live:'Live matches',Upcoming:'Upcoming matches',Completed:'Recent results'};
  const empty = {Live:'No live matches right now.',Upcoming:'No upcoming fixtures to show.',Completed:'No recent results yet.'};
  const query = new URLSearchParams(location.search);
  const archiveView=query.get('archive')==='1';
  for (const k of [...query.keys()]) if (!Object.hasOwn(stages,k) && !['team','format'].includes(k)) query.delete(k);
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
    const label = f.status==='Scheduled' ? 'Start time passed' : f.status==='Completed' ? 'Final' : f.pause || (delayed(f) ? 'Feed delayed' : f.status);
    return '<span class="tag '+(f.pause || delayed(f) ? 'hold' : f.status)+'">'+escape(label)+'</span>';
  }
  function media(f) {
    return join(f.format, f.gender==='female' ? 'Women' : f.gender==='male' ? 'Men' : '', f.league);
  }
  function score(f) {
    const rows = f.periods || [];
    if (!f.teams?.length) return '<strong>'+escape(f.title)+'</strong>';
    return f.teams.map(name=>{
      const scores=rows.filter(v=>v.team===name);
      return '<div class="side"><strong>'+escape(name||'To be confirmed')+'</strong><div>'+
        scores.map(v=>'<b>'+escape(v.runs)+'/'+escape(v.wickets)+(v.declared?'d':'')+'</b> <span>'+(f.format==='Hundred'?escape(v.balls)+' balls':escape(v.overs)+' ov')+'</span>').join(' &amp; ')+
        '</div></div>';
    }).join('');
  }
  function card(f) {
    return '<a class="fixture" href="/guest/match/'+encodeURIComponent(f.id)+'">'+
      '<div class="pair">'+pill(f)+'<small>'+media(f)+'</small></div>'+
      '<div class="teams">'+score(f)+'</div><div class="bottom">'+
      (f.result ? '<b>'+escape(f.result)+'</b>'+(f.dateOnly?' · '+matchDate(f):'') : matchDate(f))+
      '<div>'+escape(f.venue)+'<span aria-hidden="true"> ↗</span></div></div></a>';
  }
  function setupFilters(formats) {
    if (filters.hidden) {
      filters.hidden=false;
      filters.innerHTML='<div class="intro"><h1>Match centre</h1><p>Times shown in your time zone · Dates without times are local to the ground</p></div>'+
        '<div class="fields"><label>Team<input type="search" id="team" maxlength="80" placeholder="Search teams" autocomplete="off"></label>'+
        '<label>Format<select id="format"></select></label><button id="clear">Reset</button></div>';
      el('team').value=query.get('team')||'';
      el('team').oninput=()=>{ clearTimeout(filterTimer); filterTimer=setTimeout(updateFilters,300); };
      el('format').onchange=updateFilters;
      el('clear').onclick=()=>{el('team').value='';el('format').value='';updateFilters();};
    }
    const options=[...new Set([...formats,query.get('format')].filter(Boolean))];
    if (el('format').dataset.options!==JSON.stringify(options)) {
      el('format').dataset.options=JSON.stringify(options);
      el('format').innerHTML='<option value="">All formats</option>'+options.map(t=>'<option>'+escape(t)+'</option>').join('');
      el('format').value=query.get('format')||'';
    }
  }
  function updateFilters() {
    clearTimeout(filterTimer);
    for (const k of Object.keys(stages)) query.delete(k);
    for (const k of ['team','format']) {
      const v=el(k).value.trim();
      if (v) query.set(k,v); else query.delete(k);
    }
    go();
  }
  function go(){
    history.replaceState(null,'','/'+(archiveView ? '?archive=1'+(query.size?'&'+query:'') : query.size ? '?'+query : ''));
    ++epoch;
    refresh();
  }
  board.onclick=e=>{
    const button=e.target.closest('[data-step]');
    if (!button) return;
    query.set(button.dataset.group,button.dataset.step);
    go();
    el(button.dataset.group)?.focus();
  };
  function section(name,s) {
    const move=(label,n)=>'<button data-group="'+name+'" data-step="'+n+'" aria-label="'+label+' '+stages[name].toLowerCase()+'">'+label+'</button>';
    const pages=s.pages>1 ? '<div class="pages">'+(s.page>1 ? move('Previous',s.page-1) : '')+
      '<span>'+s.page+' / '+s.pages+'</span>'+(s.page<s.pages ? move('Next',s.page+1) : '')+'</div>' : '';
    if(data.openData && name==='Live'){
      const sources=Object.entries(data.openSources||{});
      const windowCards=data.scheduled?.length?'<section><h2>Scheduled now</h2><p>Play unconfirmed · Scheduled times only</p><div class="grid">'+data.scheduled.map(card).join('')+'</div></section>':'';
      return windowCards+'<div class="scope40"><strong>Live scores unavailable</strong> · Open calendar and archive only. '+
        (sources.length?sources.map(([k,v])=>escape(k==='bbl'?'BBL':'India tour')+' checked '+when(v.checked)).join(' · '):'Selected schedule reviewed on 24 Dec 2026. Automatic refresh unconfirmed.')+
        (sources.length===1?' · Other dates are from the original calendar.':'')+'</div>';
    }
    if(data.openData && name==='Completed' && data.archiveHeld)return '<p class="empty">The results archive is temporarily unavailable.</p>';
    const recent=data.openData&&name==='Completed'&&data.reported?.length?
      '<section><div class="heading"><h2>Reported results</h2></div><p>Selected series · Wikipedia contributors · Check the match report for corrections.</p><div class="grid">'+data.reported.map(card).join('')+'</div></section>':'';
    const message=(query.has('format') || query.has('team')) ? 'No matches fit these filters.' : empty[name];
    return recent+'<section><div class="heading"><h2 tabindex="-1" id="'+name+'">'+(data.openData&&name==='Completed'?'Results archive':stages[name])+' <small>'+s.count+'</small></h2>'+pages+'</div>'+
      (s.count ? '<div class="grid">'+s.items.map(card).join('')+'</div>' : '<p class="empty">'+message+'</p>')+'</section>';
  }
  function meter(label,p) {
    return '<div class="meter"><span>'+escape(label)+'</span><progress aria-label="'+escape(label)+
      '" value="'+p+'" max="1"></progress><b>'+pct(p)+'</b></div>';
  }
  const value=(number,label)=>'<div class="number"><b>'+decimal(number)+'</b> '+escape(label)+'</div>';
  const range=x=>(x.low!=null ? '<p>Model range <strong>'+escape(x.low)+'–'+escape(x.high)+' runs</strong></p>' : '')+
    (x.caution ? '<p>Higher uncertainty for this estimate.</p>' : '');
  let screen38='pulse';
  function compact38(f,a,reason) {
    const x=a?.pulse, available=x && x.id===a.id, result=a?.win;
    const forecast=result?.chaser ? escape(result.chaser)+' · Chase chance <strong>'+pct(result.reach)+'</strong>'
      : result ? escape(result.team1)+' · Regulation win <strong>'+pct(result.win1)+'</strong>' : 'Result estimate pending';
    const reasons=available?x.facts.slice(0,2).map(t=>'<span>'+escape(t)+'</span>').join(''):'';
    const split=result && !result.chaser ? '<p>'+join(result.team1+' win '+decimal(100*result.win1)+'%',result.team2+' win '+decimal(100*result.win2)+'%','Regulation tie '+decimal(100*result.tie)+'%')+'</p>' :
      result ? '<p>Target in regulation only. Separate defense and tie estimates unavailable.</p>':'';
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
    return '<section class="pulse38"><div class="pair"><h2>Crease MatchPulse</h2><span>Match ka rukh</span></div>'+
       '<div class="pulsegrid"><div><small>ABHI</small><h3>'+ (a?.wicket!=null?'Agli ball · wicket '+pct(a.wicket):available?join(x.side,x.label):a?'Data kam':'Update pending')+'</h3></div>'+
       '<div><small>AAGE</small><h3>'+(a?.window?.balls===30?'Agli 30 legal balls · '+decimal(a.window.runs)+' runs':forecast)+'</h3></div>'+
       '<div><small>KYUN</small><div class="why38">'+(reasons||escape(a?'Evidence pending':reason))+'</div></div></div>'+
       (a?'<details data-keep="pulse"><summary>Details · scenarios &amp; evidence</summary>'+split+
       '<p>Assumes normal completion without a target change. Early chase, final-over chase, defence and tie splits are under evaluation.</p>'+evidence+'</details>':'')+'</section>';
  }
  function tabs38(f) {
    const a=(!disconnected && !delayed(f) && f.forecast && now()<f.forecast.expires)?f.forecast:null;
    const why=disconnected||delayed(f)?'Feed delayed · last known score':f.reason||'Waiting for the next checked forecast.';
    const roles=a?.pulse?.roles;
    const tab=(key,name)=>'<button type="button" data-screen="'+key+'" aria-pressed="'+(key===screen38)+'">'+name+'</button>';
    return '<div class="tabs38" role="group" aria-label="Forecast views">'+tab('pulse','MatchPulse')+tab('live','Live Prediction')+'</div>'+
      (a?'<p class="meta">'+(a.pulse?.mode==='historical replay'?'Historical replay · ':'Feed timing · ')+
        'Forecast '+escape(a.id?.slice(0,12)||'pending')+' · '+a.legal+' legal balls · '+join(roles?.striker||'Striker pending',roles?.non_striker||'Partner pending',roles?.bowler||'Bowler pending')+'</p>':'')+
      (screen38==='live'?predictions(f):compact38(f,a,why));
  }
  board.addEventListener('click',e=>{
    const target=e.target.closest('button[data-screen]');
    if(!target)return;
    screen38=target.dataset.screen;paint();
    board.querySelector('[aria-pressed="true"]')?.focus({preventScroll:true});
  });
  function predictions(f) {
    const forecast=f.forecast, cards=[];
    const expired=forecast && now()>=forecast.expires;
    const a=!disconnected && !expired && !delayed(f) && forecast;
    const reason=disconnected ? 'Checking the latest score.' : expired ? 'Waiting for the next confirmed delivery.' :
      f.reason || 'Feed delayed. Forecasts will return with a fresh delivery.';
    const held=k=>'<p class="waiting">'+escape(a?.reasons?.[k]||reason)+'</p>';
    const add=(name,css,body)=>cards.push('<article class="box '+css+'"><h3>'+name+'</h3>'+body+'</article>');
    const balls=a?.remaining ?? f.equation?.remaining;
    const shorter=balls>0 && balls<30;
    const b=a?.over, w=a?.window, inn=a?.inningsTotal, win=a?.win;
    const run=a?.runs ? Object.keys(a.runs).map(t=>meter(t==='other' ? 'Other' : t+' '+(t==='1' ? 'run' : 'runs'),a.runs[t])).join('') : held('ball');
    add('Next ball','next',a ? '<p>Delivery attempt '+a.attempt+' · Innings '+a.innings+'</p>'+run+
      (a.wicket==null ? held('wicket') : '<div class="wicket">Wicket chance <b>'+pct(a.wicket)+'</b></div>')+
      '<p>Team runs include runs off the bat and extras. A wicket can fall on a scoring ball.</p>' : held('ball'));
    add(f.format==='Hundred'?'Current set':'Current over','over',b ?
      value(b.runs,'runs remaining')+'<p>'+b.banked+' already scored · '+b.balls+' legal '+(b.balls===1?'ball':'balls')+' left</p>'+
      '<p>Predicted total <strong>'+decimal(b.total)+' runs</strong></p>'+range(b).replace('Model range','Remaining range') : held('over'));
    if (['T20','ODI'].includes(f.format)) for (const key of ['next','2','3']) {
      const z=a?.windows?.[key];
      add(key==='next'?'Next full over':'Rolling '+key+' overs','window',z?value(z.runs,'expected added runs')+
        '<p>'+z.balls+' legal balls or earlier finish'+(z.score!=null?' · Projected '+decimal(z.score):' · after this over')+'</p>'+range(z):held(key));
    }
    add(shorter ? 'Final '+balls+' legal '+(balls===1?'ball':'balls') : f.format==='Hundred'?'Next 30 legal balls':'Next five overs','window',w ?
      value(w.runs,'more runs')+'<p>Up to '+w.balls+' legal '+(w.balls===1?'ball':'balls')+', including extras.'+
      (shorter?' This covers the rest of the innings.':a.windows?.['5']?' Projected '+decimal(a.windows['5'].score)+' runs.':'')+'</p>'+range(w) : held('window'));
    if (a?.windows) {
      if(Object.keys(a.marks||{}).length)add('Innings checkpoints','window',Object.entries(a.marks).map(([k,z])=>'<p>After '+escape(k)+' overs · '+(z.kind==='held'?'No reliable estimate at this ball':(z.kind==='actual'?'Actual ':'Estimated ')+decimal(z.value)+' runs')+'</p>').join(''));
      add('2+ wickets · 12 / 18 / 30 legal balls','window','<p>No reliable estimate at this stage.</p>');
      add('Longer windows','window','<details data-keep="windows"><summary>Next 6 / 10 / 12 / 15 overs</summary>'+
        ['6','10','12','15'].map(k=>{const z=a.windows[k];return '<p><b>'+k+' overs</b></p>'+(z?value(z.runs,'expected added runs')+range(z):
          a.remaining<Number(k)*6?'<p>Fewer legal balls remain.</p>':held(k))}).join('')+'</details>');
    }
    add('Final innings score','innings',inn ?
      value(inn.runs,'runs')+range(inn)+(f.equation?.target ? '<p>The innings ends when the target is reached.</p>':'') : held('innings'));
    add('Win probability','win',win ? win.chaser ?
      meter(win.chaser,win.reach)+'<p>Chance of reaching the target in regulation. No separate tie or no-result estimate.</p>' :
      meter(win.team1,win.win1)+meter(win.team2,win.win2)+meter('Tie',win.tie)+'<p>Regulation play only. No-result matches excluded.</p>' : held('win'));
    return '<section><div class="heading"><h2>Live forecasts</h2></div>'+
      (a ? '<p class="meta">Generated '+when(a.generated,true)+' · Published '+when(a.published,true)+
        ' · Based on the latest received score. On-field timing is unverified.</p>' : '')+
      '<div class="predictions">'+cards.join('')+'</div></section>';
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
  function detail(f) {
    const eq=f.equation||{}, live=f.status==='Live', lastBall=f.deliveries?.at(-1);
    const deliveries=f.deliveries?.map(v=>'<li class="'+(v.wicket?'out':v.boundary?'boundary':'')+
      '" title="'+escape(v.bowler+' to '+v.batter+' · '+v.result)+'"><small>'+escape(v.slot)+'</small>'+
      '<b>'+escape((v.wicket?'W':'')+(v.wide?'Wd':v.noball?'Nb':'')+(v.runs||(!v.wicket?'0':'')))+'</b></li>').join('')||'';
    const latest=lastBall ? '<section class="recent"><h2>Recent deliveries</h2><ol>'+deliveries+
      '</ol><p>Last ball · '+escape(lastBall.bowler)+' to '+escape(lastBall.batter)+' · '+escape(lastBall.result)+'</p></section>' : '';
    const extra=eq.target ? join((f.revised?'Revised target ':'Target ')+eq.target,
      eq.required==null?'':eq.required+' needed'+(eq.remaining==null?'':' from '+eq.remaining+' balls')) :
      f.revised?'Revised playing conditions':eq.lead!=null ? Math.abs(eq.lead)+(eq.lead<0?' behind':' ahead') : '';
    return '<a class="back" href="/">← All matches</a><section class="scoreboard">'+
      '<div class="pair">'+pill(f)+'<span>'+media(f)+'</span></div><h1>'+escape(f.title)+'</h1>'+
      '<div>'+escape(f.venue)+' · '+matchDate(f)+'</div>'+
      (f.periods?.length?'<div class="teams">'+score(f)+'</div>':'')+
      (f.innings && live ? '<p>Innings '+escape(f.innings)+(extra?' · '+extra:'')+'</p>':'')+
      (f.toss?'<p>Toss · '+escape(f.toss)+'</p>':'')+(f.result ? '<p>'+escape(f.result)+'</p>' : '')+
      (f.origin?'<div class="fresh">'+(f.origin==='cricsheet'?'Cricsheet · Completed match · Regulation scorecard':f.sourceRevision?'Wikipedia contributors · '+(f.scheduleOnly?'Schedule':'Reported result')+' · Page revised '+when(f.sourceRevision)+' · Checked '+when(f.received):'Selected fixture · Check the schedule before play')+'</div>':
      '<div class="fresh">'+(delayed(f)?'<strong>Feed delayed · Last known score</strong> · ':'')+
      (f.stamp ? 'Delivery record updated '+when(f.stamp,true)+' · ':'')+'Snapshot received '+when(f.received,!delayed(f) && live)+'</div>')+'</section>'+
      (f.ground?'<section class="recent"><h2>Ground history</h2><p>Median first innings · <strong>'+escape(f.ground.median)+' runs</strong> across '+escape(f.ground.n)+' completed men’s T20 first innings through '+escape(f.ground.latest)+'. Historical context only. Today’s surface is unconfirmed.</p></section>':'')+
      (f.status==='Scheduled'?'<p class="empty">Scheduled start has passed. Play and score are unconfirmed. '+(f.origin==='bbl'?'<a href="https://www.cricket.com.au/matches/series/CA%3A4691" rel="noreferrer" target="_blank">Check Cricket Australia</a>':'')+'</p>':'')+
      (f.status==='Upcoming'?'<p class="empty">'+(f.scheduleOnly?'Schedule only. Live delivery coverage is unconfirmed.':
        'Forecasts can begin after the first confirmed delivery if coverage is available.')+'</p>':'')+
      (live && ['T20','ODI'].includes(f.format)?tabs38(f)+latest:latest+(live ? predictions(f) : ''))+players(f);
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
      setupFilters(data.formats);
      html=Object.entries(data.sections).map(([k,s])=>section(k,s)).join('');
    }
    if (data.openData)html+=rights40();
    else if (data.archiveAvailable && !id)html+='<p class="scope40"><a href="/?archive=1">Open calendar and historical archive</a></p>';
    if (last===html) return;
    const focused=document.activeElement;
    const to=focused.closest('section')?.querySelector('h2')?.id;
    const href=focused.getAttribute('href');
    const inside=board.contains(focused);
    const opened=new Set([...board.querySelectorAll('details[open][data-keep]')].map(x=>x.dataset.keep));
    const activeTab=focused.dataset?.screen, activeDetail=focused.closest('details')?.dataset.keep;
    board.innerHTML=last=html;
    board.querySelectorAll('details[data-keep]').forEach(x=>{x.open=opened.has(x.dataset.keep)});
    if (inside) {
      const link=href && [...board.querySelectorAll('a')].find(a=>a.getAttribute('href')===href);
      const same=[...board.querySelectorAll('button[data-screen]')].find(n=>n.dataset.screen===activeTab) ||
        [...board.querySelectorAll('details[data-keep]')].find(n=>n.dataset.keep===activeDetail)?.querySelector('summary');
      (same||link||el(to)||el('matches'))?.focus({preventScroll:true});
    }
  }
  let retryStream=0;
  function events(enabled) {
    if (!enabled || document.hidden) {
      stream?.close();stream=null;
    } else if (!stream && window.EventSource && Date.now()>=retryStream) {
      stream=new EventSource('/guest/events');
      stream.onmessage=()=>{
        // Invalidate the displayed target immediately while checking which innings changed.
        if (data?.match?.forecast) {disconnected=true;paint();}
        ++epoch;
        clearTimeout(timer);
        timer=setTimeout(refresh,150+Math.random()*1750);
      };
      stream.onerror=()=>{
        stream?.close();stream=null;retryStream=Date.now()+120000+Math.random()*120000;
      };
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
      const res=await fetch('/guest/feed'+(id ? '/'+id : archiveView ? '?archive=1'+(query.size?'&'+query:'') : query.size ? '?'+query : ''),
        {cache:'no-store',signal:request.signal,credentials:'omit'});
      if (version!==epoch) return;
      if (res.status===404 || res.status===403 || res.status===503) {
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
      data=update;
      // Count network transit against the validity window, independent of the visitor's wall clock.
      syncAt=sent;
      disconnected=false;
      alertText();
      events(data.stream && !data.unavailable && !data.openData);
      paint();
    } catch {
      disconnected=true;
      alertText(data ? 'Connection lost. Showing the last received update while we reconnect.' :
        'Scores are unavailable right now. Retrying automatically.');
      if (!data) board.innerHTML=last='<a href="/">Return to the match centre</a>';
      else paint();
    } finally {
      clearTimeout(deadline);
      board.removeAttribute('aria-busy');
      request=null;
      // Poll with the live collection schedule and keep local expiration independent.
      const next=data?.match?.refreshAfter;
      const delay=dirty ? 100 : data?.openData && !disconnected ? 60000 : disconnected || !data ? 15000 : stream?.readyState===1 ? 15000 :
        data.match?.status==='Live' ? (next?Math.min(15000,Math.max(1000,next*1000)):5000) : 15000;
      dirty=false;
      timer=setTimeout(refresh,delay+(delay<500?0:Math.random()*1200));
    }
  }
  document.addEventListener('visibilitychange',()=>{
    if (document.hidden) {
      events(false);
      ++epoch;
      disconnected=true;
      paint();
    } else {paint();refresh();}
  });
  window.addEventListener('pageshow',e=>{if(e.persisted){disconnected=true;paint();refresh();}});
  window.addEventListener('online',refresh);
  setInterval(()=>{if(!document.hidden && data)paint();},1000);
  refresh();
})();
