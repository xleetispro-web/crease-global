"""Boundary checks for strict scope and prefix-only pressure estimates."""
from collections import Counter
import unittest
from unittest.mock import patch

import matrix53_research_pressure as study


def game(**kw):
    g = dict(id='g', fmt='T20', gender='male', scope='Domestic', day='2026-02-01', available='2026-02-02',
             hold='', venue='01010101', league='Big Bash League')
    g.update(kw)
    return g


def state(**kw):
    r = dict(n=60, r=80, w=2, phase='middle', target=180, i=2, scope='Domestic')
    r.update(kw)
    return r


KEY = study.scope(game())


def sample(date, available, *, y=0, runs=1, cohort=KEY):
    return dict(level=dict(innings='first', phase='early'), features=dict(day=date, available=available, scope=cohort),
                q=0.99, law=[(42, 1, 1.)], runs=runs, y=y)


class Pressure(unittest.TestCase):
    def test_first_innings_never_reads_eventual_target(self):
        status, features, positive_gap = study.pressure('T20', state(target=None, i=1))
        self.assertEqual(status, 'first')
        self.assertEqual(positive_gap, 0)
        self.assertEqual(features[-6:], [0.] * 6)
        with self.assertRaises(ValueError):
            study.pressure('T20', state(i=1))

    def test_signed_pace_gap_and_wickets(self):
        status, features, positive = study.pressure('T20', state())
        self.assertEqual(status, 'behind')
        self.assertGreater(positive, 0)
        self.assertEqual(study.pressure('T20', state(r=90))[2], 0)
        self.assertLess(study.pressure('T20', state(r=100))[1][9], 0)
        self.assertNotEqual(features, study.pressure('T20', state(w=7))[1])
        self.assertEqual(study.pressure('ODI', state(n=150))[0], 'behind')

    def test_invalid_targets(self):
        for r in [state(n=120), state(w=10), state(phase='late'), state(target=None), state(target=80)]:
            with self.assertRaises(ValueError):
                study.pressure('T20', r)

    def test_scope_and_time_are_joint_constraints(self):
        previous = dict(id='past', day='2026-01-20', available='2026-01-25', league='Indian Premier League')
        self.assertTrue(study.permitted(game(), game(**previous), '2024-02-01'))
        for change in [dict(available='2026-02-01'), dict(day='2024-01-01'), dict(id='g'), dict(fmt='ODI'),
                       dict(gender='female'), dict(scope='International'), dict(hold='revised')]:
            self.assertFalse(study.permitted(game(), game(**(previous | change)), '2024-02-01'))
        self.assertFalse(study.identity('local:game:1'))

    def test_prior_excludes_future_and_transformed_champion(self):
        one = sample('2026-01-01', '2026-01-02')
        two = sample('2026-01-02', '2026-01-03', runs=2)
        three = sample('2026-01-05', '2026-01-06', runs=8)
        four = sample('2026-10-20', '2026-10-21', runs=4)
        study.strict_prior(dict(fit=[one, two], calibration=[three], test=[four]), KEY)
        self.assertEqual(one['law'], two['law'])
        self.assertNotEqual(two['law'], three['law'])
        self.assertEqual(three['law'], four['law'])
        for row in [one, two, three, four]:
            self.assertNotIn('q', row)
            self.assertFalse(any(r in (42, 8) for r, _, _ in row['law']))
            self.assertAlmostEqual(sum(prob for _, _, prob in row['law']), 1)
        with self.assertRaises(ValueError):
            study.strict_prior(dict(fit=[sample('2026-01-01', '2026-01-01', cohort=('T20','male','International'))]), KEY)

    def test_venue_and_identical_pair_cannot_leak_between_scopes(self):
        other = game(id='past', day='2026-01-10', available='2026-01-12', scope='International', league='T20I')
        class Book:
            group = KEY
            all = {'past': other}
            def people(self, uid):
                return [(other['day'], other['available'], other['venue'], other['league'], 'past', 'team',
                         dict(balls=50, runs=100, behindBalls=20, behindRuns=60, chaseBalls=50, chaseRuns=100))]
            def pairs(self, a, b):
                return [('past', 'middle', 30, 40, 15, 3, 2, 29)]
        class History:
            book = Book()
            spots = {('all', 'middle', 2): Counter(attempts=500, runs=600, lost=32, credit=30)}
            day = '2026-02-01'
        with patch.object(study.p.engine_rules, 'next_pair', lambda *_: ('abcdef12', None, 'abcdffff')):
            def test():
                return study.observe(History(), game(), state(), [dict(wicket=False)])
            x, _, data = test()
            for name in ('role', 'venuePlayer', 'otherCompetitionDuel', 'pressureResponse'):
                self.assertFalse(data['hits'][name])
                self.assertFalse(any(x[name]))
            other.update(scope='Domestic', league='Indian Premier League')
            x, _, data = test()
            self.assertTrue(all(data['hits'].values()))
            other.update(league='Big Bash League')
            self.assertFalse(test()[2]['hits']['otherCompetitionDuel'])
            other.update(venue='ff00ff00')
            self.assertFalse(test()[2]['hits']['venuePlayer'])


if __name__ == '__main__':
    unittest.main()
