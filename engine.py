"""Pre-delivery joint event model. See MODEL.md for assumptions and data contract."""
from bisect import bisect_right
from collections import Counter, defaultdict
from itertools import accumulate
from math import isfinite, isclose
from random import Random

VERSION = "joint-0.1"
RUNS = ("0", "1", "2", "3", "4", "6", "other")
# Illustrative prior mass for (total, bat, legal, wicket, extras).
PRIOR = Counter({
    (0,0,True,False,0): 31, (0,0,True,True,0): 5,
    (1,1,True,False,0): 34, (2,2,True,False,0): 8,
    (3,3,True,False,0): 1, (4,4,True,False,0): 11,
    (6,6,True,False,0): 5, (1,0,False,False,1): 3,
    (1,0,True,False,1): 1, (5,4,False,False,1): .5,
    (1,1,True,True,0): .5,
})


def rules(format):
    key = format.lower().replace(" ", "")
    if key in ("hundred", "thehundred", "100", "h100"):
        return 100, 5, 25, 20
    if key == "t20":
        return 120, 6, 36, 24
    raise ValueError("Unsupported format")


def phase(n, cfg):
    return "powerplay" if n < cfg[2] else "death" if n >= cfg[0]-cfg[3] else "middle"


def event(b):
    r, a, l, w, e = (b[k] for k in ("runs","bat","legal","wicket","extras"))
    if (any(type(x) is not int or x < 0 for x in (r,a,e))
            or r != a+e or type(l) is not bool or type(w) is not bool
            or (not l and not e)):
        raise ValueError("Invalid delivery")
    return r,a,l,w,e


def contexts(batter, bowler, venue):
    if batter:
        yield "Batter", batter
    if bowler:
        yield "Bowler", bowler
    if batter and bowler:
        yield "Matchup", (batter,bowler)
    if venue:
        yield "Venue", venue


class History:
    """Index only finalised comparable matches available before the cutoff."""
    def __init__(self, records=()):
        self.table = defaultdict(Counter)
        self.extend(records)

    def extend(self, records):
        for b in records:
            ev = event(b)
            self.table["all"][ev] += 1
            if b.get("phase"):
                self.table["Phase", b["phase"]][ev] += 1
            for key in contexts(b.get("batter"), b.get("bowler"), b.get("venue")):
                self.table[key][ev] += 1


def normalize(c):
    n = sum(c.values())
    return Counter({k:v/n for k,v in c.items()})


def update(base, data, strength):
    counts = Counter({k:v*strength for k,v in base.items()})
    counts.update(data)
    return normalize(counts)


def marginal(dist):
    p = dict.fromkeys((*RUNS, "wicket", "extras"), 0.)
    for (r,a,l,w,e), weight in dist.items():
        p[str(r) if str(r) in RUNS else "other"] += weight
        p["wicket"] += weight*w
        p["extras"] += weight*(e > 0)
    return p


def prepare(balls, format, target, history):
    cfg = rules(format)
    if target is not None and (type(target) is not int or target <= 0):
        raise ValueError("Target must be runs required to win from start")
    score = n = lost = stand = 0
    done = False
    recent = []
    for b in balls:
        if done:
            raise ValueError("Delivery after innings end")
        ev = event(b)
        recent.append(ev)
        score += ev[0]
        n += ev[2]
        lost += ev[3]
        stand = 0 if ev[3] else stand+ev[0]
        done = lost >= 10 or n >= cfg[0] or (target is not None and score >= target)
    if done:
        return None
    db = (history if isinstance(history, History) else History(history or ())).table
    pooled = normalize(PRIOR + db.get("all", Counter()))
    stage = phase(n, cfg)
    last = balls[-1] if balls else {}
    batter = last.get("next_batter", last.get("batter"))
    bowler = last.get("next_bowler", last.get("bowler"))
    keys = list(contexts(batter, bowler, last.get("venue")))
    samples = {label: db.get((label,key), Counter()) for label,key in keys}
    # Cap influence of each correlated subset, including this innings.
    current = Counter(recent[-18:])

    def model(part, players):
        base = update(pooled, db.get(("Phase", part), {}), 200)
        mixture = Counter(base)
        for label, counts in samples.items():
            if players or label == "Venue":
                mixture.update(update(base, counts, 80))
        return update(normalize(mixture), current, 100)

    joint = model(stage, True)
    return (cfg, score, n, lost, stand, stage, samples, joint, pooled, model)


