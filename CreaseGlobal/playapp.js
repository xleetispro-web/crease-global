'use strict';
const $=x=>document.querySelector(x),view=$('#view'),pop=$('#pop'),note=$('#notice'),api='/api/play/v1';
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const btn=(action,label,cl='',attr='')=>`<button type="button" class="${cl}" data-do="${esc(action)}" ${attr}>${label}</button>`;
const tag=s=>`<span class="badge">${esc(s)}</span>`;
const input=(n,l,v='',type='text',extra='')=>`<label>${esc(l)}<input name="${n}" type="${type}" value="${esc(v)}" ${extra}></label>`;
const check=(n,l,on=false)=>`<label class="check"><input name="${n}" type="checkbox" ${on?'checked':''}>${esc(l)}</label>`;
const select=(n,l,options,v='')=>`<label>${esc(l)}<select name="${n}">${options.map(x=>{const [id,t]=Array.isArray(x)?x:[x,x];return `<option value="${esc(id)}" ${String(id)===String(v)?'selected':''}>${esc(t)}</option>`}).join('')}</select></label>`;
const area=(n,l,v='')=>`<label>${esc(l)}<textarea name="${n}">${esc(v)}</textarea></label>`;
const table=(labels,rows)=>`<div class="table"><table><thead><tr>${labels.map(l=>'<th>'+esc(l)+'</th>').join('')}</tr></thead><tbody>${rows.map(row=>'<tr>'+row.map(v=>'<td>'+esc(v??'—')+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`;
const panel=html=>'<section class="panel">'+html+'</section>',when=v=>new Date(v*1000).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'}),key=()=>crypto.randomUUID();
const icons=['⌂','✦','⌕','✉','◎'];
const words={en:['Home','Create','Records','Connect','My Play','Create a match','Free','Cricket starts here.','Runs','Wicket','Current rate','Save draft'],mr:['मुख्यपृष्ठ','नवा सामना','विक्रम','संपर्क','माझे खेळ','सामना तयार करा','मोफत','आपलं मैदान, आपला खेळ.','धावा','बळी','धावगती','मसुदा जतन करा'],hi:['होम','नया मैच','रिकॉर्ड','संदेश','मेरे मैच','मैच बनाएं','मुफ़्त','अपना मैदान, अपना खेल।','रन','विकेट','रन रेट','ड्राफ्ट सहेजें']};
let lang=localStorage.getItem('play.lang')||'en',me={},current=null,tab=0,screen=0,draft={},step=0,dialogAction,stream,poll,heartbeat,beat=0,locked=false,room='',chatTimer,selection=-1,activePath='',serial=0;
const tr=i=>(words[lang]||words.en)[i];
const tv=/^\/play\/(tv|overlay)\//.test(location.pathname);
document.body.classList.toggle('tv',tv);document.body.classList.toggle('overlay',location.pathname.includes('/overlay/'));
const light=()=>{document.body.classList.toggle('light',localStorage.getItem('play.light')==='1');$('#sun').textContent=document.body.classList.contains('light')?'☾':'☀'};
light();$('#sun').onclick=()=>{localStorage.setItem('play.light',document.body.classList.contains('light')?'0':'1');light()};
$('#language').value=lang;$('#language').onchange=e=>{localStorage.setItem('play.lang',e.target.value);location.reload()};
document.documentElement.lang=lang;
function notify(s){note.textContent=s||''}
function failure(e){const msg=e.message||'Connection interrupted';if(pop.open&&$('#error'))$('#error').textContent=msg;else notify(msg)}
async function request(q,write=false){
 const url=api+(write?'':'?'+new URLSearchParams(q));
 const res=await fetch(url,{method:write?'POST':'GET',headers:write?{'Content-Type':'application/json','X-Crease-Client':'web'}:{},body:write?JSON.stringify(q):undefined,cache:'no-store',signal:AbortSignal.timeout(8500)});
 const data=await res.json().catch(()=>({error:'Server unavailable'}));
 if(!res.ok)throw Object.assign(new Error(data.error||'Access unavailable'),{code:res.status,detail:data});
 return data
}
const read=(op,id='',query='')=>request({op,id,query}),save=(op,data)=>request({...data,op},true);
function modal(title,body,label,fn){
 dialogAction=fn;
 pop.innerHTML=`<form class="stack"><div class="between"><h2 id="title">${esc(title)}</h2>${btn('close','✕','','aria-label="Close"')}</div>${body}<div id="error" class="red" role="alert"></div>${label?'<button class="big">'+esc(label)+'</button>':''}</form>`;
 if(!pop.open)pop.showModal()
}
pop.onsubmit=async e=>{e.preventDefault();if(!dialogAction||locked)return;locked=true;const submit=e.submitter;if(submit)submit.disabled=true;
 try{const fn=dialogAction;await fn(Object.fromEntries(new FormData(e.target)));if(fn===dialogAction)pop.close()}catch(e){failure(e)}finally{locked=false;if(submit)submit.disabled=false}};
