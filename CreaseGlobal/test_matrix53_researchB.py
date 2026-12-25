"""Synthetic isolation tests, without installing weights or opening any archive."""
import math
import unittest
from unittest.mock import patch

import matrix53_researchB as p
import matrix53_research_reference as ref


def row(game='a', runs=0, y=0):
    return dict(game=game, runs=runs, y=y,
                law=[(0, 0, 0.6), (1, 1, 0.1), (2, 0, 0.3)],
                x=dict(recentRole=[1.0], direct=[0.0], venuePhase=[1.0]),
                level=dict(pair='none', phase='middle'))


class Paired(unittest.TestCase):
    def test_no_late_or_crossing_rows(self):
        self.assertTrue(p.eligible(dict(day='2026-12-12', available='2026-12-14')))
        self.assertFalse(p.eligible(dict(day='2026-11-04', available='2026-12-15')))
        self.assertFalse(p.eligible(dict(day='2026-12-15', available='2026-12-16')))
        self.assertFalse(p.eligible(dict(day='2025-12-31', available='2026-01-30')))
        self.assertEqual(p.prior.split(dict(day='2026-06-27', available='2026-07-01')), 'crossing')
        self.assertEqual(p.prior.split(dict(day='2026-10-15', available='2026-10-15')), 'test')

    def test_one_game_is_not_many_games(self):
        pools = {key: [row()] * count for key, (count, _) in p.PROTOCOL['minimum'].items()}
        self.assertFalse(p.ready(pools))
        with self.assertRaises(ValueError):
            p.solve([[0]], [1])
        self.assertEqual([p.support(x) for x in [0, 1, 23, 24]], ['none', 'sparse', 'sparse', '24+'])

    def test_run_partition_and_overlapping_wicket(self):
        self.assertEqual(list(map(p.category, range(9))), [0, 1, 2, 3, 4, 6, 5, 6, 6])
        for x in [-1, 0.3, True]:
            with self.assertRaises(ValueError):
                p.category(x)
        law = p.flatten({(1, 0, 0, 1): 0.3, (1, 1, 0, 1): 0.1, (5, 1, 1, 0): 0.6})
        self.assertAlmostEqual(sum(p.values(law)[:-1]), 1)
        self.assertEqual(p.values(law)[1], 0.4)
        self.assertEqual(p.values(law)[-1], 0.4)
        self.assertEqual(p.labels(row(runs=1, y=1)), [0, 1, 0, 0, 0, 0, 0, 1])
        for v in [float('nan'), -0.1, 0.7]:
            with self.assertRaises(ValueError):
                p.flatten({(1, 0, 0, 1): v})

    def test_bounds_and_score_semantics(self):
        r = row(runs=1, y=1)
        score = p.rawscore(r, r['law'])
        self.assertAlmostEqual(score['wicket'], 0.81)
        self.assertAlmostEqual(score['runsBrier'], 0.36 + 0.81 + 0.09)
        self.assertAlmostEqual(score['wicketLoss'], math.log(10))
        self.assertEqual((score['mae'], score['coverage'], score['width']), (1, 1, 2))
        rare = p.rawscore(row(runs=4), r['law'])
        self.assertEqual((rare['unsupported'], rare['coverage']), (1, 0))
        self.assertTrue(math.isfinite(rare['runsLoss']))

    def test_zero_support_and_structural_zeros(self):
        r = row()
        data = [r] * 4 + [row('b', 2)]
        fit = p.train(data)
        self.assertEqual(set(fit), set(p.ARMS) - {'champion'})
        self.assertEqual(p.calibrate(data, 'direct', fit['direct']), 0)
        for arm, beta in fit.items():
            weight = p.calibrate(data, arm, beta)
            self.assertLessEqual(0, weight)
            self.assertLessEqual(weight, 1)
            new = p.predict(r, arm, fit, {arm: weight})
            self.assertEqual([e[:2] for e in r['law']], [e[:2] for e in new])
            self.assertAlmostEqual(sum(e[-1] for e in new), 1)
        self.assertIs(p.predict(r, 'champion', fit, {}), r['law'])
        with self.assertRaises(ValueError):
            p.blend(r['law'], r['law'], 1.1)

    def test_selection_ties_and_cluster_intervals(self):
        data = [row(str(i // 2)) for i in range(60)]
        fit = p.train(data)
        report = p.evaluate(data, fit, dict.fromkeys(fit, 0), 'champion')
        self.assertEqual(p.choose(report), 'champion')
        for arm in fit:
            self.assertEqual(report['scores'][arm]['wicket'][2], [0, 0])
        self.assertEqual(report['by']['pair']['none']['games'], 30)
        report2 = p.evaluate(data[:-2], {}, {}, 'champion')
        self.assertIsNone(report2['scores']['champion']['wicket'][2])
        self.assertAlmostEqual(report2['scores']['champion']['wicketCalibration']['ece'], 0.1)
        self.assertIn('dropMinusJoint', report['scores']['drop-direct'])

    def test_role_and_pair_missing_identity(self):
        class Book:
            def before(self, uid, cut, skip):
                return []
            def contact(self, *args):
                raise AssertionError('Must abstain on dismissed player')
        with patch.object(p.engine_rules, 'next_pair', lambda *_: ('a', 'c', 'b')):
            features, summary = p.blocks(Book(), {'fmt': 'T20', 'day': '2026-12-01', 'league': 'X', 'id': 'test'},
                                         dict(form=[], pair=[1] * 5, venue=[], league=[]),
                                         dict(phase='middle', n=90, i=1), [dict(wicket=True)])
        self.assertEqual(features['direct'], [0] * 4)
        self.assertEqual(summary['freshness'], 'unknown')
        self.assertEqual(summary['pair'], 'unknown')

    def test_extract_never_requests_reserve(self):
        class Book:
            all = {'older': dict(day='2026-01-01', available='2026-01-02', id='older'),
                   'reserve': dict(day='2026-12-21', available='2026-12-22', id='reserve')}
        requested = []

        class Cache:
            def execute(self, query, params):
                requested.append(params)
                return self

            def fetchone(self):
                return None
        parts, counts = p.extract(Book(), Cache(), None, None, 'frozen')
        self.assertFalse(parts)
        self.assertFalse(counts)
        self.assertEqual(requested, [('frozen', 'older')])

    def test_baseline_cannot_learn_test_outcomes(self):
        fit = [row('a', 0, 0), row('b', 7, 1)]
        a = ref.reference(fit, [row('c', 4, 1)])
        b = ref.reference(fit, [row('c', 1, 0)])
        self.assertEqual(a['fitRates'], b['fitRates'])
        self.assertAlmostEqual(a['fitRates'][-1], 0.5)
        self.assertAlmostEqual(a['fitRates'][-2], 2 / 9)
        with self.assertRaises(ValueError):
            ref.constant_law([])


if __name__ == '__main__':
    unittest.main()
