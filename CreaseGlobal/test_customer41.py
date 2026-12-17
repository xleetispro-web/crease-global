"""Public-only bundle, fixture and branding checks. Run with local assets, no network."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent
PUBLIC=['customer41.html','customer41.js','publicmatch41.js','probability41.js','customer41.css','publicbase41.css','match40.css']
DISALLOWED=re.compile(r'(?i)\b(?:owners?|admin\w*|training|dashboard|workspace|research|debugging)\b|/api/(?:desk|activation|owner-password)|/admin|/(?:app|desk40|beta23|training28|forecast17|major-ui)\.js|open dashboard|private view|access key|api setup|api configuration|historical replay|invitation code|localhost:|reviewCase')


class CustomerAssets(unittest.TestCase):
    def test_asset_boundary(self):
        for path in PUBLIC:
            body=(ROOT/path).read_text('utf8')
            self.assertFalse(DISALLOWED.search(body),path)
            if path.endswith('.js'):
                for name in re.findall(r"""import\(['"]/(.*?)['"]\)""",body):
                    self.assertIn(name,PUBLIC)
        document=(ROOT/'customer41.html').read_text('utf8')
        self.assertIn('src="/customer41.js"',document)
        self.assertNotIn('<script>',document)
        self.assertNotIn('src="http',document)

    def node(self,script):
        if not shutil.which('node'):self.skipTest('Node unavailable')
        p=subprocess.run(['node','--input-type=module','-e',script],cwd=ROOT,capture_output=True,text=True,
                         encoding='utf8',timeout=15)
        self.assertEqual(p.returncode,0,p.stderr[-700:])

    def test_premium_and_account(self):
        self.node(r"""
import assert from 'node:assert/strict'
import {memberPage,siteOptions} from './customer41.js'
const site=siteOptions()
for(const premium of [false,true]){
 const x={name:'One Name',email:'test@example.invalid',remaining:2,used:1,verified:true,premium,price:199,expires:2000000000,history:[]}
 const clean=memberPage('Premium',x,site)
 for(const special of [{owner:true},{role:'owner'},{admin:true}]){
  assert.equal(memberPage('Premium',{...x,...special},site),clean)
  assert.equal(memberPage('My Account',{...x,...special},site),memberPage('My Account',x,site))
 }
 assert.match(clean,/₹199/)
 assert.match(clean,premium?/Premium plan/:/2 free matches left/)
 assert.doesNotMatch(clean,/data-action="checkout"/)
 assert.match(memberPage('Premium',{...x,price:271,checkout:true},site),/₹271/)
 assert.match(memberPage('Premium',{...x,checkout:true},site),/data-action="checkout"/)
}
""")

    def test_public_website_settings(self):
        self.node(r"""
import assert from 'node:assert/strict'
import {featureBlocks,siteOptions} from './customer41.js'
const nav=['Premium','Live','Upcoming','Results','Home']
const p=siteOptions({nav,version:7,theme:'dark',font:'serif',accent:'#112233',layout:'compact',image:true,logo:true,
 banner:'New season',heading:'Your cricket',announcement:'Match day',component:'cta',label:'Get Premium',detail:'New fixtures'})
assert.deepEqual(p.nav,[...nav,'My Account'])
const html=featureBlocks(p)
for(const part of ['New season','Your cricket','Match day','Get Premium','New fixtures','/banner.png?v=7','data-page="Premium"'])assert(html.includes(part),part)
assert.match(featureBlocks({...p,component:'faq'}),/<details/)
assert.match(featureBlocks({...p,component:'note'}),/New fixtures/)
const malformed=siteOptions({nav:['Other'],font:'toString',heading:'<One>',accent:'url(bad)',logo:'file',version:'17',image:'bad'})
assert.equal(malformed.accent,'')
assert.equal(malformed.image,false)
assert.equal(malformed.logo,false)
assert.equal(malformed.version,0)
assert.equal(malformed.font,siteOptions().font)
assert.deepEqual(malformed.nav,siteOptions().nav)
assert.match(featureBlocks(malformed),/&lt;One&gt;/)
""")

    def test_late_innings_and_hidden_invalid_windows(self):
        self.node(r"""
import assert from 'node:assert/strict'
import {outlook41,shares40,recent40,timeline35,conditions41} from './probability41.js'
const ui={esc:s=>String(s??'').replaceAll('<','&lt;')}
const f={status:'Live',innings:1,commentary:[{slot:'1.4',legal:false,wide:true,runs:1,result:'Wide',batter:'A',bowler:'B'}]}
const d={replay:false,state:{remaining:15,legal:105,score:155,unit:6,current:4,wickets:3},
 joint:{wicket:.041},match:{},outlook:{},rows:{2:{value:17.8},3:{value:21.4},current:{value:4.8},
   innings:{value:181.4},ball:{value:{0:.285,1:.32,2:.09,3:.075,4:.13,6:.09,other:.01}}},
 checkpoints:{10:{kind:'actual',value:75},18:{kind:'held',simulation:{mean:160}},20:{kind:'reviewed',value:181.4}}}
const html=outlook41(ui,d,f)
for(const k of ['Sixth Sense AI','Why this prediction?','Next delivery','This over','Next 2 overs','Over 10','Over 20','Final team score','4.1%'])assert(html.includes(k),k)
assert.doesNotMatch(html,/Next 3 overs|Next 5 overs|Over 18|Next complete over|Match winner|simulation|undefined|NaN/)
assert.doesNotMatch(outlook41(ui,{...d,replay:true},f),/Next delivery|Next 2 overs/)
const parts=shares40([.33333,.33333,.33334])
assert(Math.abs(parts.reduce((x,y)=>x+y,0)-100)<.00001)
for(const values of [[.4],[.9,.9],[-.2,1.2],[]])assert.equal(shares40(values),null)
assert.equal(recent40(ui,f).match(/mx-blank/g).length,3)
assert.match(timeline35(ui,f),/B to A/)
assert.match(conditions41(ui,{weather:[{received:1,valid:1}]}),/stale/)
""")

    def test_feed_gates_and_clean_match_cards(self):
        self.node(r"""
import fs from 'node:fs'
import assert from 'node:assert/strict'
const src=fs.readFileSync('publicmatch41.js','utf8').replace("'/probability41.js'",JSON.stringify(new URL('./probability41.js',import.meta.url).href))
const {game40,openMatches}=await import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'))
let requests=0
globalThis.document={addEventListener(){},removeEventListener(){}}
globalThis.fetch=()=>{requests++;throw Error()}
const body={querySelectorAll:()=>[]},box={isConnected:true,querySelector:()=>body,addEventListener(){}}
const ui={root:{isConnected:true,firstElementChild:box},esc:s=>String(s??'').replaceAll('<','&lt;'),live:false}
const page=await openMatches({...ui,owner:true})
assert.match(body.innerHTML,/Scores are currently unavailable/)
assert.doesNotMatch(body.innerHTML,/owner|private|dashboard|training|research|replay|unlock/i)
assert.equal(requests,0)
page.dispose()
const f={id:24,teams:['<A>','<B>'],status:'Live',received:Date.now()/1000,stamp:Date.now()/1000,interrupted:true}
assert.match(game40(ui,f),/Break in play/)
assert.doesNotMatch(game40(ui,f),/<A>|<B>/)
assert.match(game40(ui,{...f,received:0}),/Delayed/)
""")
