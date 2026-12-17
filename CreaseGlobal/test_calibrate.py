import unittest
from calibrate import margin, measure, intervals
from engine import History


class CalibrationTests(unittest.TestCase):
    def test_rank(self):
        rows = [(2, 10, y) for y in (11, 10, 0, 17, 50, 11, 6, 14, 4)]
        self.assertEqual(margin(rows), 7)
        self.assertEqual(measure(rows, 7)["coverage"], 8/9)
        self.assertEqual(measure(rows, 7)["mean_width"], 22)

    def test_small_sample(self):
        with self.assertRaises(ValueError):
            margin([(0, 1, 0)]*3)

    def test_one_per_checkpoint(self):
        wide = dict(batter="a", bowler="b", runs=1, bat=0, extras=1, legal=False, wicket=False)
        legal = dict(wide, legal=True, bat=1, extras=0)
        result = intervals([[{"balls":[wide,legal,wide,legal]}]], History(), [0,1,2])
        self.assertEqual([len(r) for r in result.values()], [1,1,0])
