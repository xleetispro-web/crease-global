"""Bounded-latency inference using a frozen statistical ensemble. See HORIZONS.md."""
import gzip
import json
import math
from functools import lru_cache
from pathlib import Path
from datetime import date
from engine_rules import canonical,rules
from engine_global import event

VERSION="horizon-1"
START="2026-01-01"
THROUGH="2026-12-14"
NAMES=("Ridge","Bayesian","Sequence","State cohorts","Context")
BINS=("0","1","2","3","4","6","other")
HORIZONS=("ball","current","next","6","10","12","innings","chase")
SIMPLE=("Pooled","Phase","Score pace","Recent pace")
FEATURES=15
DIM=14
COUNTS=(14,14,14,14,14,14,14,14,15,16,17,18,14,19)
INDEX={0:0,1:1,2:2,3:3,4:4,6:5}
ROOT=Path(__file__).resolve().parent

def group(m):return canonical(m["format"]).replace(" ","")+"_"+m["gender"]

def context(m):
    return ("t"+str(m.get("team","")),"v"+str(m.get("venue","")),"e"+str(m.get("competition","")))

class State:
    """Only the supplied prefix and announced target can change this state."""
    def __init__(self,m):
        self.limit,self.unit,self.pp,self.end=rules(m["format"])
        self.target=m["target"]
        if self.target is not None and (type(self.target) is not int or not 0<self.target<=2000):
            raise ValueError("Invalid target")
        self.n=self.score=self.lost=self.recent=self.outs=0
        self.free=False
        self.seq="--"
        self.last=[]
        self.recent_bins=[0]*7
        self.all_bins=[0]*7
        self.attempts=0
        self.complete=False

    def add(self,b):
        r,l,w,nb=b
        if self.complete:raise ValueError("Event after completion")
        self.n+=l
        self.score+=r
        self.lost+=w
        self.complete=self.n>=self.limit or self.lost>=10 or bool(self.target and self.score>=self.target)
        self.recent+=r
        self.outs+=w
        self.recent_bins[INDEX.get(r,6)]+=1
        self.all_bins[INDEX.get(r,6)]+=1
        self.attempts+=1
        self.last.append(b)
        if len(self.last)>12:
            a,_,out,_=self.last.pop(0)
            self.recent-=a
            self.outs-=out
            self.recent_bins[INDEX.get(a,6)]-=1
        self.free=bool(nb or self.free and not l)
        self.seq=self.seq[-1]+("w" if w else "x" if not l else "b" if r>=4 else "s" if r else "d")

    def features(self):
        left=self.limit-self.n
        progress=self.n/self.limit
        pace=min(3,(self.score+6)/(self.n+6))
        chase=int(bool(self.target))
        required=min(4,(self.target-self.score)/left) if chase else 0.
        w=self.lost/10
        phase=("a" if self.n<self.pp else "z" if left<=self.end else "m")+str(chase)
        x=(1,progress,progress**2,pace,w,w**2,required,required**2,chase,
           (self.recent+4)/(len(self.last)+4),self.outs/3,int(self.free),progress*w,
           required*progress,self.n%self.unit/self.unit)
        bayes="b"+phase+str(self.lost//3)+str(int(pace*3))
        seq="q"+phase+self.seq
        cohort="c%d/%d/%d/%d"%(int(progress*10), self.lost//2, int(required*3) if chase else -1,int(pace*2))
        return x,phase,bayes,seq,cohort

    def spans(self):
        t=self.unit
        remaining=self.limit-self.n
        current=t-self.n%t
        return [1,current,t if remaining>current else 0,
                t*6 if remaining>=t*6 else 0,t*10 if remaining>=t*10 else 0,
                t*12 if remaining>=t*12 else 0,remaining,int(bool(self.target))]

def normalize(values):
    v=[max(.00001,a) for a in values]
    total=sum(v)
    return [a/total for a in v]

def constrain(v,state):
    v[:7]=normalize(v[:7])
    v[13]=max(.0001,min(.9999,v[13]))
    return v

def context_estimate(m,model):
    table=model["table"]
    rows=[table.get(k,table[""]) for k in context(m)]
    return [(a+b+c)/3 for a,b,c in zip(*rows)]

def candidates(s,model,ctx):
    """Each row is seven probabilities, six run rates, and one chase probability."""
    x,phase,b,q,c=s.features()
    table=model["table"]
    base=table[""]
    stage=table.get(phase,base)
    ridge=constrain([sum(a*b for a,b in zip(x,v)) for v in model["ridge"]],s)
    bayes=table.get(b,stage)
    seq=table.get(q,table.get(q[:-2]+q[-1],stage))
    analog=table.get(c,table.get(c.rsplit("/",1)[0],stage))
    contextual=[.55*a+.45*b for a,b in zip(stage,ctx)]
    return [ridge,bayes,seq,analog,contextual],base,stage

def simple(s,base,stage):
    # Two independent scoring-rate extrapolations with different memory lengths.
    pace=(s.score+12*base[7])/(s.n+12)
    local=(s.recent+6*base[7])/(len(s.last)+6)
    def chase(rate):
        if not s.target:return .5
        left=s.limit-s.n
        z=(s.score+rate*left-s.target+.5)/math.sqrt(left)
        return 1/(1+math.exp(-max(-18,min(18,z))))
    recent=[(count+12*prob)/(len(s.last)+12) for count,prob in zip(s.recent_bins,stage)]
    observed=[(count+24*prob)/(s.attempts+24) for count,prob in zip(s.all_bins,stage)]
    return [base,stage,observed+[pace]*6+[chase(pace)],recent+[local]*6+[chase(local)]]

def values(s,rows,j,span):
    if j==0:return [r[:7] for r in rows]
    if j==7:return [r[13] for r in rows]
    cap=s.target-s.score+6 if s.target else 10*span
    return [max(0,min(cap,span*r[j+6])) for r in rows]

def chase_spread(votes,weights,alpha,prior):
    """Only voting methods can veto a chase. Preserve the full spread for audit."""
    if (len(votes)!=5 or len(weights)!=5 or not all(math.isfinite(v) and 0<=v<=1 for v in (*votes,*weights,alpha,prior))
            or not math.isclose(math.fsum(weights),1,abs_tol=1e-8)):
        raise ValueError('Invalid chase inputs')
    active=[v for v,w in zip(votes,weights,strict=True) if w*(1-alpha)>0]
    if alpha>0:active.append(prior)
    if len(active)<2:raise ValueError('No independent comparison for chase')
    return max(active)-min(active)

def mix(votes,weights,alpha,prior):
    if isinstance(prior,list):
        return [(1-alpha)*sum(a*b for a,b in zip(x,weights))+alpha*p
                for x,p in zip(zip(*votes),prior)]
    return (1-alpha)*sum(a*b for a,b in zip(votes,weights))+alpha*prior

def interval(estimate,q,span):
    width=q*math.sqrt(span)
    return max(0,math.floor(estimate-width)),math.ceil(estimate+width)

@lru_cache(maxsize=3)
def load(key):
    with gzip.open(ROOT/("horizon_"+key+".json.gz"),"rt",encoding="utf8") as f:
        model=json.load(f)
    if model["key"]!=key or model["version"]!=VERSION:raise ValueError("Model mismatch")
    return model

def review(key):
    """Post-test decisions apply only after the archive window, or on explicit live input."""
    obj=json.loads((ROOT/"horizon_review.json").read_bytes())
    if obj["version"]!=VERSION or obj["through"]!=THROUGH:
        raise ValueError("Review mismatch")
    return obj["groups"][key]

def conditioned(m,score,legal,baseline,adjusted,prior=None,shadow=None):
    """Apply separately learned horizon residuals to eligible frozen estimates.

    No alteration to candidate weights. The envelope is a translated reference
    interval for subsequent scoring, without a coverage guarantee.
    """
    state=State(m)
    state.n,state.score=legal,score
    rows={}
    for key,span in zip(HORIZONS,state.spans()):
        if not span:continue
        if key=="ball":
            if not prior or not shadow:continue
            old,expanded=prior
            ratios=[expanded[k]*shadow[k]/old[k] if old[k]>0 else 0. for k in BINS]
            total=sum(ratios)
            if total>0:
                rows[key]=dict(status="Shadow",value={k:v/total for k,v in zip(BINS,ratios)},
                               method="Delivery likelihood ratio applied to the expanded bins")
            continue
        if key not in adjusted or key not in baseline:continue
        value=adjusted[key]
        if not math.isfinite(value):continue
        floor=score if key=="innings" else 0
        ceiling=(state.target+6-score+floor if state.target else None)
        if key=="chase":floor,ceiling=0,1
        if value<floor or ceiling is not None and value>ceiling:continue
        item=dict(value=value,status="Shadow",low=None,high=None,
                  method="Joint condition correction of the frozen horizon")
        band=baseline.get(key+"_interval")
        if band is not None:
            shift=value-baseline[key]
            low,high=band[0]+shift,band[1]+shift
            item.update(low=max(floor,low),high=min(high,ceiling) if ceiling is not None else high)
        rows[key]=item
    return dict(status="Shadow" if rows else "Unavailable",horizons=rows,
                warning="Experimental. Shifted reference intervals have no validated coverage.")

def forecast(m,balls):
    answer=dict(version=VERSION,status="Unavailable",group=None,as_of=START,horizons={},
                names=list(NAMES),warning="Requires a dated standard limited-overs match from 2026 onward.")
    try:
        if (m.get("gender") not in ("male","female") or not m.get("date")
                or date.fromisoformat(m["date"])<date.fromisoformat(START)
                or any(m.get(k) for k in ("reason","super_over","revised","interrupted","declared","method"))):
            return answer
        key=group(m)
        answer["group"]=key
        s=State(m)
        for b in balls:
            event(b)
            s.add((b["runs"],int(b["legal"]),int(b["wicket"]),int(bool(b.get("noball")))))
        if s.complete:
            answer.update(status="Complete",warning="Innings complete.")
            return answer
        future=(date.fromisoformat(m["date"])>date.fromisoformat(THROUGH)
                or m.get("origin")=="Live" or m.get("status")=="Live")
        decision=review(key) if future else None
        answer["scope"]="Post-test research" if future else "2026 retrospective"
        model=load(key)
        rows,base,stage=candidates(s,model,context_estimate(m,model))
        any_enabled=False
        for j,span in enumerate(s.spans()):
            if not span:continue
            name=HORIZONS[j]
            gate=model["gates"][name]
            enabled=gate["passed"]
            reason=gate["reason"]
            if decision is not None:
                enabled=enabled and decision[name]["passed"] is True
                reason=decision[name]["reason"]
            if s.target and s.target-s.score<=3:
                enabled=False
                reason="Too few runs required for this approximation."
            spec=model["blend"][name]
            stats=dict(status="Enabled" if enabled else "Withheld",reason=reason,n=gate["matches"],
                       metric="Brier" if j in (0,7) else "MAE",loss=gate["loss"],
                       baseline_loss=gate["baseline_loss"],baseline=gate["baseline"],
                       weights=spec["weights"],prior_weight=spec["alpha"],
                       candidates=[],value=None,low=None,high=None)
            if enabled:
                votes=values(s,rows,j,span)
                prior=values(s,[base],j,span)[0]
                value=mix(votes,spec["weights"],spec["alpha"],prior)
                if j==0:
                    value=dict(zip(BINS,value))
                    votes=[dict(zip(BINS,v)) for v in votes]
                elif j!=7:
                    offset=s.score if j==6 else 0
                    lo,hi=interval(value,spec["q"],span)
                    stats.update(low=offset+lo,high=offset+hi)
                    value+=offset
                    votes=[v+offset for v in votes]
                if j==0:
                    spread=max(sum(abs(a[k]-b[k]) for k in BINS)/2 for a in votes for b in votes)
                else:
                    spread=max(votes)-min(votes)
                if name!='chase':
                    active=[v for v,w in zip(votes,spec['weights'],strict=True) if w*(1-spec['alpha'])>0]
                    anchor=dict(zip(BINS,prior)) if j==0 else prior+offset
                    if spec['alpha']>0:active.append(anchor)
                    if len(active)<2:
                        stats.update(status='Withheld',value=None,low=None,high=None,candidates=[],
                            reason='Insufficient contributing estimates',warning='')
                        answer['horizons'][name]=stats
                        continue
                    stats.update(full_range78=spread,anchor78=anchor,span78=span)
                    if j==0:
                        spread=max(sum(abs(a[k]-b[k]) for k in BINS)/2 for a in active for b in active)
                    else:spread=max(active)-min(active)
                elif key in ('T20_male','T20_female'):
                    stats["all_spread"]=spread
                    stats["prior"]=prior
                    spread=chase_spread(votes,spec["weights"],spec["alpha"],prior)
                threshold=.25 if j in (0,7) else 2*math.sqrt(span)
                stats.update(value=value,candidates=votes,spread=spread,
                             warning="Candidates diverge. Treat this estimate cautiously." if spread>threshold else "")
                # Separate frozen coverage check. The short-horizon expansion has
                # 0–22 completed labels per format and cannot support a new release.
                if name in ('ball','current','next') and stats['full_range78']>threshold and spread<=threshold:
                    stats.update(value=None,candidates=[],low=None,high=None,status='Withheld',
                                 warning='',reason='Insufficient comparison support for this short horizon.')
                if name=='chase' and key=='ODI_male' and spread>threshold:
                    # The separately screened ODI subset failed its frozen prior comparison.
                    # Keep that region withheld even if a T20-only policy would admit it.
                    effective=chase_spread(votes,spec['weights'],spec['alpha'],prior)
                    if effective<=threshold:
                        stats.update(value=None,candidates=[],status='Withheld',warning='',
                                     reason='ODI coverage screen failed for this comparison region.')
                if stats['status']=='Enabled':any_enabled=True
            answer["horizons"][name]=stats
        info="2025 and 2026 screens." if future else "2025 screen only."
        answer.update(status="Enabled" if any_enabled else "Withheld",
                      warning="Historical research. "+info+" Ranges target 80% marginal coverage. Chase means reaching the target in regulation.")
    except (OSError,ValueError,TypeError,IndexError,KeyError,OverflowError):
        answer.update(status="Unavailable",horizons={},warning="No compatible model or valid prefix.")
    return answer

