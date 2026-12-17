"""Private permitted phrase extraction. Synthetic permissions and network isolation."""
import json,shutil,subprocess,time,unittest
from pathlib import Path
from unittest.mock import patch
import core,public20,activation,situation_evidence as ev,test_situation_evidence as seed
import test_major_schedule as replay,major_live,situation

def submission(fixture,s,now,excerpt='dry pitch; low bounce'):
    return dict(action='situationEvidence',op='extract',fixture=fixture,binding=s['binding'],position=s['count'],
        anchor=s['anchor'],category='Pitch report',publisher='Example club',reference='Ground A',
        permission='Practice agreement',url='https://club.example/pitch-brief',speaker='',
        excerpt=excerpt,player=0,claimed=now-30,published=now-15,minutes=15,rights=True,safe=True)

class Allowed(unittest.TestCase):
    # Use the existing virtual clock and mocked provider. No production database.
    setUp=seed.Evidence.setUp
    read=seed.Evidence.read
    raw=seed.Evidence.raw
    policy=seed.Evidence.policy
    store=seed.Evidence.store
    tick=seed.Evidence.tick
    revoke=seed.Evidence.revoke

    def save(self,**kw):
        return activation.process(submission(42,self.read(),self.at)|kw,{})

    def test_local_extraction_and_dedup(self):
        start=self.read()
        self.assertIn('dry pitch',start['phrases']['ground'])
        self.clock.return_value+=1
        with patch('gemini_live._body',side_effect=AssertionError):
            result=self.save()
        self.assertEqual(result['added'],2)
        self.assertFalse(result['gemini'] or result['training'] or result['main_weight'])
        s=self.read()
        self.assertEqual(s['values'],dict(pitch='dry',bounce='low'))
        for row in s['reports']:
            self.assertEqual(row['parser'],ev.PERMITTED)
            self.assertEqual(row['permission'],'Practice agreement')
            self.assertEqual(row['url'],'https://club.example/pitch-brief')
            self.assertFalse(row['gemini'] or row['training'] or row['main_weight'])
        self.assertEqual(self.read(self.at)['version'],start['version'])
        self.assertTrue(self.save(excerpt='Dry pitch;   low bounce.')['duplicate'])
        self.refresh.assert_called_once_with(42)
        self.revoke(result['proofs'][0])
        self.assertEqual(self.read()['values'],dict(bounce='low'))
        self.assertTrue(self.save()['duplicate'])
        self.assertEqual(self.read()['values'],dict(bounce='low'))
        self.get.assert_not_called()
        self.fetch.assert_not_called()

    def test_no_authorization_no_inference(self):
        for kw in [dict(rights=False),dict(safe=False),dict(permission=''),dict(permission='API key x'),
                   dict(training=True),dict(gemini=True),dict(url='http://club.example/story'),
                   dict(url='https://club.example/story?key=value'),dict(url='https://name@club.example/story'),
                   dict(url='https://club.example/redirect%2Fto'),dict(url='https://club.example/private/token'),
                   dict(excerpt='dry pitch; predicted four'),dict(excerpt='dry pitch; 104/2'),
                   dict(excerpt='dry pitch; high bounce; low bounce'),dict(excerpt='not a dry pitch'),
                   dict(excerpt='wet ball; injured'),dict(excerpt='dry pitch; wet ball',minutes=60),
                   dict(category='Expert opinion'),dict(player=442),dict(player=99,excerpt='fit'),
                   dict(published=self.at+1),dict(claimed=self.at-3600),dict(excerpt='out of form; unavailable')]:
            with self.assertRaises(ValueError,msg=str(kw)):self.save(**kw)
        self.assertFalse(self.read()['reports'])
        self.assertFalse(self.refresh.called)
        with self.assertRaises(ValueError):
            seed.Evidence.add(self,category='News report')
        with self.assertRaises(ValueError):
            seed.Evidence.add(self,category='Official report',permission='')
        previous=submission(42,self.read(),self.at)
        self.tick(2,diagnostics=['Delivery gap'],eligible=False)
        self.assertFalse(self.read().get('binding'))
        with self.assertRaises(ValueError):activation.process(previous,{})

    def test_player_news_conflict_and_opinion(self):
        self.save(category='News report',player=442,excerpt='recovering from injury; out of form; changed stance')
        self.assertEqual(self.read()['player_values']['442'],dict(fitness='recovering from injury',
                         form='out of form',technique='changed stance'))
        self.save(category='Former player opinion',speaker='Cricket expert',excerpt='flat pitch')
        self.assertFalse(self.read()['values'])
        self.assertIn('Opinion only',[q['status'] for q in self.read()['reports']])
        self.save(category='Official report',player=442,reference='Next report',excerpt='fit')
        s=self.read()
        self.assertIn('fitness@442',s['conflicts'])
        self.assertNotIn('fitness',s['player_values']['442'])
        self.tick(4,delivery_ids=[124])
        self.assertFalse(self.read()['reports'])

    @unittest.skipUnless(shutil.which('node'),'No JS runner')
    def test_owner_form_serializes_local_phrases(self):
        js=r"""
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
const ui=await import('data:text/javascript;base64,'+readFileSync('evidence-form.js').toString('base64'))
const page=ui.evidenceForm({id:42,title:'Practice',venue:'Ground',innings:1,
 evidence:{binding:'key',anchor:'first',count:1,phrases:{ground:['dry pitch'],player:['fit']},
 reports:[{field:'fitness',value:'fit',publisher:'Club',url:'<script>',player:{name:'Example',player_id:1}}]}})
assert.match(page,/Extract permitted phrases locally/)
assert.match(page,/Gemini calls and forecast weight/)
assert(!page.includes('<script>'))
const listeners={},dataset={fid:'42',count:'1',binding:'key',anchor:'first'}
let q
ui.wireEvidence({addEventListener:(name,fn)=>{listeners[name]=fn}},async x=>{q=x;return {ok:true}},async()=>{})
globalThis.FormData=class { *[Symbol.iterator](){
 yield* Object.entries({field:'extract',permission:'Permit',rights:'on',safe:'on',category:'Pitch report',
   excerpt:'dry pitch; low bounce',minutes:'15',claimed:'2026-12-16T05:30',published:'2026-12-16T05:31'})
}}
const form={closest:s=>s==='dialog'?{close(){}}:s==='form[data-observation]'?form:{dataset},querySelector:()=>({})}
await listeners.submit({target:form,preventDefault(){}})
assert.equal(q.op,'extract')
assert.equal(q.player,0)
assert.equal(q.rights,true)
assert.equal(q.published-q.claimed,60)
assert.equal(q.claimed,Date.parse('2026-12-16T00:00Z')/1000)
assert(!('field' in q||'value'in q))
"""
        subprocess.run(['node','--input-type=module'],input=js.encode(),cwd=Path(__file__).parent,
                       check=True,timeout=10)