function nav(){
 $('#nav').innerHTML=me.owner?btn('owner','⚙ Play admin'):[0,1,2,3,4].map(i=>btn('nav:'+i,`<i>${icons[i]}</i>${tr(i)}`,'',`aria-current="${screen===i}"`)).join('')
}
function stop(){document.body.classList.remove('ground');clearTimeout(poll);clearInterval(heartbeat);clearTimeout(chatTimer);room='';stream?.close();stream=null;current=null;serial++}
function title(n,s=''){return `<div class="between"><h2>${esc(n)}</h2><small>${esc(s)}</small></div>`}
function hero(){
 return `<section class="hero"><svg viewBox="0 0 460 380" aria-hidden="true"><defs><radialGradient id="red" cx=".3" cy=".23" r=".74"><stop stop-color="#ff9774"/><stop offset=".4" stop-color="#cb382e"/><stop offset=".95" stop-color="#651422"/></radialGradient><linearGradient id="wood"><stop stop-color="#b87739"/><stop offset=".16" stop-color="#ffd99a"/><stop offset=".81" stop-color="#fff3c7"/><stop offset="1" stop-color="#b48447"/></linearGradient></defs>
 <g fill="none" stroke="#ffdfa8" opacity=".27" transform="rotate(-28 270 210)"><ellipse cx="270" cy="200" rx="210" ry="161"/><ellipse cx="270" cy="200" rx="189" ry="143"/><ellipse cx="270" cy="200" rx="111" ry="80"/><path d="M25 200h457M270 0v380" stroke-dasharray="4 12"/></g>
 <g transform="rotate(31 280 200)"><rect x="245" y="-20" width="20" height="156" rx="9" fill="#080e10"/><path d="M246 0v120m9-120v120m8-120v120" stroke="#956e39" stroke-width="3" stroke-dasharray="3 4"/><path fill="url(#wood)" d="M212 337V143Q212 120 255 97Q298 120 298 143V337Q298 350 255 350T212 337"/><path fill="#51271c" d="M222 146L255 119L288 146V211L255 236L222 211Z"/><path fill="#ffdf9a" d="M275 152H241L230 168V193L242 205H275L266 191H247L243 184V175L247 167H266Z"/></g>
 <g transform="translate(334 257) rotate(-23)"><circle r="60" fill="#07130f" opacity=".35" cy="14"/><circle r="58" fill="url(#red)"/><path d="M-19 -54Q39 -9 -19 54M-10 -56Q47 -9 -10 56" fill="none" stroke="#ffdfbd" stroke-width="3" stroke-dasharray="4 3"/></g></svg>
 <div class="cap">🏏 &nbsp; CREASE Play &nbsp; · &nbsp; 100% ${tr(6)}</div><h1>${lang==='en'?'Create. Play.<br><em>Score. Repeat.</em>':tr(7)}</h1><p>${lang==='mr'?'तुमचा संघ निवडा आणि प्रत्येक चेंडूची नोंद करा.':lang==='hi'?'अपनी टीम चुनें और हर गेंद का स्कोर लिखें।':'From first toss to final ball. Score with your club and share every over.'}</p>
 <div class="line">${btn('nav:1',tr(5)+' &nbsp; →','big')}</div></section>`
}
function cards(items){
 return `<div class="grid">${items.map(o=>btn('open:'+o.id,`<div class="between">${tag(o.status||({T:'Club',G:'Ground',L:'Cup',P:'Player'}[o.kind]))}<small>${esc(o.id)}</small></div><b>${esc(o.name).replace(' vs ',' <span class="vs">vs</span> ')}</b><div class="between"><small>${o.start?esc(when(o.start)):o.kind==='T'?'Team records':'View record'}</small><span class="gold">↗</span></div>`,'card')).join('')||panel('No matching records yet.')}</div>`
}
async function page(n,q=''){
 stop();screen=n;nav();notify('');tab=0;const ticket=serial;
 if(location.pathname!=='/play'&&!me.owner)history.replaceState(null,'','/play');
 if(me.owner)return owner();
 if(n===0||n===2){
 const res=await read('search','',q);if(ticket!==serial)return;
 const items=n===0?res.items.filter(x=>x.kind==='M'):res.items;
 view.innerHTML=`<div class="stack">${n===0?hero():title('Cricket records','Free · local cricket')}<form class="line" id="lookup"><input class="stretch" name="query" aria-label="Search Play" value="${esc(q)}" placeholder="Player, team, tournament or CR ID"><button>Search</button></form>${title(n===0?'Match centre':'Results',items.length+' shown')}${cards(items)}</div>`;
 $('#lookup').onsubmit=e=>{e.preventDefault();page(2,e.target.query.value).catch(failure)}
 }else if(!me.user){
 view.innerHTML=panel(`<h2>${me.verified?'Join CREASE Play':'Sign in to play'}</h2><p>Free scoring for verified Crease accounts. Everyone can follow public scores.</p>${me.verified?btn('joinPlay','Set up Play','big'):'<a class="btn big" href="/account">Open my account →</a>'}`)
 }else if(n===1){
 if(!me.flags.play_create_enabled||!me.adult){view.innerHTML=panel('Match creation is not available for this account.');return}
 draft={key:key(),...me.draft};step=0;wizard()
 }else{
 me=await read('home');const inbox=(me.requests||[]).filter(r=>(r.kind==='dm')===(n===3));
 view.innerHTML=`<div class="stack">${title(n===3?'Crease Connect':'Captain Command Centre',me.user)}
 ${n===3?panel(`<p>Share your Play ID with a teammate to start a private conversation.</p>${btn('dm','New request','big')}`):
 panel(`<div class="line">${btn('profile','Player profile','big')+btn('team','Create team')+btn('league','Tournament')+btn('import','Import records')+btn('claim','Claim player')+btn('correct','Correct my details')+btn('delete','Deletion request')}</div>`)}
 ${title('Inbox')}${inbox.map(r=>panel(`<b>${esc(r.kind)} · ${esc(r.actor)} → ${esc(r.target)}</b>${r.status==='waiting'&&r.actor!==me.user?'<div class="line">'+btn('approve:'+r.id,'Accept','big')+btn('reject:'+r.id,'Decline')+'</div>':r.kind==='dm'&&r.status==='approved'?btn('chat:'+r.id,'Messages'):tag(r.status)}`)).join('')||'<p class="quiet">No requests yet.</p>'}</div>`
 }
}
const stepTitles=['Match style','Teams & squads','Venue & time','Playing conditions','Review & publish'];
function wizard(){
 const v=draft,local=new Date(Date.now()-new Date().getTimezoneOffset()*60000).toISOString().slice(0,16);
 const bodies=[
 `<div class="two">${select('mode','Plan',['Quick match','Schedule later','Challenge'],v.mode)}${select('format','Ball & format',['tennis','leather','box','gully','custom'],v.format)}</div>${input('size','Players per side',v.size||6,'number','min="2" max="15" required')}`,
 [0,1].map(i=>panel(`${input('team'+i,'Team '+(i+1)+' name or CR-T ID',v['team'+i], 'text','required')}${area('list'+i,'Playing order · one name or CR-P ID per line',v['list'+i])}<small>First ${esc(v.size)} play. Up to five reserves. Add |keeper or |captain after a name to assign a role.</small>`)).join(''),
 `<div class="two">${input('ground','Ground or CR-G ID',v.ground,'text','required')+input('city','City',v.city,'text','required')}</div>${input('date','Starts · device local time',v.date||local,'datetime-local','required')}${input('minutes','Duration in minutes',v.minutes||180,'number','min="15" max="1440"')}<small>${esc(Intl.DateTimeFormat().resolvedOptions().timeZone)} · New venues are reviewed before public display.</small>`,
 `<div class="fields">${[['overs','Overs',10,1,50],['balls','Balls per over',6,3,10],['maximum','Bowler limit',10,1,50],['power','Powerplay overs',0,0,50],['wide','Wide penalty',1,1,5],['noball','No-ball penalty',1,1,5]].map(([k,l,d,a,b])=>input(k,l,v[k]??d,'number',`min="${a}" max="${b}" required`)).join('')}</div>${select('tie','Tie breaker',['tie','super'],v.tie)+check('free','Free hit after no-ball',v.free??true)+check('last','Last batter stands',v.last)}`,
 `<h3>${esc(v.team0)} vs ${esc(v.team1)}</h3><p>${esc(v.ground)} · ${esc(v.date)} · ${esc(v.overs)} × ${esc(v.balls)} balls · ${esc(v.size)} per team</p>${select('visibility','Scoreboard',['public','unlisted','private'],v.visibility)+check('consent','I have permission to publish the selected names and scores.',v.consent)+check('overlap','Separate pitch confirmed if the ground is booked.',v.overlap)}<small>You are the organizer. Invite a scorer or umpire from the match.</small>`];
 view.innerHTML=`<form class="stack panel" id="wizard">${title(stepTitles[step],(step+1)+' / 5')}<div class="bar"><i style="width:${(step+1)*20}%"></i></div>${bodies[step]}<div class="actions">${step?btn('back','← Back'):''}${btn('draft',tr(11))}<button class="big">${step===4?'Confirm →':'Next →'}</button></div></form>`;
 $('#wizard').onsubmit=async e=>{
  e.preventDefault();if(locked)return;capture();
  if(step===1)for(const i of [0,1])if(players(i).length<+draft.size)return notify('Enter the playing order for both teams.');
  if(step<4){step++;notify('');return wizard()}
  locked=true;
  try{
   const teams=[0,1].map(i=>{const a=draft['team'+i].trim();return {players:players(i),...(a.startsWith('CR-T-')?{id:a}:{name:a})}});
   const q={key:v.key,visibility:v.visibility,ground:v.ground,city:v.city,consent:v.consent,overlap:v.overlap,minutes:+v.minutes,teams,format:v.format,start:new Date(v.date).getTime()/1000,zone:Intl.DateTimeFormat().resolvedOptions().timeZone,rules:{free:v.free,last:v.last,tie:v.tie,...Object.fromEntries('size overs balls power maximum wide noball'.split(' ').map(k=>[k,+v[k]]))}};
   if(v.mode==='Challenge'){await save('challenge',{id:teams[0].id,other:teams[1].id,fixture:q});await page(4);return notify('Challenge sent')}
   const x=await save('fixture',q);me.draft=null;await openRecord(x.id);notify('Match created · invite your scorer or start the toss.')
  }catch(err){failure(err)}finally{locked=false}
 }
}
function players(i){return draft['list'+i].split(/\n/).map(a=>a.trim()).filter(Boolean).map(a=>{const [name,role]=a.split('|');return role?{name:name.trim(),role:role.trim()}:name})}
function capture(){for(const el of $('#wizard').elements)if(el.name)draft[el.name]=el.type==='checkbox'?el.checked:el.value}

