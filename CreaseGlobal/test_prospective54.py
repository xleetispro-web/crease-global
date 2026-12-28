"""Offline paired clock exercises. The feed is synthetic, never live credit."""
import json
import sqlite3
import time
import unittest
from unittest.mock import patch
import core
import feed
import condition_ledger as journal
import live_validation as live
import major_research as major
import prospective54 as audit
import test_condition_ledger as paired
import test_major_research as single


class Paired(unittest.TestCase):
    def setUp(self):
        if not audit.artifact():
            # Source-only checkouts have no installed manifest.
            p=patch.object(audit,'artifact',return_value='a'*64)
            p.start()
            self.addCleanup(p.stop)
        paired.LiveResearch.setUp(self)
    send=paired.LiveResearch.send

    def summary(self):
        t=self.t+86400
        with core.db() as c:
            return live.compute(c,t,journal._policy(self.home,t))

    def test_shadow_gets_correct_innings_from_paired_feed(self):
        # This transport does not accept arbitrary provider-defined 'number'.
        with patch('six29.forecast',return_value={}) as observer:
            self.clock.return_value=self.t+18
            self.assertEqual(self.send(1),'Live')
            self.assertEqual(observer.call_args.args[0]['number'],2)
            self.assertEqual(observer.call_args.args[0]['target'],8)

    def test_new_attempts_zero_weight_and_early_finish(self):
        self.clock.return_value=self.t+18
        self.send(1)
        self.clock.return_value=self.t+24
        self.send(2)
        report=self.summary()
        stats=report['independent54']
        self.assertEqual((stats['studyGoal'],stats['attempts'],stats['closedGames']),(75,2,1))
        self.assertEqual(stats['receipts']['publishedRevisions'],2)
        self.assertEqual(report['eligible'],2)
        rows={v['component']:v for v in stats['metrics'] if v['horizon']=='wicket'}
        self.assertTrue(set(audit.PRIMARY[:5])<=set(rows))
        for engine in audit.PRIMARY[:5]:
            self.assertEqual(rows[engine]['n'],2)
            self.assertAlmostEqual(rows[engine]['sameRowsChampion'],rows['Champion']['value'])
        self.assertIn(audit.FIVE,rows)
        self.assertFalse({'current','next','5','checkpoint_6'} & {v['horizon'] for v in stats['metrics']})
        self.assertTrue(any(v['horizon']=='innings' for v in stats['metrics']))
        self.assertEqual(self.send(2),'Unchanged')
        self.assertEqual(self.summary(),report)
        with core.db() as c:
            item=journal._read(journal._last(c,self.key,0)[0][4])
            frozen=item['receipt54']
            self.assertEqual(frozen['attempt'],1)
            self.assertEqual(frozen['target'],8)
            self.assertEqual(frozen['prior'],None)
            self.assertEqual(frozen['policy'],'paired')
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute("update condition_journal set created=0")

    def test_clockless_tail_rejects_long_label(self):
        self.clock.return_value=self.t+17;self.send(1)
        self.clock.return_value=self.t+25;self.send(2,clock=False)
        r=self.summary()
        self.assertEqual(r['eligible'],1)
        self.assertIn('unverified_suffix',r['excluded'])
        self.assertEqual(r['independent54']['closedGames'],0)
        self.assertFalse(any(v['horizon']=='innings' for v in r['independent54']['metrics']))

    def test_corroborated_clock_edit_still_disputed(self):
        self.clock.return_value=self.t+18;self.send(1)
        self.assertEqual(self.summary()['eligible'],1)
        self.clock.return_value=self.t+19
        for source in ('primary','secondary'):
            path=self.home/'inbox'/('fieldcase.'+source+'.json')
            d=json.loads(path.read_text())
            d['event_times']=[self.t+14]
            path.write_text(json.dumps(d))
        self.assertEqual(feed.sync('fieldcase'),'Unchanged')
        self.assertEqual(feed.sync('fieldcase'),'Unchanged')
        r=self.summary()
        self.assertEqual(r['eligible'],0)
        self.assertEqual(r['excluded']['disputed'],1)
        with core.db() as c:
            self.assertEqual(c.execute("select count(*) from audit where action='study_clock_dispute'").fetchone()[0],1)

    def test_no_retroactive_refresh(self):
        self.clock.return_value=self.t+108
        for source in ('primary','secondary'):
            d=dict(self.meta,source=source,stamp=self.clock.return_value,balls=self.balls[:1],event_times=[self.t+105])
            path=self.home/'inbox'/('fieldcase.'+source+'.json')
            path.write_text(json.dumps(d))
        self.assertEqual(feed.sync('fieldcase'),'Live')
        r=self.summary()
        self.assertEqual(r['eligible'],0)
        self.assertEqual(r['excluded']['expired'],1)

    def test_clustered_differences_require_multiple_games(self):
        m=audit.Values()
        for _ in range(60):m.add('one',1,.3,.25)
        self.assertNotIn('pairedMatchSE',m.report('wicket'))
        for game in range(5):m.add(str(game),0,.3,.25)
        result=m.report('wicket')
        self.assertGreater(result['pairedMatchSE'],0)
        self.assertEqual(result['matches'],6)

    def test_source_alias_and_skew(self):
        rules=dict(sources={'x':' SAME','y':'same '},token='a')
        marker=dict(event=18,received=20,sources=['x','y'],pair54=dict(study='a',events=[18,19]))
        self.assertIsNone(audit.paired_stamp(rules,marker,20))
        rules['sources']['y']='second'
        self.assertIsNotNone(audit.paired_stamp(rules,marker,20))
        marker['pair54']['events']=[18,21]
        self.assertIsNone(audit.paired_stamp(rules,marker,20))
        self.clock.return_value=self.t+24;self.send(2,skew=3)
        r=self.summary()
        self.assertEqual(r['eligible'],0)
        self.assertEqual(r['excluded']['clock_disagreement'],2)

    def test_champion_not_replaced_by_last_ground_estimate(self):
        from collections import Counter
        self.clock.return_value=self.t+24;self.send(2)
        with core.db() as c:
            row=next(live.dataset(c,self.t+86400,journal._policy(self.home,self.t+86400),Counter()))
        p=row['p']
        q=p['probs']['wicket']
        p['six29']=dict(state=p['prefix'],scope='Prospective shadow',trained=self.t-3,
                        built=self.t-1,weight=0,independent=False,version='synthetic',
                        names=list(audit.PRIMARY),probabilities=[.1]*5+[.27],blend=.15,
                        runs={k:1/7 for k in audit.BINS},
                        surface=dict(version='synthetic',weight=0,labels=['proxy'],estimates=[.94]))
        z=live.Summary();z.event(row)
        self.assertEqual(z.recent[0][6],q)
        self.assertEqual(z.days[row['day']][2],q)
        self.assertEqual(z.audit54.report()['commonSix'],1)
        scores=z.audit54.report()['metrics']
        line=next(v for v in scores if v['component']==audit.SIX and v['horizon']=='wicket')
        self.assertAlmostEqual(line['value'],.27**2)
        p['six29']['built']=self.t+6
        z=live.Summary();z.event(row)
        self.assertEqual(z.audit54.holds['missing/'+audit.SIX],1)

    def test_frozen_receipt_rejects_wrong_horizon_and_tamper(self):
        self.clock.return_value=self.t+24;self.send(2)
        from collections import Counter
        with core.db() as c:
            row=next(live.dataset(c,self.t+86400,journal._policy(self.home,self.t+86400),Counter()))
        args=(row['ledger'],row['p'],row['pos'],row['revision'],row['cut'],row['issued'],row['event'])
        sealed=row['receipt54']
        self.assertTrue(audit.validate(sealed,*args))
        for edit in ({'attempt':2},{'target':7},{'revision':2},{'prefix':'wrong'},{'policy':'single'}):
            self.assertFalse(audit.validate(dict(sealed,**edit),*args))


