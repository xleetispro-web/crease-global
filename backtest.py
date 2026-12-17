"""Offline, date-blocked evaluation of a single competition from a Cricsheet ZIP."""
import argparse
import hashlib
import json
import math
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import engine
from history import parse


def archive(path):
    games, skipped = [], Counter()
    with zipfile.ZipFile(path) as z:
        for f in z.infolist():
            if not f.filename.endswith(".json"):
                continue
            try:
                if f.file_size > 5000000:
                    raise ValueError("oversize")
                game = parse(json.loads(z.read(f)), Path(f.filename).stem)
                if len(game) != 2:
                    raise ValueError("incomplete game")
                for row in game:
                    b = row["balls"]
                    if (sum(x["legal"] for x in b) < engine.rules(row["format"])[0]
                            and sum(x["wicket"] for x in b) < 10
                            and sum(x["runs"] for x in b) < (row["target"] or math.inf)):
                        raise ValueError("truncated innings")
                games.append(game)
            except (ValueError, TypeError, KeyError, IndexError) as exc:
                skipped[str(exc)] += 1
    return sorted(games, key=lambda g: (g[0]["date"], g[0]["match_id"])), skipped


def score(c, p, b):
    key = str(b["runs"])
    if key not in engine.RUNS:
        key = "other"
    c["n"] += 1
    c["run_logloss"] -= math.log(max(1e-15, p[key]))
    c["run_brier"] += sum((p[k] - (k == key))**2 for k in engine.RUNS)
    for k in ("wicket", "extras"):
        y = bool(b[k])
        c[k+"_brier"] += (p[k]-y)**2
        c[k+"_logloss"] -= math.log(max(1e-15, p[k] if y else 1-p[k]))
        bin_id = k + "_" + str(min(19, int(p[k]*20)))
        c[bin_id+"_count"] += 1
        c[bin_id+"_predicted"] += p[k]
        c[bin_id+"_observed"] += y


def metrics(c):
    result = {"n": c["n"], "calibration": {}}
    for k, v in c.items():
        if k.endswith(("brier", "logloss")):
            result[k] = v / c["n"]
        if k.endswith("_count"):
            label = k[:-6]
            result["calibration"][label] = [v, c[label+"_predicted"]/v, c[label+"_observed"]/v]
    return result


def evaluate(games):
    groups = defaultdict(list)
    ids = set()
    for game in games:
        key = game[0]["match_id"]
        if key in ids:
            raise ValueError("duplicate game")
        ids.add(key)
        groups[game[0]["date"]].extend(game)
    dates = sorted(groups)
    if len(dates) < 5:
        raise ValueError("at least five distinct dates required")
    start, freeze = len(dates)*3//5, len(dates)*4//5
    hist = engine.History()
    report = {"model": engine.VERSION, "first": dates[0], "last": dates[-1],
              "walk_start": dates[start], "holdout_start": dates[freeze], "games": len(games)}
    scores = defaultdict(Counter)
    endpoints = defaultdict(Counter)
    for i, day in enumerate(dates):
        split = "walk" if i < freeze else "holdout"
        if i >= start:
            base = engine.marginal(engine.normalize(engine.PRIOR + hist.table["all"]))
            for row in groups[day]:
                balls = row["balls"]
                args = row["format"], row["target"], hist
                prefix = []
                for b in balls:
                    p = engine.next_ball(prefix, *args)
                    score(scores[split+"_model"], p, b)
                    score(scores[split+"_pooled"], base, b)
                    prefix.append(b)
                if row["target"] is None:
                    fc = engine.forecast([], *args, trials=500)["innings"]
                    actual = sum(b["runs"] for b in balls)
                    c = endpoints[split]
                    c["n"] += 1
                    c["mae"] += abs(fc["mean"] - actual)
                    c["coverage"] += fc["low"] <= actual <= fc["high"]
        if i < freeze:
            hist.extend(b for row in groups[day] for b in row["balls"])
    report.update({k: metrics(c) for k,c in scores.items()})
    report["opening_first_innings"] = {k: dict(n=c["n"], mae=c["mae"]/c["n"],
        coverage=c["coverage"]/c["n"]) for k,c in endpoints.items()}
    report["loss_change"] = report["holdout_model"]["run_logloss"] - report["walk_model"]["run_logloss"]
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("zip")
    parser.add_argument("--last", type=int, default=0)
    parser.add_argument("--out", default="metrics.json")
    args = parser.parse_args()
    all_games, exclusions = archive(args.zip)
    sets = defaultdict(list)
    for game in all_games:
        sets[game[0]["competition"] + "/" + game[0]["format"]].append(game)
    output = {"sha256": hashlib.sha256(Path(args.zip).read_bytes()).hexdigest(),
              "skipped": exclusions, "last": args.last}
    for label, games in sets.items():
        subset = games[-args.last:]
        if len({g[0]["date"] for g in subset}) >= 5:
            output[label] = evaluate(subset)
        else:
            output[label] = "insufficient dates"
    Path(args.out).write_text(json.dumps(output, indent=2), encoding="utf8")
