"""Offline HTTP checks in an isolated Windows profile. No actual supplier accounts."""
import json,os,shutil,sqlite3,subprocess,time,unittest
from unittest.mock import patch
from contextlib import closing
from email.utils import formatdate
import activation as auth,core,worker,radar19 as rd,major_http as h,test_activation
from test_gemini_live import Response
import test_radar19 as radar

class Coverage(unittest.TestCase):
    send=test_activation.OwnerSetup.send
    sign=test_activation.OwnerSetup.sign
    setup_request=test_activation.OwnerSetup.setup_request
    def setUp(self):
        test_activation.OwnerSetup.setUp(self)
        self.enterContext(patch.dict(os.environ,CREASE_OFFLINE='0'))
        self.enterContext(patch.dict(worker.NEXT_REQUEST,{},clear=True))
        self.enterContext(patch.object(worker,'addresses',return_value=['8.8.8.8']))
        self.enterContext(patch.object(h,'STOP',time.time()+4000))
        self.http=self.enterContext(patch.object(worker,'DirectTLS')).return_value
        self.status={'action':'coverage20'}
        self.test={'action':'majorCheck20','confirm':True,'included':True}
        self.setup_request(dict(action='configure',kind='limit',config=dict(daily=6)))

    def test_auth_and_access(self):
        user=self.setup_request(dict(op='add',name='ExampleViewer'),path='/api')['token']
        viewer=self.sign(user)
        for q in (self.test,self.status):
            self.send(q,401)
            self.send(q,403,viewer)
            self.setup_request(q|{'host':'elsewhere.invalid'},400)
        self.setup_request(self.test,400)
        self.setup_request(self.test|{'included':False},400)
        self.setup_request(self.test|{'confirm':False},400)
        self.http.request.assert_not_called()
        status=self.setup_request(self.status)
        c=status['coverage']
        self.assertEqual(c['major']['counts']['Live'],0)
        self.assertEqual(c['radar']['key'],'Missing')
        self.assertIn('ai',c)
        self.assertIn('rss',c)
        self.assertNotIn('queue',c)
        self.assertNotIn('headlines',c['rss'][0])
        self.assertEqual(c['budget']['cap'],9000)
        self.assertEqual(c['budget']['gemini']['cap'],500)
        self.http.request.assert_not_called()
        if shutil.which('node'):
            code="""
import assert from 'node:assert/strict'
import fs from 'node:fs'
import {openSetup} from './activation.js'
const data=JSON.parse(fs.readFileSync(0,'utf8'))
globalThis.fetch=async(_u,o)=>{assert.equal(JSON.parse(o.body).action,'coverage20');return {ok:true,status:200,json:async()=>data}}
let box={addEventListener(){},querySelector(){return null}}
const mount=await openSetup({panel:(k,v)=>k+v,title:String,esc:String,note:String,chip:String,stat:(k,v)=>k+v,table:(k,v)=>JSON.stringify(v)})
mount({firstElementChild:box})
for (const field of ['API Setup & Coverage','type="password"','Save &amp; test once','₹9,000','₹7,200','₹500','Timeline checks','Gemini, RSS &amp; weather'.replace('&amp;','&')])assert(box.innerHTML.includes(field),field)
"""
            subprocess.run(['node','--input-type=module','-e',code],input=json.dumps(status),text=True,check=True)

    def test_manual_one_page_and_redaction(self):
        cred={'action':'saveKey','kind':'sportmonks','secret':self.sample}
        self.setup_request(cred)
        pin=h.pin(core.DATA)
        self.setup_request(cred)
        self.assertEqual(pin,h.pin(core.DATA))
        body=dict(data=[dict(balls=[dict(score={'id':4}),{}],batting=[1],bowling=[1],player='synthetic name')])
        self.http.getresponse.return_value=Response(json.dumps(body).encode())
        response=self.setup_request(self.test)
        self.assertEqual(response['diagnostic']['with_score'],1)
        self.assertEqual(response['diagnostic']['deliveries'],2)
        self.assertEqual(response['diagnostic']['scorecards'],1)
        self.assertFalse(response['coverage']['major']['enabled'])
        self.assertNotIn('synthetic name',json.dumps(response))
        self.setup_request(self.test,400)
        self.http.request.assert_called_once()

    def test_shared_stop(self):
        auth.credential(core.DATA,'sportmonks',self.sample)
        self.setup_request(dict(action='configure',kind='limit',config=dict(daily=0)))
        self.setup_request(self.test,400)
        self.http.request.assert_not_called()

    def test_trial_meter_and_expiry(self):
        now=time.time()
        cfg=dict(match='sr:match:99',event='sr:sport_event:99',plan='trial',expires=radar.iso(3600),rights_ref='mock',
                 limit=1000,hour=25,approved=True,included=True)
        # Reject expired grants. The owner's actual expiry replaces the former artificial 30-day maximum.
        with self.assertRaises(auth.Problem):rd._validated(cfg|{'expires':radar.iso(-60)},now)
        rd._validated(cfg|{'expires':radar.iso(30.5*86400)},now)
        for i in range(3):rd._reserve(cfg|dict(match='sr:match:'+str(i+1)),now-5000+i*100)
        meter=rd.counters(cfg,now)
        self.assertEqual((meter['reserve'],meter['attempts'],meter['available']),(50,3,0))
        with self.assertRaises(auth.Problem):rd._reserve(cfg,now)
        cfg.update(match='sr:match:2')
        for i in range(17):rd._reserve(cfg,now-2000+i*50)
        with self.assertRaises(auth.Problem):rd._reserve(cfg,now)
        self.assertEqual(rd.counters(cfg,now+31*86400)['available'],20)
        self.http.request.assert_not_called()

    def test_pair_counter_and_http_date(self):
        now=time.time()
        cfg=dict(match='sr:match:99',plan='trial',limit=3,hour=5)
        rd._reserve(cfg,now-200)
        with closing(sqlite3.connect(rd._path())) as db,db:
            db.execute('insert into attempts values (?,?)',('match',now-100))
        with self.assertRaises(auth.Problem):rd._reserve(cfg,now)
        rd._cooldown(formatdate(now+420,usegmt=True))
        meter=rd.counters(cfg,now)
        self.assertGreater(meter['wait_until'],now+415)
        self.assertEqual((meter['used'],meter['reserve'],meter['available']),(2,1,0))
        self.http.request.assert_not_called()