const inn=()=>current?.state?.innings.at(-1),name=k=>current.match.names[k]||'—',opts=ids=>ids.map(i=>[i,name(i)]);
const over=(n,b)=>Math.floor(n/b)+'.'+n%b,avg=(n,d)=>d?(n/d).toFixed(2):'—';
const matchLink=(kind,id)=>'/play/'+({M:'matches',L:'tournaments',G:'grounds',T:'teams',P:'players'}[kind]||'matches')+'/'+id;
async function openRecord(id){
 stop();notify('');tab=0;screen=2;selection=-1;nav();const stamp=serial;
 const x=await read('record',id);if(stamp!==serial)return;
 if(!tv&&!me.owner)history.pushState(null,'',matchLink(x.kind,id));
 if(x.match){
 current=x;activePath=location.pathname;draw();subscribe(id,stamp);
 if(current.mine)renew();
 if(me.user&&getQueue().length)notify('Unsynced deliveries saved on this device. Review before sending.');
 return
 }
 view.innerHTML=`<div class="stack">${btn('nav:2','← Records')}${panel(tag(id)+title(x.name,x.details?.status||x.city||x.role)+
 (x.details?.role?'<p>'+esc(x.details.role)+'</p>':'')+
 (x.kind==='L'?table(['Team','P','W','Pts','NRR'],x.points.map(v=>[v.name,v.played,v.won,v.points,v.nrr]))+table(['Fixtures','Opponent'],x.fixtures.map(a=>a.map(k=>x.names[x.teams.indexOf(k)]))):'')+
 (x.roster?table(['Member','Player','Status'],x.roster.map(z=>[z.u,z.player,z.left_at?'Left':'Active'])):'')+
 (x.kind==='T'&&me.user?'<div class="line">'+(x.role==='captain'?btn('inviteMember:'+id,'Invite')+btn('transfer:'+id,'Transfer')+btn('remove:'+id,'Remove'):x.role==='member'?btn('leave:'+id,'Leave'):btn('join:'+id,'Request to join'))+(x.role?btn('chat:'+id,'Team room'):'')+'</div>':'')+
 (x.native?title('Verified · native scores')+table(['Match','Rev','Runs','Balls','Wkts'],x.native.map(r=>[r.name,r.rev,r.stats.runs,r.stats.balls,r.stats.wickets]))+
 title('Verified · imported')+table(['Source','Game','Runs','Balls','Wkts'],x.external.map(r=>[r.source,r.game,r.stats.runs,r.stats.balls,r.stats.wickets])):'')+
 ((x.role==='captain'||x.kind==='P'&&x.mine)?btn('export:'+id,'Export verified records'):'') )}</div>`
}
function subscribe(id,stamp){
 const check=async()=>{
 if(stamp!==serial)return;
 try{if(!document.hidden&&!locked&&!pop.open){
 const v=await read('revision',id);
 if(current?.id===id&&v.rev>current.rev)await refresh(id);
 if($('#connection'))$('#connection').textContent='Synced · r'+current.rev
 }}catch(e){if($('#connection'))$('#connection').textContent='Offline · last r'+current?.rev}
 if(stamp===serial)poll=setTimeout(check,stream?.readyState===1?5000:document.hidden||current?.status==='locked'?8000:510)
 };
 if(location.protocol==='https:'&&current.match.visibility==='public'&&window.EventSource){
 stream=new EventSource('/play/change/'+id);
 stream.onmessage=ev=>{if(stamp===serial&&Number(ev.data)>current.rev&&!locked&&!pop.open)refresh(id).catch(failure)}
 }
 poll=setTimeout(check,470)
}
async function refresh(id=current?.id){
 const x=await read('record',id);
 if(current?.id===id&&x.rev>=current.rev){current=x;draw()}
}
function renew(){
 clearInterval(heartbeat);heartbeat=setInterval(async()=>{
 if(!current?.mine)return;
 try{await save('heartbeat',{id:current.id,epoch:current.epoch})}
 catch(e){if(e.code&&current){current.mine=false;draw();notify('Lease expired. Review pending scores before resuming.')}}
 },14000)
}
function score(i,m){
 const s=current.state,b=m.rules.balls;
 if(!i)return panel(`${tag(current.status)}<h2>${esc(current.name)}</h2><p>${esc(current.venue)} · ${esc(when(m.start))}</p><small>${m.rules.overs} overs × ${b} balls · ${esc(m.format)} · ${m.rules.size} per side</small>`);
 const recent=current.events.filter(z=>z.type==='ball'&&z.context[0]===i.number).slice(-10);
 return `<div class="panel score"><div class="between">${tag(current.status)}<b>${esc(m.clubs[i.team])} · Innings ${i.number}</b></div>
 <div class="between"><div class="total arrived">${i.runs}/${i.wickets} <small>${over(i.legal,b)} ov</small></div>${i.free&&!i.closed?tag('Free hit'):''}</div>
 <div class="line">${tr(10)} <b>${avg(i.runs*b,i.legal)}</b> ${i.target?'Target <b>'+i.target+'</b>':''} ${i.adjusted?tag('Revised'):''}</div>
 ${s.result?'<h3 class="gold">'+(s.winner!=null?esc(m.clubs[s.winner])+' · ':'')+esc(s.result)+'</h3>':i.closed?'<b>Innings break</b>':i.target?'Need '+(i.target-i.runs)+' from '+(i.limit-i.legal)+' · RRR '+avg((i.target-i.runs)*b,i.limit-i.legal):''}
 <div class="balls">${recent.map(z=>`<span class="${z.chip.includes('W')?'red':[4,6].includes(z.data.runs)?'bound':''}">${esc(z.chip)}</span>`).join('')}</div>
 ${i.closed?'':table(['Batting','R','B','4','6','SR'],[i.striker,i.partner].filter(Boolean).map(p=>{const a=i.bat[p];return [name(p)+(p===i.striker?' *':''),a.runs,a.balls,a.fours,a.sixes,avg(a.runs*100,a.balls)]}))+table(['Bowling','O','M','R','W','Econ'],i.bowler?[bowlLine(i,i.bowler,b)]:[])+`<small>Partnership ${i.stand} off ${i.standBalls} · ${esc(current.venue)}</small>`}
 </div>`
}
function bowlLine(i,p,b){const a=i.bowl[p]||{balls:0,maidens:0,runs:0,wickets:0};return [name(p),over(a.balls,b),a.maidens,a.runs,a.wickets,avg(a.runs*b,a.balls)]}
function card(i,b){
 const pts=i.graph.map(([n,r],j)=>[(j+1)*300/Math.max(1,i.graph.length),87-80*r/Math.max(1,i.runs)].join(',')).join(' ');
 return panel(title(current.match.clubs[i.team],i.runs+'/'+i.wickets+' · '+over(i.legal,b))+
 (pts?`<svg class="graph" viewBox="0 0 300 92" role="img" aria-label="Cumulative runs per attempt"><polyline fill="none" stroke="currentColor" stroke-width="2" points="0,87 ${pts}"/></svg>`:'')+
 table(['Batting','Status','R','B','4','6'],i.batting.map(p=>{const a=i.bat[p];return [name(p),a.status,a.runs,a.balls,a.fours,a.sixes]}))+
 '<small>'+Object.entries(i.extras).map(([k,v])=>k+' '+v).join(' · ')+'</small>'+
 table(['Bowler','O','M','R','W','Econ'],Object.keys(i.bowl).map(p=>bowlLine(i,p,b)))+
 (i.fow.length?table(['Fall','Score','Over','How'],i.fow.map(r=>[name(r[0]),r[1],over(r[2],b),r[3]])):''))
}
function controls(){
 const x=current,i=inn(),m=x.match;
 if(!['organizer','umpire','scorer'].includes(x.role))return panel(title('Playing squads')+lineups(m));
 if(x.status==='locked')return panel(tag('Verified · revision '+x.rev)+(x.role!=='scorer'?btn('reopen','Reopen for review'):''));
 if(x.state.result)return panel(title(x.state.result)+(x.role!=='scorer'?btn('verify','Verify & lock','big'):'Awaiting verification')+(x.mine?btn('undo','Undo last event'):''));
 if(!x.mine)return panel(title('MatchFlow',x.occupied?'Scorer active':'Ready')+(x.role==='umpire'&&!x.occupied?'Ask the organizer to hand over.':btn('acquire','Take scoring controls','big')));
 if(x.status==='paused')return panel(btn('resume','Resume play','big'));
 if(!i||i.closed)return panel(title('MatchFlow',x.role)+btn('start',i?'Start next innings':'Toss & open innings','big')+(i?btn('undo','Undo'):'')+btn('abandon','No result'));
 const missing=!i.striker||!i.partner&&!(m.rules.last&&i.wickets===m.rules.size-1)||!i.bowler;
 return panel(title('MatchFlow',x.role)+(missing?btn('replace','Select next player →','big'):
 `<div class="runs">${[0,1,2,3,4,5,6].map(n=>btn('run:'+n,String(n),n===4?'four':n===6?'six':'')).join('')}${btn('out','W','w','aria-label="'+tr(9)+'"')}</div><div class="extras">${btn('wide','Wide')+btn('noball','No ball')+btn('bye','Byes')+btn('legbye','Leg byes')+btn('extra','Extras +')+btn('out',tr(9))}</div>`)+
 '<div class="line">'+btn('undo','↶ Undo')+btn('redo','↷ Redo')+btn('swap','Swap ends')+'</div><details><summary>Players & innings</summary><div class="line">'+['replace','retire','absent','sub','adjust','pause','end','abandon','release'].map(a=>btn(a,({end:'End innings',sub:'Substitute',adjust:'Revised target',abandon:'No result'}[a]||a))).join('')+'</div></details>')
}
function lineups(m){return '<div class="two">'+m.squads.map((side,n)=>'<div><b>'+esc(m.clubs[n])+'</b>'+side.map(p=>`<div class="row"><a href="/play/players/${esc(p)}">${esc(name(p))}</a><br><small>${esc(m.roles[p])}</small></div>`).join('')+'</div>').join('')+'</div>'}
const ballev=()=>current.events.filter(e=>e.type==='ball');
function timeline(){
 const events=ballev();if(!events.length)return panel('No deliveries yet.');
 if(selection<0||selection>=events.length)selection=events.length-1;
 const z=events[selection];
 return panel(title('ReSync · delivery history',selection+1+' / '+events.length)+
 '<div class="line">'+btn('prev','← Previous')+btn('next','Next ball →')+btn('tab:0','Live entry')+'</div>'+
 input('find','Find over.ball, innings or player','','search','id="filter"')+select('jump','Recorded delivery',events.map((e,n)=>[n,`I${e.context[0]} · ${e.over}.${e.slot} · ${name(e.context[3])} to ${name(e.context[1])} · ${e.chip}`]),selection)+
 `<b>${esc(name(z.context[3]))} to ${esc(name(z.context[1]))} · ${esc(z.chip)} · score ${z.score}</b>`+
 (current.mine&&current.status!=='locked'?'<div class="line">'+btn('edit','Edit ball')+btn('insert','Insert')+btn('void','Void')+btn('over','Edit over')+btn('batch','Resolve batch')+'</div>':''))
}
function draw(){
 document.body.classList.toggle('ground',!tv&&tab===0);
 const x=current,m=x.match,i=inn();const tabs=['Overview','Scorecard','Timeline','Teams'];
 if(x.role==='organizer')tabs.push('Manage');
 view.innerHTML=`<div class="stack"><div class="between"><small>${esc(x.name)} · ${x.id}</small><small class="green" id="connection" role="status">Synced · r${x.rev}</small></div>
 ${!tv?`<div class="tabs">${tabs.map((a,n)=>btn('tab:'+n,a,tab===n?'selected':'')).join('')}</div>`:''}
 ${me.user&&getQueue().length?panel(title('Saved on device',getQueue().length+' pending')+btn('sync','Review & sync')):''}
 ${tab===0?`<div class="${tv?'stack':'columns'}">${score(i,m)}${tv?'':controls()}</div>`:tab===1?(x.state.innings.map(z=>card(z,m.rules.balls)).join('')||'Waiting for the toss'):tab===2?timeline():tab===3?panel(lineups(m)):
 panel(title('Match access')+table(['User','Role'],x.roles||[])+table(['Invitee','Role','Status'],(x.invites||[]).map(z=>[z[1],z[2],z[4]<Date.now()/1000?'expired':z[3]]))+'<div class="line">'+['invite','revoke','handover','history'].map(k=>btn(k,k)).join('')+'</div>')}
 ${tv?'':`<div class="line controls">${btn('share','Share score')+btn('tv','Stadium TV')+btn('overlay','OBS view')+(x.status==='locked'?btn('export:'+x.id,'Export score')+btn('print','Print / PDF'):'')}</div>`}
 </div>`;
 if($('#filter')){
 const jump=$('[name=jump]');jump.onchange=()=>{selection=Number(jump.value);draw()};
 $('#filter').oninput=e=>{for(const el of jump.options)el.hidden=!el.textContent.toLowerCase().includes(e.target.value.toLowerCase())}
 }
}
const storageKey=()=> 'crease-play-'+me.user+'-'+current.id;
function getQueue(){return JSON.parse(localStorage.getItem(storageKey())||'[]')}
function queue(q){localStorage.setItem(storageKey(),JSON.stringify(q))}
async function flush(){
 const rows=getQueue();
 while(rows.length){
 const answer=await save('commit',rows[0]);rows.shift();queue(rows);
 if(!current||answer.id!==current.id)return;
 if(answer.rev>=current.rev)Object.assign(current,answer);
 }
 await refresh()
}
async function command(type,data={},review=false){
 const x=current;const rows=getQueue();
 const q={id:x.id,key:key(),epoch:x.epoch,rev:x.rev+rows.length,type,data};
 if(review){
 if(rows.length)throw Error('Sync the queued deliveries first.');
 const check=await save('preview',q);
 const line=s=>s.innings.map(i=>i.runs+'/'+i.wickets+' ('+over(i.legal,x.match.rules.balls)+')'+(i.target?' target '+i.target:'')).join(' · ')+' '+(s.result||'');
 return modal('Confirm · '+type,`<p>Before · ${esc(line(check.before))}</p><p class="gold">After · ${esc(line(check.state))}</p>${input('reason','Reason','','text','minlength="4" required')}`,'Confirm correction',async v=>{
 await save('commit',{...q,previewHash:check.previewHash,reason:v.reason});await refresh();notify('Saved · revision '+current.rev)
 })
 }
 if(rows.length&&type!=='ball')throw Error('Review pending balls before changing roles.');
 if(rows.length>=50)throw Error('Reconnect before recording more deliveries.');
 queue([...rows,q]);
 try{await flush();notify('')}
 catch(e){
 if(e.code===422){if(!rows.length)queue([]);throw e}
 draw();throw Error((e.code===409?'Revision or writer changed.':'Connection interrupted.')+' Saved locally for review.')
 }
}

