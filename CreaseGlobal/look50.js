/* Crease 20.50 • visual state never enters a match request. */
(()=>{
'use strict';
const D=document,R=D.documentElement,script=D.currentScript,role=script.dataset.surface,owner=role==='owner',visitor=role==='visitor';
let site=JSON.parse(script.dataset.site), signed=owner,saving=false,dialog,source,preview,videoEnd,revision=0,epoch=0;
const themes=['emerald-gold','obsidian-gold','midnight-sapphire','pearl-platinum'],names=['Emerald Gold','Obsidian Gold','Midnight Sapphire','Pearl Platinum'];
const E=s=>String(s??'').replace(/[<>&"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
const one=(s,p=D)=>p.querySelector(s),all=(s,p=D)=>[...p.querySelectorAll(s)],key='crease.guest.theme.v2',base='/guest/ui50/';
const read=(k,s=false)=>{try{return (s?sessionStorage:localStorage).getItem(k)}catch{return null}};
function store(k,v,s=false){try{const b=s?sessionStorage:localStorage;v?b.setItem(k,v):b.removeItem(k);return true}catch{return false}}
const defaults=()=>Object.fromEntries('version themeId introMode motionMode compactView timeZone clockFormat saveData language favorites'.split(' ').map(k=>[k,site[k]]));
const valid=id=>themes.includes(id)&&!site.disabled.includes(id);
// Guest-only preferences. Never serialize site policy, user or owner credentials.
const guestKey='crease.guest.appearance.v3';
function guest(){
 const g=defaults(),v=read(key);if(valid(v))g.themeId=v;
 try{
  const o=JSON.parse(read(guestKey));
  if(o?.version!==2)return g;
  for(const k of ['compactView','saveData'])if(typeof o[k]==='boolean')g[k]=o[k];
  const choices={clockFormat:['12','24','auto'],language:['hi','en'],motionMode:['system','reduced','off'],introMode:['first-session','once','off']};
  for(const k in choices)if(choices[k].includes(o[k]))g[k]=o[k];
  if(Array.isArray(o.favorites))g.favorites=o.favorites.filter(k=>typeof k==='string'&&/^[\w .&'-]{1,64}$/.test(k)).slice(0,8);
  if(typeof o.timeZone==='string'&&o.timeZone.length<=60){
   if(o.timeZone!=='auto')new Intl.DateTimeFormat('en',{timeZone:o.timeZone});
   g.timeZone=o.timeZone;
  }
 }catch{/* Invalid saved values use the safe site defaults. */}
 return g
}
function saveGuest(x){
 const stored=x&&Object.fromEntries(Object.keys(defaults()).filter(k=>k!=='themeId').map(k=>[k,x[k]]));
 return store(guestKey,stored&&JSON.stringify(stored))&&store(key,x?.themeId)
}
const low=()=>!!(navigator.connection?.saveData||/2g|3g/.test(navigator.connection?.effectiveType)||!navigator.onLine);
const media=matchMedia('(prefers-reduced-motion: reduce)');
const automatic=()=>Intl.DateTimeFormat().resolvedOptions().timeZone||'UTC';
function timezone(z){try{if(z==='auto')z=automatic();const actual=new Intl.DateTimeFormat('en',{timeZone:z}).resolvedOptions().timeZone;return actual==='Asia/Calcutta'?'Asia/Kolkata':actual}catch{return 'UTC'}}
const dates=new Map();
function time(t,short=false){
 if(!Number.isFinite(t))return '—';
 const z=timezoneFast(),k=z+prefs.clockFormat+short;
 if(!dates.has(k)){
  if(dates.size>40)dates.clear();
  dates.set(k,new Intl.DateTimeFormat('en-GB',{timeZone:z,day:short?undefined:'2-digit',month:short?undefined:'short',year:short?undefined:'numeric',hour:'2-digit',minute:'2-digit',second:short?'2-digit':undefined,timeZoneName:'shortOffset',hourCycle:prefs.clockFormat==='12'?'h12':prefs.clockFormat==='24'?'h23':undefined}));
 }
 return dates.get(k).format(t*1000);
}
let prefs=owner?defaults():guest(),zone=timezone(prefs.timeZone);
const timezoneFast=()=>zone;
const still=()=>media.matches||prefs.motionMode!=='system'||prefs.saveData||low()||site.motion[prefs.themeId]==='off'||D.hidden;
function motion(){
 R.dataset.motion=still()?'off':site.motion[prefs.themeId];
 if(still())videoEnd?.();
 const v=all('.spin50.visible50').filter(x=>x.isConnected);
 all('.spin50').forEach(x=>x.classList.toggle('turn50',!still()&&x===v.at(-1)&&(!dialog?.open||dialog.contains(x))));
}
function apply(next){
 prefs={...next,themeId:valid(next.themeId)?next.themeId:valid(site.themeId)?site.themeId:themes[0]};
 zone=timezone(prefs.timeZone);
 R.dataset.creaseTheme=prefs.themeId;R.dataset.mode=prefs.themeId===themes[3]?'light':'dark';R.dataset.density=prefs.compactView?'compact':'normal';
 if(!D.body)return;
 motion(); D.dispatchEvent(new CustomEvent('appearance50'));
 all('[data-zone50]').forEach(x=>x.textContent=zone.replaceAll('_',' '));
 one('meta[name="theme-color"]')?.setAttribute('content',getComputedStyle(R).getPropertyValue('--bg').trim());
}
apply(prefs);
/*! Lucide static 0.468.0
ISC License

Copyright (c) for portions of Lucide are held by Cole Bemis 2013-2022 as part of Feather (MIT). All other copyright (c) for Lucide are held by Lucide Contributors 2022.

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
*/
const lucide={"calendar":"<path d=\"M8 2v4\" />  <path d=\"M16 2v4\" />  <rect width=\"18\" height=\"18\" x=\"3\" y=\"4\" rx=\"2\" />  <path d=\"M3 10h18\" />","clock":"<circle cx=\"12\" cy=\"12\" r=\"10\" />  <polyline points=\"12 6 12 12 16 14\" />","cup":"<path d=\"M6 9H4.5a2.5 2.5 0 0 1 0-5H6\" />  <path d=\"M18 9h1.5a2.5 2.5 0 0 0 0-5H18\" />  <path d=\"M4 22h16\" />  <path d=\"M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22\" />  <path d=\"M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22\" />  <path d=\"M18 2H6v7a6 6 0 0 0 12 0V2Z\" />","globe":"<circle cx=\"12\" cy=\"12\" r=\"10\" />  <path d=\"M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20\" />  <path d=\"M2 12h20\" />","team":"<path d=\"M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2\" />  <circle cx=\"9\" cy=\"7\" r=\"4\" />  <path d=\"M22 21v-2a4 4 0 0 0-3-3.87\" />  <path d=\"M16 3.13a4 4 0 0 1 0 7.75\" />","search":"<circle cx=\"11\" cy=\"11\" r=\"8\" />  <path d=\"m21 21-4.3-4.3\" />","star":"<path d=\"M11.525 2.295a.53.53 0 0 1 .95 0l2.31 4.679a2.123 2.123 0 0 0 1.595 1.16l5.166.756a.53.53 0 0 1 .294.904l-3.736 3.638a2.123 2.123 0 0 0-.611 1.878l.882 5.14a.53.53 0 0 1-.771.56l-4.618-2.428a2.122 2.122 0 0 0-1.973 0L6.396 21.01a.53.53 0 0 1-.77-.56l.881-5.139a2.122 2.122 0 0 0-.611-1.879L2.16 9.795a.53.53 0 0 1 .294-.906l5.165-.755a2.122 2.122 0 0 0 1.597-1.16z\" />","swap":"<path d=\"M8 3 4 7l4 4\" />  <path d=\"M4 7h16\" />  <path d=\"m16 21 4-4-4-4\" />  <path d=\"M20 17H4\" />","flag":"<path d=\"M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z\" />  <line x1=\"4\" x2=\"4\" y1=\"22\" y2=\"15\" />","target":"<circle cx=\"12\" cy=\"12\" r=\"10\" />  <circle cx=\"12\" cy=\"12\" r=\"6\" />  <circle cx=\"12\" cy=\"12\" r=\"2\" />","bars":"<line x1=\"18\" x2=\"18\" y1=\"20\" y2=\"10\" />  <line x1=\"12\" x2=\"12\" y1=\"20\" y2=\"4\" />  <line x1=\"6\" x2=\"6\" y1=\"20\" y2=\"14\" />","win":"<line x1=\"19\" x2=\"5\" y1=\"5\" y2=\"19\" />  <circle cx=\"6.5\" cy=\"6.5\" r=\"2.5\" />  <circle cx=\"17.5\" cy=\"17.5\" r=\"2.5\" />","up":"<polyline points=\"22 7 13.5 15.5 8.5 10.5 2 17\" />  <polyline points=\"16 7 22 7 22 13\" />","down":"<polyline points=\"22 17 13.5 8.5 8.5 13.5 2 7\" />  <polyline points=\"16 17 22 17 22 11\" />","weather":"<path d=\"M12 2v2\" />  <path d=\"m4.93 4.93 1.41 1.41\" />  <path d=\"M20 12h2\" />  <path d=\"m19.07 4.93-1.41 1.41\" />  <path d=\"M15.947 12.65a4 4 0 0 0-5.925-4.128\" />  <path d=\"M13 22H7a5 5 0 1 1 4.9-6H13a3 3 0 0 1 0 6Z\" />","dew":"<path d=\"M12 22a7 7 0 0 0 7-7c0-2-1-3.9-3-5.5s-3.5-4-4-6.5c-.5 2.5-2 4.9-4 6.5C6 11.1 5 13 5 15a7 7 0 0 0 7 7z\" />","wind":"<path d=\"M12.8 19.6A2 2 0 1 0 14 16H2\" />  <path d=\"M17.5 8a2.5 2.5 0 1 1 2 4H2\" />  <path d=\"M9.8 4.4A2 2 0 1 1 11 8H2\" />","rain":"<path d=\"M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242\" />  <path d=\"M16 14v6\" />  <path d=\"M8 14v6\" />  <path d=\"M12 16v6\" />","sun":"<circle cx=\"12\" cy=\"12\" r=\"4\" />  <path d=\"M12 2v2\" />  <path d=\"M12 20v2\" />  <path d=\"m4.93 4.93 1.41 1.41\" />  <path d=\"m17.66 17.66 1.41 1.41\" />  <path d=\"M2 12h2\" />  <path d=\"M20 12h2\" />  <path d=\"m6.34 17.66-1.41 1.41\" />  <path d=\"m19.07 4.93-1.41 1.41\" />","night":"<path d=\"M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z\" />","temp":"<path d=\"M14 4v10.54a4 4 0 1 1-4 0V4a2 2 0 0 1 4 0Z\" />","news":"<path d=\"M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-2 2Zm0 0a2 2 0 0 1-2-2v-9c0-1.1.9-2 2-2h2\" />  <path d=\"M18 14h-8\" />  <path d=\"M15 18h-5\" />  <path d=\"M10 6h8v4h-8V6Z\" />","warn":"<path d=\"m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3\" />  <path d=\"M12 9v4\" />  <path d=\"M12 17h.01\" />","secure":"<path d=\"M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z\" />  <path d=\"m9 12 2 2 4-4\" />","settings":"<path d=\"M20 7h-9\" />  <path d=\"M14 17H5\" />  <circle cx=\"17\" cy=\"17\" r=\"3\" />  <circle cx=\"7\" cy=\"7\" r=\"3\" />","card":"<rect width=\"20\" height=\"14\" x=\"2\" y=\"5\" rx=\"2\" />  <line x1=\"2\" x2=\"22\" y1=\"10\" y2=\"10\" />","refresh":"<path d=\"M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8\" />  <path d=\"M21 3v5h-5\" />  <path d=\"M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16\" />  <path d=\"M8 16H3v5\" />","engine":"<rect width=\"16\" height=\"16\" x=\"4\" y=\"4\" rx=\"2\" />  <rect width=\"6\" height=\"6\" x=\"9\" y=\"9\" rx=\"1\" />  <path d=\"M15 2v2\" />  <path d=\"M15 20v2\" />  <path d=\"M2 15h2\" />  <path d=\"M2 9h2\" />  <path d=\"M20 15h2\" />  <path d=\"M20 9h2\" />  <path d=\"M9 2v2\" />  <path d=\"M9 20v2\" />","paint":"<circle cx=\"13.5\" cy=\"6.5\" r=\".5\" fill=\"currentColor\" />  <circle cx=\"17.5\" cy=\"10.5\" r=\".5\" fill=\"currentColor\" />  <circle cx=\"8.5\" cy=\"7.5\" r=\".5\" fill=\"currentColor\" />  <circle cx=\"6.5\" cy=\"12.5\" r=\".5\" fill=\"currentColor\" />  <path d=\"M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996c3.051 0 5.555-2.503 5.555-5.554C21.965 6.012 17.461 2 12 2z\" />","help":"<circle cx=\"12\" cy=\"12\" r=\"10\" />  <path d=\"M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3\" />  <path d=\"M12 17h.01\" />","home":"<path d=\"M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8\" />  <path d=\"M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z\" />","filter":"<line x1=\"21\" x2=\"14\" y1=\"4\" y2=\"4\" />  <line x1=\"10\" x2=\"3\" y1=\"4\" y2=\"4\" />  <line x1=\"21\" x2=\"12\" y1=\"12\" y2=\"12\" />  <line x1=\"8\" x2=\"3\" y1=\"12\" y2=\"12\" />  <line x1=\"21\" x2=\"16\" y1=\"20\" y2=\"20\" />  <line x1=\"12\" x2=\"3\" y1=\"20\" y2=\"20\" />  <line x1=\"14\" x2=\"14\" y1=\"2\" y2=\"6\" />  <line x1=\"8\" x2=\"8\" y1=\"10\" y2=\"14\" />  <line x1=\"16\" x2=\"16\" y1=\"18\" y2=\"22\" />","dot":"<circle cx=\"12.1\" cy=\"12.1\" r=\"1\" />","extra":"<circle cx=\"12\" cy=\"12\" r=\"10\" />  <path d=\"M8 12h8\" />  <path d=\"M12 8v8\" />","validation":"<path d=\"M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.76Z\" />  <path d=\"m9 12 2 2 4-4\" />","history":"<path d=\"M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8\" />  <path d=\"M3 3v5h5\" />  <path d=\"M12 7v5l4 2\" />","providers":"<path d=\"M13 7 9 3 5 7l4 4\" />  <path d=\"m17 11 4 4-4 4-4-4\" />  <path d=\"m8 12 4 4 6-6-4-4Z\" />  <path d=\"m16 8 3-3\" />  <path d=\"M9 21a6 6 0 0 0-6-6\" />","records":"<path d=\"M12 7v14\" />  <path d=\"M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z\" />","powerplay":"<path d=\"M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z\" />","injury":"<path d=\"M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z\" />  <path d=\"M3.22 12H9.5l.5-1 2 4.5 2-7 1.5 3.5h5.27\" />","venue":"<path d=\"M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0\" />  <circle cx=\"12\" cy=\"10\" r=\"3\" />","calibration":"<circle cx=\"12\" cy=\"12\" r=\"10\" />  <line x1=\"22\" x2=\"18\" y1=\"12\" y2=\"12\" />  <line x1=\"6\" x2=\"2\" y1=\"12\" y2=\"12\" />  <line x1=\"12\" x2=\"12\" y1=\"6\" y2=\"2\" />  <line x1=\"12\" x2=\"12\" y1=\"22\" y2=\"18\" />","momentum":"<path d=\"M3 3v16a2 2 0 0 0 2 2h16\" />  <path d=\"m19 9-5 5-4-4-3 3\" />","feedHealth":"<path d=\"M4.9 16.1C1 12.2 1 5.8 4.9 1.9\" />  <path d=\"M7.8 4.7a6.14 6.14 0 0 0-.8 7.5\" />  <circle cx=\"12\" cy=\"9\" r=\"2\" />  <path d=\"M16.2 4.8c2 2 2.26 5.11.8 7.47\" />  <path d=\"M19.1 1.9a9.96 9.96 0 0 1 0 14.1\" />  <path d=\"M9.5 18h5\" />  <path d=\"m8 22 4-11 4 11\" />","language":"<path d=\"m5 8 6 6\" />  <path d=\"m4 14 6-6 2-3\" />  <path d=\"M2 5h12\" />  <path d=\"M7 2h1\" />  <path d=\"m22 22-5-10-5 10\" />  <path d=\"M14 18h6\" />","favorites":"<path d=\"m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z\" />","budget":"<circle cx=\"12\" cy=\"12\" r=\"10\" />  <path d=\"M16 8h-6a2 2 0 1 0 0 4h4a2 2 0 1 1 0 4H8\" />  <path d=\"M12 18V6\" />","unknown":"<path d=\"m2 2 20 20\" />  <path d=\"M5.782 5.782A7 7 0 0 0 9 19h8.5a4.5 4.5 0 0 0 1.307-.193\" />  <path d=\"M21.532 16.5A4.5 4.5 0 0 0 17.5 10h-1.79A7.008 7.008 0 0 0 10 5.07\" />","latency":"<line x1=\"10\" x2=\"14\" y1=\"2\" y2=\"2\" />  <line x1=\"12\" x2=\"15\" y1=\"14\" y2=\"11\" />  <circle cx=\"12\" cy=\"14\" r=\"8\" />","alerts":"<path d=\"M10.268 21a2 2 0 0 0 3.464 0\" />  <path d=\"M3.262 15.326A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.673C19.41 13.956 18 12.499 18 8A6 6 0 0 0 6 8c0 4.499-1.411 5.956-2.738 7.326\" />","audit":"<path d=\"M15 12h-5\" />  <path d=\"M15 8h-5\" />  <path d=\"M19 17V5a2 2 0 0 0-2-2H4\" />  <path d=\"M8 21h12a2 2 0 0 0 2-2v-1a1 1 0 0 0-1-1H11a1 1 0 0 0-1 1v1a2 2 0 1 1-4 0V5a2 2 0 1 0-4 0v2a1 1 0 0 0 1 1h3\" />","player":"<circle cx=\"12\" cy=\"8\" r=\"5\" />  <path d=\"M20 21a8 8 0 0 0-16 0\" />","admin":"<path d=\"M12 20a8 8 0 1 0 0-16 8 8 0 0 0 0 16Z\" />  <path d=\"M12 14a2 2 0 1 0 0-4 2 2 0 0 0 0 4Z\" />  <path d=\"M12 2v2\" />  <path d=\"M12 22v-2\" />  <path d=\"m17 20.66-1-1.73\" />  <path d=\"M11 10.27 7 3.34\" />  <path d=\"m20.66 17-1.73-1\" />  <path d=\"m3.34 7 1.73 1\" />  <path d=\"M14 12h8\" />  <path d=\"M2 12h2\" />  <path d=\"m20.66 7-1.73 1\" />  <path d=\"m3.34 17 1.73-1\" />  <path d=\"m17 3.34-1 1.73\" />  <path d=\"m11 13.73-4 6.93\" />","twoFactor":"<path d=\"M2.586 17.414A2 2 0 0 0 2 18.828V21a1 1 0 0 0 1 1h3a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h1a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h.172a2 2 0 0 0 1.414-.586l.814-.814a6.5 6.5 0 1 0-4-4z\" />  <circle cx=\"16.5\" cy=\"7.5\" r=\".5\" fill=\"currentColor\" />"};
const routes={
 phase:'M3 4h18v16H3ZM9 4v16m6-16v16',allrounder:'M2 18 14 6l4 4L6 22ZM16 8l5-5M20 16a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z',
 rank:'M3 20V10h6v10m0 0V4h6v16m0 0v-7h6v7M2 20h20',
 next:'M4 12h16m-6-6 6 6-6 6',back:'M20 12H4m6-6-6 6 6 6',play:'M7 4v16l12-8Z',home:'M3 10 12 3l9 7v11h-6v-7H9v7H3Z',live:'M2 12h4l4-8 4 16 4-8h4',calendar:'M3 5h18v16H3ZM3 10h18M8 3v4m8-4v4',clock:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M12 6v6l4 2',cup:'M6 3h12v6a6 6 0 0 1-12 0ZM6 5H2q0 6 5 6M18 5h4q0 6-5 6M12 15v5m-5 1h10',
globe:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M2 12h20M12 2q-8 10 0 20 8-10 0-20',pitch:'M6 3h12l3 18H3ZM4 7h15M4 17h16M10 5h4M10 19h4',team:'M12 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM2 20a6 6 0 0 1 12 0M16 4q7 3 0 7m2 3q5 1 5 6',filter:'M3 5h18M6 12h12M9 19h6',search:'M16 10a6 6 0 1 1-12 0a6 6 0 0 1 12 0ZM15 15l6 6',star:'m12 2 3 7 7 .6-5.5 5 1.5 7-6-4-6 4 1.5-7-5.5-5L9 9Z',swap:'M3 7h17l-4-4M21 17H4l4 4',ball:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M6 4q10 4 14 14M4 6q10 4 14 14',wicket:'M5 5v16m7-16v16m7-16v16M4 2h6m4 0h6',dot:'M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',extra:'M3 12h18M12 3v18',flag:'M5 22V3l14 3-14 7',target:'M19 12a8 8 0 1 1-7-8M12 12l9-9M16 3v5h5M15 12a3 3 0 1 1-3-3',
bars:'M4 20v-6m5 6V8m6 12v-9m5 9V4',win:'M5 19 19 5M10 7a3 3 0 1 1-6 0 3 3 0 1 1 6 0M20 17a3 3 0 1 1-6 0 3 3 0 1 1 6 0',up:'m2 18 7-8 4 4 8-10M15 4h6v6',down:'m2 5 7 8 4-4 8 10M15 19h6v-6',bat:'M3 16 14 5l5 5L8 21ZM16 8l6-6',ground:'M2 10q10 7 20 0l-3 8q-7 4-14 0ZM2 10q10-6 20 0M12 7V2l5 1-5 2',weather:'M7 18h12a4 4 0 0 0-1-8 6 6 0 0 0-11 2 3 3 0 0 0 0 6M10 3a5 5 0 0 0-7 7',dew:'M12 2C10 6 5 10 5 14a7 7 0 1 0 14 0c0-4-5-8-7-12ZM9 14q0 3 3 4',wind:'M2 8h10a3 3 0 1 0-3-3M2 12h17a2 2 0 1 0-2-2M4 16h10a3 3 0 1 1-3 3',rain:'M5 14a4 4 0 0 1 2-8A6 6 0 0 1 18 8a3 3 0 0 1 1 6ZM8 17l-2 4m7-4-2 4m7-4-2 4',sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2',night:'M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10Z',temp:'M10 13V5a2 2 0 0 1 4 0v8a5 5 0 1 1-4 0M12 9v8',news:'M3 4h14v16H5a2 2 0 0 1-2-2ZM17 8h4v10q0 2-2 2h-2M7 8h6M7 12h6M7 16h3',warn:'M12 3 2 21h20ZM12 9v5m0 3v.3',secure:'M12 2L3 6v6q1 7 9 10 8-3 9-10V6ZM8 12l3 3 5-6',settings:'M3 6h5m4 0h9M3 17h10m4 0h4M12 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0',card:'M2 5h20v14H2ZM2 10h20M6 15h3',refresh:'M20 9a8 8 0 1 0 0 6M20 3v6h-6',engine:'M5 5h14v14H5ZM9 9h6v6H9ZM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3',paint:'M12 3A9 9 0 1 0 12 21q3 0 2-3t3-4q6 1 4-5-2-6-9-6ZM7 10h.4M11 7h.4M16 9h.4M7 15h.4',help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4 3q-1 0-1 3m0 3v.1'};
const aliases={phase:'checkpoint spell',rank:'ranking',allrounder:'allRounder',calendar:'upcoming fixtures schedule recency',cup:'results series captain rankings',globe:'international',ground:'domestic venue stadium',team:'men women people partnership lineup strength fielding users player',swap:'compare strikeRotation matchup',star:'favorites',clock:'time timestamp latency cacheAge freshness history',ball:'bowler legalBall over',bat:'batter innings',extra:'extras noBall wide injury',flag:'powerplay boundary toss',bars:'runs runRate requiredRate form calibration brier scoreboard records',target:'chase defend agreement',live:'pulse radio trajectory pressure feedHealth',win:'chance',up:'momentum trendUp',down:'drift trendDown',weather:'cloud',temp:'temperature',dew:'humidity',sun:'daylight',news:'reporter source audit log',warn:'warning uncertainty unknown alerts',engine:'five shadow active providers api',refresh:'updates retraining',secure:'security admin validation twoFactor',card:'budget subscriptions',paint:'appearance'};
const registry={};for(const k in routes){registry[k]=k;for(const a of (aliases[k]||'').split(' ').filter(Boolean))registry[a]=k}
const digits={one:'1',two:'2',three:'3',four:'4',six:'6',t20:'T20',odi:'ODI',test:'T'};
for(const k in digits)registry[k]='digit';registry.sense='silver';
function icon(k,n=18){
 if(k==='sense')return spark('Sixth Sense · Reviewer',n);
 const name=E(k.replace(/([A-Z])/g,' $1')),path=routes[registry[k]];
 if(!path&&!Object.hasOwn(digits,k))return '';
 return '<svg class="i50" width="'+n+'" height="'+n+'" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><title>'+name+'</title>'+(lucide[k]||lucide[registry[k]]||(path?'<path d="'+path+'"/>':'<rect x="2" y="2" width="20" height="20" rx="6"/><text x="12" y="16" font-size="'+(digits[k].length>1?9:13)+'" text-anchor="middle" fill="currentColor" stroke="none">'+digits[k]+'</text>'))+'</svg>';
}
const silver='M32 1 39 20 44 25 63 32 44 39 39 44 32 63 25 44 20 39 1 32 20 25 25 20Z';
function spark(label,n=40,run=false,until=0){
 return '<span class="spark50 '+(run&&n>24?'spin50':'')+'" data-until="'+(until||'')+'" role="img" aria-label="'+E(label)+'" title="'+E(label)+'"><svg width="'+n+'" height="'+n+'" viewBox="0 0 64 64"><path d="'+silver+'" fill="url(#metal50)" stroke="#b4c4d1"/><path d="M32 1V32L20 25 25 20ZM63 32H32L44 25ZM32 63V32L44 39 39 44ZM1 32H32L20 39Z" fill="#fff" opacity=".82"/><path d="M32 32 39 20 44 25ZM32 32 25 44 20 39Z" fill="#5d718b"/></svg></span>';
}
let watch;
function observe(){
 if(!watch)return;
 watch.disconnect();for(const s of all('.spin50'))watch.observe(s);
 motion()
}
async function call(q){
 const r=await fetch(owner?'/api/desk':'/api',{method:'POST',headers:{'Content-Type':'application/json','X-Crease-Client':'web'},body:JSON.stringify(q),cache:'no-store'});
 if(!r.ok)throw Error(r.status);return r.json()
}
async function sync(){
 if(role==='signin'||saving||(!owner&&visitor&&!one('.home[href="/account"]')))return;
 if(visitor)delete R.dataset.viewerSession;
 const id=++epoch;
 try{
 const x=await call({op:'appearance50'});if(id!==epoch||saving)return;
 if(visitor)R.dataset.viewerSession='member';
 signed=true;site=x.site;source=x.saved;apply(x.saved||defaults());if(dialog?.open&&pane==='personal'){preview=prefs;open()}
 }catch(e){if(id===epoch&&!owner&&e.message==='401')logout()}
}
function logout(){
 epoch++;signed=false;source=null;preview=null;apply(guest());dialog?.close();
 if(visitor){R.dataset.viewerSession='guest';D.dispatchEvent(new Event('crease-session-closed'))}
}
const opts=(arr,v)=>arr.map(([k,t])=>'<option value="'+E(k)+'" '+(k===v?'selected':'')+'>'+E(t)+'</option>').join('');
const select=(k,label,arr,v)=>'<label>'+label+'<select name="'+k+'">'+opts(arr,v)+'</select></label>';
const tick=(k,label,on)=>'<label class="tick50"><input type="checkbox" name="'+k+'" '+(on?'checked':'')+'>'+E(label)+'</label>';
const toast=s=>{one('#status50',dialog).textContent=s};
function swatches(v){
 return '<div class="swatches50" role="group" aria-label="Choose a theme">'+themes.map((id,i)=>'<button type="button" data-swatch="'+id+'" data-crease-theme="'+id+'" aria-pressed="'+(id===v)+'" '+(valid(id)?'':'disabled')+'><span class="sample50">'+icon('live',24)+'<i></i><i></i><em></em></span>'+names[i]+'</button>').join('')+'</div>'
}
const intros=[['first-session','Once per session'],['once','Once per browser'],['off','Off']],motions=[['system','Cinematic · follow system'],['reduced','Reduced'],['off','Off']];
function settings(){
 const v=prefs, list=Intl.supportedValuesOf?.('timeZone')||['Asia/Kolkata','America/New_York','Europe/London','Australia/Sydney'];
 return swatches(v.themeId)+'<div class="grid50">'+select('introMode','Brand intro',intros,v.introMode)+select('motionMode','Motion',motions,v.motionMode)+
 '<label>Time zone<input name="timeZone" list="zones50" autocomplete="off" value="'+E(v.timeZone)+'" maxlength="60"><datalist id="zones50">'+['auto','UTC',...list].map(k=>'<option value="'+E(k)+'"></option>').join('')+'</datalist></label>'+
 select('clockFormat','Clock',[['auto','Automatic'],['12','12 hour'],['24','24 hour']],v.clockFormat)+select('language','MatchPulse language',[['hi','Hinglish'],['en','English']],v.language)+
 '<label>Favourite teams<input name="favorites" placeholder="Separate with commas" maxlength="520" value="'+E(v.favorites.join(', '))+'"></label>'+tick('compactView','Compact cards',v.compactView)+tick('saveData','Data saver',v.saveData)+'</div>'+
 '<p class="sub50">'+(signed?'Synced to this '+(owner?'owner profile.':'account.'):'Guest · these preferences stay on this browser.')+' Time zone uses your device or a chosen city. No location request.</p>'+
 '<div class="row50"><button class="solid50">Save</button><button type="button" data-x="default">Use site default</button><button type="button" data-x="preview">Play intro</button><button type="button" data-x="revert">Revert</button></div>'
}
function health(a){
 const t=a.test,l=a.live,state=!a.site.reviewer?'Paused':l?.error?'Error':l?.status==='WARNING'?'Warning at last publication':l?'Active at last publication':t?.status==='Error'?'Error':'No eligible live data';
 return '<div class="row50">'+spark('Sixth Sense · Reviewer · '+state,72,false)+'<div><h2>Sixth Sense · Reviewer</h2><p>'+state+' · No probability override</p></div></div>'+
 '<p>Live review · '+(l?'Attempt '+time(l.attempt)+' · Last success '+time(l.last)+' · '+E(l.error||l.status)+' · '+E(l.ms??'—')+' ms · '+E(l.version||'—'):'No new receipt recorded on this version.')+'</p>'+
 (Array.isArray(a.reasons53)?a.reasons53.map(x=>'<p class="warn">'+E(x)+'</p>').join(''):'')+
 '<button type="button" data-x="check">Run local replay self-test</button>'+
 (t?'<h3>Historical replay · '+E(t.status)+'</h3><p>Attempt '+time(t.attempt)+' · Last success '+time(t.last)+' · '+E(t.error||t.version)+' · '+t.elapsed+' ms</p>'+
 (t.inputs?'<p>'+t.inputs+' inputs · '+t.modules+' module checks · '+t.ms+' ms review · '+E(t.schema)+' · Wicket '+(100*t.wicket).toFixed(2)+'% · Spread '+(100*t.spread).toFixed(2)+' pp</p>'+
 '<table><tr><th>Engine</th><th>Wicket</th><th>Weight</th><th>μs</th></tr>'+t.engines.map(x=>'<tr><td>'+E(x.name)+'</td><td>'+(x.value*100).toFixed(2)+'%</td><td>'+(x.weight*100).toFixed(2)+'%</td><td>'+E(x.us)+'</td></tr>').join('')+'</table><p>Numerical challenger · '+E(t.candidate.status)+' · '+(Number.isFinite(t.candidate.value)?(100*t.candidate.value).toFixed(2)+'% · '+E(t.candidate.version?.slice(0,12)):'No eligible local artifact')+' · production weight 0.</p>':''):'')+
 '<p class="sub50">The self-test checks execution, not live accuracy. The five-engine blend retains its calibrated weights. Review the Validation and AI Engines pages for comparisons.</p>';
}


const switches87={news:'Team news',graphs:'Graphs',recent:'Home results',upcoming:'Home schedule',alerts:'In-page score alerts'};
function centre87(x={}){
 const field=(k,label,v,n=150)=>'<label>'+label+'<input type="text" maxlength="'+n+'" name="cg87'+k+'" value="'+E(v??'')+'"></label>';
 return '<details><summary>Website &amp; Android match centre</summary><p>Public display only. Comma-separated IDs or exact competition names, up to 12 each. Changes apply on next page load.</p>'+
  field('banner','Public announcement',x.banner)+field('maintenance','Service notice',x.maintenance)+
  field('featured','Featured match IDs',x.featured,400)+field('hideMatches','Unlist matches',x.hideMatches,400)+
  field('hideLeagues','Unlist competitions',x.hideLeagues,1100)+
  field('version','Published app version',x.version||'1.0.0',14)+field('minimum','Minimum version advisory',x.minimum||'1.0.0',14)+
  Object.entries(switches87).map(([k,label])=>tick('cg87'+k,label,x[k]!==false)).join('')+'</details>';
}
function branding(a){
 const v=a.site;
 return '<h2>New visitor defaults</h2><p>Verified local media · '+a.media+'/7 <button type="button" data-x="media">Check files</button></p><p class="sub50">Preview with a swatch. Personal choices stay separate.</p>'+swatches(prefs.themeId)+
 '<div class="grid50">'+select('defaultId','Default theme',themes.map((k,i)=>[k,names[i]]),v.themeId)+select('introMode','Intro frequency',intros,v.introMode)+select('motionMode','Motion',motions,v.motionMode)+tick('adminIntro','Intro after owner sign-in',v.adminIntro)+tick('saveData','Data saver',v.saveData)+tick('compactView','Compact layout',v.compactView)+tick('reviewer','Show Sixth Sense reviews',v.reviewer)+'</div>'+
 centre87(v.centre87)+'<p class="sub50">Review display only. Prediction integrity checks always run.</p>'+
 themes.map((k,i)=>'<div class="grid50">'+(i?tick('enable'+i,names[i],!v.disabled.includes(k)):'<strong>Emerald Gold · fallback</strong>')+select('motion'+i,'Intensity',[['off','Off'],['soft','Soft'],['full','Full']],v.motion[k])+'</div>').join('')+
 '<div class="row50"><button type="button" data-x="preview">Preview intro</button><button type="button" data-x="compare">Compare published</button></div>'+
 '<details><summary>Poster and match news</summary><p>Approved PNG · up to 280 KB. No automatic publishing of private stories.</p><input aria-label="Approved poster" name="image" type="file" accept="image/png"><button type="button" data-x="poster">Publish poster only</button>'+tick('clearPoster','Restore canonical mark on publish',false)+
 (a.citations.length?select('citation','Recent story',a.citations.map(x=>[String(x.number),x.label+(x.approved?' · linked':'')]),'')+'<label>Confirmed Sportmonks fixture ID<input name="fixture"></label><label>Link permission reference<input name="reference"></label><label>Expiry (UTC, within 48h)<input type="datetime-local" name="expires"></label>'+tick('rights','I confirm fixture identity and public linking rights',false)+'<button type="button" data-x="cite">Publish link only</button><button type="button" data-x="remove">Revoke link</button>':'<p>No recent fixture citations available.</p>')+'</details>'+
 '<label>Current owner password<input type="password" name="current" autocomplete="current-password"></label>'+tick('confirm','Confirm this site change',false)+
 '<div class="row50"><button class="solid50">Publish defaults</button><button type="button" data-x="undo" '+(a.undo?'':'disabled')+'>Undo last publication</button></div><details><summary>Publication history</summary>'+a.history.map(x=>'<p>'+E(x.actor)+' · '+time(x.at)+' · '+new Date(x.at*1000).toISOString()+'</p><code>'+E(JSON.stringify(x.old))+' → '+E(JSON.stringify(x.new))+'</code>').join('')+'</details>'
}
function feed52(x){
 const q=x.efficiency53||{},v=x.settings, m=x.worker.counters, t=x.worker.milliseconds, n=x.counts,u=x.calls, w=x.stream,h=x.resources||{};
 const show=a=>a==null?'—':typeof a==='number'?String(Math.round(a*1000)/1000):typeof a==='string'?a:JSON.stringify(a);
 const row=(k,value)=>'<p class="row50"><span>'+E(k)+'</span><strong style="overflow-wrap:anywhere">'+E(show(value))+'</strong></p>';
 const detail=(k,a)=>'<details><summary>'+E(k)+'</summary><pre style="white-space:pre-wrap;overflow-wrap:anywhere">'+E(a==null?'No current measurement':JSON.stringify(a,null,2))+'</pre></details>';
 const asCount=n=>Number.isSafeInteger(n)&&n>=0?n:0;
 const ratio=(a,b)=>{const hits=asCount(a),d=hits+asCount(b);return d?(100*hits/d).toFixed(2)+'% · '+hits+' / '+d:null};
 const y=q.yield53,s=y?.totals,p=q.adaptive;
 const validation=x.validation54;
 const stamp=t=>Number.isFinite(t)&&t>0&&t<253402300800?new Date(t*1000).toISOString():null;
 const alloc=(validation?.providers||[]).map(r=>'<details><summary>'+E(r.source+' · '+r.resource+' · '+(r.hold||'Validation window'))+'</summary>'+
   row('App used / cap / remaining',[r.localUsed,r.localLimit,r.localRemaining])+row('App reset UTC',stamp(r.localReset))+
   row('Provider limit / remaining / unit',[r.providerLimit,r.providerRemaining,r.unit])+row('Provider reset UTC',stamp(r.providerReset))+
   (r.source==='sportmonks'?row('Separate live balance / reset UTC',[r.liveRemaining,stamp(r.liveReset)]):'')+
   row('Access until UTC',stamp(r.term))+row('Term source',r.termBasis)+
   (r.observedRemaining!=null?row('Reported balance and time',[r.observedRemaining,stamp(r.asOf)]):'')+
   row('HTTP / cooldown UTC',[r.lastHttp,stamp(r.cooldown)])+row('Fixture hold',r.matchHold)+
   row('Ceiling before reservation',r.potential)+row('Reservation ends UTC',stamp(r.reservationEnd))+row('Evidence',r.evidence)+row('Effective available',r.effective)+
   row('Validation reserved / used / left',[r.reserved,r.used,r.remaining])+row('Existing replies reused',r.reused)+
   row('Last success UTC',stamp(r.lastSuccess))+row('Next local check UTC',stamp(r.nextPoll))+
   detail('Validation calls today',r.responses)+'</details>').join('');
 const proof=x.liveProof54||{}, lab=proof.assessment, metrics=(lab?.metrics||[]).filter(r=>r.group?.length===0);
 const main=horizon=>metrics.find(r=>r.component==='Champion'&&r.horizon===horizon);
 const measured=(horizon,accuracy=false)=>{
    const r=main(horizon);
    if(!r||!r.n)return '—';
    if(accuracy)return r.classified?(100*r.accuracy).toFixed(1)+'% · '+r.correct+'/'+r.classified:'—';
    return r.value.toFixed(r.metric==='MAE'?2:5)+' · n '+r.n
 };
 const heading=proof.authorized?(lab?(lab.attempts?'Paired evidence':'Awaiting outcomes'):'Awaiting fresh assessment'):'Study on hold';
 const window54=proof.primary?.counts;
 const engineRows=(proof.components||[]).map(name=>{
   const r=metrics.find(o=>o.horizon==='wicket'&&o.component===name);
   const issued=lab?asCount(lab.issuedRevisionsByEngine?.[name]):'—';
   const count=r?.n??(lab?0:'—');
   return row(name,'Issued '+issued+' · settled '+count+(r?.n?' · Brier '+r.value.toFixed(6)+' · log loss '+r.logLoss.toFixed(5)+' · calibration gap '+(r.ece==null?'—':(100*r.ece).toFixed(2)+' pp'):''));
 }).join('');
 const scope=x.rights?.fixtures&&x.rights?.scores&&x.rights?.forecasts;
 const gate=lab?.models?.length===1&&!!proof.artifact&&lab.models[0].manifest===proof.artifact&&lab.models[0].engine===proof.active;
 const compare=metrics.filter(r=>r.horizon==='wicket'&&r.component!=='Champion').map(r=>row(r.component,
   r.value.toFixed(5)+' vs '+r.sameRowsChampion.toFixed(5)+' · '+r.n+' attempts / '+r.matches+' games')).join('');
 const tile=(label,value)=>'<div><small>'+E(label)+'</small><b>'+E(String(value??'—'))+'</b></div>';
 const top='<section class="measure54"><small>OWNER / LIVE ACCURACY</small><h3>'+E(heading)+'</h3>'+
   '<div class="tiles54">'+tile('Published revisions',lab?lab.receipts?.publishedRevisions||0:null)+tile('Settled attempts',lab?.attempts)+tile('Closed games',lab?.closedGames)+
   tile('Wicket Brier',measured('wicket'))+tile('Runs · top pick',measured('ball',true))+tile('Match · top pick',measured('match',true))+'</div>'+
   row('Feed · current reading',x.feed?.state)+row('Production engine',proof.active)+
   row('Manifest SHA-256',proof.artifact)+
   (window54?'<details open><summary>Sportmonks · latest sequence of up to 50 fixtures</summary>'+
     row('Last seen UTC',stamp(proof.primary.seen))+row('Published / timed / missing clock',[window54.forecasts,window54.scored,window54.unclocked])+
     row('Late / missed',[window54.late,window54.missed])+
     (proof.primary.counted?row('Issues with an execution audit',proof.primary.counted)+
      (proof.components||[]).map(k=>row(k,proof.primary.publishedByEngine?.[k]??0)).join(''):'')+
     '<p>Primary feed only. These counts carry no independent credit.</p></details>':'')+
   '<details open><summary>Independent wicket study</summary>'+
   (lab?.attempts?'':lab?'<p>No independently settled predictions yet.</p>':'<p>No current independent assessment. A dash means unavailable.</p>')+
   engineRows+'<p>Issued counts are study revisions. Outcomes require two occurrence times and an earlier publication.</p></details>'+
   row('Same deployed artifact',gate?'Matched':lab?.attempts?'Mixed or unconfirmed':'No qualifying sample')+
   row('Assessment UTC',stamp(proof.asOf))+
   row('Public live forecast launch',scope?'Coverage enabled · qualification separate':'Coverage held')+
   row('Player and matchup files',proof.assets?.['open54.sqlite']?'Index verified':'No verified index')+
   row('Context and style',proof.assets?.['context54.json.gz']&&proof.assets?.['style54.json']?'Files verified':'Incomplete')+
   detail('Local matchup cache · this process',proof.profilePrep)+
   row('Weather · last MET cache check',stamp(proof.lastWeatherCheck)||'No current evidence')+
   row('Sixth Sense · last receipt',x.review?.status?[x.review.status,stamp(x.review.last)].filter(Boolean).join(' · '):'No current evidence')+
   '<details open><summary>Run projections · mean absolute error</summary>'+
   [['current','This over · remaining'],['current_total','This over · total'],['next','Next full over'],['5','Next five overs'],['innings','Innings']].map(([k,label])=>row(label,measured(k))).join('')+'</details>'+
   '<details><summary>Models on matched rows</summary>'+row('All six available together',lab?.commonSix)+
   (compare||'<p>Waiting for a paired sample. Champion retained.</p>')+
   '<p>Each comparison uses the champion on the same attempts. Match picks count forecast decisions. Tied top picks are excluded. No promotion from descriptive scores.</p></details>'+
   detail('Recent corroborated deliveries · private',lab?.settlements)+detail('Exclusions',lab?.excluded)+detail('Separate single-source counts',proof.primary)+
   '<p>Missing evidence is shown as a dash. Only predictions published before both occurrence clocks qualify.</p></section>';
 const fields=[['floor','Active minimum (s)',15,120],['quiet','Quiet minimum (s)',120,1800],['ttl','Match view TTL (s)',1,3],['fresh','Score freshness (s)',15,90],['capacity','Socket ceiling',1,12000]];
 return top+'<h3>Feed efficiency &amp; scale</h3><div class="sub50">Measured '+time(x.at)+' · Missing values have no current evidence.</div>'+
 (alloc?'<h4>Prospective validation</h4><p>'+E(validation.policy)+'</p>'+alloc:'')+
 row('Feed',x.feed.state)+row('Last sweep age (s)',x.feed.age_seconds)+row('Local UTC day · used / cap',[q.utc,q.limit])+row('Remaining · app / provider header',[q.remaining,q.headerRemaining])+row('Local reset · UTC',q.reset)+row('Local reset · India',q.resetIST)+row('Supplier clock · latest bulk header',q.vendorAt)+row('Supplier reset · UTC',q.vendorReset)+row('Retry-After · UTC',q.vendorRetry)+
 row('Configured access ends · UTC',q.expiry)+row('Earliest local check · UTC',q.earliest)+row('Scheduler',q.hold)+
 detail('Coverage budget · pages, balances and separate resets',q.sweepBudget)+
 detail('Bulk yield · initial versus additional attempts',y?.bulkYield)+
 row('Current interval (s)',q.interval)+row('Active / quiet plan · seconds',[p?.activeSeconds,p?.quietSeconds])+row('Estimated playing minutes · shared pages',p?.windowSeconds?Math.ceil(p.windowSeconds/60):null)+
 row('Planned active calls / repair reserve / calendar reserve',[p?.projectedActiveCalls,p?.repairReserve,p?.calendarReserve])+
 detail('Current rolling allocation · estimates',p)+row('Coverage',q.cause)+row('Uncapped demand at this interval until reset',q.continuousDemandAtCurrentCadence)+row('Empty / unchanged pages since diagnostics',[n.emptyPages53,n.noChange53])+(q.quietWindow?detail('Quiet discovery · calendar and next start (UTC seconds)',q.quietWindow):'')+detail('UTC day by endpoint',q.utcEndpoints)+detail('17-hour estimate · shared pages and reserve',q.scenario)+
  detail('Sportmonks field coverage · fixture observations',{total:n.observations53,balls:n.balls53,runs:n.runs53,batting:n.batting53,bowling:n.bowling53,lineup:n.lineup53,venue:n.venue53,scoreboards:n.scoreboards53,commentaryFlag:[n.commentaryYes53,n.commentaryNo53,n.commentaryMissing53],meaning:'Flag true / false / missing. Does not prove text access, clocks or public rights. Counts include repeat observations.'})+
  '<details><summary>Automatic learning · reserved for future development</summary>'+detail('Player, team and league profiles · descriptive',q.learning?.matrix)+
  detail('Commentary, transfer and next training gate',q.learning?.relay)+
  detail('Last worker vs fit · versions and review',q.learning?.evidence)+'</details>'+
 row('Sportmonks calls · hour / 24h / 30d',[u.hour,u.day,u.last30d])+row('Matches per successful bulk response',u.perBulk)+row('HTTP 429 / 5xx · 30d',[u['429'],u['5xx']])+
 row('Accepted / repeated attempts since upgrade',[n.unique,n.repeat])+row('New attempts per accepted bulk page',n.bulkPages?n.bulkUnique/n.bulkPages:null)+row('Corrections / gaps',[n.corrections,n.gaps])+
 '<h4>Sportmonks · UTC day yield</h4>'+row('Measured calls / local reservations',[y?.calls,y?.localReservations])+
 row('Cache hits / duplicate calls avoided · process',[y?.processCacheHits,y?.processMerged])+row('New attempts per measured call',s?.newPerCall)+row('Changed fields per measured call',s?.fieldsPerCall)+row('Expected field groups present %',s?.completenessPct)+
 row('No change / pages evaluated',[s?.noChange,s?.measured])+row('Empty checks / unchanged match checks',[s?.emptyChecks,s?.unchangedChecks])+row('Changed with repeat attempts / card changes / withdrawn XIs',[s?.productiveOverlap,s?.scorecards,s?.withdrawals])+row('Gaps / recoveries',[s?.gaps,s?.recovered])+
 row('Eligible new prefixes / research rows / published',[s?.eligibleOrigins,s?.shadow,s?.publications])+row('Supplier billing units',y?.supplierUnits)+
 '<p class="sub50">Live windows overlap on shared pages. The supplier header does not grant a daily allowance. A new attempt is measured against the previous accepted innings prefix. Missing fields include optional scorecard groups. Missing clocks stay blank. Edit age measures a record update, not stadium delay.</p>'+
 detail('Calls by purpose',y?.lanes)+detail('Cache or shared request by purpose · process',y?.processAvoided)+detail('Live and detail yield by fixture · up to 100',y?.perMatch)+detail('Missing fields',y?.missing)+detail('Delay p50 / p95 · milliseconds',y?.times)+detail('Latest 12 request receipts · private',y?.recent)+
 row('Published · research ledger',x.publications)+row('Reused forecast prefixes · process',ratio(m.samePrefix,m.computed))+row('Guest projection hits · process',ratio(m.projectionHit,m.projectionMiss))+
 row('Guests / match subscriptions',[w.visitors,w.subscriptions])+row('Stream writes / body bytes',[w.stats?.sent52,w.stats?.bytes52])+
 row('Process RAM MiB / host CPU %',[h.rss,h.host])+row('Estimated ₹ / alert / cap',[x.budget.estimated,x.budget.alert_inr,x.budget.cap])+
 '<p class="sub50">Local timings · p50 / p95 / p99, ms. Writes measure dispatch, not browser receipt. Stadium delay and billing are unknown without external evidence.</p>'+
 Object.entries(t).map(([k,a])=>row(k,a)).join('')+detail('Endpoints, quotas, bytes and merged requests',{bulk:x.endpoint,detail:'fixtures/{id}',calendar:'fixtures',calls:u,sources:x.collector})+
 detail('Source freshness',x.feed)+detail('Independent live results & calibration',x.verified)+detail('Sixth Sense · last review',x.review)+
 detail('Publication settings · separate from training and live verification',x.rights)+detail('Process and broadcast counters',{worker:x.worker,stream:x.stream,host:x.resources})+detail('Cost estimates & Gemini',x.budget)+
 '<details><summary>Private profile exchange · '+(q.profiles?.enabled?'Enabled':'Off')+'</summary>'+
 '<p>Requires matching private research and transfer grants on both peers. Only permitted fixtures and derived archive summaries. No change to model weights. Use the same document references on both machines. Leave the public scope blank unless separately authorized.</p>'+
 row('Existing transfer scope',q.profiles?.ready?'Ready · expires '+time(q.profiles.until):'Missing, mismatched or expired')+
 tick('profilePrivate','Authorized private player IDs, XI and profile transfer',false)+
 '<label>Private authorization reference<input name="basis53" maxlength="128"></label>'+
 tick('profileDisplay','Separate public rights for matchup summaries',false)+
 '<label>Public authorization reference, if granted<input name="basisPublic53" maxlength="128"></label>'+
 '<p>Fill the owner password and confirmation below, then use these buttons.</p><button type="button" data-x="enable53" '+(q.profiles?.ready?'':'disabled')+'>Enable profiles</button> <button type="button" data-x="disable53">Disable profiles</button></details>'+
 '<h3>Delivery controls</h3><p>Provider limits and deployment admission always take precedence. Disable streaming for polling fallback. Pause upstream collection in Providers.</p><div class="grid50">'+
 fields.map(([k,label,min,max])=>'<label>'+label+'<input name="'+k+'" type="number" required min="'+min+'" max="'+max+'" value="'+v[k]+'"></label>').join('')+
 tick('fast','Early score publication',v.fast)+tick('stream','Guest streaming',v.stream)+tick('metrics','Persist delivery counters',v.metrics)+'</div>'+
 '<label>Current owner password<input type="password" name="current" autocomplete="current-password"></label>'+tick('confirm','Confirm settings change',false)+
 '<div class="row50"><button class="solid50">Save</button><button type="button" data-x="undo" '+(x.undo?'':'disabled')+'>Restore previous</button><button type="button" data-x="feed52">Refresh</button></div>'+detail('Recent changes · UTC',x.change.map(n=>new Date(1000*n).toISOString()))
}
let pane='personal',pending=false,loaded;
function open(which='personal'){
 if(!dialog)return;videoEnd?.();
 if(!dialog.open){preview=prefs;dialog.showModal()}
 pane=which;const seq=++revision;
 dialog.innerHTML='<div class="row50">'+(!low()&&!prefs.saveData?'<img class="mini50" alt="" width="64" height="64" src="'+base+'icon-'+(owner?'admin':'user')+'-dashboard-128.webp">':'')+'<h2 id="label50">Appearance</h2><button type="button" data-x="close" aria-label="Close appearance">×</button></div>'+
 (owner?'<div class="row50">'+[['personal','My theme'],['brand','Branding & Experience'],['review','Sixth Sense']].map(([k,t])=>'<button type="button" data-x="'+k+'" aria-pressed="'+(k===pane)+'">'+t+'</button>').join('')+'</div>':'')+
 '<form id="form50">'+(which==='personal'?settings():'Reading local evidence…')+'</form><p id="status50" role="status"></p>';
 if(which==='feed52'&&owner){
  one('#label50').textContent='Feed operations';
  call({op:'efficiency52'}).then(a=>{if(seq===revision){loaded=a;one('#form50').innerHTML=feed52(a)}}).catch(()=>toast('Feed report unavailable. Check your owner session.'));
 }else if(which!=='personal'&&owner)call({op:'branding50'}).then(a=>{if(seq===revision){loaded=a;site=a.site;one('#form50').innerHTML=which==='brand'?branding(a):health(a)}}).catch(()=>toast('Could not read owner settings. Sign in again.'));
 dialog.scrollTop=0;one('[data-x="close"]',dialog).focus()
}
async function action(op){
 if(pending)return;
 const f=one('#form50'),q=new FormData(f),v=k=>q.get(k),yes=k=>q.has(k);
 if(op==='close'){dialog.close();return}
 if(['personal','brand','review','feed52'].includes(op)){apply(preview);open(op);return}
 if(op==='revert'){apply(preview);open();return}
 if(op==='compare'){apply({...prefs,themeId:prefs.themeId===site.themeId?(preview.themeId||site.themeId):site.themeId});return}
 if(op==='preview'){intro(true);return}
 pending=saving=true;
 try{
  if(pane==='personal'){
    const x=op==='default'?null:{...prefs,introMode:v('introMode'),motionMode:v('motionMode'),compactView:yes('compactView'),saveData:yes('saveData'),clockFormat:v('clockFormat'),language:v('language'),timeZone:v('timeZone').trim()||'auto',favorites:v('favorites').split(',').map(t=>t.trim()).filter(Boolean)};
    if(x){
      if(x.timeZone!=='auto')new Intl.DateTimeFormat('en',{timeZone:x.timeZone});
      if(x.favorites.length>8||x.favorites.some(k=>!(/^[\w .&'-]{1,64}$/).test(k)))return toast('Choose up to eight team names.');
    }
    if(signed){
      const r=await call({op:'appearance50',value:x});site=r.site;source=r.saved;
    }else if(!saveGuest(x)){apply(x||defaults());preview=prefs;return toast('Storage unavailable. Applied to this page only.')}
    apply(x||defaults());preview=prefs;dialog.close();return
  }
  if(!owner)return;
  if(pane==='feed52'){
    if(!yes('confirm')||!v('current'))return toast('Enter your current owner password and confirm here.');
    const settings=Object.fromEntries(Object.keys(loaded.settings).map(k=>[k,typeof loaded.settings[k]==='boolean'?yes(k):Number(v(k))]));
    f.elements.current.value='';
    if(op==='enable53'||op==='disable53'){
     await call({op:'profiles53',current:v('current'),confirm:true,stamp:loaded.stamp,enabled:op==='enable53',private:yes('profilePrivate'),display:yes('profileDisplay'),basis:v('basis53'),displayBasis:v('basisPublic53')});
     open('feed52');toast('Local profile policy saved. Verify the next peer receipt.');return;
    }
    await call({op:op==='undo'?'undo52':'set52',current:v('current'),confirm:true,stamp:loaded.stamp,settings});
    open('feed52');toast('Delivery settings saved.');return;
  }
  toast(op==='check'?'Running a local historical replay…':'Checking…');
  let a={op:'publish50',confirm:yes('confirm'),current:v('current'),revision:loaded.site.revision};
  if(op==='check')a={op:'diagnose50'};
  else if(op==='media')a={op:'media50'};
  else if(!a.confirm||!a.current)return toast('Enter your current owner password and confirm here.');
  else if(op==='undo')a.op='undo50';
  else if(op==='poster'){
    const file=v('image');if(!file?.size||file.size>280*1024)return toast('Choose a PNG up to 280 KB.');
    a.op='poster50';a.file=await new Promise((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(r.result.split(',')[1]);r.onerror=reject;r.readAsDataURL(file)})
  }else if(op==='cite'||op==='remove')Object.assign(a,{op:'citation50',number:Number(v('citation')),rights:yes('rights'),fixture:v('fixture'),ref:v('reference'),until:Date.parse(v('expires')+'Z')/1000,revoke:op==='remove'});
  else a.value={...loaded.site,themeId:v('defaultId'),introMode:v('introMode'),motionMode:v('motionMode'),disabled:themes.filter((k,i)=>i&&!yes('enable'+i)),motion:Object.fromEntries(themes.map((k,i)=>[k,v('motion'+i)])),reviewer:yes('reviewer'),adminIntro:yes('adminIntro'),saveData:yes('saveData'),compactView:yes('compactView'),poster:yes('clearPoster')?'':loaded.site.poster};
  if(a.value){
   const raw=k=>v('cg87'+k).trim(),list=k=>raw(k).split(',').map(x=>x.trim()).filter(Boolean);
   a.value.centre87={banner:raw('banner'),maintenance:raw('maintenance'),featured:list('featured'),
     hideMatches:list('hideMatches'),hideLeagues:list('hideLeagues'),version:raw('version'),minimum:raw('minimum'),
     ...Object.fromEntries(Object.keys(switches87).map(k=>[k,yes('cg87'+k)]))};
  }
  if(f.elements.current)f.elements.current.value='';
  loaded=await call(a);site=loaded.site;
  apply(source||defaults());preview=prefs;f.innerHTML=pane==='review'?health(loaded):branding(loaded);
  toast(op==='media'?'Checking signed media on this server. Reopen Appearance to see the count.':op==='check'?'Completed local diagnostic · '+loaded.test.status:'Saved · revision '+site.revision);
 }catch(e){toast(e instanceof RangeError?'Please choose a valid IANA city.':'Could not save or run this check. Check your session, values and permissions before retrying.')}
 finally{pending=saving=false}
}
let ready=false,onReady,wasIntent=false;
D.addEventListener('scores50',()=>{ready=true;onReady?.()});
function intro(manual=false){
 if(videoEnd||role==='signin'||(!manual&&(wasIntent||role==='account'||owner&&!site.adminIntro||prefs.introMode==='off'||D.hidden)))return;
 // Auto playback uses only the space beside the home heading. Match and sign-in
 // pages get the compact mark immediately. Explicit playback keeps full-size media.
 const home=visitor&&location.pathname==='/'&&one('#matches');
 if(!manual&&visitor&&!home)return;
 if(!manual&&ready&&home&&!one('.hero'))return;
 const session=prefs.introMode!=='once',k='crease.intro50.'+(owner?'admin':'public')+'.'+prefs.introMode;
 if(!manual&&(read(k,session)||!store(k,'1',session)))return;
 const box=D.createElement('aside'),embedded=dialog.open&&manual;
 box.className='intro50';box.setAttribute('aria-label','Crease Global intro');
 const vertical=matchMedia('(orientation:portrait),(max-width:600px)').matches;
 box.dataset.vertical=String(vertical);
 box.innerHTML='<img alt="Crease Global" src="'+base+(site.poster?'poster.png':'mark.svg')+'"><button type="button">'+(manual?'Close':'Skip')+'</button>';
 const autoHost=!manual&&(home||owner&&one('header'));
 if(autoHost){
  box.classList.add('inline53');
  if(owner)box.classList.add('owner53');
 }
 (embedded?dialog:autoHost||D.body).append(box);
 let v,timer,started=false,done=false,unavailable=false;
 const end=()=>{
   if(done)return;
   done=true;onReady=null;clearTimeout(timer);
   if(v){v.onplaying=v.onerror=v.onended=v.ontimeupdate=null;v.pause();v.removeAttribute('src');v.load()}
   box.remove();videoEnd=null
 };
 videoEnd=end;one('button',box).onclick=end;
 box.addEventListener('click',end);
 if(still()){if(!manual)box.classList.add('dock51');timer=setTimeout(end,manual?1700:850);return}
 box.classList.add('cinema51');
 v=D.createElement('video');v.muted=true;v.defaultMuted=true;v.playsInline=true;v.autoplay=true;v.disablePictureInPicture=true;
 v.setAttribute('aria-hidden','true');v.onended=end;
 // A score response may beat the first decoded frame. Only media time counts as playback.
 const fit=()=>{
   if(manual||done||unavailable||!(ready||owner))return;
   if(home&&!one('.hero'))return end();
   box.classList.add('dock51')
 };
 onReady=fit;fit();if(done)return;
 v.onplaying=()=>{
   if(done||started||unavailable)return;
   started=true;box.classList.add('playing50');clearTimeout(timer);
   timer=setTimeout(end,11000);fit()
 };
 const fallback=()=>{
   if(done||unavailable)return;
   unavailable=true;v.pause();v.hidden=true;box.classList.remove('cinema51','playing50');
   clearTimeout(timer);timer=setTimeout(end,1000)
 };
 timer=setTimeout(fallback,6000);
 v.onerror=fallback;v.src=base+(vertical?'mobile':'desktop')+'.mp4';box.prepend(v);v.play().catch(fallback)
}
function adorn(scope){
 const labels=[[/all.rounder/,'allrounder'],[/rankings?/,'rank'],[/checkpoints?|phase/,'phase'],[/wicket|stumps/,'wicket'],[/humidity|dew/,'dew'],[/temperature/,'temperature'],[/wind/,'wind'],[/rain/,'rain'],[/weather/,'weather'],[/pitch/,'pitch'],[/boundary/,'boundary'],[/brier|calibration/,'brier'],[/matchpulse/,'pulse'],[/bowler/,'bowler'],[/batter/,'batter'],[/players|teams/,'people'],[/lineup/,'lineup'],[/news/,'news'],[/history|historical/,'history'],[/innings|runs/,'runs'],[/odds|probability/,'win'],[/chase|target/,'chase'],[/ground|stadium|venue/,'ground'],[/providers|api /,'api'],[/quota|budget/,'budget'],[/alerts/,'alerts'],[/validation/,'validation'],[/training|learning/,'retraining'],[/settings|configuration/,'settings'],[/security|access/,'secure'],[/members|customers|users/,'users'],[/subscriptions/,'subscriptions'],[/software|upgrade/,'updates'],[/engines|intelligence/,'engine'],[/delivery|next ball/,'ball'],[/audit/,'audit'],[/last update|latency/,'latency']];
 for(const node of all('h2,h3,.meter>span,.stat>span:first-child,.statrow small,.balls span:not(.future),.desk40 .tile strong',scope)){
  if(node.querySelector('svg,img')||node.closest('#prefs50'))continue;
  const label=node.textContent.trim().toLowerCase(),type=node.closest('.meter,.balls')?({'0':'dot','1':'one','2':'two','3':'three','4':'four','6':'six','w':'wicket','wd':'wide','nb':'noBall','other':'extras'})[label]:labels.find(([r])=>r.test(label))?.[1];
  if(type)node.insertAdjacentHTML('afterbegin',icon(type,node.matches('h2,h3')?20:16));
 }
}
// Keep the approved silhouette on every surface. Depth is drawn inside the mark.
function brand53(){
 const mark=one('.brand>svg');if(!mark)return;
 const path='M15 3H47L42 12H20L9 32L3 22Z M19 17H38L33 26H14Z M12 31H30L40 31L35 40H7Z';
 mark.classList.add('emblem53');mark.setAttribute('aria-hidden','true');
 mark.innerHTML='<defs><linearGradient id="green53" x2="0.34" y2="1"><stop stop-color="#78f8ce"/><stop offset=".36" stop-color="#06b783"/><stop offset=".68" stop-color="#059b73"/><stop offset="1" stop-color="#01664d"/></linearGradient>'+
  '<linearGradient id="gold53"><stop stop-color="#ffe6ae" stop-opacity="0"/><stop offset=".5" stop-color="#ffdf90"/><stop offset="1" stop-color="#ffeaaf" stop-opacity="0"/></linearGradient>'+
  '<clipPath id="cut53"><path d="'+path+'"/></clipPath></defs>'+
  '<path d="'+path+'" fill="#034437" transform="translate(0,2.2)"/><path d="'+path+'" fill="url(#green53)" stroke="#42dab2" stroke-width=".45"/>'+
  '<path d="M15 4H45 M19 18H36 M13 32H38" stroke="#d6ffea" stroke-opacity=".64" stroke-width="1.25"/>'+
  '<g clip-path="url(#cut53)"><path d="M-16 0H2L-9 44H-27Z" fill="url(#gold53)" class="goldRay53"/></g>';
}
function wire(){
 brand53();
 D.addEventListener('error',e=>{if(e.target.matches?.('img.mini50'))e.target.remove()},true);
 if(role==='signin'){motion();return}
 D.body.insertAdjacentHTML('beforeend','<svg aria-hidden="true" width="0" height="0" style="position:absolute"><defs><linearGradient id="metal50" x2=".5" y2="1"><stop stop-color="#fff"/><stop offset=".28" stop-color="#8699b2"/><stop offset=".53" stop-color="#fbfdff"/><stop offset=".72" stop-color="#8796af"/><stop offset="1" stop-color="#d6e5fc"/></linearGradient></defs></svg><dialog id="prefs50" aria-labelledby="label50"></dialog>');
 dialog=one('#prefs50');
 dialog.addEventListener('submit',e=>{e.preventDefault();action('save')});
 dialog.addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b)return;
  if(b.dataset.swatch){
    apply({...prefs,themeId:b.dataset.swatch});all('[data-swatch]',dialog).forEach(x=>x.setAttribute('aria-pressed',String(x===b)));
    if(pane==='brand')one('[name=defaultId]',dialog).value=b.dataset.swatch;
    toast('Preview · Save to keep your choice.');
  }else if(b.dataset.x)action(b.dataset.x)
 });
 dialog.onclose=()=>{videoEnd?.();if(preview)apply(preview);dialog.textContent='';revision++};
 if(visitor){
  const film=()=>{const h=one('.heroCopy');if(h&&!one('[data-film51]',h))h.insertAdjacentHTML('beforeend','<button type="button" data-film51>'+icon('play',16)+'Play intro</button>')};
  D.addEventListener('scores50',film);D.addEventListener('appearance50',()=>queueMicrotask(film));
  const main=one('#board');
  if(main)new MutationObserver(film).observe(main,{childList:true});
  film();
  one('.top')?.insertAdjacentHTML('beforeend','<button type="button" class="change50" title="Settings · Appearance" aria-label="Appearance / Theme">'+icon('paint',20)+'<span>Appearance</span></button>');
  one('.change50')?.addEventListener('click',()=>open())
 }
 if(owner){
   const bar=one('header .bar');
   bar?.insertAdjacentHTML('beforeend','<button type="button" class="change50" title="Settings · Appearance" aria-label="Branding and experience">'+icon('paint')+'<span>Appearance</span></button>');
   one('.change50')?.addEventListener('click',()=>open('brand'));
   D.addEventListener('click',e=>{let x=e.target.closest('[data-owner50]');if(x){e.preventDefault();open(x.dataset.owner50)}},true)
 }
 if('IntersectionObserver' in window)watch=new IntersectionObserver(items=>{items.forEach(t=>t.target.classList.toggle('visible50',t.isIntersecting));motion()});
 D.addEventListener('visibilitychange',()=>{motion();if(!D.hidden&&prefs.timeZone==='auto'&&timezone('auto')!==zone)apply(prefs)});
 media.addEventListener?.('change',motion);navigator.connection?.addEventListener('change',motion);
 D.addEventListener('keydown',e=>{if(e.key==='Escape'||e.key==='Tab')videoEnd?.()});
 const interact=()=>{wasIntent=true;videoEnd?.()};
 // Collapsing the inline film before pointerup can move a match tile out
 // from under the pointer. Dismiss once the click has a stable target.
 D.addEventListener('pointerdown',e=>{if(!e.target.closest?.('.intro50'))wasIntent=true},true);
 D.addEventListener('click',e=>{if(!e.target.closest?.('.intro50'))interact()},true);
 D.addEventListener('pointercancel',interact,true);
 D.addEventListener('keydown',e=>{if(!e.target.closest?.('.intro50'))interact()},true);
 D.addEventListener('wheel',interact,{passive:true});
 D.addEventListener('click',e=>{if(e.target.closest('[data-film51]')){videoEnd?.();intro(true)}});
 D.addEventListener('visibilitychange',()=>{if(D.hidden)videoEnd?.()});
 addEventListener('pagehide',()=>videoEnd?.());
 addEventListener('pageshow',e=>{if(e.persisted)sync()});
 apply(prefs);observe();
 if(!visitor){
   const body=one('#main');if(body){adorn(body);let queued=false;
   new MutationObserver(changes=>{if(!queued&&changes.some(x=>[...x.addedNodes].some(y=>y.nodeType===1&&y.tagName!=='svg'))){
    queued=true;requestAnimationFrame(()=>{queued=false;adorn(body)})
   }}).observe(body,{childList:true,subtree:true})}
 }
 Promise.race([sync(),new Promise(r=>setTimeout(r,1400))]).then(()=>{if(!dialog.open)intro()})
}
window.CG50={get centre87(){return site.centre87||{}},adorn,icon,spark,time,open,observe,sync,logout,registry,timezone,get zone(){return zone},get settings(){return prefs},get active(){return site.reviewer}};
D.addEventListener('DOMContentLoaded',wire,{once:true});
})();
