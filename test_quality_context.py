"""Disposable private-study profiles. Generated reports, outcomes and provider replies only."""
from datetime import datetime,timezone
from unittest.mock import patch
import json,time,unittest
import condition_ledger as journal,condition_training as training,core,gemini_live as g,major_context as ctx
import major_match as mm,news_intel,news_trial as trial,news_weather as nw,quality_context as qc,rss_live as rss
import test_major_context as seed

class Bridge(unittest.TestCase):
    raw=seed.Conditions.raw
    policy=seed.Conditions.policy
    tick=seed.Conditions.tick
    store=seed.Conditions.store
    news=seed.Conditions.news
    def setUp(self):
        seed.Conditions.setUp(self)
        self.key='live-major-42-1'
        self.tick(0,innings=1,batting_team='West Indies',target=None,consistent=True,eligible=True,
                  stamp=self.at,events=[{'seq':1}],diagnostics=[])
        self.m=mm.metadata(self.f)
        self.cfg=dict(enabled=True,major=True,pin='synthetic',major_since=self.at-90)
        self.enterContext(patch.object(nw,'_config',return_value=self.cfg))
        self.record=dict(forecast=dict(checked=True,independent=False,wicket=.05))

    def permit(self):
        def iso(x):return datetime.fromtimestamp(x,timezone.utc).isoformat()
        study=dict(owner_approved=True,training_and_retention=True,rights_ref='generated data only',
                   matches=[self.key],sources={},start=iso(self.at-100),expires=iso(self.at+3600))
        (core.DATA/'condition-study.json').write_text(json.dumps(study))
        self.assertTrue(journal.permit(core.DATA,self.key,self.at))

    def capture(self):
        with core.db() as c:return qc.capture(c,self.f,self.m,self.record,self.f['received'])

    def test_requires_separate_major_rights(self):
        self.news()
        self.assertFalse(rss.snippets())
        self.assertIn('grant',self.capture()['reason'])
        self.permit()
        self.cfg.pop('major')
        self.assertFalse(rss.snippets())
        self.cfg.update(major=True)
        self.assertEqual(rss.snippets()[0]['key'],self.key)
        self.store(dict(self.f,id=43,status='Upcoming'))
        self.assertFalse(nw._valid(rss.snippets()[0]))
        self.policy(ai=False)
        self.assertFalse(rss.snippets())

    def test_grid_attaches_only_at_cutoff(self):
        self.permit()
        self.assertEqual(ctx.refresh()['fresh'],1)
        rec=self.capture()
        self.assertEqual(rec['status'],'Recorded',rec)
        self.assertIn('weather_estimate',rec['present'])
        self.assertNotIn('ground_dew',rec['weather'][0]['values'])
        self.assertFalse(rec['scored'])
        self.fetch.assert_called_once()
        self.f['received']-=1
        self.assertFalse(self.capture()['present'])
        self.f['received']+=1
        with core.db() as c:c.execute("update weather_location set proof='changed'")
        self.assertFalse(self.capture()['present'])

    def review(self,feed,title):
        self.policy(feed)
        cfg=rss._cfg(core.DATA,feed)
        parsed=rss.parse(feed,self.raw(feed,titles=[title]),self.at)
        rss._save(core.DATA,feed,dict(parsed,id=feed,success=self.at,grant=cfg['grant']))
        s=next(v for v in rss.snippets() if v['id']==feed)
        self.assertTrue(nw._valid(s))
        cue=dict(category='Pitch',claim='dry',subject='Windsor Park',side='ground',attribution='',
                 kind='report',certainty='stated',polarity='affirmative',evidence='dry')
        def answer(token,text,meta,**kw):
            self.assertTrue(kw['free_only'] and kw['public_permitted'])
            self.assertEqual(text,title)
            kw['authorize']()
            return g._result('ok',[cue])
        with patch.object(nw.vault,'read',return_value='synthetic'),patch.object(nw,'_reserve',return_value=1),patch.object(g,'extract',side_effect=answer):
            self.assertEqual(nw._call(self.cfg,s),'ok')
        with core.db() as c:
            item=nw._queue(c,time.time())[0]
        self.assertTrue(item['eligible'])
        nw.review(dict(digest=item['digest'],index=item['index'],accept=True,confirm=True))

    def test_review_then_corroborate_then_revoke(self):
        self.permit()
        self.review('cricinfo',self.title)
        self.assertFalse(self.capture()['present'])
        self.review('hindustan','Cricket inspection confirms dry pitch before England and West Indies play at Windsor Park')
        r=self.capture()
        self.assertEqual(r['status'],'Recorded',r)
        self.assertEqual(r['present'],['pitch_dry'])
        self.assertEqual(len(r['sources']),2)
        self.assertNotIn('wicket',r)
        self.assertNotIn('title',str(r))
        self.assertNotIn('url',str(r))
        shadow=dict(variant='facts',wicket={'pitch_dry':.1})
        with patch.object(trial,'current',return_value=dict(variants={'facts':shadow},selected='facts',version='sample')):
            out=self.capture()
            self.assertEqual(out['status'],'Shadow')
            self.assertEqual(out['without']['pitch_dry']['wicket'],.05)
            self.assertFalse(out['scored'])
            self.assertEqual(self.record['forecast']['wicket'],.05)
        self.cfg.update(major=False)
        self.assertFalse(self.capture()['present'])
        self.cfg.update(major=True,major_since=self.at)
        self.assertFalse(self.capture()['present'])

