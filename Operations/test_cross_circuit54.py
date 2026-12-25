"""Exposure cutoffs for the offline paired audit, no remote calls."""
import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from cross_circuit54 import signals,window


class Comparable(unittest.TestCase):
    base=dict(day='2026-02-18',id='m',fmt='T20',gender='female',scope='International',
              venue='v',league='Series')
    old=dict(base,id='prior',available='2025-12-13',day='2025-12-12',hold='',attempts=7,
             legal=6,outs=1,bounds=2,runs=10)
    def test_blocked(self):
        for x in (dict(fmt='ODI'),dict(gender='male'),dict(scope='Other'),dict(id='m'),
                  dict(day='2026-02-18'),dict(available='2026-02-19'),dict(available=''),
                  dict(legal=5),dict(hold='correction')):
            with self.subTest(x):self.assertFalse(any(signals(self.base,[dict(self.old,**x)]).values()))

    def test_split(self):
        same=signals(self.base,[self.old]);self.assertEqual(same['same12'],same['same24'])
        self.assertTrue(same['league'] and same['venue'])
        transfer=signals(self.base,[dict(self.old,scope='Domestic',league='WBBL')])
        self.assertIsNone(transfer['circuit'])
        self.assertEqual(transfer['allCircuits'],same['circuit'])
        self.assertEqual(transfer['stratified'],[0.]*4+same['circuit'])

    def test_windows(self):
        self.assertEqual(window('2024-02-29',1),'2023-02-28')
        rows=[dict(self.old,day='2024-02-18',league='Other',venue='different')]
        x=signals(self.base,rows)
        self.assertIsNone(x['same12'])
        self.assertIsNone(x['venue'])
        self.assertEqual(x['same24'],x['otherLeagues'])
        self.assertIsNone(x['league'])


if __name__=='__main__':unittest.main()

