"""Synthetic clocks and isolated recorded match prefixes. No provider connections."""
import json,shutil,unittest,subprocess
import public20,test_major_schedule as sched

class Screen35(unittest.TestCase):
    setUp=sched.Scheduler.setUp
    poll=sched.Scheduler.poll

    def test_order_and_corrections(self):
        events=[dict(seq=i+1,batter='A',bowler='B',runs=int(i!=0),legal=i not in (1,2),noball=i==2,wide=i==1,commentary='UNLICENSED') for i in range(9)]
        f=dict(status='Live',format='ODI',consistent=True,innings=2,legal=7,events=events)
        lines=public20.delivery_lines(f)
        self.assertEqual([e['slot'] for e in lines],['0.1','0.2','0.2','0.2','0.3','0.4','0.5','0.6','1.1'])
        self.assertNotIn('UNLICENSED',json.dumps(lines))
        self.assertIn('Wide',lines[1]['result'])
        events[3]['runs']=4
        self.assertEqual(public20.delivery_lines(f)[3]['result'],'4 runs')
        for fields in (dict(changed=True),dict(consistent=False),dict(events=events[1:]),dict(legal=4)):
            self.assertFalse(public20.delivery_lines(dict(f,**fields)))

    @unittest.skipUnless(shutil.which("node"),"Optional browser-component checks")
    def test_email_form(self):
        script="""import {entry} from './beta23.js'
import assert from 'node:assert/strict'
const sent=[]
let mail=false,button=null
globalThis.document={createElement:()=>({})}
globalThis.fetch=async(url,o)=>{assert.equal(url,'/api/beta');sent.push(JSON.parse(o.body));return {ok:true,json:async()=>({mail35:mail})}}
globalThis.setTimeout=()=>{}
const status={},form={elements:{email:{value:'test@example.org',reportValidity:()=>true,closest:()=>({after:b=>button=b})}},querySelector:()=>status}
const root={replaceChildren(e){this.firstElementChild=e},querySelectorAll:()=>[],querySelector:()=>form}
for(const mode of ['signup','reset']){
 mail=false;button=null
 await entry({root,note:String},mode)
 assert.equal(button,null)
 assert(root.innerHTML.includes(mode==='signup'?'Invitation code':'Owner-issued'))
 mail=true
 await entry({root,note:String},mode)
 assert(root.innerHTML.includes('name="code" required'))
 await button.onclick()
 assert.deepEqual(sent.at(-1),{op:'mail35',purpose:mode,email:'test@example.org'})
 assert(status.textContent.includes('If eligible'))
}
"""
        subprocess.run(['node','--input-type=module'],input=script,text=True,check=True)

    def test_readers(self):
        game=sched.GAMES[0]
        self.poll([sched.recorded(game,40,self.start)])
        q=dict(action='matchCentre',filter='Live',fixture=game,page=1)
        with self.assertRaises(PermissionError):public20.beta(q)
        for i in range(3):
            d=public20.beta(q,live=True,access=dict(unlocked=True,premium=True),experimental=True)['major']['detail']
            self.assertEqual(len(d['commentary']),12)
            self.assertEqual(d['commentary'][-1]['slot'],'6.4')
            self.assertFalse({'events','results30','six29','proof','engines'}&set(d['review']))
        self.assertEqual(self.fetch.call_count,1)
        if shutil.which('node'):
            s="""import {betaForecast,sense35,timeline35} from './forecast17.js'
const ui={note:String,esc:String,stat:(a,b)=>a+b,chip:String,table:(_,r)=>JSON.stringify(r),panel:(a,b)=>a+b}
const d="""+json.dumps(d)+"""
const html=betaForecast(ui,d.review)+timeline35(ui,d)
for(const k of ['Sixth Sense AI','Why this prediction?','Live commentary','Generated from scoring events','Provider commentary text unavailable'])if(!html.includes(k))throw Error(k)
if(html.includes('Research only')||html.includes('log loss'))throw Error('technical data')
const pre=sense35(ui,{status:'Upcoming',ground:{matches:17,rpo:8.5}},null)
if(!pre.includes('17 historical matches'))throw Error('pregame prior')
"""
            subprocess.run(['node','--input-type=module'],input=s,text=True,check=True)
