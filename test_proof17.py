"""Offline real-prefix, arithmetic, fail-closed and provenance tests for section 17B."""
import copy,json,statistics,time,unittest
from pathlib import Path
from unittest.mock import patch
import ai_checks,engine_global as eg,proof17 as pr,world

def replay(pos=10,inning=1):
    m=world.replay('1535465',inning)
    b=m.pop('balls')[:pos]
    t={};result=ai_checks.run(m,b,False,t)
    if not result:raise AssertionError('Expected eligible replay')
    return m,b,result[0],t

def receipt(x):
    m,b,p,t=x
    return pr.trace(m,b,p,execution=t)

class ProofTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case=replay()
    def test_replay(self):
        frozen=pr._stable(self.case)
        q=receipt(self.case)
        self.assertEqual(q['status'],'CHECKS PASSED',q['reasons'])
        self.assertEqual(pr._stable(self.case),frozen)
        self.assertEqual(len(q['engines']),5)
        self.assertAlmostEqual(sum(v['weight'] for v in q['engines']),1)
        self.assertEqual(q['engines'][1]['support']['pair']['attempts'],43)
        self.assertEqual(q['engines'][4]['support']['venue']['attempts'],5152)
        self.assertAlmostEqual(q['selected']['wicket'],self.case[2]['probs']['wicket'])
        sample=next(a for a in q['historical']['examples'] if a['role']=='pair')
        self.assertEqual(sample['match_id'],'1304086')
        ball=world.replay(sample['match_id'],sample['innings'])['balls'][sample['attempt']-1]
        self.assertEqual(sample['key'],ball['batter_id']+':'+ball['bowler_id'])
        self.assertEqual(sample['date'],'2022-04-27')
        self.assertTrue(all(r['date']<'2023-01-01' for r in q['historical']['examples']))
        self.assertIn('horizons',q['historical']['separate_models'])
    def test_mask(self):
        m,b,p,_=copy.deepcopy(self.case)
        test=receipt(self.case)['sensitivity']['tests']['both_player_ids']
        for k in ('batter_id','non_striker_id','bowler_id'):b[-1].pop(k,None)
        t={};q=ai_checks.run(m,b,False,t)[0]
        r=pr.trace(m,b,q,execution=t)
        self.assertEqual(r['status'],'WARNING')
        self.assertAlmostEqual(q['probs']['wicket'],test['without_final'])
        self.assertAlmostEqual(q['engines'][1]['wicket'],test['without_vote'])
        self.assertFalse(r['engines'][1]['support']['pair']['retained'])
    def test_tamper(self):
        for k in ('id','bowler','weight','vote','final','inputs','missing','horizon','decision','version'):
            with self.subTest(k=k):
                m,b,p,t=copy.deepcopy(self.case)
                if k=='id':b[-1]['batter_id']=b[-1]['bowler_id']
                if k=='bowler':b[-1]['bowler_id']='12345678'
                if k=='vote':p['engines'][4]['wicket']+=.01
                if k=='weight':p['engines'][0]['weight']+=.05
                if k=='final':p['probs']['wicket']+=.05
                if k=='inputs':t['engines'][0]['inputs']['splits']-=1
                if k=='missing':t['engines'].pop()
                if k=='horizon':p['expanded']['horizons']['ball']['value']['0']+=.02
                if k=='decision':t['decision']['selected']+=.1
                if k=='version':t['version']='incompatible'
                self.assertEqual(pr.trace(m,b,p,execution=t)['status'],'BLOCKED')
    def test_absent_archive(self):
        with patch.object(pr,'_witness',side_effect=OSError):
            q=receipt(self.case)
            self.assertEqual(q['status'],'WARNING')
            self.assertFalse(q['historical']['examples'])
            self.assertTrue(q['historical']['unresolved_examples'])
    def test_forged_before_prediction(self):
        m,b,_,_=copy.deepcopy(self.case)
        for e in b:
            if e.get('bowler_id')==b[-1]['bowler_id']:e['bowler_id']='12345678'
        t={};p=ai_checks.run(m,b,False,t)[0]
        q=pr.trace(m,b,p,execution=t)
        self.assertEqual(q['status'],'BLOCKED')
        self.assertIn('Registry identity',q['summary'])
    def test_late_or_incomplete(self):
        self.assertEqual(pr.trace({},[],{})['status'],'NOT REVIEWED')
        self.assertIn(receipt(replay(85,2))['status'],('WARNING','CHECKS PASSED'))
        self.assertEqual(receipt(replay(21))['status'],'WARNING')
    def test_one_vote(self):
        with world.database() as db:
            key=db.execute("""select id from games where reason='' and gender='female' and
                format='ODI' and date>='2026-01-01' order by date desc limit 1""").fetchone()[0]
        m=world.replay(key,1);b=m.pop('balls')[:10]
        # Only a control for the policy switch. No date-shifted performance claim.
        m.update(date='2026-12-16',origin='Live')
        opts={k:m[k] for k in ('gender','date','competition','venue','team')}
        p=eg.prepare(b,m['format'],m['target'],None,**opts,prospective=True)[0]
        z=pr.trace(m,b,p)
        self.assertEqual(z['selected']['method'],'boost')
        self.assertEqual([e['effective_weight'] for e in z['engines']],[1,0,0,0,0])
        self.assertAlmostEqual(z['sensitivity']['tests']['all_context_keys']['delta'],0)
        self.assertAlmostEqual(z['sensitivity']['tests']['both_player_ids']['delta'],0)

if __name__=='__main__':unittest.main()
