"""Run customer rendering and preference logic offline on explicitly synthetic data."""
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parent

@unittest.skipUnless(shutil.which("node"),"Node.js required for browser logic")
class Customer(unittest.TestCase):
    def run_js(self,program):
        run=subprocess.run(["node","--input-type=commonjs","-e",r"""
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const node={addEventListener(){},dataset:{},setAttribute(){},append(){},querySelectorAll(){return []}};
node.dispatchEvent=()=>true;node.body=node;node.createElement=()=>({...node});
global.window=global;
global.document={...node,documentElement:node,getElementById:()=>node,querySelector(){return null}};
global.location={search:'',pathname:'/guest/match/111',hash:''};
global.addEventListener=()=>{};
global.fetch=()=>{throw Error('Rendering must not fetch data')};
global.setInterval=()=>{};
function viewer(){
  const source=fs.readFileSync('view34.js','utf8');
  const end=source.lastIndexOf('  refresh();');
  assert(end>=0);
  return Function('return '+source.slice(0,end)+
   'return {detail,projected53,matchup53,checkpoint53,ahead47,sixth47,roles54,quality54,numbers47,retryAfter,set:(v)=>{data=v;syncAt=performance.now()}};})();')()
}
"""+program],cwd=ROOT,text=True,encoding='utf-8',capture_output=True,timeout=12)
        self.assertEqual(run.returncode,0,run.stderr[-1200:])

    def test_next_roles_and_score_continuity(self):
        self.run_js(r"""
const v=viewer();v.set({now:100,until:300});
const a={id:'sample',basis:{snapshot:'verified',score:41,wickets:2},innings:1,published:98,expires:135,reference52:'q1',
 attempt:19,legal:18,unit:6,remaining:102,wicket:.03,
 pulse:{id:'sample',roles:{striker:'A<',non_striker:'P&',bowler:'B'}}};
const f={id:'111',status:'Live',format:'T20',received:97,innings:1,freshUntil:130,lane52:'Ready',revision52:'q1',forecast:a,
 teams:['Red','Blue'],periods:[{team:'Red',runs:41,wickets:2,overs:'3.0'}]};
const html=v.detail(f);
assert(html.includes('A&lt;'));assert(html.includes('P&amp;'));assert(html.includes('Forecast issued'));
assert(!v.roles54({...a,id:'other'}).includes('P&amp;'));
for(const delta of [{revision52:'fixed'},{received:1},{pause:'Rain'},{revised:true},{forecast:null}]){
 const clipped=v.detail({...f,...delta});assert(clipped.includes('41/2'));
 assert(clipped.includes('Forecast unavailable'));assert(!clipped.includes('P&amp;'));assert(!clipped.includes('Team wicket'));
}
assert.equal(v.retryAfter({headers:{get:()=>'75'}}),75000);
const labels=v.quality54({weight:0,form:{grade:'Limited'},venue:{grade:'Poor',balls:90,rate:80}},true);
assert(labels.includes('Insufficient evidence'));assert(labels.includes('Less favorable'));assert(labels.includes('Batting · Venue only'));
const runs={0:.35,1:.33,2:.12,3:.02,4:.11,6:.06,other:.01};
assert(v.numbers47({...a,runs}).includes('Read its chance separately'));
assert(!v.numbers47({...a,runs:{...runs,0:.18}}).includes('bins53'));
""")

    def test_match_gates(self):
        self.run_js(r"""
const v=viewer();v.set({now:100,until:300});
const a={id:'sample',basis:{snapshot:'verified',score:41},innings:1,published:98,expires:135,reference52:'q1'};
const f={status:'Live',received:97,stamp:95,innings:1,freshUntil:130,lane52:'Ready',revision52:'q1',forecast:a};
assert.equal(v.projected53(f),a);
for(const changes of [{status:'Upcoming'},{status:'Completed'},{received:5},{pause:'rain'},{revised:true},
 {revision52:'q2'},{forecast:{...a,reference52:null}},{forecast:{...a,innings:2}},
 {forecast:{...a,published:120}},{forecast:{...a,expires:99}}]){
  assert.equal(v.projected53({...f,...changes}),null,JSON.stringify(changes));
}
""")

    def test_checkpoint_actual_and_rolling(self):
        self.run_js(r"""
const v=viewer();v.set({now:100,until:300});
const f={format:'T10'};
const a={unit:6,legal:36,remaining:24,basis:{score:44},
 marks:{6:{kind:'actual',value:44},10:{kind:'reviewed',value:72},12:{kind:'reviewed',value:88}}};
const marks=v.checkpoint53(f,a);assert(marks.includes('>44<'));assert(marks.includes('>72.0<'));
assert(!marks.includes('At 12'));assert(!marks.includes('At 15'));assert(!marks.includes('At 20'));
assert(!v.checkpoint53(f,{...a,legal:35}).includes('>44<'));
assert(!v.checkpoint53(f,{...a,legal:60}).includes('>72.0<'));
assert(!v.checkpoint53(f,{...a,marks:{10:{kind:'shadow',value:72}}}).includes('>72.0<'));
assert.equal(v.checkpoint53({format:'Test'},a),'');
assert.equal(v.checkpoint53({format:'Hundred'},{...a,unit:5}),'');
const odi={...a,remaining:264};const key='data-choice="rolling" data-key="20"';
assert(!v.ahead47({format:'ODI'},odi).includes(key));
odi.windows={20:{runs:98}};
assert(v.ahead47({format:'ODI'},odi).includes(key));
""")

    def test_cgim_release_shape(self):
        self.run_js(r"""
const v=viewer();
const matrix53={status:'Descriptive',weight:0,edge:'Bowler edge',phase:'middle',attempts:45,
  legal:42,runs:16,why:['<script>x</script>','2 wickets.'],dotInterval:[.2,.6],xiPairs:44,
  striker24:{games:15,balls:80,runs:90,strikeRate:112.5},cutoff:'2026-10-10'};
const a={id:'f',pulse:{id:'f',roles:{striker:'A',bowler:'B'},matrix53}};
const raw=v.matchup53(a);
assert(raw.includes('Bowler edge'));assert(raw.includes('20.0%'));assert(raw.includes('SR 112.5'));
assert(!raw.includes('<script>'));assert(raw.includes('&lt;script&gt;'));
assert.equal(v.matchup53({...a,id:'other'}),'');
for(const m of [{...matrix53,status:'Withheld'},{...matrix53,weight:1},null]){
 assert(!v.matchup53({id:'f',pulse:{...a.pulse,matrix53:m}}).includes('Bowler edge'));
}
""")

    def test_guest_storage_and_explicit_review_state(self):
        self.run_js(r"""
const bag=new Map();global.localStorage={getItem:k=>bag.get(k),setItem:(k,v)=>bag.set(k,v),removeItem:k=>bag.delete(k)};
global.matchMedia=()=>({matches:false});
const site={version:2,motionMode:'system',introMode:'first-session',favorites:[],saveData:false,
  compactView:false,themeId:'obsidian-gold',timeZone:'auto',language:'hi',clockFormat:'auto',disabled:[],reviewer:true};
document.currentScript={dataset:{surface:'visitor',site:JSON.stringify(site)}};
let source=fs.readFileSync('look50.js','utf8');
const cut=source.indexOf("D.addEventListener('DOMContentLoaded',wire");
assert(cut>0);
const prefs=Function('return '+source.slice(source.indexOf('(()=>{'),cut)+'return {guest,saveGuest};})();')();
const input={...site,saveData:true,compactView:true,themeId:'pearl-platinum',timeZone:'Europe/Paris',favorites:['One'],motionMode:'reduced',privateField:'hidden'};
prefs.saveGuest(input);const read=prefs.guest();
assert.equal(read.timeZone,'Europe/Paris');assert.equal(read.themeId,'pearl-platinum');assert.deepEqual(read.favorites,['One']);
assert(read.saveData&&read.compactView);assert(!JSON.stringify([...bag]).includes('hidden'));
bag.set('crease.guest.appearance.v3','{"version":2,"motionMode":"forged","timeZone":"invalid / value","favorites":[3]}');
assert.equal(prefs.guest().timeZone,'auto');assert.deepEqual(prefs.guest().favorites,[]);
prefs.saveGuest(null);assert.equal(prefs.guest().themeId,'obsidian-gold');
const v=viewer();
const check={forecast:'f',count:5,role:'Reviewer',weight:0,status:'WARNING',spread:.02,limits:['A','B']};
const a={id:'f',insight50:check,unit:6,basis:{score:45,wickets:1},legal:34};
assert(v.sixth47({},a,'Waiting').includes('Review warning'));
check.status='BLOCKED';assert(!v.sixth47({},a,'Waiting').includes('review50'));
check.status='CHECKS PASSED';assert(v.sixth47({},a,'Waiting').includes('Review complete'));
check.forecast='other';assert(!v.sixth47({},a,'Waiting').includes('review50'));
""")
