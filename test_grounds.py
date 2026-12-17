import unittest
from unittest.mock import patch

import grounds


class VenueTests(unittest.TestCase):
    def test_rates_and_toss(self):
        row=dict(runs=1,legal=True,phase='powerplay',bat=1,batter='A',bowler='B',dismissal='',wicket=False)
        first=[dict(row,legal=False,bat=0)]+[row]*120
        chase=[dict(row,runs=6,bat=6)]*21
        data=[dict(format='T20',date='2025-02-01',balls=first,target=None),dict(balls=chase,target=122)]
        game=dict(info=dict(outcome=dict(winner='X'),toss=dict(winner='X')))
        venue=grounds.stats()
        with patch.object(grounds.history,'parse',return_value=data):
            grounds.summarize(game,'abc',venue)
        out=grounds.report(venue)
        self.assertIn('1 chased',out['Results'])
        self.assertIn('1 of 1',out['Toss winner won'])
        self.assertIn('141 legal',out['Powerplay'])
        self.assertEqual('A 246',out['Bat runs'])
        self.assertIn('121.0 avg',out['First innings'])

    def test_reject_short(self):
        row=dict(runs=0,legal=True,wicket=False)
        first=dict(format='T20',balls=[row],target=None)
        with patch.object(grounds.history,'parse',return_value=[first,first]):
            with self.assertRaises(ValueError):
                grounds.summarize({'info':{}},'abc',grounds.stats())

    def test_tie_and_empty(self):
        venue=grounds.stats()
        self.assertIn('No eligible',grounds.report(venue)['Coverage'])
        venue['games']=[('2025-01-01','match',122,122)]
        out=grounds.report(venue)
        self.assertIn('1 tied',out['Results'])
        self.assertEqual(out['Toss winner won'],'Unknown')
