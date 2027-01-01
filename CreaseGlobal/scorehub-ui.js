// Crease Global ScoreHub · display-only projection over existing authenticated cache.
// This module never calls a cricket provider, creates predictions or grants unlocks.
const arr = x => Array.isArray(x) ? x : [];
const esc = v => String(v == null ? '' : v).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const clock = n => Number.isFinite(n) && n > 0 ? (globalThis.CG50?.time?.(n) || new Date(n * 1000).toLocaleString('en-IN')) : 'Unavailable';
const number = x => Number.isFinite(x) ? x.toLocaleString('en-IN') : '—';
const age = x => Number.isFinite(x) && x > 0 ? Math.max(0,Math.round(Date.now()/1000-x)) : Infinity;
const fresh = f => f?.status === 'Live' && f?.paused !== true && !f?.interrupted && age(f.received) < 90 && age(f.stamp) < 90;
const fmt = f => [f.format, f.gender === 'female' ? 'Women' : f.gender === 'male' ? 'Men' : ''].filter(Boolean).join(' · ');
const teams = f => arr(f.teams).length === 2 ? f.teams : String(f.title || 'Teams pending').split(' vs ').slice(0,2);
const monogram = name => String(name || '?').split(/\s+/).filter(x => x && !['women','men','the','of'].includes(x.toLowerCase())).slice(0,3).map(x => x[0]).join('').toUpperCase() || '?';
const source = 'Sportmonks cached match feed · single source · availability depends on provider rights';
const status = f => f.status === 'Live' && !fresh(f) ? 'Delayed' : f.status === 'Completed' ? 'Result' : f.interrupted ? 'Break in play' : f.status || 'Unavailable';
const b = (label, action, val, extra='') => '<button type="button" '+action+'="'+esc(val)+'" class="'+extra+'">'+esc(label)+'</button>';
const blank = (title,detail) => '<div class="sh-empty"><span aria-hidden="true">◌</span><h3>'+esc(title)+'</h3><p>'+esc(detail)+'</p></div>';
const readable = x => x == null || x === '' ? '—' : esc(x);
const scoreOf = (f,team) => {
 const innings=arr(f.periods).filter(p=>p && p.team===team);
 return innings.length ? innings.map(p=>esc(p.runs)+'-'+esc(p.wickets)+' <small>('+esc(p.overs)+')</small>').join(' &nbsp; ') : '—';
};
function category(f){
 const explicit=String(f.scope || f.category || f.competition_type || '').trim().toLowerCase();
 if(['international','league','domestic'].includes(explicit)) return explicit[0].toUpperCase()+explicit.slice(1);
 const s=String(f.league || '').toLowerCase();
 if(/big bash|premier league|super smash|sa20|the hundred|major league cricket|caribbean premier|international league t20|bangladesh premier|pakistan super/.test(s))return 'League';
 if(/ranji|syed mushtaq|vijay hazare|county championship|marsh cup|duleep|ir(a|an)i trophy/.test(s))return 'Domestic';
 if(/icc |world cup|test series|international series|bilateral|asia cup/.test(s))return 'International';
 return 'Other';
}
function tabs(section){
 return '<div class="sh-status-tabs" role="navigation" aria-label="Match status">'+
  [['Live','LIVE'],['Upcoming','UPCOMING'],['Results','RECENT']].map(([go,label]) =>
   '<button type="button" data-go="'+go+'"'+(section===go?' aria-current="page" class="is-active"':'')+'>'+label+'</button>').join('')+'</div>';
}
function categories(active){
 return '<div class="sh-categories" role="group" aria-label="Filter match categories">'+
  ['All','International','League','Domestic'].map(x=>b(x,'data-sh-scope',x,x===active?'is-selected':'')).join('')+'</div>';
}
function scoreRow(f,side,i){
 return '<div class="sh-team"><span class="sh-logo sh-logo'+i+'">'+esc(monogram(side))+'</span>'+
 '<div class="sh-name">'+esc(side)+'</div><strong class="sh-runs">'+scoreOf(f,side)+'</strong></div>';
}
function resultText(f){
 if(f.status==='Upcoming')return 'Starts '+clock(f.start);
 if(f.result)return esc(f.result);
 if(f.interrupted)return 'Break in play';
 if(f.status==='Live' && fresh(f)){
  const q=f.equation || {};
  if(Number.isFinite(q.required)&&Number.isFinite(q.remaining))return 'Need '+q.required+' from '+q.remaining+' balls';
  if(Number.isFinite(q.current_rate))return 'CRR '+q.current_rate.toFixed(2);
  return 'Match in progress';
 }
 return f.status==='Live' ? 'Last cached score · live status unconfirmed' : 'Result pending';
}
function matchCard(f){
 const sides=teams(f),valid=fresh(f),tag=status(f);
 return '<button type="button" class="sh-match" data-open="'+esc(f.id)+'" data-kind="'+esc(f.status)+'" aria-label="View '+esc(sides.join(' versus '))+'">'+
  '<div class="sh-matchtop"><span class="sh-matchno">'+esc(fmt(f))+'</span><span class="sh-pill '+(tag==='Live'?'live':tag==='Delayed'?'delayed':'')+'">'+(valid?'● ':'')+esc(tag)+'</span></div>'+
  '<div class="sh-score-grid">'+sides.map((t,i)=>scoreRow(f,t,i)).join('')+'</div>'+
  '<p class="sh-result">'+resultText(f)+'</p><div class="sh-cardfoot"><span>'+esc(f.venue||'Venue pending')+'</span><span>'+esc(f.status==='Live'?'Updated '+clock(f.received):clock(f.start))+'</span></div>'+
  '</button>';
}
function groupRows(rows){
 const groups=new Map();
 for(const f of rows){
  const key=String(f.league||'Other matches');
  if(!groups.has(key))groups.set(key,[]);
  groups.get(key).push(f);
 }
 return [...groups].map(([name,fs])=>'<section class="sh-league"><div class="sh-league-title"><span class="sh-league-icon">✦</span>'+
  '<div><span class="sh-eyebrow">SERIES / COMPETITION</span><h2>'+esc(name)+'</h2></div><span class="sh-count">'+fs.length+' shown</span></div>'+
  fs.map(matchCard).join('')+'</section>').join('');
}
function bottomNav(active,more=false){
 return '<nav class="sh-bottom" aria-label="ScoreHub navigation">'+
 [['Home','⌂','Home'],['Live','◉','Matches'],['Upcoming','◷','Upcoming'],['Results','▤','Recent']].map(([to,icon,label])=>
 '<button type="button" data-go="'+to+'" class="'+(to===active&&!more?'is-active':'')+'"><span aria-hidden="true">'+icon+'</span><small>'+label+'</small></button>').join('')+
 '<button type="button" data-sh-more="1" class="'+(more?'is-active':'')+'"><span aria-hidden="true">⋮</span><small>More</small></button></nav>';
}
function morePanel(){
 return '<section class="sh-more"><h2>Explore Crease</h2><p>Quick access to available sections.</p>'+
 [['My Account','Account & membership'],['Upcoming','Full schedule'],['Results','Recent results'],['Live','Live matches']].map(([v,t])=>
 '<button type="button" data-go="'+esc(v)+'"><span>'+esc(t)+'</span><span>›</span></button>').join('')+
 '<h3>Additional data sections</h3>'+
 '<div class="sh-unavailable">Browse Teams, Players, ICC Rankings, Videos and News will appear here when their verified public data endpoints are enabled. No rankings or table values are invented.</div></section>';
}
export function renderList({section='Live',data={},category:scope='All',filterHtml='',more=false}){
 const rows=arr(data.rows),recent=arr(data.recent),soon=arr(data.soon);
 const selected=(items)=>items.filter(f=>scope==='All'||category(f)===scope);
 const home=section==='Home';
 const block=(label,items)=>{
  const filtered=selected(items);
  return filtered.length?'<div class="sh-block"><div class="sh-blocktitle"><h2>'+esc(label)+'</h2><span>'+filtered.length+' on this page</span></div>'+groupRows(filtered)+'</div>':'';
 };
 let content='';
 if(more)content=morePanel();
 else if(home)content=block('Live now',rows)+block('Coming up',soon)+block('Recent matches',recent);
 else content=groupRows(selected(rows));
 const has=Boolean(content);
 const total=Number.isFinite(data.total)?data.total:rows.length;
 const page=Number.isFinite(data.page)?data.page:1,pages=Number.isFinite(data.pages)?data.pages:1;
 const pager=!home&&pages>1?'<div class="sh-pager">'+(page>1?b('‹ Previous','data-pg',page-1):'')+
  '<span>Page '+page+' of '+pages+'</span>'+(page<pages?b('Next ›','data-pg',page+1):'')+'</div>':'';
 const connected=data.enabled===true;
 const meta='<div class="sh-feedline"><span class="sh-dot '+(connected?'ok':'')+'"></span>'+
  '<span>'+esc(connected?'Feed connected':'Feed paused / unavailable')+'</span><span>· Last sync '+clock(data.last_ok)+'</span>'+
  b('↻ Refresh','data-sh-refresh','1','sh-refresh')+'</div>';
 return '<section class="scorehub" data-scorehub>'+
  '<div class="sh-hero"><div class="sh-eyebrow">CREASE GLOBAL / CRICKET CENTRE</div><h1>Matches <span>live intelligence</span></h1>'+
  '<p>Match scores, schedules and evidence-backed updates</p></div>'+meta+
  tabs(home?'Live':section)+(more?'':categories(scope)+
  '<div class="sh-search">'+filterHtml+'</div>')+
  (connected?'':'<p class="sh-warning" role="status">Showing only cached data. Do not treat delayed scores as live; forecasts are withheld.</p>')+
  (has?content:blank(more?'No items available':section==='Live'?'No confirmed live matches':'No matching fixtures',
    more?'Data sections will appear when connected.':scope!=='All'?'Try All. Category grouping uses available competition metadata.':'The connected cache has no fixtures for this view.'))+
  (more?'':pager)+'<p class="sh-source">'+esc(source)+' · Category labels may be inferred where official classification is missing. '+total+' fixtures match the server filter.</p>'+
  bottomNav(section,more)+'</section>';
}
function facts(f){
 const q=f.equation||{};
 const list=[
  ['Competition',f.league],['Format',fmt(f)],['Venue',f.venue],['Start',clock(f.start)],
  ['Status',status(f)],['Toss',f.toss],['Latest score received',clock(f.received)],['Last delivery timestamp',clock(f.stamp)],
  ['Target',q.target],['CRR',Number.isFinite(q.current_rate)?q.current_rate.toFixed(2):null],
  ['RRR',Number.isFinite(q.required_rate)?q.required_rate.toFixed(2):null],
  ['Required runs',q.required],['Remaining balls',q.remaining]
 ];
 return '<div class="sh-facts">'+list.map(([k,v])=>'<div><span>'+esc(k)+'</span><strong>'+readable(v)+'</strong></div>').join('')+'</div>';
}
function table(title,headers,records){
 if(!records.length)return blank(title+' unavailable','The authorized match cache has not supplied this table.');
 return '<div class="sh-table-scroll"><table class="sh-table"><thead><tr>'+headers.map(h=>'<th>'+esc(h)+'</th>').join('')+'</tr></thead><tbody>'+
 records.slice(0,60).map(row=>'<tr>'+row.map(v=>'<td>'+readable(v)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
}
function renderGraph(f){
 let events=arr(f.commentary).filter(x=>x && typeof x==='object' && Number.isInteger(x.runs)&&x.runs>=0&&x.runs<=40 && /^\d{1,3}\.\d$/.test(String(x.slot||''))).slice(-12);
 if(events.length<2)return blank('Graph awaiting deliveries','At least two verified recent delivery records are needed. A full-innings worm graph needs the authorized complete innings history.');
 events=events.slice().sort((a,b)=>Number(a.slot)-Number(b.slot));
 const w=460,h=192,space=36,bw=24;
 const max=Math.max(6,...events.map(x=>x.runs)),start=22,axis=140;
 const bars=events.map((x,i)=>{
  const bh=Math.max(x.runs?5:2,Math.round(x.runs/max*102));
  const px=start+i*space;
  return '<rect x="'+px+'" y="'+(axis-bh)+'" width="'+bw+'" height="'+bh+'" rx="4" fill="'+(x.wicket?'#f27875':'#25cda8')+'"></rect>'+
  '<text x="'+(px+bw/2)+'" y="'+(axis-bh-8)+'" text-anchor="middle" font-size="12" fill="#e9f5f3">'+x.runs+'</text>'+
  '<text x="'+(px+bw/2)+'" y="'+(axis+22)+'" text-anchor="middle" font-size="10" fill="#a9b8c5">'+esc(x.slot)+'</text>';
 }).join('');
 return '<article class="sh-panel"><h3>Recent delivery runs</h3><p>Only the '+events.length+' deliveries currently present in the checked cache—not the entire innings.</p>'+
 '<div class="sh-graph-scroll"><svg viewBox="0 0 '+w+' '+h+'" role="img" aria-label="Runs per recent recorded delivery"><line x1="8" x2="454" y1="'+axis+'" y2="'+axis+'" stroke="#718c95" opacity=".45"></line>'+bars+'</svg></div>'+
 '<div class="sh-legend"><span><i class="sh-swatch"></i> Runs</span><span><i class="sh-swatch wicket"></i> Wicket delivery</span></div></article>';
}
function observedPlayers(f){
 const a=new Set(),b=new Set();
 for(const x of arr(f.batting))if(x && x.player)a.add(x.player);
 for(const x of arr(f.bowling))if(x && x.player)b.add(x.player);
 if(!a.size&&!b.size)return blank('Squads unavailable','The feed has not supplied a verified playing XI. No roster is inferred.');
 return '<p class="sh-muted">Observed participants only. These lists are NOT the confirmed playing XI.</p>'+
 '<div class="sh-persons"><div><h3>Recorded batters</h3>'+[...a].slice(0,22).map(x=>'<p>'+esc(x)+'</p>').join('')+'</div>'+
 '<div><h3>Recorded bowlers</h3>'+[...b].slice(0,22).map(x=>'<p>'+esc(x)+'</p>').join('')+'</div></div>';
}
function seriesStats(f){
 const rows=arr(f.series_stats);
 if(rows.length){
  const keys=['team','matches','wins','losses','runs'];
  return table('Series statistics',keys.map(x=>x.toUpperCase()),rows.map(x=>keys.map(k=>x[k])));
 }
 return blank('Series statistics not connected','The present authorized cache supplies match details but does not include full series aggregates. This panel will use verified league statistics when connected.');
}
function points(f){
 const rows=arr(f.standings);
 if(rows.length){
  const keys=['position','team','played','won','lost','points','nrr'];
  return table('Points table',keys.map(x=>x.toUpperCase()),rows.map(x=>keys.map(k=>x[k])));
 }
 return blank('Points table not available','No verified league standings were supplied for this competition. Rankings will never be fabricated.');
}
const matchTabs=[['Live','LIVE'],['Scorecard','SCORECARD'],['Commentary','COMMENTARY'],['Graphs','GRAPHS'],['Squads','SQUADS'],['Series stats','SERIES STATS'],['Points table','POINTS TABLE'],['AI outlook','AI OUTLOOK'],['Info','INFO']];
export function renderDetail({f,tab='Live',back='',score='',recent='',outlook='',conditions='',commentary='',details='',message='',more=false}){
 if(!f)return blank('Match unavailable','Return to the match list.');
 const head='<div class="sh-detail-head">'+back+'<span class="sh-pill '+(fresh(f)?'live':'')+'">'+esc(status(f))+'</span></div>'+
 '<div class="sh-match-title"><span>'+esc(f.league||'Cricket fixture')+'</span><h1>'+esc(teams(f).join(' vs '))+'</h1>'+
 '<small>'+esc(fmt(f))+' · '+esc(f.venue||'Venue pending')+'</small></div>';
 const nav='<div class="sh-detail-tabs" role="tablist" aria-label="Match information">'+matchTabs.map(([id,label])=>
 '<button role="tab" type="button" aria-selected="'+(id===tab)+'" data-sh-tab="'+esc(id)+'" class="'+(id===tab?'is-active':'')+'">'+label+'</button>').join('')+'</div>';
 let content='';
 switch(tab){
 case 'Scorecard': content='<section class="sh-panel"><h2>Full scorecard</h2>'+details+'</section>';break;
 case 'Commentary': content='<section class="sh-panel"><h2>Ball-by-ball commentary</h2>'+commentary+'</section>';break;
 case 'Graphs': content=renderGraph(f);break;
 case 'Squads': content='<section class="sh-panel"><h2>Squads & players</h2>'+observedPlayers(f)+'</section>';break;
 case 'Series stats': content='<section class="sh-panel"><h2>Series statistics</h2>'+seriesStats(f)+'</section>';break;
 case 'Points table': content='<section class="sh-panel"><h2>League points table</h2>'+points(f)+'</section>';break;
 case 'AI outlook':content='<section class="sh-panel"><h2>Crease AI outlook</h2><p>Only the already-issued and access-authorized predictions are shown.</p>'+outlook+conditions+'</section>';break;
 case 'Info':content='<section class="sh-panel"><h2>Match information</h2>'+facts(f)+'</section>';break;
 default: content='<div class="sh-live-layout">'+score+recent+
 '<section class="sh-panel"><div class="sh-paneltitle"><h2>Latest commentary</h2>'+b('See all','data-sh-tab','Commentary','sh-textbutton')+'</div>'+commentary+'</section></div>';
 }
 return '<section class="scorehub sh-detail" data-scorehub>'+head+
 (!fresh(f)&&f.status==='Live'?'<div class="sh-warning" role="status">Live update delayed. Last cached score only; forecasts may be unavailable.</div>':'')+
 nav+(message?'<p class="sh-warning">'+esc(message)+'</p>':'')+
 '<div class="sh-detail-content" role="tabpanel">'+content+'</div>'+
 '<div class="sh-source">'+esc(source)+' · Received '+clock(f.received)+'</div>'+
 bottomNav('Live',more)+'</section>';
}
export const testHelpers={category,fresh,status,scoreOf,renderGraph};