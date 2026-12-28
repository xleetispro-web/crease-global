"""Offline beta projections, no provider activity."""
import json,unittest,subprocess,shutil
from unittest.mock import patch
import public20,test_major_schedule as sched

class BetaScreen(unittest.TestCase):
    setUp=sched.Scheduler.setUp
    poll=sched.Scheduler.poll
    def test_scopes_cache_and_render(self):
        import review17
        public20._demo23.cache_clear()
        q=dict(action='reviewCase',sample='late')
        for sample in ('pitch','odi'):
            with self.assertRaises(PermissionError):public20.beta(dict(q,sample=sample))
        with patch.object(review17,'replay',wraps=review17.replay)as replay:
            doc=public20.beta(q)['review']
            self.assertEqual(doc['state']['remaining'],49)
            self.assertNotIn('12',doc['rows'])
            self.assertIn('12',doc['checkpoints'])
            self.assertNotIn('simulation',doc['checkpoints']['15'])
            for k in ('slots','engines','language','votes','proof','experiment','review_status','evidence_refs'):
                self.assertNotIn(k,doc)
            for _ in range(10):self.assertEqual(doc,public20.beta(q)['review'])
            replay.assert_called_once()
        self.assertTrue(public20.beta(q,experimental=True)['review']['slots'])
        self.fetch.assert_not_called()
        if shutil.which('node'):
            script="""import {betaForecast,betaConditions} from './forecast17.js'
const ui={note:String,esc:String,stat:(a,b)=>a+b,chip:String,table:(_,r)=>JSON.stringify(r),panel:(a,b)=>a+b}
const sample="""+json.dumps(doc)+"""
const html=betaForecast(ui,sample)
const edge=structuredClone(sample)
edge.state.remaining=5*edge.state.unit
edge.rows['5']={value:40.7}
edge.rows.innings={value:161.9}
const last=betaForecast(ui,edge)
if(html.includes('separate estimates')||!last.includes('separate estimates')||last.includes('Projected score after'))throw Error('ambiguous end of innings')
delete edge.rows.innings
const single=betaForecast(ui,edge)
if(single.includes('separate estimates')||!single.includes('Projected score after'))throw Error('missing innings model')
for(const s of ['11.5 ov','49 legal balls remain','Local review','Next 5 overs','Sessions & checkpoints','40.6','112.6'])if(!html.includes(s))throw Error(s)
if(html.includes('Engines')||html.includes('simulation'))throw Error('unexpected detail')
if(!betaConditions(ui,{weather:[{valid:1,received:1}]}).includes('stale'))throw Error('age check')
"""
            subprocess.run(['node','--input-type=module'],input=script,text=True,check=True)
    def test_live_projection(self):
        key=sched.GAMES[0]
        self.poll([sched.recorded(key,40,self.start)])
        q=dict(action='matchCentre',page=1,fixture=key,filter='Live')
        with self.assertRaises(PermissionError):public20.beta(q)
        d=public20.beta(q,live=True,access=dict(unlocked=True,premium=True))['major']['detail']
        for k in ('weather','diagnostics','events','lineup','research','pitch','audit19','recovery'):self.assertNotIn(k,d)
        self.assertFalse(d['review']['replay'])
        self.assertNotIn('engines',d['review'])
        self.assertIn('weather',public20.beta(q,live=True,access=dict(unlocked=True,premium=True),weather=True)['major']['detail'])
        self.assertEqual(self.fetch.call_count,1)
