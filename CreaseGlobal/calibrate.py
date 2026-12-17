"""Offline IPL interval experiment. Separate history, calibration and evaluation dates."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import mean

import engine
from backtest import archive


def margin(intervals, coverage=.8):
    """Split conformal expansion, never shrink. Entries are (low, high, actual)."""
    if not 0 < coverage < 1:
        raise ValueError("Invalid coverage")
    residuals = sorted(max(lo-y, y-hi, 0) for lo,hi,y in intervals)
    k = math.ceil((len(residuals)+1)*coverage)
    if k > len(residuals):
        raise ValueError("Too few independent matches for this coverage")
    return residuals[k-1]


def measure(intervals, delta=0):
    return dict(n=len(intervals), coverage=mean(lo-delta <= y <= hi+delta for lo,hi,y in intervals),
                mean_width=mean(hi-lo+2*delta for lo,hi,y in intervals),
                above=mean(y > hi+delta for lo,hi,y in intervals),
                below=mean(y < lo-delta for lo,hi,y in intervals))


def intervals(games, history, checkpoints):
    result = {k:[] for k in checkpoints}
    for game in games:
        balls = game[0]["balls"]
        total = sum(b["runs"] for b in balls)
        n = 0
        for i, b in enumerate(balls):
            if n in result and (i == 0 or balls[i-1]["legal"]):
                fc = engine.forecast(balls[:i], "T20", None, history, trials=500)["innings"]
                result[n].append((fc["low"], fc["high"], total))
            n += b["legal"]
    return result


def evaluate(games):
    if any((g[0]["competition"],g[0]["format"]) != ("Indian Premier League","T20") for g in games):
        raise ValueError("Only IPL T20")
    if len(set(g[0]["match_id"] for g in games)) != len(games):
        raise ValueError("duplicate ID")
    days = sorted({g[0]["date"] for g in games})
    if len(days) < 20:
        raise ValueError("insufficient history")
    a,b = days[len(days)*3//5], days[len(days)*4//5]
    train = [g for g in games if g[0]["date"] < a]
    history = engine.History(ball for g in train for row in g for ball in row["balls"])
    checkpoints = [0,36,60,96]
    calibration = intervals([g for g in games if a <= g[0]["date"] < b],history,checkpoints)
    corrections = {k:margin(calibration[k]) for k in checkpoints}
    test = intervals([g for g in games if g[0]["date"] >= b],history,checkpoints)
    return dict(model=engine.VERSION, train_matches=len(train), calibration_start=a, test_start=b,
                test_end=days[-1], checkpoints={
                    k:dict(calibration_n=len(calibration[k]), expansion=corrections[k],
                           raw=measure(test[k]), expanded=measure(test[k],corrections[k]))
                    for k in checkpoints})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("zip")
    parser.add_argument("--out", default="IPL_intervals.json")
    args = parser.parse_args()
    report = evaluate(archive(args.zip)[0])
    report["sha256"] = hashlib.sha256(Path(args.zip).read_bytes()).hexdigest()
    Path(args.out).write_text(json.dumps(report, indent=2),encoding="utf8")