class LocalRecord(unittest.TestCase):
    setUp=replay.Scheduler.setUp
    poll=replay.Scheduler.poll

    def test_experimental_revision_and_public_exclusions(self):
        k=replay.GAMES[0]
        self.enterContext(patch('worker.offline',return_value=False))
        self.poll([replay.recorded(k,40,self.start)])
        with core.db() as c:
            f=major_live.status(c,fixture=k)['detail']
            before=situation.valid(situation._last(c,k))
            n=c.execute('select count(*) from sm_publication').fetchone()[0]
        reply=activation.process(submission(k,f['evidence'],time.time()),{})
        with core.db() as c:
            updated=situation.valid(situation._last(c,k))
            self.assertEqual(updated['conditions'],dict(pitch='dry',bounce='low'))
            self.assertEqual(set(reply['proofs']),set(updated['added']))
            self.assertEqual(updated['baseline'],before['baseline'])
            self.assertEqual(updated['model']['wicket'],before['model']['wicket'])
            self.assertEqual(c.execute('select count(*) from sm_publication').fetchone()[0],n)
            self.assertEqual(c.execute('select count(*) from live_receipts').fetchone()[0],0)
            data=json.dumps(public20.detail(major_live.status(c,fixture=k)['detail'],True))
            for label in ('Practice agreement','club.example','Example club','dry pitch','Ground A'):
                self.assertTrue(label not in data,label)
