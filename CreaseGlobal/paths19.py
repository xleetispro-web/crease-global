"""Persistent venue sampling. Uncalibrated first-innings scenario, no direct model weight."""
from pathlib import Path
from functools import lru_cache
import math,hashlib,json
import engine_global as eg,pitch_model as pm

VERSION='venue-paths-1'
REGIMES=24
TRIALS=120

@lru_cache(1)
def fitted():
    data=Path(__file__).with_name('path_fit19.json').read_bytes()
    obj=json.loads(data)
    if (obj['version']!=VERSION or obj['pitch_sha']!=pm.artifact()[1] or
        obj['through']!='2026-06-30' or obj['games']!=846 or obj['positions']!=6679 or
        len(obj['draws'])!=120 or any(len(t)!=6 or not all(map(math.isfinite,t))for t in obj['draws'])):
        raise ValueError('Unrecognised grouped fit')
    return obj,hashlib.sha256(data).hexdigest()

def slopes(d,deltas,left):
    # The root search matches the existing venue path rate. Work on sufficient
    # totals by runs, legality and dismissal to keep the derivative inexpensive.
    bins=[{},{}]
    for k,p in d.items():
        a=bins[int(bool(k[3]))].setdefault(k[0],[0.,0.])
        a[0]+=p;a[1]+=p*k[2]
    groups=[(sum(a for a,w in col.values()),[(k,a,b)for k,(a,b)in col.items()])for col in bins if col]
    def rate(beta):
        runs=legal=0.
        for mass,col in groups:
            den=x=y=0.
            for k,a,b in col:
                s=math.exp(beta*k)
                den+=s*a;x+=k*s*a;y+=s*b
            if den:
                runs+=mass*x/den;legal+=mass*y/den
        return runs/legal
    lo=-.15;hi=.15;start=rate(0)
    if not rate(lo)<=start+deltas[0]/left<=start+deltas[-1]/left<=rate(hi):
        raise ValueError('Bootstrap outside run support')
    out=[]
    for delta in deltas:
        a,z=lo,hi;target=start+delta/left
        for _ in range(24):
            t=(a+z)/2
            if rate(t)<target:a=t
            else:z=t
        out.append((a+z)/2)
    return out

class Persistent:
    def __init__(self,start,betas):
        from pitch18 import Paths
        self.transforms=[Paths(t)for t in betas]
        self.tables=[x.future(start)for x in self.transforms]
        self.initial=[eg.sampler(d)for d in self.tables]
        self.current=-1;self.starts=0;self.transitions=0
    def start(self):
        # Deterministic stratification. Each path keeps its venue draw until terminal.
        self.current=self.starts%len(self.initial)
        self.starts+=1
    def first_table(self):
        return self.initial[self.current]
    def regime(self,used,a,b):
        self.transitions+=1
        return self.current
    def future(self,table,s,regime):
        if regime!=self.current:raise ValueError('Venue draw changed mid-path')
        return self.transforms[regime].future(table,s,regime)

def compare(m,b,v,start,delta):
    import situation
    def hold(why):return dict(status='Withheld',reason=why,version=VERSION)
    if (m.get('target') is not None or m.get('format')!='T20' or m.get('number',1)!=1 or
        any(m.get(k)for k in ('interrupted','revised','super_over','reason','method','revised_target')) or
        m.get('date','')<='2026-06-30' or m.get('limit',120)!=120 or not b):
        return hold('Outside frozen fit scope')
    if not isinstance(v,tuple) or v[1][5] or not 5<=v[1][1]<=109:
        return hold('Unreviewed state or free hit')
    fit,sha=fitted();art=pm.artifact()[0];gender=m['gender']
    matching=[g for g in art['grounds'][gender].values() if g['venue']==m.get('venue')]
    if len(matching)!=1:return hold('Exact frozen ground unavailable')
    x=pm.prior(m,matching[0],art['players'][gender],b)
    if not math.isclose(delta,math.sumprod(x,art['models']['B']['innings']),abs_tol=1e-8):
        return hold('Clipped or mismatched shift')
    draws=sorted(math.sumprod(x[:6],coeff) for coeff in fit['draws'])
    if not all(map(math.isfinite,draws)):return hold('Invalid coefficient')
    shifts=[draws[int((i+.5)*len(draws)/REGIMES)]for i in range(REGIMES)]
    if shifts[0]>=shifts[-1]:return hold('No sampled variation')
    try:betas=slopes(start,shifts,120-v[1][1])
    except (ValueError,ArithmeticError):return hold('Run shift outside simulation support')
    path=Persistent(start,betas)
    q=eg.probabilities(start)['wicket']
    if any(not math.isclose(eg.probabilities(d)['wicket'],q,abs_tol=1e-10) for d in path.tables):
        return hold('Wicket drift')
    mean={k:math.fsum(d[k] for d in path.tables)/len(path.tables) for k in start}
    out=situation.runpaths(v,m,b,mean,TRIALS,path)
    if out['status']!='Simulation only' or path.starts!=TRIALS:return hold('Incomplete paths')
    def stats(q):return {k:q[k]for k in ('mean','low','high')}
    return dict(status='Experimental',version=VERSION,sha=sha,draws=len(draws),regimes=REGIMES,trials=TRIALS,
        transitions=path.transitions,delta_p10=draws[11],delta_p90=draws[107],wicket_change=0,
        innings=stats(out['innings']),checkpoints={k:stats(q)for k,q in out['checkpoints'].items()},
        limitation='Uncalibrated. Match-resampled coefficient uncertainty only. Physical conditions unmeasured.')