class Major(unittest.TestCase):
    setUp=single.Research.setUp
    write=single.Research.write

    def test_six_votes_cannot_be_assumed_from_the_review(self):
        vote=dict(names=list(audit.PRIMARY),probabilities=[.1]*6,blend=.1,state='x',weight=0,
                  independent=False,scope='Prospective shadow',trained=1,built=2,version='stable')
        for edit in ({'built':5},{'state':'y'},{'weight':.1},{'blend':1.01},{'probabilities':[.1]*5+[None]},
                     {'probabilities':[.1]*5+[float('nan')]},{'trained':False},{'names':None}):
            self.assertFalse(audit.six_ok(dict(vote,**edit),'x',3))
        self.assertTrue(audit.six_ok(vote,'x',3))
        metrics={}
        audit.issued_primary(metrics,dict(forecast=dict(wicket=.1),execution=dict(six29=vote),state_id='x'),3)
        self.assertEqual(metrics['published54'],{audit.BASE:1,audit.SIX:1,audit.FULL:1})

    def test_score_only_clocks_earn_nothing(self):
        self.write(single.fixture(6,event_times=[None]*6))
        d=major._valid(major._row(self.c,111))
        r=d['receipt54']
        self.assertEqual((r['policy'],r['attempt'],r['providerEvent']),('single',7,None))
        self.assertIsNotNone(r['five'])
        self.assertEqual(r['forecastId'],d['forecast']['review_id'])
        self.write(single.fixture(7,now=single.START+310,event_times=[None]*7))
        view=audit.single_source(self.c)
        self.assertEqual(view['independent'],0)
        self.assertEqual(view['counts']['unclocked'],1)
        self.assertEqual(view['counts']['forecasts'],2)
        self.assertEqual(view['counts']['scored'],0)
        self.assertEqual(view['counted'],2)
        self.assertEqual(view['publishedByEngine']['Champion'],2)
        self.assertEqual(view['publishedByEngine']['Gradient boosting'],2)
        self.assertNotIn(audit.SIX,view['publishedByEngine'])
        self.assertFalse(major.publish(self.c,111))
        self.assertEqual(audit.single_source(self.c),view)
        self.assertEqual(self.c.execute('select count(*) from sm_shadow').fetchone()[0],2)


