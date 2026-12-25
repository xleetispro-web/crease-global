"""Regression checks for the paired review and revised-term boundary handling."""
import unittest

import chase48
import session53
import session53_diagnostics as diag
import session53_fit as fit
import session53_revised as revised
from test_session53 import dots, packet, match, source


def chase(over=14,maximum=15,**changes):
    fixture = dict(id=1,format='T20',innings=2,rpc_target=144,rpc_overs=maximum,
                   provider_status='2nd innings',status='Live',
                   periods=[dict(innings=2,overs=over,runs=111,wickets=3)])
    return dict(fixture,**changes)


class Revised(unittest.TestCase):
    def test_current_and_next_are_disjoint(self):
        for over,maximum,left,allowed in [(14,15,6,False),(13,15,12,True),('13.5',15,7,True),
                ('14.1',15,5,False),('13.5','14.5',6,False),('0.0',1,6,False)]:
            equation = chase48.read(chase(over,maximum))
            self.assertEqual(equation['remaining'],left)
            self.assertEqual('next' in equation['windows'],allowed)
            self.assertEqual(equation['windows']['over'],6-revised.legal_count(over)%6)
        self.assertIsNone(revised.legal_count('13.6'))
        self.assertIsNone(revised.legal_count('13.00'))

    def test_change_retracts_and_missing_terms_are_unknown(self):
        x = chase48.read(chase())
        self.assertEqual((x['required'],x['rate']),(33,33))
        for patch in [dict(rpc_target=147), dict(maximum=16),dict(over='14.1')]:
            self.assertNotEqual(x['revision'],chase48.read(chase(**patch))['revision'])
        for patch in [dict(changed=True),dict(rpc_target=None),dict(maximum=None),dict(format='Hundred'),
                      dict(status='Completed'),dict(provider_status='Innings Break'),dict(gaps=1),
                      dict(over='14.6'),dict(provider_status='No Result'),dict(provider_status='Interrupted'),
                      dict(provider_status='Abandoned'),dict(provider_status='Tied'),dict(rpc_target=111)]:
            self.assertNotIn('rate',chase48.read(chase(**patch)))
        self.assertIsNone(chase48.read(chase(super_over=True)))

    def test_unsupported_regulation_aliases_hold(self):
        b = dots(6)
        for patch in [dict(rpc_overs=18),dict(rpc_target=120),dict(revised_target=120),dict(limit=114),
                      dict(status='Completed'),dict(status='Abandoned'),dict(status='No Result'),
                      dict(status='Tied'),dict(status='Interrupted'),dict(super_over=True)]:
            self.assertEqual(session53.review(match(**patch),b,packet(b),{})['status'],'Withheld')

    def test_revised_review_frame(self):
        b = dots(35)
        m = match(origin='Live',state_id='prefix',number=1)
        frame = dict(format='T20',id='prefix',status='1st Innings',target=None,innings=1,score=35,legal=35,
                     wickets=0,complete=True,terminal=False,rules=dict(limit=120,unit=6,revised=False))
        def review(**patch):
            return session53.review(m,b,packet(b),{'current':source(2)},frame=dict(frame,**patch))
        self.assertEqual(review()['rows']['6']['value'],37)
        for patch in [dict(status='Innings Break'),dict(status='Rain Delay'),dict(innings=2),dict(format='ODI'),
                      dict(terminal=True),dict(id='other'),dict(rules=dict(limit=114,unit=6)),
                      dict(rules=dict(limit=120,unit=5)),dict(rules=dict(limit=120,unit=6,revised=True))]:
            self.assertEqual(review(**patch)['status'],'Withheld')

    def test_revised_historical_replay(self):
        prefix = dots(11)
        prefix[1].update(wide=1,bat=0,legal=False,extras=1)
        prefix[3]['wicket'] = True
        tested,last,sample = revised.assertions('sample','T20',dict(overs=2,runs=14),prefix)
        self.assertEqual((tested,last),(2,1))
        self.assertEqual((sample['wickets'],sample['required'],sample['remaining']),(1,8,7))
        with self.assertRaises(ValueError):
            revised.assertions('sample','T20',dict(overs=1,runs=10),prefix)

    def test_all_six_ball_limits(self):
        for limit in range(1,21):
            for used in range(limit*6):
                d = chase48.read(chase(f'{used//6}.{used%6}',limit))
                self.assertEqual('next' in d['windows'],used//6+2<=limit)
                self.assertTrue(all(v<=limit*6-used for v in d['windows'].values()))


class Analysis(unittest.TestCase):
    def test_support_not_slope(self):
        for coeff in (-.1,0,.1):
            table = fit.Scoreboard()
            x = [0.]*fit.N
            i = len(session53.STATE)+session53.EXTRA.index('pair')
            x[i:i+2] = coeff,1
            table.score('g',6,x,None,0,True,None,None,None)
            self.assertEqual(table.context_counts['pair'],1)
            x[i:i+2] = .1,0
            table.score('g',6,x,None,0,True,None,None,None)
            self.assertEqual(table.context_counts['pair'],1)

    def test_bootstrap_pairs_and_hold(self):
        score = fit.Score()
        for j in range(50):
            score.add(str(j),10,7,3,12,8)
        self.assertEqual(diag.bootstrap(score,30)['delta95'],[-1.,-1.])
        self.assertFalse(diag.bootstrap(fit.Score()))
        with self.assertRaises(ValueError):
            diag.compare(dict(n=10),dict(n=5))

    def test_ablation_support_and_multiplicity(self):
        row = dict(n=10,difference=1,lower=.1,upper=1.9,ablated_n=10,state=6,incumbent=7,
                   context_delta=2)
        small = dict(row,lower=None,upper=None,ablated_n=9)
        diag.adjust([row,small])
        self.assertAlmostEqual(row['holm'],2*row['p'])
        self.assertIsNone(small['holm'])
        self.assertIn('omitted',small['diagnosis'])
        self.assertIn('reversed',row['diagnosis'])
