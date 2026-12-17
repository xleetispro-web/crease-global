"""Shared limited-overs state and point-in-time features."""
from collections import Counter
from math import exp, log
from contextvars import ContextVar
from time import perf_counter_ns,time

# A scoped observer captures the real inference calls, never the simulator's draws.
observer=ContextVar('wicket_observer',default=None)

LIMITS = {"Hundred":(100,5,25,20), "T20":(120,6,36,24),
          "ODI":(300,6,60,60), "List A":(300,6,60,60), "T10":(60,6,12,12)}
ALIASES = {"hundred":"Hundred", "thehundred":"Hundred", "100":"Hundred",
           "h100":"Hundred", "hnd":"Hundred", "t20":"T20","t20i":"T20","it20":"T20",
           "odi":"ODI","odm":"List A","lista":"List A","t10":"T10"}

def canonical(fmt):
    try:
        return ALIASES[fmt.lower().replace(" ","")]
    except (AttributeError,KeyError):
        raise ValueError("unsupported format") from None

def rules(fmt):
    return LIMITS[canonical(fmt)]

def phase(used,cfg):
    return "powerplay" if used < cfg[2] else "death" if used >= cfg[0]-cfg[3] else "middle"

def event_key(b):
    # total, off bat, legal, team wicket, extras, wide, no-ball, boundary, free-hit eligible wicket.
    r,a,l,w,e = (b[k] for k in ("runs","bat","legal","wicket","extras"))
    wide,nb = b.get("wide",0),b.get("noball",0)
    boundary = not b.get("non_boundary") and a in (4,6)
    return (r,a,int(l),int(w),e,wide,nb,int(boundary),
            int(w and b.get("dismissal") in ("run out","obstructing the field","hit the ball twice")))

def token(b):
    if b["wicket"]:return "W"
    if not b["legal"]:return "X"
    return "B" if b["bat"] in (4,6) else "R" if b["runs"] else "D"

def features(cfg,n,score,lost,target,seq,free):
    pace=min(10,int(score*4/max(1,n)))
    rate=min(15,int(4*(target-score)/(cfg[0]-n)))+1 if target else 0
    x=(min(19,n*20//cfg[0]), n%cfg[1], lost, pace, rate, int(free),
       int(seq[-1]=="W"), int(seq[-1]=="D"),int(seq[-1]=="B"))
    stage=phase(n,cfg)
    return (x,stage,stage+seq, stage+str(lost//3)+"/"+str(rate//3 if rate else -1))

def next_pair(b,n,cfg):
    """Known IDs only. Leave incoming batter or next bowler unknown."""
    a,z=b.get("batter_id"),b.get("non_striker_id")
    if b["wicket"]:
        if b.get("player_out") and b["player_out"]==b.get("non_striker"):z=None
        elif b.get("player_out") and b["player_out"]==b.get("batter"):a=None
        else:a=z=None
    if (b["runs"]-bool(b.get("wide"))-b.get("noball",0))%2: a,z=z,a
    if b["legal"] and n%(10 if cfg[1]==5 else 6)==0:a,z=z,a
    bowler=None if b["legal"] and n%cfg[1]==0 else b.get("bowler_id")
    return a,z,bowler

def smooth(stats,key,base,m):
    n,w=stats.get(key,(0,0))
    return (w+m*base)/(n+m)

def sigmoid(v):return 1/(1+exp(-max(-35,min(35,v))))
def logit(p):
    p=max(1e-8,min(1-1e-8,p))
    return log(p/(1-p))

def gradient(model,obs,context,pair):
    x=obs[0]
    trees=model["trees"]
    return sigmoid(trees[0]+sum(left if x[j]<=cut else right for j,cut,left,right in trees[1:]))

def bayesian(model,obs,context,pair):
    db=model["stats"]
    base=smooth(db,obs[1],model["rate"],200)
    a,z,b=pair
    prior=(base+smooth(db,"bat"+str(a),base,150)+smooth(db,"bowl"+str(b),base,150))/3
    return smooth(db,str(a)+":"+str(b),prior,80)

def sequential(model,obs,context,pair):
    _,s,seq,_=obs
    db=model["stats"]
    base=smooth(db,s,model["rate"],200)
    seq_base=smooth(db,s+seq[-1],base,80)
    return smooth(db,seq,seq_base,120)

def cohort(model,obs,context,pair):
    db=model["stats"]
    return smooth(db,obs[3],smooth(db,obs[1],model["rate"],200),250)

def contextual(model,obs,context,pair):
    db=model["stats"]
    base=smooth(db,obs[1],model["rate"],200)
    return sum(smooth(db,k,base,400) for k in context)/len(context)

def predict(model,obs,context,pair):
    methods=(gradient,bayesian,sequential,cohort,contextual)
    trace=observer.get()
    args=(model,obs,context,pair)
    if trace is None:return tuple(fn(*args) for fn in methods)
    stats=model['stats']
    a,_,b=pair
    keys=(f'bat{a}',f'bowl{b}',f'{a}:{b}')
    def counts(names):return {k:stats.get(k,[0])[0] for k in names}
    inputs=[dict(vector=obs[0],splits=len(model['trees'])-1),
            dict(phase=obs[1],players=pair,support=counts(keys)),
            dict(phase=obs[1],support=counts((obs[2],obs[1]+obs[2][-1]))),
            dict(phase=obs[1],support=counts((obs[3],))),
            dict(phase=obs[1],support=counts(context))]
    votes=[]
    for fn,detail in zip(methods,inputs,strict=True):
        start=perf_counter_ns()
        try:
            value=fn(*args)
        except Exception as exc:
            trace.append(dict(at=time(),us=(perf_counter_ns()-start)/1000,inputs=detail,
                              error=type(exc).__name__,value=None))
            raise
        elapsed=(perf_counter_ns()-start)/1000
        valid=type(value) in (int,float) and 0<=value<=1
        trace.append(dict(at=time(),us=elapsed,inputs=detail,error='' if valid else 'Invalid probability',
                          value=value if valid else None))
        votes.append(value)
    return tuple(votes)

def context_keys(venue,team,competition):
    return ("venue:"+str(venue), "team:"+str(team), "event:"+str(competition))

def aggregate(model,votes):
    offset,slope=model["platt"]
    raw=sum(v*w for v,w in zip(votes,model["weights"],strict=True))
    return sigmoid(offset+slope*logit(raw))