class Ablations(unittest.TestCase):
    def test_conditional_removes_all_interactions(self):
        f={'condition/humidity':80,'joint/humidity*pitch/dry':1,'condition/pitch/dry':1}
        arm=dict(offset=0,support={training.signature(f):training.MIN_SUPPORT},
                 ranges={k:[0,100] for k in f},terms={k:[0,100,1] for k in f})
        row=dict(day='2026-01-01',game='g',base=dict(runs=1),features=f,actual=dict(runs=1))
        pairs,_=training._records([row],'runs',arm,arm)
        scores=training._field_metrics('runs',pairs,arm)
        self.assertAlmostEqual(scores['humidity']['without_feature']['MAE'],.01)
        self.assertAlmostEqual(scores['pitch']['without_feature']['MAE'],.8)
        model=dict(operational=False,groups={'T20/male':dict(targets={'runs':arm})})
        candidate=dict(status='Shadow',support=dict(fields={'runs':['humidity','pitch']}))
        m=dict(format='T20',gender='male')
        before=training.freeze_fields(m,f,row['base'],candidate,model)
        self.assertAlmostEqual(before['humidity']['runs'][1],1.01)
        self.assertAlmostEqual(before['pitch']['runs'][1],1.8)
        self.assertFalse(training.freeze_fields(m,f,row['base'],dict(candidate,status='Unavailable'),model))
        self.assertFalse(training.freeze_fields(m,{},row['base'],candidate,model))
        self.assertFalse(training.freeze_fields(m,f,row['base'],candidate,dict(model,operational=True)))

    def test_frozen_trial_test_set_used_once(self):
        import test_live_lab
        rows=test_live_lab.rows()
        report,spec=trial.run_trial(rows,None,'')
        self.assertTrue(spec)
        self.assertEqual(report['feature_comparison']['bat_injured']['wicket']['days'],16)
        self.assertFalse(trial.run_trial(rows,None,report['consumed'])[1])

    def test_pairs_on_active_tags_with_interactions(self):
        frame=dict(facts=['bat_injured','bowl_fit','pitch_dry','bat_unavailable','weather_rain'],
                   opinions=['expert_batting'],base=dict(wicket=.2,runs=1),actual=dict(wicket=1,runs=1),
                   day='2026-01-01',game='sample')
        spec=dict(variant='joint',wicket={'bat_injured|expert_batting':.3,'pitch_dry':.1},
                  runs={'bowl_fit':-.2,'weather_rain':.2,'bat_unavailable':.1})
        tests=trial.ablations(frame,spec)
        self.assertEqual(set(tests),set(frame['facts']+frame['opinions']))
        self.assertEqual(tests['expert_batting'],tests['bat_injured'])
        self.assertNotEqual(tests['expert_batting']['wicket'],.2)
        self.assertAlmostEqual(tests['bowl_fit']['runs'],1.3)
        report=trial.by_feature([frame],spec)
        score=report['pitch_dry']['wicket']
        self.assertEqual(score['games'],1)
        self.assertAlmostEqual(score['without_feature']['brier'],(1-tests['pitch_dry']['wicket'])**2)
        self.assertFalse(trial.ablations(frame,None))
