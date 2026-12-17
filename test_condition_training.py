"""All data and effects here are synthetic. No external service or permanent study."""
from datetime import date,timedelta
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import json,unittest
import condition_eval as ev
import condition_training as ct

START=1735689600
NOW=START+150*ev.DAY
TOKEN='b'*64

def examples(count=60,wide=False):
    """Invent matches with a strong, deliberate wet/dry difference to exercise routing."""
    rng=Random(71073)
    for day in range(count):
        start=START+day*ev.DAY
        game='fiction-'+str(day)
        # Synthetic 20-over legal deliveries. Byes are extras, never boundaries.
        paths=[]
        for innings in (1,2):
            dew=int(day%2==(innings-1))
            path=[]
            lost=0
            for j in range(120):
                wet=int((j//4+day)%3!=0)
                wicket=int(rng.random() < (.011 if wet else .066) and lost<9)
                lost+=wicket
                extra=int(not wicket and rng.random() < (.14 if wet else .01))
                boundary=int(not (extra or wicket) and rng.random()<(.32 if dew else .04))
                runs=0 if wicket else 4 if boundary else 1 if extra else rng.choice([0,0,1,1,2])
                path.append([runs,wicket,boundary,extra,wet,dew])
            paths.append(path)
        first=sum(z[0] for z in paths[0])
        second=sum(z[0] for z in paths[1])
        for inning,path in enumerate(paths,1):
            scores=[0]
            for k in path:
                if inning==2 and scores[-1]>first:break
                scores.append(scores[-1]+k[0])
            for pos in range(20):
                if pos>=len(scores)-1:break
                event=start+inning*7200+pos*40
                runs,w,b,e,wet,dew=path[pos]
                style='pace' if pos%3 else 'spin'
                pitch='damp' if dew else 'dry'
                phase='powerplay'
                features={'context/progress':pos/120,'context/phase/'+phase:1.,
                          'condition/wet_ball':wet,'condition/ground_dew':dew}
                if wide:
                    features.update({'condition/style/'+style:1.,'condition/pitch/'+pitch:1.,
                        'condition/wind_kmh':float(10+pos%5),'context/pair_rate':float(1+day%3),
                        'cross/wet_ball*pair_rate':float(wet*(1+day%3)),
                        'joint/ground_dew*pitch/'+pitch:dew})
                base={'runs':1.4,'runs_interval':[0,3]}
                actual={'runs':runs}
                shadow={'runs':1.5,'runs_interval':[0,4]}
                if wide:
                    stop=pos+6-pos%6
                    base.update(wicket=.04,boundary=.17,extras=.08,current=(stop-pos)*1.4,
                                next=8.4,innings=165.,innings_interval=[125,205])
                    actual.update(wicket=w,boundary=b,extras=e,current=scores[min(stop,len(scores)-1)]-scores[pos],
                                  next=scores[min(stop+6,len(scores)-1)]-scores[min(stop,len(scores)-1)],
                                  innings=scores[-1])
                    for length in ('6','10','12'):
                        base[length]=int(length)*8.4
                        actual[length]=scores[min(pos+int(length)*6,len(scores)-1)]-scores[pos]
                    name='match' if inning==1 else 'chase'
                    actual[name]=int(first>second if inning==1 else second>first)
                    base[name]=.5
                    shadow['boundary']=.18
                yield dict(game=game,day=str(date(2025,1,1)+timedelta(days=day)),
                        format='T20',gender='male',innings=inning,pos=pos,legal=pos,authorized=True,
                        authorization=TOKEN,cutoff=event-15,event=event,settled_at=start+30000,
                        use_until=NOW+45*ev.DAY,observation={'wet_ball':f'{game}-{inning}-{pos}'},
                        actual=actual,base=base,shadow=shadow,features=features,shadow_version='fiction-only')

class ConditionStudy(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
    def report(self,x):
        file=self.root/x['report']
        raw=file.read_bytes()
        self.assertEqual(file.name,'report-'+ct.digest(raw)+'.json')
        return json.loads(raw)
    def test_empty_unknown_unlicensed_and_clock(self):
        self.assertFalse(ct.rollback(self.root,NOW)['active'])
        row=next(examples())
        tests=[dict(row,authorized=False),dict(row,authorization=''),dict(row,features={}),
            dict(row,cutoff=row['event']),dict(row,settled_at=NOW),dict(row,format='T10'),
            dict(row,features={'condition/wind_kmh':float('nan')}),dict(row,use_until=NOW-1),
            dict(row,day='2027-01-01'),dict(row,actual={'runs':-1})]
        x=ct.refresh(self.root,tests,NOW)
        self.assertFalse(x['active'])
        self.assertEqual(x['status'],'Blocked')
        self.assertEqual(sum(x['excluded'].values()),len(tests))
        self.assertIsNone(ct.load(self.root,NOW))
        self.assertFalse(ct.status(self.root,NOW)['operational'])
        self.assertEqual(ct.refresh(self.root,[],NOW)['eligible_rows'],0)
        self.assertEqual(ct.refresh(self.root,examples(7),NOW)['evaluated_groups'],0)

    def test_duplicate_or_cross_fixture(self):
        row=next(examples())
        with self.assertRaises(ValueError):
            ct.refresh(self.root,[row,dict(row,revision=9)],NOW)
        with self.assertRaises(ValueError):
            ct.refresh(self.root,[row,dict(row,pos=1,gender='female')],NOW)
        self.assertIsNone(ct.load(self.root,NOW))

    def test_embargo_and_complete_match(self):
        rows=list(examples())
        parts=ev.partition(rows,{})
        self.assertEqual([ev.sizes(p)['matches'] for p in parts],[36,12,12])
        # A late settlement in a single innings purges the entire training match.
        rows[0]['settled_at']=parts[1][0]['cutoff']
        clean=ev.partition(rows,{})
        self.assertFalse(any(r['game']==rows[0]['game'] for s in clean for r in s))
        for past,future in zip(clean,clean[1:]):
            self.assertLess(max(r['settled_at'] for r in past),min(r['cutoff'] for r in future))
        lock=ev.reserve({},parts[2])
        self.assertFalse(ev.partition(rows,lock)[2])

    def test_all_targets_real_fit_and_fallback(self):
        rows=list(examples(wide=True))
        outcome=ct.refresh(self.root,rows,NOW)
        self.assertEqual(outcome['status'],'Shadow')
        model=ct.load(self.root,NOW)
        self.assertFalse(model['operational'])
        self.assertEqual(model['authorizations'],[TOKEN])
        report=self.report(outcome)['groups']['T20/male']
        self.assertEqual(set(report['targets']),set(ev.TARGETS))
        for t,m in report['targets'].items():
            self.assertIn('diagnostics',m,t)
            self.assertIn('phase/powerplay',m['diagnostics'])
            self.assertIn('style/spin',m['diagnostics'])
            for arm in ('base','conditional','without_conditions'):
                log=m['holdout'][arm]
                if t in ev.BINARY:
                    self.assertTrue(all(k in log for k in ('log_loss','brier','bins','ECE')))
                else:self.assertTrue(all(k in log for k in ('MAE','coverage','interval_n')))
            self.assertEqual(m['holdout']['vs_base']['days'],12)
            self.assertIsNotNone(m['holdout']['vs_base']['approx95'])
        checks=report['targets']['runs']['holdout']
        self.assertGreater(checks['base']['interval_n'],0)
        self.assertIn('prospective',checks)
        evaluated=report['prospective']['runs']
        self.assertEqual(evaluated['rows'],evaluated['groups']['version/fiction-only']['rows'])
        self.assertGreater(evaluated['groups']['style/spin']['shadow']['coverage'],0.)
        self.assertEqual(report['prospective']['wicket'],{'rows':0})
        self.assertIn('runs',report['selected'])
        # Same progress, pitch, style and wind, different observed wetness.
        x=rows[0]['features']
        y=dict(x,**{'condition/wet_ball':1-x['condition/wet_ball'],
                    'cross/wet_ball*pair_rate':(1-x['condition/wet_ball'])*x['context/pair_rate']})
        pred=lambda f:ct.estimate(model,'T20','male',f,'runs',1.4)
        self.assertNotEqual(pred(x),pred(y))
        self.assertTrue(ct.used(model,'T20','male',x,'runs'))
        self.assertEqual(pred({}),1.4)
        self.assertEqual(pred(dict(x,**{'condition/wind_kmh':2000})),1.4)
        self.assertEqual(pred(dict(x,**{'condition/news/unseen':1})),1.4)
        self.assertFalse(ct.supported(model,'T20','female',x,'runs'))
        self.assertFalse(ct.supported(model,'ODI','male',x,'runs'))
        self.assertFalse(ct.load(self.root,NOW-1))
        self.assertFalse(ct.load(self.root,NOW+45*ev.DAY))

    def test_holdout_never_selects_or_repeats(self):
        rows=list(examples())
        a=ct.refresh(self.root,rows,NOW)
        b=ct.refresh(self.root,rows,NOW+1)
        self.assertEqual(b['evaluated_groups'],0)
        self.assertEqual(b['version'],a['version'])
        self.assertTrue(a['active'])
        for r in rows:
            if r['day']>='2025-02-18':r['actual']['runs']=0
        fresh=self.root/'isolated'
        c=ct.refresh(fresh,rows,NOW)
        self.assertEqual(ct.load(self.root,NOW),ct.load(fresh,NOW))
        def final(out):
            return out['groups']['T20/male']['targets']['runs']['holdout']['base']['MAE']
        self.assertNotEqual(final(self.report(a)),final(json.loads((fresh/c['report']).read_bytes())))

    def test_no_signal_and_validation_veto(self):
        rows=list(examples())
        for r in rows:r['base']['runs']=r['actual']['runs']
        result=ct.refresh(self.root,rows,NOW)
        self.assertFalse(result['active'])
        self.assertEqual(result['status'],'Withheld')
        self.assertFalse(self.report(result)['groups']['T20/male']['targets']['runs']['selected'])

    def test_version_rotation_tampering_and_disable(self):
        a=ct.refresh(self.root,examples(),NOW)
        b=ct.refresh(self.root,examples(80),NOW+7*ev.DAY)
        self.assertTrue(a['active'] and b['active'])
        self.assertNotEqual(a['version'],b['version'])
        folder=ct._folder(self.root)
        path=folder/('model-'+ct._state(folder)['active']+'.json')
        path.write_bytes(path.read_bytes()+b' ')
        self.assertIsNone(ct.load(self.root,NOW+7*ev.DAY))
        self.assertFalse(ct.status(self.root,NOW+7*ev.DAY)['active'])
        restored=ct.rollback(self.root,NOW+7*ev.DAY)
        self.assertEqual(restored['version'],a['version'])
        self.assertFalse(ct.rollback(self.root,NOW+8*ev.DAY)['active'])
        self.assertIsNone(ct.load(self.root,NOW+8*ev.DAY))
        self.assertTrue((self.root/b['report']).exists())

    def test_persistence_requires_distinct_reports(self):
        rows=list(examples(18))
        p=ev.persistence(rows)['wet_ball']
        self.assertGreater(p['n'],60)
        self.assertTrue(0<p['wet']<1 and 0<p['dry']<1)
        self.assertAlmostEqual(ev._pwet(.7,.8,0,2),.7*.3+.3*.8)
        self.assertAlmostEqual(ev._pwet(.7,.8,1,2),.8*.8+.2*.3)
        self.assertEqual(ev.persistence(rows,[]),{})
        for row in rows:row['observation']={'wet_ball':'repeated'}
        self.assertEqual(ev.persistence(rows),{})

    def test_fitted_model_into_actual_shadow_simulator(self):
        import condition_engine as engine, engine_global as primary
        rows=list(examples())
        # Exercise all condition states and fit on native features.
        import condition_features as design
        for r in rows:
            ctx={'progress':r['pos']/120,'phase/powerplay':1.}
            raw={'wet_ball':r['features']['condition/wet_ball'],'ground_dew':r['features']['condition/ground_dew']}
            r['features'].update(design.interactions(raw,ctx))
        ct.refresh(self.root,rows,NOW)
        model=ct.load(self.root,NOW)
        m=dict(format='T20',gender='male',date='2026-12-14',venue='Unknown',team='fiction',competition='test',target=None)
        p=primary.forecast([],'T20',gender=m['gender'],date=m['date'],competition=m['competition'],
                           venue=m['venue'],team=m['team'],trials=64)
        self.assertTrue(p['verified'])
        original=ct.native(p)
        def evaluate(values):
            snapshot=dict(values=values,cutoff=NOW+1)
            f=engine.features(m,[],p,snapshot)
            return engine.predict(m,[],p,snapshot,f,model)
        dry=evaluate({'wet_ball':False,'ground_dew':False})
        wet=evaluate({'wet_ball':True,'ground_dew':True})
        for forecast in (dry,wet):
            self.assertEqual(forecast['status'],'Shadow')
            self.assertTrue({'runs','current','next','6','10','12','innings'}<=set(forecast['targets']))
            self.assertGreater(forecast['persistence']['adjusted_tables'],0)
        self.assertNotEqual(dry['targets']['runs'],wet['targets']['runs'])
        self.assertFalse(evaluate({})['targets'])
        self.assertEqual(ct.native(p),original)

if __name__=='__main__':unittest.main()