def next_ball(balls, format="T20", target=None, history=None):
    state = prepare(balls, format, target, history)
    return marginal(state[7]) if state else {}


def verify(p, baseline):
    """Check probability support, normalization and total variation of run bins."""
    if set(p) != set(baseline) or not all(
            isfinite(x) and 0 <= x <= 1 for x in p.values()):
        return False, 1.
    distance = sum(abs(p[k]-baseline[k]) for k in RUNS)/2
    return (isclose(sum(p[k] for k in RUNS),1.) and distance <= .25), distance


def summary(values):
    values.sort()
    n = len(values)
    return dict(mean=sum(values)/n, low=values[n//10], high=values[(9*n-1)//10],
                distribution={str(k):v/n for k,v in Counter(values).items()})


def describe(label, counts):
    n = sum(counts.values())
    if not n:
        return "No matching historical deliveries"
    legal = sum(k[2]*v for k,v in counts.items())
    runs = sum(k[0]*v for k,v in counts.items())
    bat = sum(k[1]*v for k,v in counts.items())
    dots = sum((k[0]==0)*v for k,v in counts.items())
    wickets = sum(k[3]*v for k,v in counts.items())
    boundaries = sum((k[1] in (4,6))*v for k,v in counts.items())
    head = f"{bat} off bat" if label == "Batter" else f"{runs} total runs"
    flag = " · sparse" if n < 80 else ""
    return (f"{head} · {n} events ({legal} legal) · {dots/n:.1%} dots · "
            f"{boundaries/n:.1%} bat 4/6 · {wickets/n:.1%} wicket events{flag}")


def forecast(balls, format="T20", target=None, history=None, trials=1000):
    state = prepare(balls, format, target, history)
    if not state:
        return dict(complete=True, probs={}, over={}, innings={}, verified=False,
                    disagreement=0., analysis={"Status":"Innings complete"})
    if type(trials) is not int or not 1 <= trials <= 100000:
        raise ValueError("Invalid trial count")
    cfg, score, n, lost, stand, stage, samples, joint, pooled, model = state
    probs = marginal(joint)
    ok, distance = verify(probs, marginal(pooled))
    rng = Random(5012)

    def sampler(dist):
        events = tuple(dist)
        cdf = list(accumulate(dist.values()))
        cdf[-1] = 1.
        return events,cdf

    initial = sampler(joint)
    future = {s:sampler(model(s, False)) for s in ("powerplay","middle","death")}
    stop = n + cfg[1] - n%cfg[1]
    finals, overs = [], []
    wins = wickets = boundaries = remaining = 0
    for _ in range(trials):
        total, used, out = score,n,lost
        wr = 0
        has_wicket = boundary = False
        events,cdf = initial
        while used < cfg[0] and out < 10 and (target is None or total < target):
            r,bat,legal,w,e = events[bisect_right(cdf, rng.random())]
            if used < stop:
                wr += r
                has_wicket |= w
                boundary |= bat in (4,6)
            total += r
            used += legal
            out += w
            events,cdf = future[phase(used,cfg)]
        overs.append(wr)
        finals.append(total)
        wins += target is not None and total >= target
        remaining += 10-out
        wickets += has_wicket
        boundaries += boundary
    over = dict(summary(overs), wicket=wickets/trials, boundary=boundaries/trials)
    innings = dict(summary(finals), win=wins/trials if target else None,
                   remaining_wickets=remaining/trials)
    analysis = {label:describe(label,c) for label,c in samples.items()}
    analysis.setdefault("Venue","Venue ID unavailable")
    analysis["Phase"] = f"{stage.title()} · {cfg[0]-n} legal balls left · {10-lost} wickets left"
    analysis["Partnership"] = f"{stand} runs since last wicket"
    analysis["Momentum"] = f"{sum(b['runs'] for b in balls[-12:])} runs in last {min(len(balls),12)} events"
    if target:
        analysis["Chase"] = f"Need {target-score} · {(target-score)*cfg[1]/(cfg[0]-n):.2f} per {cfg[1]} balls"
    return dict(probs=probs, over=over, innings=innings, analysis=analysis,
                complete=False, verified=ok, disagreement=distance)
