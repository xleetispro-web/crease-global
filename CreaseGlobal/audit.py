"""Read-only diagnostics for the local delivery ledger.

Only matched, sealed forecast/outcome pairs are eligible. Both creation time and the
append sequence must place the forecast first. This establishes local recording
order, not when a result became knowable outside Crease. A separate integrity.verify
call checks the ledger hashes. No match suffix, profile or raw article is read.
"""
from collections import Counter, defaultdict, deque
import json
import math

MODES=("Live","Replay","Synthetic")
BINS=("0","1","2","3","4","6","other")
WINDOW=100
ALERT=.02
FLOOR=1e-15
NOTES=[
    "Local recording order only. Even Live does not establish prospective timing or source independence.",
    "Replay and synthetic observations remain separate. Pending forecasts and outcomes without a forecast are unscored.",
    "Drift compares wicket Brier across the latest two blocks of 100 settlements in ledger order. A rise of 0.02 triggers review.",
    "This descriptive alert can reflect match mix or correlated deliveries. Check ledger hashes separately.",
    "Wicket calibration bins are five percentage points wide. Positive engine delta means higher Brier than the displayed forecast.",
]

# Start with settlements to preserve append order and avoid sorting large forecast blobs.
# SQLite extracts the small fields needed for this report before the Python boundary.
PAIRS="""
SELECT p.id,p.model,p.created,o.created,cp.seq,co.seq,
       CASE WHEN json_valid(p.result)
            THEN json_extract(p.result,'$.origin','$.verified','$.probs','$.engines') END,
       CASE WHEN json_valid(m.meta)
            THEN json_extract(m.meta,'$.format','$.gender','$.competition','$.match_id') END,
       o.ball
FROM outcomes o
JOIN predictions p ON p.id=o.id AND p.pos=o.pos
LEFT JOIN matches m ON m.id=o.id
LEFT JOIN chain cp ON cp.kind='predictions' AND cp.id=o.id AND cp.pos=o.pos
LEFT JOIN chain co ON co.kind='outcomes' AND co.id=o.id AND co.pos=o.pos
ORDER BY o.rowid
"""

def finite(x):
    return type(x) in (int,float) and math.isfinite(x)

def probability(x):
    return finite(x) and 0<=x<=1

def label(x,limit=180):
    return isinstance(x,str) and 0<len(x)<=limit and x.isprintable()

def loss(p):
    return -math.log(max(FLOOR,p))

def diagnostics(candidates):
    votes=[]
    seen=set()
    for row in candidates or ():
        if row.get("wicket") is None:continue
        name=row["name"]
        if (not label(name,80) or name in seen or not probability(row["wicket"])
                or not probability(row["weight"])):
            raise ValueError("Invalid engine probabilities")
        votes.append((name,row["wicket"],row["weight"]))
        seen.add(name)
    if votes and not math.isclose(sum(v[2] for v in votes),1.,abs_tol=1e-8):
        raise ValueError("Invalid engine mix")
    return votes

def validate(prediction,meta,ball):
    mode,verified,p,candidates=json.loads(prediction)
    fmt,gender,competition,match=json.loads(meta)
    if mode not in MODES or verified is not True or not label(fmt):
        raise ValueError("Unverified or missing origin")
    if not label(competition):competition="Unknown"
    if gender not in ("male","female"):gender="Unknown"
    if not label(match):match=None
    if not all(probability(p[k]) for k in (*BINS,"wicket","extras")):
        raise ValueError("Probability out of range")
    if not math.isclose(sum(p[k] for k in BINS),1.,abs_tol=1e-8):
        raise ValueError("Run mass")
    b=json.loads(ball)
    if (type(b["wicket"]) is not bool or type(b["legal"]) is not bool
            or not all(type(b[k]) is int and 0<=b[k]<=1000 for k in ("runs","extras","bat"))
            or b["bat"]+b["extras"]!=b["runs"] or not b["legal"] and not b["extras"]):
        raise ValueError("Invalid outcome")
    key=str(b["runs"])
    if key not in BINS:key="other"
    y=int(b["wicket"])
    q=p["wicket"]
    scores=dict(brier=(q-y)**2,logloss=loss(q if y else 1-q),
                run_brier=sum((p[k]-(k==key))**2 for k in BINS),run_logloss=loss(p[key]),
                extras_brier=(p["extras"]-bool(b["extras"]))**2,predicted=q,observed=y)
    return mode,fmt,gender,competition,match,scores,diagnostics(candidates)