function start(){
 const m=current.match,n=current.state.innings.length;
 modal(n?'Change innings':'Toss & openers',(n?'':select('toss','Toss winner',m.clubs.map((v,i)=>[i,v]))+select('decision','Decision',['bat','field']))+'<div class="stack" id="openers"></div>','Start innings',f=>command('start',n?f:{...f,toss:+f.toss}));
 const reset=()=>{
 const j=n?current.state.first^(n%2)^(n>=2):Number($('[name=toss]').value)^Number($('[name=decision]').value==='field');
 const side=m.squads[j];
 $('#openers').innerHTML=title(m.clubs[j],'Batting')+select('striker','Striker',opts(side))+select('partner','Non-striker',opts(side),side[1])+select('bowler','Bowler',opts(m.squads[1-j]))
 };
 reset();if(!n)$('[name=toss]').onchange=$('[name=decision]').onchange=reset
}
function ballForm(kind){
 const old=ballev()[selection],editing=kind==='edit'||kind==='insert';
 const i=editing?current.state.innings[old.context[0]-1]:inn(),v=kind==='edit'?old.data:{};
 const extra=kind==='extra'||kind==='out'||editing?v.extra||'':kind;
 const names=opts(editing?old.context.slice(1,3).filter(Boolean):[i.striker,i.partner].filter(Boolean));
 const field=opts(i.fielding);
 modal(editing?'ReSync · '+kind:'Delivery details',
 (kind==='insert'?select('where','Position',['before','after']):'')+
 '<div class="two">'+select('extra','Extra',[['','None'],'wide','noball','bye','legbye'],extra)+input('runs','Bat runs',v.runs||0,'number','min="0" max="24"')+
 input('plus','Extra runs',v.plus??(['bye','legbye'].includes(extra)?1:0),'number','min="0" max="24"')+select('by','No-ball byes',[['','None'],'bye','legbye'],v.by)+select('penalty','Penalty',[0,5,10],v.penalty)+
 select('wicket','Dismissal',[['','Not out'],'bowled','caught','lbw','hit wicket','stumped','run out','obstructing','hit twice'],v.wicket||(kind==='out'?'bowled':''))+'</div>'+
 select('out','Player out',names,v.out)+select('fielder','Fielder / keeper',[['','Choose if required'],...field],v.fielder)+select('assist','Assist',[['','None'],...field],v.assist)+
 (editing?select('bowler','Bowler',field,v.bowler||old.context[3]):'')+
 check('crossed','Crossed on run out',v.crossed)+check('allRun','All run, no boundary',v.boundary===false),editing?'Preview':'Record ball',f=>{
 const d={runs:+f.runs,extra:f.extra,plus:+f.plus,by:f.by,penalty:+f.penalty,wicket:f.wicket};
 if(f.wicket){d.out=f.out;if(f.fielder)d.fielder=f.fielder;if(f.assist)d.assist=f.assist;if(f.crossed)d.crossed=true}
 if(f.allRun)d.boundary=false;if(f.bowler)d.bowler=f.bowler;
 return editing?command(kind,{id:old.id,value:d,...(f.where?{where:f.where}:{})},true):command('ball',d)
 })
}
function editOver(){
 const all=ballev(),z=all[selection],rows=all.filter(e=>e.over===z.over&&e.context[0]===z.context[0]).map(e=>({...e.data}));
 modal('ReSync · over '+z.over,'<small>One attempt per row. Wides and no-balls do not count.</small><div id="rows" class="stack"></div>'+btn('addRow','Add attempt'),'Preview over',()=>command('over',{id:z.id,rows},true));
 const render=()=>{
 $('#rows').innerHTML=rows.map((d,j)=>panel('<b>'+(j+1)+'. '+esc(d.wicket||d.extra||'Bat')+'</b><div class="two">'+input('runs'+j,'Runs',d.runs||0,'number','min="0" max="24"')+select('extra'+j,'Extra',[['','None'],'wide','noball','bye','legbye'],d.extra)+'</div><div class="line">'+btn('up:'+j,'↑')+btn('down:'+j,'↓')+btn('drop:'+j,'Remove')+'</div>')).join('');
 $('#rows').onchange=e=>{const [,k,j]=e.target.name.match(/([a-z]+)(\d+)/);rows[j][k]=k==='runs'?+e.target.value:e.target.value}
 };
 render();pop.onclick=e=>{const a=e.target.closest('[data-do]')?.dataset.do||'';const [op,j]=a.split(':'),n=+j;
 if(op==='addRow')rows.push({runs:0});else if(op==='drop')rows.splice(n,1);
 else if(op==='up'&&n>0||op==='down'&&n<rows.length-1){const k=n+(op==='up'?-1:1);[rows[k],rows[n]]=[rows[n],rows[k]]}else return;
 render()
 };pop.addEventListener('close',()=>pop.onclick=null,{once:true})
}
const ownerFields=()=>input('reason','Review reason','','text','minlength="4" required')+input('current','Current owner password','','password','autocomplete="current-password" required');
async function owner(){
 stop();me=await read('home');nav();
 view.innerHTML='<div class="stack">'+title('Play · Super Admin','Private')+'<div class="grid">'+Object.entries(me.metrics).map(([k,v])=>panel('<small class="cap">'+esc(k)+'</small><h2>'+v+'</h2>')).join('')+'</div>'+
 panel(title('Service controls')+'<form id="flags" class="stack"><div class="fields">'+Object.keys(me.flags).map(k=>check(k,k.replaceAll('_',' '),me.flags[k])).join('')+'</div><small>Voice scoring is unavailable on this build.</small><button class="big">Review changes</button></form>'+btn('suspend','Restrict / restore account')+btn('handoff','Emergency handover'))+
 title('Grounds, claims, reports & imports')+(me.requests.map(r=>panel(tag(r.kind)+'<b>'+esc(r.target)+' · '+esc(r.actor)+'</b><details><summary>Evidence</summary><pre>'+esc(JSON.stringify(r.payload,null,2))+'</pre></details>'+(r.status==='approved'?btn('withdraw:'+r.id,'Withdraw'):btn('approve:'+r.id,'Review & approve')+btn('reject:'+r.id,'Reject')))).join('')||'Queue clear.')+
 panel(title('Recent activity')+table(['Action','Record','Time','Reason'],me.audit.map(r=>[r.action,r.id,when(r.stamp),r.reason])))+'</div>';
 $('[name=play_voice_enabled]').disabled=true;
 $('#flags').onsubmit=e=>{e.preventDefault();const flags=Object.fromEntries(Object.keys(me.flags).map(k=>[k,e.target.elements[k].checked]));
 modal('Update Play controls',ownerFields(),'Confirm changes',async f=>{await save('settings',{flags,...f});await owner()})}
}
async function chat(id){
 clearTimeout(chatTimer);room=id;
 const list=await read('messages',id);if(room!==id)return;
 const markup=()=>list.items.map(m=>'<div class="row"><small>'+esc(m.sender)+' · '+esc(when(m.at))+'</small><p>'+esc(m.body)+'</p>'+(m.sender!==me.user?btn('report:'+m.seq,'Report')+btn('block:'+m.sender,'Block'):'')+'</div>').join('');
 view.innerHTML=panel(title('Crease Connect',list.unread+' unread')+'<div id="messages">'+markup()+'</div><form id="message" class="line"><input aria-label="Message" class="stretch" maxlength="600" required><button class="big">Send</button></form>'+btn('mute',list.muted?'Unmute':'Mute'));
 $('#message').onsubmit=async e=>{e.preventDefault();try{await save('send',{id,body:e.target.elements[0].value});await chat(id)}catch(e){failure(e)}};
 const checkRoom=async()=>{
 if(id!==room)return;
 try{const x=await read('messages',id);if(room!==id)return;
 list.items=x.items;$('#messages').innerHTML=markup();
 if(x.unread&&!document.hidden)await save('read',{id,seen:x.items.at(-1).seq})
 }catch(e){room='';view.innerHTML=panel('Conversation unavailable.');return}
 chatTimer=setTimeout(checkRoom,document.hidden?20000:3000)
 };
 chatTimer=setTimeout(checkRoom,1800)
}

