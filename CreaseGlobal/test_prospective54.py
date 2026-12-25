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
    setUp=paired.LiveResearch.setUp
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
        self.assertEqual(self.c.execute('select count(*) from sm_shadow').fetchone()[0],2)
