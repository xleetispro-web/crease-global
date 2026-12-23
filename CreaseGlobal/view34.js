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
  function pill(f) {
    const label = f.status==='Completed' ? 'Final' : f.pause || (delayed(f) ? 'Feed delayed' : f.status);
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
        scores.map(v=>'<b>'+escape(v.runs)+'/'+escape(v.wickets)+'</b> <span>'+escape(v.overs)+' ov</span>').join(' &amp; ')+
        '</div></div>';
    }).join('');
  }
  function card(f) {
    return '<a class="fixture" href="/guest/match/'+encodeURIComponent(f.id)+'">'+
      '<div class="pair">'+pill(f)+'<small>'+media(f)+'</small></div>'+
      '<div class="teams">'+score(f)+'</div><div class="bottom">'+
      (f.result ? '<b>'+escape(f.result)+'</b>' : when(f.start))+
      '<div>'+escape(f.venue)+'<span aria-hidden="true"> ↗</span></div></div></a>';
  }
  function setupFilters(formats) {
    if (filters.hidden) {
      filters.hidden=false;
      filters.innerHTML='<div class="intro"><h1>Match centre</h1><p>All times in your local time zone</p></div>'+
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
    history.replaceState(null,'','/'+(query.size ? '?'+query : ''));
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
    const message=(query.has('format') || query.has('team')) ? 'No matches fit these filters.' : empty[name];
    return '<section><div class="heading"><h2 tabindex="-1" id="'+name+'">'+stages[name]+' <small>'+s.count+'</small></h2>'+pages+'</div>'+
      (s.count ? '<div class="grid">'+s.items.map(card).join('')+'</div>' : '<p class="empty">'+message+'</p>')+'</section>';
  }
  function meter(label,p) {
    return '<div class="meter"><span>'+escape(label)+'</span><progress aria-label="'+escape(label)+
      '" value="'+p+'" max="1"></progress><b>'+pct(p)+'</b></div>';
  }
  const value=(number,label)=>'<div class="number"><b>'+decimal(number)+'</b> '+escape(label)+'</div>';
  const range=x=>(x.low!=null ? '<p>Model range <strong>'+escape(x.low)+'–'+escape(x.high)+' runs</strong></p>' : '')+
    (x.caution ? '<p>Higher uncertainty for this estimate.</p>' : '');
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
    add(shorter ? 'Final '+balls+' legal '+(balls===1?'ball':'balls') : f.format==='Hundred'?'Next 30 legal balls':'Next five overs','window',w ?
      value(w.runs,'more runs')+'<p>Up to '+w.balls+' legal '+(w.balls===1?'ball':'balls')+', including extras.'+
      (shorter?' This covers the rest of the innings.':'')+'</p>'+range(w) : held('window'));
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
      '<div>'+escape(f.venue)+' · '+when(f.start)+'</div>'+
      (f.periods?.length?'<div class="teams">'+score(f)+'</div>':'')+
      (f.innings && live ? '<p>Innings '+escape(f.innings)+(extra?' · '+extra:'')+'</p>':'')+
      (f.toss?'<p>Toss · '+escape(f.toss)+'</p>':'')+(f.result ? '<p>'+escape(f.result)+'</p>' : '')+
      '<div class="fresh">'+(delayed(f)?'<strong>Feed delayed · Last known score</strong> · ':'')+
      (f.stamp ? 'Delivery record updated '+when(f.stamp,true)+' · ':'')+'Snapshot received '+when(f.received,!delayed(f) && live)+'</div></section>'+
      (f.status==='Upcoming'?'<p class="empty">'+(f.scheduleOnly?'Schedule only. Live delivery coverage is unconfirmed.':
        'Forecasts can begin after the first confirmed delivery if coverage is available.')+'</p>':'')+
      latest+(live ? predictions(f) : '')+players(f);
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
    if (last===html) return;
    const focused=document.activeElement;
    const to=focused.closest('section')?.querySelector('h2')?.id;
    const href=focused.getAttribute('href');
    const inside=board.contains(focused);
    board.innerHTML=last=html;
    if (inside) {
      const link=href && [...board.querySelectorAll('a')].find(a=>a.getAttribute('href')===href);
      (link||el(to)||el('matches')).focus({preventScroll:true});
    }
  }
  function events(enabled) {
    if (!enabled || document.hidden) {
      stream?.close();stream=null;
    } else if (!stream && window.EventSource) {
      stream=new EventSource('/guest/events');
      stream.onmessage=()=>{
        // Invalidate the displayed target immediately while checking which innings changed.
        if (data?.match?.forecast) {disconnected=true;paint();}
        ++epoch;
        clearTimeout(timer);
        timer=setTimeout(refresh,250);
      };
      stream.onerror=()=>{if (stream?.readyState===2) stream=null;};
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
      const res=await fetch('/guest/feed'+(id ? '/'+id : query.size ? '?'+query : ''),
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
      events(data.stream && !data.unavailable);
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
      const delay=dirty ? 100 : disconnected || !data ? 15000 : stream?.readyState===1 ? 15000 :
        data.match?.status==='Live' ? 5000 : 15000;
      dirty=false;
      timer=setTimeout(refresh,delay);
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
