"""New release integration guardrails. Test profiles have no credentials or network access."""
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from datetime import date,timedelta
import time,io,json,zipfile,sqlite3,hashlib,os
import core,world,feed,updates,sports_news as news,maintenance,retrain,science,engine_global as engine
import make_data,integrity

class Release(TestCase):
    def setUp(self):
        self.data=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',self.data))
        core.init()
        self.owner=dict(role='owner',name='owner')
        self.now=int(time.time())
        self.m=core.demo('T20')
        self.m.update(date=date.today().isoformat(),gender='male',team='Delhi',balls=[])
        self.id='live-a'
        with core.db() as c:core.register(c,self.id,self.m,'Live',0)
    def record(self,name,**kw):
        item=dict(category='Injury',subject='Player',claim='out',side='batting',rights='yes',publisher=name,
            link='https://'+name+'.example.org/report',summary='Unique summary '+name,published=news.iso(self.now-60))
        return dict(item,**kw)
    def add(self,c,name,**kw):
        return news.submit(c,self.id,self.record(name,**kw),self.now)
    def test_timestamps_and_supersession(self):
        with core.db() as c:
            self.add(c,'one');self.add(c,'two')
            at=lambda t:news.freeze(c,self.id,self.m,self.data,t)
            self.assertFalse(at(self.now-1)['features'])
            self.assertEqual(at(self.now)['features'],['Injury|batting|out'])
            self.assertEqual(at(self.now)['offset'],0)
            self.assertFalse(at(self.now+7*86400)['features'])
            self.add(c,'one',claim='available',published=news.iso(self.now-1))
            self.assertFalse(at(self.now)['features'])
            self.assertIn('Superseded',[r['status'] for r in news.resolve(news.read(c,self.id,self.now),self.now)['reports']])
            self.assertRaises(sqlite3.IntegrityError,c.execute,'delete from news')
    def test_news_input_guards(self):
        with core.db() as c:
            for a in (dict(rights='no'),dict(link='http://invalid/'),dict(link='https://site.example/?token=secret'),
                dict(category='Weather',side='batting',claim='rain'),dict(published='2025-05-01T10:00:00'),
                dict(published=news.iso(self.now+1)),dict(category='Expert',side='ground',claim='neutral')):
                self.assertRaises(ValueError,self.add,c,'one',**a)
            self.add(c,'one')
            self.assertRaises(ValueError,self.add,c,'one')
            self.assertRaises(ValueError,core.action,c,dict(role='viewer',name='V'),dict(self.record('two'),id=self.id,op='news'))
            self.assertIn('Injury',news.triage('खिलाड़ी को चोट लगी')['labels'])
    def test_opinions_need_independent_voices(self):
        with core.db() as c:
            for name in ['one','two']:self.add(c,name,category='Former player',side='ground',claim='bowling',speaker='Voice A')
            self.assertFalse(news.freeze(c,self.id,self.m,self.data,self.now)['features'])
            self.add(c,'three',category='Former player',side='ground',claim='bowling',speaker='Voice B')
            self.assertEqual(news.freeze(c,self.id,self.m,self.data,self.now)['features'],['Former player|ground|bowling'])
    def test_syndication_and_dispute(self):
        with core.db() as c:
            for name in ['one','two']:self.add(c,name,summary='Identical')
            self.assertFalse(news.freeze(c,self.id,self.m,self.data,self.now)['features'])
            self.add(c,'third',claim='available')
            self.assertFalse(news.freeze(c,self.id,self.m,self.data,self.now)['features'])
    def test_bulletin(self):
        cfg=dict(enabled=True,free=True,rights_ref='Test only',family='Source one',host='one.example.org',matches=[self.id],expires=news.iso(self.now+3600))
        (self.data/'bulletins.json').write_text(json.dumps({'x':cfg}))
        (self.data/'bulletins'/'x.json').write_text(json.dumps([self.record(k,id=self.id,fixture=self.m['name']) for k in ('one','two')]))
        self.assertEqual(news.collect(self.data),dict(saved=1,blocked=1,duplicates=0))
        self.assertEqual(news.collect(self.data)['duplicates'],1)
    def test_time_folds(self):
        samples=[(str(i),str(date(2024,1,1)+timedelta(days=i)),.04,1) for i in range(360)]
        self.assertFalse(news.validate(samples[:100])['enabled'])
        self.assertFalse(news.validate(samples[:1]*400)['enabled'])
        self.assertTrue(news.validate(samples)['enabled'])
        self.assertFalse(news.validate(samples[:280]+[(k,d,p,0) for k,d,p,y in samples[280:]])['enabled'])
    def test_update_changes_only_next_prediction(self):
        with core.db() as c:
            saved=core.prediction(c,self.id)
            self.assertTrue(saved['verified'])
            self.assertEqual(saved['news']['refs'],[])
            self.add(c,'one');self.add(c,'two')
            self.assertEqual(core.prediction(c,self.id)['news']['refs'],[])
            self.assertEqual(integrity.verify(c)['n'],1)
            path=self.data/'models'
            path.mkdir()
            gate={'T20/male/Injury|batting|out':dict(enabled=True,offset=.10,games=350)}
            (path/'news.json').write_text(json.dumps(dict(trained=self.now-90,groups=gate)))
            b=core.demo('T20')['balls'][0]
            core.settle(c,self.id,0,b)
            c.execute('update matches set balls=?,pos=1 where id=?',(core.dump([b]),self.id))
            nxt=core.prediction(c,self.id)
            self.assertEqual(nxt['news']['offset'],.10)
            self.assertAlmostEqual(nxt['probs']['wicket'],news.change(nxt['raw_wicket'],.10))
            self.assertEqual(integrity.verify(c)['n'],3)
    def test_live_registry(self):
        m=world.replay('1422119',2)
        balls=[dict(batter='S Dube',bowler='AS Joseph')]
        binding=dict(verified=True,date=m['date'],name=m['name'],people={'S Dube':'a4e37e47','AS Joseph':'b0946605'})
        (self.data/'rosters.json').write_text(json.dumps({self.id:binding}))
        self.assertEqual(world.mapped(self.id,m,balls)[-1]['batter_id'],'a4e37e47')
        self.assertNotIn('batter_id',world.mapped('live-b',m,balls)[-1])
        self.assertTrue(world.insights(m,balls,self.id)['bat'])
    def test_lazy(self):
        with core.db() as c:
            with patch.object(world,'insights',side_effect=AssertionError):
                s=core.action(c,self.owner,dict(panel='Forecasts'))
                self.assertEqual(s['score'],dict(legal=71,runs=107,wicket=3))
                self.assertEqual(len(s['balls']),8)
                self.assertNotIn('lineups',s['meta'])
                self.assertNotIn('expanded',s['forecast'])
                w=core.action(c,self.owner,dict(op='open',game='1535657',number=1,panel='Engines'))
                self.assertEqual(len(w['forecast']['engines']),5)
                self.assertTrue(w['forecast']['expanded']['horizons'])
            self.assertEqual(len(core.action(c,self.owner,dict(panel='Sources'))['newsBoard']['notes']),5)
        self.assertTrue(world.scorecard('1528711',1)['longform']['frames'])
        self.assertEqual(len(world.coverage_page(dict(page=1))['items']),60)
        self.assertFalse(world.coverage_page(dict(term='nonexistentcode0'))['items'])
    def test_due(self):
        t=self.now
        state={k:dict(stamp=t,status='OK') for k in ('archive','training')}
        self.assertEqual(maintenance.due(state,t+86399,True),[])
        self.assertEqual(maintenance.due(state,t+86400,True),['archive'])
        self.assertEqual(maintenance.due(state,t+7*86400,False),['training'])
        with patch.dict(os.environ,CREASE_OFFLINE='1'),patch.object(maintenance,'train',return_value={'x':1}) as train:
            maintenance.run();maintenance.run()
            self.assertEqual(train.call_count,1)
    def test_retrain_keeps_prior_when_rejected(self):
        with patch.object(retrain,'build',return_value=dict(groups={'x':dict(method='form',mae=44,baseline=40,test=200)},total=200)):
            with self.assertRaises(ValueError):retrain.refresh(self.data)
        self.assertFalse((self.data/'models'/'opening.json').exists())
    def test_precomputed_opening(self):
        report=retrain.current(self.data)
        k='T20I/female';h=science.History(*k.split('/'))
        with world.database() as c:
            for r in c.execute("select * from games where reason='' and format='T20' and gender='female' and scope='International' and end<=date(?,'-2 days') order by date,id",(report['through'],)):
                x=retrain.context(r)
                h.add(science.Label(x,r['end'],json.loads(r['innings'])[0][1]))
        from dataclasses import replace
        x=replace(x,date=report['through'])
        f,_=retrain.features(h,x);v=report['groups'][k]
        self.assertAlmostEqual(retrain.projected(v,x),science.point(f,h.center,{int(i):w for i,w in v['weights'].items()}))
    def zip(self,key,body):
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,'w') as z:
            z.writestr('README.txt','2024-03-22 - club - IPL - male - '+key+' - Royal Challengers Bengaluru vs Chennai Super Kings')
            z.writestr(key+'.json',body)
        return stream.getvalue()
    def test_new_match_duplicate_and_revision(self):
        original=make_data.raw('1422119')
        key='trial_unique'
        pack=self.zip(key,original)
        self.assertEqual(maintenance.archive(lambda:pack)['added'],1)
        self.assertEqual(world.raw(key),json.loads(original))
        self.assertEqual(world.context('1422119')['n'],75)
        self.assertEqual(world.game(key)['country'],'India')
        self.assertEqual(maintenance.archive(lambda:pack)['unchanged'],1)
        self.assertEqual(maintenance.archive(lambda:self.zip(key,original+b' '))['revisions'],1)
        with world.database() as c:self.assertEqual(c.execute('select count(*) from additions').fetchone()[0],1)
        for fn in (world.raw,world.facets,world.coverage,world.context,world.profiles):fn.cache_clear()
    def test_bad_update(self):
        game=world.raw('1422119')
        b=json.loads(json.dumps(game))
        b['innings'][0]['overs'][0]['deliveries'][0]['runs']['total']=99
        self.assertRaises(ValueError,updates.apply,self.data,self.zip('unique',json.dumps(b)))
        self.assertRaises(ValueError,updates.apply,self.data,self.zip('../outside',json.dumps(game)))
        self.assertFalse(world.library().exists())
    def test_review_selection(self):
        for k,v in engine.review_wickets().items():
            fmt,gender=k.split('/')
            p=engine.forecast([],fmt,gender=gender,date='2026-12-15',trials=10,prospective=True)
            if v['method']=='withheld':
                self.assertFalse(p['verified']);continue
            self.assertEqual(p['wicket_method'],v['method'])
            self.assertEqual(len(p['engines']),5)
            self.assertTrue(p['verified'])
            for period in ['selection','veto']:
                for metric in ['brier','logloss']:
                    a=v[period]['scores']
                    self.assertLessEqual(a[v['method']][metric],a['pooled'][metric])