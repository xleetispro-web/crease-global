"""Offline negative controls for the paired historical audit."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_study54 as study
import player_audit54 as audit


class Data:
    def __init__(self):
        self.all = {}
        self.hits = []
        self.rows = []

    def insert(self, key, day, available, phase='middle', place='A', hold=''):
        self.all[key] = dict(day=day, available=available, hold=hold, venue=place)
        self.hits.append((key, phase, 6, 9, 1, 1, 1, 6))
        self.rows.append((day, available, place, 'L', key, 'team', dict(balls=6)))

    def before(self, player, cut, skip):
        return self.rows

    def pairs(self, a, b):
        return self.hits


class PairedStudy(unittest.TestCase):
    game = dict(day='2026-02-20', id='target', venue='A')

    def test_calendar(self):
        self.assertEqual(study.yearly('2024-02-29', 1), '2023-02-28')
        self.assertEqual(study.yearly('2026-01-01', 1), '2025-01-01')
        self.assertEqual(study.months24('2024-02-29'), '2022-02-28')

    def test_late_revision_and_future_games(self):
        b = Data()
        b.insert('prior', '2025-12-30', '2026-01-01')
        b.insert('late', '2026-01-02', '2026-03-02')
        b.insert('target', '2025-12-31', '2026-01-01')
        b.insert('same', '2026-02-20', '2026-02-20')
        b.insert('future', '2026-03-01', '2026-01-02')
        self.assertEqual([row[4] for row in study.before(b, 'abcd0000', self.game, 'balls')], ['prior'])
        self.assertFalse(study.before(b, 'local:target:1', self.game, 'balls'))
        self.assertFalse(study.before(b, 'abcd0000', self.game, 'attempts'))
        tally, at = study.legal_counts(b, 'abcd0000', 'abcd2222', self.game, 'middle')
        self.assertEqual(tally, [6, 9, 1, 1, 1, 6])
        self.assertEqual(tally, at)

    def test_observed_sparse_pair(self):
        b = Data()
        b.insert('earlier', '2026-01-12', '2026-01-15')
        b.insert('elsewhere', '2025-10-13', '2025-10-20', place='B')
        b.insert('held', '2025-10-14', '2025-10-20', hold='identity')
        b.insert('mismatch', '2025-10-16', '2025-10-20', phase='early')
        all0, at = study.legal_counts(b, 'abcd0000', 'abcd2222', self.game, 'middle')
        self.assertEqual((all0[5], at[5]), (12, 6))
        self.assertEqual(study.legal_counts(b, 'abcd0000', None, self.game, 'middle')[0][5], 0)
        self.assertEqual(study.legal_counts(b, 'abcd0000', 'abcd0000', self.game, 'middle')[0][5], 0)
        self.assertEqual(study.encounter([9,1,1,1,0,5], .1, .9), [0.,0.])

    def test_regulation(self):
        rows = [('one','chase',.7), ('one','chase',.6), ('two','defense',.4)]
        result = audit.regulation(rows)
        self.assertEqual((result['games'], result['n']), (2,3))
        self.assertIsNone(result['interval95'])
        self.assertAlmostEqual(result['brier'], (.09+.16+.16)/3)
        with self.assertRaises(ValueError):
            audit.regulation(rows + [('one','defense',.5)])
        with self.assertRaises(ValueError):
            audit.regulation([('two','abandoned',.4)])

    def test_crossing_and_ablation(self):
        with self.assertRaises(ValueError):
            study.verify(dict(fit=[{'game':'1'}], test=[{'game':'1'}]), {})
        self.assertEqual(study.ARMS['champion'], ())
        for feature in study.BLOCKS:
            self.assertEqual(set(study.ARMS['drop-' + feature]), set(study.BLOCKS) - {feature})


if __name__ == '__main__':
    unittest.main()
