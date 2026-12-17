"""Closed-loop paired feed and authorized timing tests on a synthetic fixture only."""
import json,time,sqlite3,unittest,datetime as dt,tempfile
from pathlib import Path
from unittest.mock import patch
import core,feed,condition_samples as study,condition_ledger as journal,condition_view,conditions,integrity,telegram_bot
UTC=dt.timezone.utc
def iso(t):return dt.datetime.fromtimestamp(t,UTC).isoformat()
class LiveResearch(unittest.TestCase):
    def setUp(self):
        self.home=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(core,'DATA',self.home))
        self.t=int(time.time())-4*86400
        self.clock=self.enterContext(patch('time.time',return_value=self.t))
        core.init()
        self.key='live-fieldcase'
        self.meta=dict(core.demo('T20'),team='Delhi',target=8,gender='male',date=iso(self.t)[:10],id='fieldcase',balls=[])
        self.balls=[dict(runs=4,bat=4,extras=0,wicket=False,legal=True,seq=i,batter='Sample A',bowler='Sample B') for i in (1,2)]
        self.config=dict(owner_approved=True,training_and_retention=True,sources=dict(primary='scorer A',secondary='scorer B'),
                matches=[self.key],rights_ref='QA ONLY',start=iso(self.t-86400),expires=iso(self.t+10*86400))
        self.policy=self.home/'condition-study.json'
        self.policy.write_text(json.dumps(self.config))
        self.assertEqual(self.send(0),'Live')
    def send(self,n,clock=True,skew=0):
        for name in ('primary','secondary'):
            m=dict(self.meta,source=name,stamp=self.clock.return_value,balls=self.balls[:n])
            if clock:m['event_times']=[self.t+t-(skew if name=='secondary' else 0) for t in (15,22)[:n]]
            (self.home/'inbox'/('fieldcase.'+name+'.json')).write_text(json.dumps(m))
        return feed.sync('fieldcase')
    def report(self,offset=7,pos=0,role='owner',**vals):
        self.clock.return_value=self.t+offset
        q=dict(op='condition',id=self.key,pos=pos,panel='Conditions',fixture=self.meta['name'],venue=self.meta['venue'],
               date=self.meta['date'],innings='2',rights='yes',observed=iso(self.t+offset-1),kind='observed',summary='Synthetic inspection '+str(offset),uncertainty='medium')
        with core.db() as c:return core.action(c,dict(role=role,name='QA'),dict(q,**vals))
    def study(self):
        self.clock.return_value=self.t+4*86400
        with core.db() as c:
            integrity.verify(c)
            return study.collect(c,self.home,self.clock.return_value)
    def test_revision_and_selection(self):
        with core.db() as c:
            original=c.execute('select * from predictions').fetchone()
            self.assertEqual(len(journal._last(c,self.key,0)),1)
        x=self.report(5,wet_ball='no',wind_kmh='7')
        self.assertEqual(x['groundConditions']['revision'],2)
        y=self.report(10,wet_ball='yes',ground_dew='yes',pitch='damp',air_c='26.8',dew_c='24',humidity='82')
        self.assertEqual(y['groundConditions']['revision'],3)
        self.assertEqual(y['groundConditions']['values']['spread_c'],2.8)
        self.assertEqual(y['groundConditions']['status'],'Unavailable')
        with core.db() as c:
            self.assertEqual(tuple(original),tuple(c.execute('select * from predictions').fetchone()))
            self.assertIn('Wet ball · Yes',telegram_bot.render(c,self.key,'/conditions'))
        self.assertEqual(self.send(0),'Live')
        self.report(17,wet_ball='no') # Received before score ingestion but after the actual event
        self.clock.return_value=self.t+25
        self.assertEqual(self.send(2),'Live')
        with self.assertRaises(ValueError):self.report(26,0,wet_ball='yes')
        with core.db() as c:
            self.assertEqual(c.execute("select revision from condition_journal where kind='settlement' and pos=0").fetchone()[0],3)
            self.assertEqual(len(journal._last(c,self.key,0,99)),4)
            self.assertEqual(integrity.verify(c)['conditions']['n'],6)
            with self.assertRaises(sqlite3.IntegrityError):c.execute('delete from condition_journal')
            with self.assertRaises(sqlite3.IntegrityError):c.execute('update condition_journal set created=0')
            with self.assertRaises(sqlite3.IntegrityError):journal.record(c,'revision',self.key,2,0,5,'old','model',self.t,self.t,{})
        # The score feed normally lapses after the final delivery. This does not erase a closed innings.
        self.clock.return_value=self.t+500
        self.assertEqual(feed.sync('fieldcase'),'Missing, malformed or stale sources')
        dataset,diag=self.study()
        self.assertEqual(len(dataset),1,diag)
        r=dataset[0]
        self.assertEqual(r['revision'],3)
        self.assertEqual(r['event'],self.t+15)
        self.assertEqual(r['actual']['wicket'],0)
        self.assertEqual(r['actual']['boundary'],1)
        self.assertEqual(r['actual']['current'],8)
        self.assertEqual(r['actual']['chase'],1)
        self.assertEqual(r['actual']['innings'],8)
        self.assertTrue(r['observation']['wet_ball'])
        self.assertTrue(any(k.startswith('joint/') for k in r['features']))
        self.assertFalse(r['shadow'])
        self.assertIn('wicket',r['base'])
        self.assertTrue(r['authorized'])
        import condition_eval
        self.assertIsNone(condition_eval.clean(r,self.clock.return_value))
        self.policy.unlink()
        self.assertFalse(self.study()[0])
    def test_trained_shadow_routes_and_revocation(self):
        import condition_training
        from test_condition_training import examples
        token=journal.permit(self.home,self.key,self.t)
        self.assertTrue(token)
        rows=[dict(x,authorization=token,use_until=self.t+7*86400) for x in examples(wide=True)]
        info=condition_training.refresh(self.home,rows,self.t+1)
        self.assertTrue(info['active'])
        with core.db() as c:
            original=c.execute('select result from predictions').fetchone()[0]
        first=self.report(5,style='spin',bowler='Sample B',pitch='damp',wet_ball='yes',ground_dew='yes',wind_kmh='12')
        g=first['groundConditions']
        self.assertEqual(g['status'],'Shadow',g.get('detail'))
        self.assertTrue(g['used'] and g['base'] and g['shadow'])
        self.assertIn('Experimental only',condition_view.telegram(g))
        second=self.report(10,style='spin',bowler='Sample B',pitch='damp',wet_ball='no',ground_dew='yes',wind_kmh='12')
        self.assertTrue(second['groundConditions']['numeric'])
        self.assertEqual(first['forecast'],second['forecast'])
        with core.db() as c:
            self.assertEqual(original,c.execute('select result from predictions').fetchone()[0])
            self.policy.unlink()
            current=core.action(c,dict(role='viewer',name='QA'),dict(id=self.key,panel='Conditions'))['groundConditions']
            self.assertFalse(current['shadow'])
            self.assertEqual(current['status'],'Unavailable')
    def test_four_run_without_boundary(self):
        self.balls[0]['non_boundary']=True
        self.report(7,wet_ball='yes')
        self.clock.return_value=self.t+25
        self.assertEqual(self.send(2),'Live')
        rows,_=self.study()
        self.assertEqual((rows[0]['actual']['boundary'],rows[0]['actual']['runs']),(0,4))
    def test_untrusted_time(self):
        self.report(6,ground_dew='yes')
        self.clock.return_value=self.t+25
        self.send(2,False)
        self.assertFalse(self.study()[0])
    def test_source_disagreement_on_time(self):
        self.clock.return_value=self.t+26
        self.send(2,True,5)
        self.assertFalse(self.study()[0])
    def test_time_guard_and_identity(self):
        for changes in (dict(role='viewer'),dict(date='2001-01-01'),dict(innings='1'),dict(fixture='Other fixture'),
                        dict(venue='Harbour Oval 2'),dict(observed=iso(self.t+500)),dict(summary='Dew may arrive later.')):
            with self.assertRaises(ValueError):self.report(wet_ball='yes',**changes)
    def test_stable_reads_and_conflict(self):
        self.report(7,wet_ball='yes')
        self.assertEqual(self.send(0),'Live')
        for i in range(4):self.assertEqual(self.send(0),'Unchanged')
        with core.db() as c:
            self.assertEqual(len(journal._last(c,self.key,0,99)),2)
            c.execute("update matches set status='Conflict' where id=?",(self.key,))
            x=core.action(c,dict(role='owner',name='QA'),dict(id=self.key,panel='Conditions'))
            self.assertFalse(x['groundConditions']['values'])
            self.assertFalse(x['forecast'])
    def test_migration_and_tamper(self):
        core.init()
        with core.db() as c:
            self.assertEqual(c.execute('pragma user_version').fetchone()[0],2)
            self.assertEqual(integrity.verify(c)['conditions']['n'],1)
            c.execute('drop trigger condition_journal_u')
            c.execute('update condition_journal set model_version="fake"')
            with self.assertRaises(ValueError):integrity.verify(c)
    def test_unavailable_and_offline_policy(self):
        self.report(8,ground_dew='yes')
        self.clock.return_value=self.t+25
        self.config['sources']['secondary']='scorer A'
        self.policy.write_text(json.dumps(self.config))
        self.send(2)
        self.assertFalse(self.study()[0])
