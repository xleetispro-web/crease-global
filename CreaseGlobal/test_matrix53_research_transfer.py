"""Offline source-boundary and exposure tests for the T20 transfer experiment."""
import unittest

import matrix53_research_transfer as x


def game(**kw):
    base = dict(id='past', day='2026-01-10', available='2026-01-11', gender='male', fmt='T20', hold='',
                scope='Domestic', league='Indian Premier League', venue='abcdef01')
    base.update(kw)
    return base


class SourceFence(unittest.TestCase):
    def setUp(self):
        self.g = game(id='new', league='Big Bash League', day='2026-11-25')
        self.cut = '2024-11-25'

    def test_cross_competition_and_venue_are_independent(self):
        self.assertCountEqual(x.pools(self.g, game(), self.cut), ['otherCompetition', 'exactVenue'])
        self.assertEqual(x.pools(self.g, game(league='Big Bash League'), self.cut), ['exactVenue'])
        self.assertEqual(x.pools(self.g, game(venue='abcdef33'), self.cut), ['otherCompetition'])
        self.g['venue'] = ''
        self.assertEqual(x.pools(self.g, game(venue=''), self.cut), ['otherCompetition'])

    def test_franchise_and_international_directions(self):
        t20i = game(scope='International', league='T20 world cup', venue=None)
        self.assertEqual(x.pools(self.g, t20i, self.cut), ['otherScope'])
        self.g.update(scope='International', league='T20 world cup')
        self.assertEqual(x.pools(self.g, game(venue=None), self.cut), ['otherScope'])
        self.assertFalse(x.pools(self.g, game(venue=None, league='Syed Mushtaq Ali Trophy'), self.cut))
        self.assertEqual(x.tag(t20i), 'T20I')
        self.assertEqual(x.tag(game()), 'IPL')

    def test_exclusions(self):
        for kw in [dict(fmt='ODI'), dict(gender='female'), dict(available='2026-11-25'), dict(day='2024-11-24'),
                   dict(day='2026-11-25'), dict(hold='no result'), dict(id='new')]:
            self.assertFalse(x.pools(self.g, game(**kw), self.cut))
        self.assertFalse(x.identified('local:game:1'))
        self.assertFalse(x.identified(None))
        self.assertTrue(x.identified('aabbcc11'))

    def test_exposure_counts_unique_people(self):
        batch = [dict(game='a', features={'exactVenue': {'a', 'b'}})] * 3
        batch.append(dict(game='b', features={'exactVenue': {'a'}}))
        self.assertEqual(x.exposures(batch)['exactVenue'], [4, 2, 2])
        d = {'fit': {'duelOtherScope': [95, 10, 18]}, 'calibration': {'duelOtherScope': [12, 2, 4]}}
        self.assertFalse(x.sufficient(d, 'duelOtherScope'))
        d['calibration']['duelOtherScope'][1] = 3
        self.assertTrue(x.sufficient(d, 'duelOtherScope'))

    def test_same_gender_and_t20_are_hard_boundaries(self):
        class Scoped:
            def __init__(self, *group):
                self.group = group
        book = Scoped('T20', 'male', 'International')
        x.Observer(book, Scoped('T20', 'male', 'Domestic'))
        for candidate in [book, Scoped('T20', 'female', 'Domestic'), Scoped('ODI', 'male', 'Domestic')]:
            with self.assertRaises(ValueError):
                x.Observer(book, candidate)


if __name__ == '__main__':
    unittest.main()