class StrictDashboard(unittest.TestCase):
    def test_top_categories_only_for_unique_maxima(self):
        z=audit.Values()
        dist=dict(win1=.55,win2=.35,tie=.10)
        z.add('one','win1',dist,dist)
        z.add('one','win2',dist,dist)
        z.add('two','win1',dict(win1=.45,win2=.45,tie=.10),dist)
        z.add('three','win2',dict(win1=.55,win2=.35,tie=.90),dist)
        r=z.report('match')
        self.assertEqual((r['n'],r['classified'],r['tiedTop'],r['accuracy']),(3,2,1,.5))
        self.assertEqual(r['matches'],2)
        # The tied distribution still contributes to Brier loss. Its excess
        # loss is (.515 - .335) / 3 across these three forecasts.
        self.assertAlmostEqual(r['delta'],.06)
        self.assertNotIn('accuracy',audit.Values().report('ball'))

    def test_run_bin_loss_and_projection_mae(self):
        z=audit.Values()
        dist=dict.fromkeys(audit.BINS,0.)
        dist.update({'0':.75,'1':.25})
        z.add('one','1',dist,dist)
        z.add('one','0',dist,dist)
        z.add('two','7',dist,dist)
        self.assertEqual(z.report('ball')['accuracy'],.5)
        self.assertAlmostEqual(z.report('ball')['value'],.625)
        r=audit.Values()
        r.add('one',3,8,4,(1,10))
        r.add('one',4,3,8,(0,5))
        self.assertEqual(r.report('5')['value'],3.)
        self.assertEqual(r.report('5')['delta'],.5)

    def test_reported_rows_must_be_distinct_live_revisions(self):
        from collections import Counter
        t=Paired()
        self.addCleanup(t.doCleanups)
        t.setUp()
        t.clock.return_value=t.t+24
        t.send(2)
        with core.db() as c:
            r=next(live.dataset(c,t.t+86400,journal._policy(t.home,t.t+86400),Counter()))
        v=audit.Matrix()
        v.add(dict(r,receipt54=dict(r['receipt54'],release='unknown')))
        with patch.object(audit,'artifact',return_value=None):
            v.add(dict(r,receipt54=dict(r['receipt54'],release=None)))
        v.add(dict(r,pairedClock54=False))
        v.add(dict(r,settled_at=None))
        v.add(dict(r,issued=r['event']))
        v.add(dict(r,receipt54=dict(r['receipt54'],state54=dict(revised=True))))
        self.assertEqual(v.attempts,0)
        v.add(r)
        v.add(r)
        self.assertEqual(v.attempts,1)
        self.assertEqual(v.holds['duplicate'],1)
        proof=v.report()['settlements'][0]
        self.assertEqual(proof['target'],8)
        self.assertEqual(proof['atIssue']['stage'],'chase')
        self.assertLess(proof['issued'],proof['occurred'])
        self.assertLessEqual(proof['occurred'],proof['settled'])
        self.assertEqual(proof['actual']['runs'],4)
        json.dumps(v.report(),allow_nan=False)
        for i in range(20,0,-1):
            v.add(dict(r,key='other-%d'%i,settled_at=r['settled_at']+i))
        self.assertEqual([e['id'] for e in v.report()['settlements']],
                         ['other-%d'%i for i in range(20,4,-1)])
