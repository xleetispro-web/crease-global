"""No real paid or unauthenticated connections. Synthetic timeline and temporary owner profile."""
import json,unittest,os,time,sqlite3,shutil,subprocess
from datetime import datetime,timezone
from unittest.mock import patch
from contextlib import closing
import test_activation as auth
from test_gemini_live import Response
import core,activation,worker,radar19 as rd

def iso(dt=0):return datetime.fromtimestamp(time.time()+dt,timezone.utc).isoformat()
def payload():
    return dict(sport_event=dict(id='sr:sport_event:999'),coverage=dict(sport_event_property={'level':'advanced'}),
        sport_event_conditions=dict(pitch_info=dict(grass_cover='light',pitch_moisture='unknown')),
        timeline=[dict(type='period_start'),dict(type='ball',id=9,time=iso(-10),
         batting_params=dict(shot_type='drive',connect='outside_edge',trace=False,angle_traversed=200,striker=dict(id='sr:player:6')),
         bowling_params=dict(pitch_x=0,pitch_y=20,delivery_type='slower',bowling_end='screen_end',beat_bat=False),
         commentary=[{'text':'Synthetic private observation'}]),dict(type='wicket',id=10,time=iso(-1),batting_params=dict(connect='poor'))])

class Timeline(unittest.TestCase):
    send=auth.OwnerSetup.send
    sign=auth.OwnerSetup.sign
    setup_request=auth.OwnerSetup.setup_request
    def setUp(self):
        auth.OwnerSetup.setUp(self)
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE='0'))
        self.enterContext(patch.dict(worker.NEXT_REQUEST,{},clear=True))
        self.enterContext(patch.object(worker,'addresses',return_value=['8.8.8.8']))
        self.http=self.enterContext(patch.object(worker,'DirectTLS')).return_value
        activation.credential(core.DATA,'sportradar',self.sample)
        self.cfg=dict(match='sr:match:99',event='sr:sport_event:999',plan='trial',expires=iso(3200),rights_ref='synthetic',
                      limit=3,hour=2,approved=True,included=True)
        self.status=dict(action='radar19',op='status')
        self.probe=dict(action='radar19',op='probe',confirm=True)
        self.set_daily(6)
    def set_daily(self,n):
        self.setup_request(dict(action='configure',kind='limit',config=dict(daily=n)))
    def allow(self,code=200,**kw):
        return self.setup_request(dict(action='radar19',op='approve',cfg={**self.cfg,**kw}),code)['radar' if code==200 else 'error']
    def mock(self,obj,http=200):
        self.http.getresponse.return_value=Response(json.dumps(obj).encode(),http)
    def test_auth_approval_no_egress(self):
        self.send(self.status,401)
        self.setup_request(self.probe,400)
        self.allow(400,match='sr:match:9?token=x')
        self.allow(400,rights_ref=self.sample)
        self.allow(400,included=False)
        self.allow(400,limit=1001)
        self.allow(400,expires=iso(-1))
        self.allow(400,approved=False)
        self.assertEqual(self.allow()['status'],'Approved')
        self.setup_request(dict(action='radar19',op='disable',confirm=True))
        self.setup_request(self.probe,400)
        self.http.request.assert_not_called()
    def test_response_scope_quota_and_redaction(self):
        p=payload();p['timeline'][1]['commentary'][0]['text']=self.sample
        self.mock(p);self.allow()
        res=self.setup_request(self.probe)['radar']['probe']
        self.assertEqual(res['http'],200)
        self.assertEqual(res['delivery_events'],2)
        self.assertEqual(res['counts']['edge'],1)
        self.assertEqual(res['counts']['pitch_xy'],1)
        self.assertEqual(res['counts']['commentary'],1)
        self.assertEqual(res['counts']['trace'],1)
        self.assertEqual(res['counts']['beat_bat'],1)
        self.assertEqual(res['level'],'advanced')
        self.assertFalse(res['fields']['pitch_moisture'])
        self.assertTrue(res['times_in_order'])
        self.assertFalse(res['independent'])
        self.assertEqual(res['weight'],0)
        self.assertNotIn(self.sample,(core.DATA/rd.CONFIG).read_text())
        self.assertEqual(self.http.request.call_args.args,('GET','/cricket-t2/en/matches/sr:match:99/timeline.json'))
        with core.db() as db:
            self.assertEqual(worker.general_calls(db),1)
            self.assertEqual(db.execute("select calls from call_costs where service='sportradar'").fetchone()[0],1)
        self.setup_request(self.probe,400)
        self.http.request.assert_called_once()
    def test_prepaid_requires_budget_and_daily(self):
        self.allow(plan='prepaid')
        self.setup_request(self.probe,400)
        self.set_daily(0);self.allow()
        self.setup_request(self.probe,400)
        self.set_daily(3)
        with core.db() as db:db.execute('update live_controls set paused=1')
        self.setup_request(self.probe,400)
        self.http.request.assert_not_called()
    def test_grant_rotated(self):
        self.allow()
        activation.credential(core.DATA,'sportradar','dummy_replacement_key')
        self.assertEqual(self.setup_request(self.status)['radar']['status'],'Reapproval required')
        self.setup_request(self.probe,400)
        self.http.request.assert_not_called()
    def test_throttled(self):
        self.allow();self.mock({},429)
        self.assertEqual(self.setup_request(self.probe)['radar']['probe']['http'],429)
        self.assertGreater(worker.NEXT_REQUEST[rd.HOST],time.monotonic()+30)
        self.http.request.assert_called_once()
    def test_schema_guards(self):
        obj=payload()
        with self.assertRaises(activation.Problem):rd.profile(obj,'sr:sport_event:1',time.time())
        obj['timeline'][-1]['id']=9
        with self.assertRaises(activation.Problem):rd.profile(obj,self.cfg['event'],time.time())
        obj['timeline'][-1]['id']=10
        obj['timeline'][-1]['time']=iso(-100)
        self.assertFalse(rd.profile(obj,self.cfg['event'],time.time())['times_in_order'])
    def test_rolling_counter(self):
        self.allow(limit=1)
        rd._reserve(self.cfg,time.time()-300)
        self.setup_request(self.probe,400)
        self.http.request.assert_not_called()
    @unittest.skipUnless(shutil.which('node'),'Use Node for the timeline panel')
    def test_private_ui(self):
        code="""
import assert from 'node:assert/strict'
import {mount} from './radar19.js'
let obj={key:'Missing',status:'Off'},root={isConnected:true,addEventListener(){}}
globalThis.fetch=async(u,o)=>{assert.equal(u,'/api/activation');assert.equal(JSON.parse(o.body).op,'status');return {ok:true,json:async()=>({radar:obj})}}
const ui={note:String,panel:(k,v)=>v,chip:String,stat:String,toast:e=>{throw Error(e)}}
await mount(root,ui)
assert(root.innerHTML.includes('Save the encrypted'))
assert(!root.innerHTML.includes('name="secret"'))
obj={key:'Saved',status:'Approved',expires:new Date().toISOString()}
await mount(root,ui)
assert(root.innerHTML.includes('Test one timeline')&&root.innerHTML.includes('Disable diagnostic'))
"""
        subprocess.run(['node','--input-type=module','-e',code],check=True)
