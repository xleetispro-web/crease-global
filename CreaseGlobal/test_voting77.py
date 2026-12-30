"""Regression for the T20 chase agreement filter. No provider or model changes."""
import unittest, math
import horizons as hz
import oversight as check

class Voting(unittest.TestCase):
    def row(self,votes=(.3,.9,.95,.36,.02),weights=(.59,0.,0.,.41,0.),alpha=0.,prior=.46):
        spread=hz.chase_spread(votes,weights,alpha,prior)
        return dict(status='Enabled',value=hz.mix(votes,weights,alpha,prior),n=90,
            candidates=list(votes),weights=list(weights),prior_weight=alpha,prior=prior,
            loss=.15,baseline_loss=.2,spread=spread,all_spread=max(votes)-min(votes),
            warning='diverge' if spread>.25 else '')
    def review(self,row):
        p=dict(clock=check.clock([]),expanded=dict(scope='Post-test research',horizons={'chase':row}))
        check.inspect(p,dict(target=170),[])
        return row.get('reason') or row['value']
    def test_shadow_recorded_without_veto(self):
        r=self.row()
        self.assertGreater(r['all_spread'],.25)
        self.assertAlmostEqual(r['spread'],.06)
        self.assertAlmostEqual(self.review(r),.3246)
    def test_real_disagreement(self):
        self.assertEqual(self.review(self.row((.3,.3,.3,.56,.31))),'Large model disagreement')
        self.assertAlmostEqual(self.review(self.row((.25,.21,.9,.5,.1))),.3525)
    def test_small_positive_vote_and_active_prior(self):
        self.assertEqual(self.review(self.row(weights=(.59,.000001,0.,.409999,0.))),'Large model disagreement')
        self.assertEqual(self.review(self.row(alpha=.1,prior=.92)),'Large model disagreement')
    def test_guard_recomputes(self):
        for update in [dict(spread=0),dict(all_spread=.1),dict(prior=-1),dict(warning='wrong'),dict(value=.7),
                       dict(n=0),dict(loss=.5),dict(weights=[.1]*5),dict(candidates=[.3,.88,.9,.36,float('nan')])]:
            self.assertEqual(self.review(dict(self.row(),**update)),'Independent check failed')
    def test_reject_invalid(self):
        for update in [dict(votes=[.1]*4),dict(weights=[1,0,0,0,0]),dict(weights=[.7,-.4,.6,0,.1]),dict(prior=math.inf)]:
            with self.assertRaises(ValueError):self.row(**update)
    def test_withheld_stays_withheld(self):
        r=dict(status='Withheld',reason='Too few runs',candidates=[],value=None)
        self.assertEqual(self.review(r),'Too few runs')