function userForm(op,id){
 const fields={team:input('name','Team name')+input('player','My CR-P ID (optional)')+check('public','Public team'),
 profile:input('name','Cricket display name')+select('role','Role',['batter','bowler','keeper','all-rounder'])+check('consent','Use my display name for cricket')+check('public','List in player search'),
 join:input('player','My player ID'),joinPlay:check('consent','Join free local cricket with my verified account')+check('adult','I am 18 or older'),
 league:input('name','Tournament name')+input('teams','Team IDs separated by commas')+input('matches','Existing match IDs (optional)')+check('public','Public table'),
 import:input('id','Your CR-P or captain CR-T ID')+input('proof','Permission and source reference')+area('rows','JSON array · source, game, team, player, runs, balls, wickets')+check('consent','I can share these cricket records for review.'),
 dm:input('id','Recipient Play ID'),claim:input('id','Provisional player ID')+area('reason','Reference for review'),report:area('reason','What happened?'),
 correct:area('reason','Correction details'),delete:area('reason','Account deletion request'),suspend:input('id','Play user ID')+check('blocked','Restrict this account')+ownerFields(),
 handoff:input('id','Match ID')+input('user','Assigned Play user ID')+ownerFields()};
 modal(op==='joinPlay'?'Play registration':op,fields[op]??(op==='leave'?'Leave this team?':input('user','Play user ID')),'Confirm',async f=>{
 if(op==='league')for(const k of ['teams','matches'])f[k]=f[k].split(',').map(a=>a.trim()).filter(Boolean);
 if(op==='import')f.rows=JSON.parse(f.rows);
 for(const k of ['consent','adult','public','blocked'])if(k in f||op==='suspend'&&k==='blocked')f[k]=!!f[k];
 const result=await save(op==='joinPlay'?'enrol':op==='handoff'?'handover':op,{id:id||me.user,...f,...(op==='report'?{id:room,message:+id}:{})});
 me=await read('home');await page(op==='dm'?3:op==='joinPlay'?1:4);notify(result.id?'Created · '+result.id:result.status==='waiting'?'Request sent for review.':'Saved.')
 })
}
async function action(raw){
 const [op,k]=raw.split(':'),x=current,id=x?.id,i=inn(),z=current?ballev()[selection]:null;
 if(op==='close'){pop.close();return}
 if(op==='nav')return page(+k);
 if(op==='owner')return owner();
 if(op==='open')return openRecord(k);
 if(op==='back'){capture();step--;return wizard()}
 if(op==='draft'){capture();await save('draft',{draft});me.draft=draft;return notify('Draft saved.')}
 if(op==='tab'){tab=+k;return draw()}
 if(op==='prev'||op==='next'){selection=Math.max(0,Math.min(ballev().length-1,selection+(op==='prev'?-1:1)));return draw()}
 if(op==='start')return start();
 if(op==='acquire'||op==='release'){await save(op,{id});await refresh();if(current.mine)renew();return}
 if(op==='run')return command('ball',{runs:+k});
 if(['wide','noball','bye','legbye','extra','out','edit','insert'].includes(op))return ballForm(op);
 if(op==='over')return editOver();
 if(op==='void')return command('void',{id:z.id},true);
 if(op==='batch')return modal('Resolve replay conflict',area('actions','Review ordered edit, void or insert actions',JSON.stringify([{type:'edit',data:{id:z.id,value:z.data}}])),'Preview',f=>command('batch',{actions:JSON.parse(f.actions)},true));
 if(['undo','redo','end','abandon'].includes(op))return command(op,{},true);
 if(['pause','resume','swap'].includes(op))return command(op);
 if(op==='replace'){
 const bat=opts(i.batting.filter(p=>['yet to bat','retired hurt'].includes(i.bat[p].status)));
 const field=opts(i.fielding.filter(p=>p!==i.previous));
 return modal('Select players',(!i.striker?select('striker','Next striker',bat):'')+(!i.partner&&!(x.match.rules.last&&i.wickets===x.match.rules.size-1)?select('partner','Next partner',bat):'')+select('bowler','Bowler',field,i.bowler),'Confirm',d=>command('replace',d))
 }
 if(op==='retire'||op==='absent'||op==='sub')return modal('Player change',select('player','Player',opts(op==='sub'?i.fielding:op==='absent'?i.batting:[i.striker,i.partner].filter(Boolean)))+(op==='retire'?select('how','Status',['retired hurt','retired out']):op==='sub'?select('replacement','Reserve',opts(x.match.bench[1-i.team])):''),'Preview',d=>command(op,d,true));
 if(op==='adjust')return modal('Officials’ adjustment',input('source','Reference')+input('limit','Revised legal balls',i.limit,'number')+(i.target?input('target','Revised target',i.target,'number'):''),'Preview',f=>command(op,{source:f.source,limit:+f.limit,...(i.target?{target:+f.target}:{})},true));
 if(op==='sync'&&x.mine&&getQueue()[0]?.rev===x.rev&&getQueue()[0].epoch!==x.epoch){
 const rows=getQueue();return modal('Review recovered lease','<p>Server revision unchanged. Check each delivery before assigning to this device.</p><pre>'+esc(JSON.stringify(rows.map(r=>r.data)))+'</pre>','Confirm & send',async()=>{queue(rows.map(row=>({...row,epoch:x.epoch})));await flush()})
 }
 if(op==='sync')return modal('Review pending deliveries','<p>Saved revision '+getQueue()[0].rev+' · server r'+x.rev+'</p><pre>'+esc(JSON.stringify(getQueue().map(a=>a.data)))+'</pre>'+btn('discard','Discard after manual reconciliation'),'Retry safely',flush);
 if(op==='discard')return modal('Clear this local queue?','Only clear after comparing each delivery.','Clear queue',async()=>{queue([]);await refresh()});
 if(op==='verify'||op==='reopen')return modal(op,input('reason','Reason'),'Confirm',async f=>{await save(op,{id,key:key(),rev:x.rev,...f});await refresh()});
 if(op==='history'){const data=await read('history',id);return notify('Replay consistent through revision '+data.revision)}
 if(['invite','revoke','handover'].includes(op)){
 return modal('Match access',input('user','Verified Play user ID')+(op==='invite'?select('role','Role',['scorer','umpire','viewer']):input('reason','Reason')),'Confirm',async f=>{
 const result=await save(op==='handover'?op:'invite',{id,...f,revoke:op==='revoke'});await refresh();
 if(result.invite)modal('Private invitation',input('link','Send only to the named recipient',location.origin+result.invite,'text','readonly'),null)
 })
 }
 if(['approve','reject','withdraw'].includes(op)){
 const r=me.requests.find(v=>v.id===k);
 return modal('Review request',(me.owner?ownerFields():'')+(r.kind==='inviteMember'&&op==='approve'?input('player','Your CR-P ID'):'')+'<p>'+esc(r.kind)+' · '+esc(r.actor)+'</p>','Confirm',async f=>{await save('decide',{ref:k,status:op==='approve'?'approved':'rejected',withdraw:op==='withdraw',...f});await page(screen)})
 }
 if(op==='chat')return chat(k);
 if(op==='block'){await save('block',{id:k});return page(3)}
 if(op==='mute'){const m=await read('messages',room);await save('mute',{id:room,on:!m.muted});return chat(room)}
 if(op==='print'){tab=1;draw();return window.print()}
 if(op==='tv'||op==='overlay'){location.assign('/play/'+op+'/'+id);return}
 if(op==='share'){
 const url=location.origin+'/play/matches/'+id;
 return modal('Share scoreboard',input('url','Read-only link · access rules still apply',url,'text','readonly'),'Copy',()=>navigator.clipboard.writeText(url))
 }
 if(op==='export'){
 const out=await read('export',k);
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(out,null,2)],{type:'application/json'}));a.download=k+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);return
 }
 if(['joinPlay','profile','team','dm','league','import','inviteMember','transfer','remove','join','leave','claim','correct','delete','report','suspend','handoff'].includes(op))return userForm(op,k)
}
document.addEventListener('click',async e=>{
 const b=e.target.closest('[data-do]');if(!b||locked||b.disabled)return;
 locked=true;b.disabled=true;
 try{notify('');await action(b.dataset.do)}catch(err){failure(err)}finally{locked=false;b.disabled=false}
});
async function init(){
 const path=location.pathname,token=path==='/play/redeem'?location.hash.slice(1):'';
 if(token)history.replaceState(null,'','/play/redeem');
 me=await read('home');nav();
 if(me.owner)return owner();
 if(token){await page(0);return modal('Match invitation','Accept this role with your verified account?','Accept',async()=>openRecord((await save('redeem',{token})).id))}
 const id=path.split('/').at(-1);
 if(/^CR-[A-Z]-[0-9]{8}$/.test(id))return openRecord(id);
 await page(0)
}
window.onpopstate=()=>location.reload();
document.addEventListener('crease-refresh',()=>{(current?refresh():page(screen)).catch(failure)});
init().catch(e=>{view.innerHTML=panel(title('Play unavailable')+'<p>'+esc(e.message)+'</p><a href="/">Back to Crease</a>')});
