import unittest
from collections import Counter
from history import parse
from backtest import evaluate, score


def sample(i):
    wide = dict(batter="A", bowler="B", extras={"wides":1},
                runs=dict(total=1, batter=0, extras=1))
    bye = dict(batter="A", bowler="B", extras={"byes":1},
               wickets=[dict(kind="run out")], runs=dict(total=1, batter=0, extras=1))
    return dict(info=dict(match_type="T20", overs=20, balls_per_over=6,
                          dates=[f"2024-01-{i:02}"]),
                innings=[dict(team="X", overs=[dict(over=0, deliveries=[wide, bye])])])


class HistoryTests(unittest.TestCase):
    def test_extras(self):
        a,b = parse(sample(1), "1")[0]["balls"]
        self.assertFalse(a["legal"])
        self.assertTrue(b["legal"] and b["wicket"])

    def test_invalid(self):
        g = sample(2)
        g["innings"][0]["overs"][0]["deliveries"][0]["runs"]["batter"] = 4
        with self.assertRaises(ValueError):
            parse(g, "1")

    def test_revised(self):
        g = sample(2)
        g["info"]["outcome"] = {"method":"D/L"}
        with self.assertRaises(ValueError):
            parse(g, "1")

    def test_exact(self):
        c = Counter()
        p = dict.fromkeys(("0","1","2","3","4","6","other","extras","wicket"), 0)
        p["1"] = p["extras"] = 1
        score(c, p, parse(sample(1), "1")[0]["balls"][0])
        self.assertEqual(c["run_brier"], 0)
        self.assertEqual(c["extras_logloss"], 0)

    def test_split_and_leakage(self):
        games = [parse(sample(i), str(i)) for i in range(1, 6)]
        original = evaluate(games)
        self.assertEqual(original["holdout_start"], "2024-01-05")
        games[-1][0]["balls"][-1].update(bat=2, runs=3)
        changed = evaluate(games)
        self.assertEqual(original["walk_model"], changed["walk_model"])
        self.assertNotEqual(original["holdout_model"], changed["holdout_model"])
        with self.assertRaises(ValueError):
            evaluate(games + games[:1])