class Segment:
    def __init__(self):
        self.sums=Counter()
        self.bins=defaultdict(Counter)
        self.engines=defaultdict(Counter)
        self.innings=set()
        self.matches=set()
        self.recent=deque(maxlen=WINDOW*2)

    def add(self,ident,match,scores,votes):
        self.sums.update(scores)
        self.sums["n"]+=1
        self.innings.add(ident)
        self.matches.add(match or ident)
        self.recent.append(scores["brier"])
        q=scores["predicted"]
        y=scores["observed"]
        cell=self.bins[min(19,int(q*20))]
        cell.update(n=1,predicted=q,observed=y)
        for name,p,w in votes:
            brier=(p-y)**2
            self.engines[name].update(n=1,weight=w,brier=brier,delta=brier-scores["brier"],
                                      logloss=loss(p if y else 1-p))

    def export(self,mode):
        n=self.sums["n"]
        means={k:self.sums[k]/n if n else None for k in
               ("brier","logloss","run_brier","run_logloss","extras_brier","predicted","observed")}
        curve=[dict(low=i/20,high=(i+1)/20,n=c["n"],predicted=c["predicted"]/c["n"],
                    observed=c["observed"]/c["n"]) for i,c in sorted(self.bins.items())]
        engines=[dict(name=name,n=c["n"],**{k:c[k]/c["n"] for k in ("weight","brier","logloss","delta")})
                 for name,c in sorted(self.engines.items())]
        delta=previous=recent=None
        warning="Insufficient data"
        if len(self.recent)==2*WINDOW:
            series=list(self.recent)
            previous=sum(series[:WINDOW])/WINDOW
            recent=sum(series[WINDOW:])/WINDOW
            delta=recent-previous
            warning="Review increase" if delta>=ALERT else "No alert"
        return dict(mode=mode,n=n,innings=len(self.innings),matches=len(self.matches),**means,
                    calibration=curve,engines=engines,drift=warning,delta=delta,recent=recent,
                    previous=previous)

def metrics(c):
    """Summarize observed delivery pairs without changing the caller's transaction."""
    modes={name:Segment() for name in MODES}
    groups=defaultdict(Segment)
    rejected=Counter()
    pending=c.execute("""SELECT count(*) FROM predictions AS p
        WHERE NOT EXISTS (SELECT 1 FROM outcomes AS o WHERE o.id=p.id AND o.pos=p.pos)""").fetchone()[0]
    for ident,model,created,settled,cp,co,raw,meta,ball in c.execute(PAIRS):
        if cp is None or co is None:
            rejected["unsealed"]+=1
            continue
        if (cp>=co or not finite(created) or not finite(settled) or created>=settled):
            rejected["recording_order"]+=1
            continue
        try:
            if not label(model):raise ValueError("No model")
            mode,fmt,gender,competition,match,scores,votes=validate(raw,meta,ball)
        except (ValueError,KeyError,TypeError,AttributeError,OverflowError,RecursionError):
            rejected["invalid"]+=1
            continue
        modes[mode].add(ident,match,scores,votes)
        groups[mode,model,fmt,gender,competition].add(ident,match,scores,votes)
    summary=[s.export(k) for k,s in modes.items()]
    segments=[dict(model=model,format=fmt,gender=gender,competition=event,**s.export(mode))
              for (mode,model,fmt,gender,event),s in sorted(groups.items())]
    return dict(scored=sum(r["n"] for r in summary),pending=pending,excluded=sum(rejected.values()),
                reasons=dict(rejected),modes=summary,segments=segments,notes=list(NOTES))

