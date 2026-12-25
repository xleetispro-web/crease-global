"""Historical evidence and isolated auth/failure checks. No calls to providers or live profile."""
import json, unittest, time, subprocess, shutil
from unittest.mock import patch
import core, world, ai_checks as checks, ai_health as health, engine_rules as rules
import engine_global as eg, intelligence, test_activation as auth, live_validation as lv

class Health(unittest.TestCase):
    send=auth.OwnerSetup.send
    sign=auth.OwnerSetup.sign
    setup_request=auth.OwnerSetup.setup_request
    def setUp(self):
        auth.OwnerSetup.setUp(self)
        self.q={'action':'engineHealth'}
    def test_route_owner_no_study_no_network_no_secrets(self):
        self.send(self.q,401)
        self.setup_request(self.q,403,HTTP_ORIGIN='https://example.org')
        token=self.setup_request(dict(op='add',name='HealthViewer'),path='/api')['token']
        self.send(self.q,403,self.sign(token))
        self.setup_request(self.q|{'fixture':1},400)
        def evidence():
            with core.db() as c:
                return {t:list(map(tuple,c.execute('select * from '+t))) for t in
                 ['usage','sm_publication','sm_shadow','live_receipts','live_decisions','predictions']}
        before=evidence()
        out=self.setup_request(self.q)['engineHealth']
        encoded=json.dumps(out,allow_nan=False)
        self.assertNotIn(self.private,encoded)
        self.assertNotIn(token,encoded)
        self.assertFalse(out['study']['authorized'])
        self.assertEqual(out['study']['published'],0)
        self.assertEqual(out['live']['engines'],[])
        replay=out['replay']
        self.assertEqual(replay['id'],'1535465')
        self.assertEqual(replay['input']['clock'],dict(score=39,legal=29,lost=2))
        self.assertEqual(replay['metrics']['n'],24)
        self.assertEqual([x['name'] for x in replay['engines']],list(eg.NAMES))
        self.assertEqual([x['name'] for x in replay['modules']],out['module_names'])
        self.assertEqual(len(replay['modules']),18)
        self.assertEqual({r['name'] for r in replay['modules'] if r['status']!='PASS'},
                         {'Pitch','Experts','News','Weather','Source checks'})
        self.assertTrue(all(x['us']>=0 and x['last'] for x in replay['engines']))
        cells={x['name']:x for x in replay['horizons']}
        self.assertEqual({k for k,x in cells.items() if x['status']!='PASS'},{'20'})
        self.assertEqual(cells['20']['status'],'PARTIAL')
        self.assertIsNone(cells['20']['value'])
        self.assertIn('Too few scheduled legal balls',cells['20']['warning'])
        self.assertTrue({'ball','current','next','6','10','12','innings'}<=cells.keys())
        self.assertEqual(replay['at'],self.setup_request(self.q)['engineHealth']['replay']['at'])
        with core.db() as c:
            self.assertEqual(lv.weekly(c,core.DATA,time.time()),{'state':'Off'})
        self.assertEqual(before,evidence())
    def test_no_placeholder_or_forged_signal(self):
        self.assertIsNone(intelligence.matchup(dict(intel={'pair':{'events':0,'runs':0}}),[]))
        self.assertEqual(intelligence.verify_prediction(dict(forecast={},accepted_major={'checked':True}),[]),'Distribution error')
        obs=health.Modules()
        def fail(*a):raise ValueError('secret-sentinel')
        self.assertIsNone(obs('History',fail,dict(intel={}),[]))
        self.assertEqual(obs.rows[0]['status'],'FAIL')
        self.assertNotIn('sentinel',str(obs.rows))
    def test_engine_exception_never_replaced_with_prior(self):
        with patch.object(rules,'sequential',side_effect=ValueError('secret-sentinel')):
            r=health.replay()
        self.assertEqual([x['status'] for x in r['engines']],['PASS','PASS','FAIL','NOT TESTED','NOT TESTED'])
        self.assertNotIn('sentinel',str(r))
        self.assertNotIn('horizons',r)
        self.assertIsNone(rules.observer.get())
    def test_live_mapping_rejects_ambiguous_ids_and_wrong_city(self):
        import major_history as mh
        f=dict(teams=['West Indies W','Pakistan W'],team_ids=[75,80],league_id=261,gender='female',
               venue='Windsor Park',city='Roseau',country_id=380155,venue_id=116,team='Pakistan W')
        aliases=mh.exact_labels(f)
        self.assertEqual(aliases,dict(teams=['West Indies','Pakistan'],venue='Windsor Park, Roseau'))
        self.assertEqual(mh.model_input(f,aliases)['team'],'Pakistan')
        self.assertEqual(f['team'],'Pakistan W')
        for patch_ in [dict(league_id=1),dict(team_ids=[75,75]),dict(gender='male'),dict(team_ids=[80,75])]:
            self.assertNotIn('teams',mh.exact_labels(f|patch_))
        self.assertNotIn('venue',mh.exact_labels(f|dict(city='Other')))
    def test_live_capture_and_stale_suppression(self):
        import major_research as mr,major_live as ml,major_http as h
        from test_major_research import fixture, START
        f=fixture(9)
        self.enterContext(patch.object(h,'pin',return_value='test'))
        with core.db() as c,patch.object(time,'time',return_value=START+300) as stamp,patch.object(ml,'enabled',return_value=True):
            c.execute("insert into major_ctl values(1,'test',?,1,?,'',0,0,0,?,'Major')",(START+1000,START+300,START+300))
            c.execute("insert into major_fixtures values(111,?,'Live','International',?,'{}',?)",(START,START+300,json.dumps(f)))
            mr.observe(c,f,stamp())
            c.commit()
            stamp.return_value+=.1
            self.assertTrue(mr.publish(c,f['id']))
            c.commit()
            now=health.live_read(c)
            self.assertEqual(len(now['engines']),5)
            self.assertEqual(now['engines'][1]['status'],'PARTIAL')
            self.assertTrue(now['engines'][0]['value']>0)
            self.assertEqual(len(now['modules']),18)
            stamp.return_value+=91
            late=health.live_read(c)
            self.assertTrue(late.get('hold'))
            self.assertNotIn('trace',late)
            self.assertTrue(all('value' not in row for row in late['engines']))
            self.assertEqual(c.execute('select count(*) from live_receipts').fetchone()[0],0)
    def test_individual_votes_arithmetic_and_fail_closed(self):
        m=world.replay(health.KEY,1);b=m.pop('balls')[:health.POS];trace={}
        p,s=checks.run(m,b,False,trace)
        cfg=eg.rules(m['format'])
        score,n,lost,_,_,free,seq=eg.state(b,cfg,None)
        args=(eg.models()['T20/male'],rules.features(cfg,n,score,lost,None,seq,free),
              rules.context_keys(m['venue'],m['team'],m['competition']),rules.next_pair(b[-1],n,cfg))
        for i,fn in enumerate([rules.gradient,rules.bayesian,rules.sequential,rules.cohort,rules.contextual]):
            self.assertEqual(fn(*args),trace['engines'][i]['value'])
            self.assertEqual(fn(*args),p['engines'][i]['wicket'])
        self.assertTrue(all(trace['mix'].values()))
        p['expanded']['horizons']['ball']['value']['1']+=.02
        p['expanded']['horizons']['current']['value']+=.1
        p['expanded']['horizons']['innings']['value']+=1
        checks.verify_mixes(m,b,p,s)
        for k in ('ball','current','innings'):
            self.assertIsNone(p['expanded']['horizons'][k]['value'])
        self.assertIsNone(s['horizons']['current_total']['value'])
        p['raw_wicket']+=.01
        with self.assertRaises(ValueError):checks.decision(p,m)
    @unittest.skipUnless(shutil.which('node'),'Node unavailable')
    def test_health_screen_with_actual_owner_response(self):
        reply=self.setup_request(self.q)
        script=r"""
import fs from 'node:fs'
import assert from 'node:assert/strict'
const u=await import('data:text/javascript;base64,'+fs.readFileSync('engine-health.js').toString('base64'))
const payload=JSON.parse(fs.readFileSync(0,'utf8'))
let calls=0
globalThis.fetch=async (path,opts)=>{
 assert.equal(path,'/api/activation')
 assert.deepEqual(JSON.parse(opts.body),{action:'engineHealth'})
 assert.equal(opts.cache,'no-store')
 calls++
 return {ok:true,status:200,json:async()=>payload}
}
const box={addEventListener(){},isConnected:true}
const esc=x=>String(x).replaceAll('<','&lt;')
const view=await u.openHealth({esc,note:esc,chip:esc,stat:(a,b)=>a+esc(b),title:(a,b)=>a+b,
 panel:(a,b)=>a+b,table:(a,b)=>esc(JSON.stringify(b))})
view({firstElementChild:box})
for(const k of [...payload.engineHealth.names,...payload.engineHealth.module_names,'Weights and calibration','Historical replay','Last successful execution','No independent verification'])assert(box.innerHTML.includes(k))
assert.equal(calls,1)
let expire
let now=100000
Date.now=()=>now
globalThis.setTimeout=(fn,delay)=>{expire=fn;return 17}
payload.engineHealth.live={kind:'Sportmonks',expires:110,engines:[{name:'Gradient boosting',status:'PASS',
  value:0.291234,last:92,at:92,us:12.5,inputs:{vector:[99]}}]}
box.isConnected=true
view({firstElementChild:box})
assert(box.innerHTML.includes('29.1234%'))
now=110001
expire()
assert(!box.innerHTML.includes('29.1234%'))
assert(box.innerHTML.includes('Previous execution time retained'))
assert(box.innerHTML.includes('12.5 µs'))
assert.equal(calls,1)
"""
        r=subprocess.run(['node','--input-type=module','-e',script],input=json.dumps(reply),text=True,capture_output=True,timeout=20)
        self.assertEqual(r.returncode,0,r.stderr[-400:])
