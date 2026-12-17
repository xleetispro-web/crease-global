"""Crease Global delivery and innings research API. See MODEL.md."""
from bisect import bisect_right
from collections import Counter
from contextvars import ContextVar
path_probe=ContextVar('path_probe',default=None)
from datetime import date as Day
from functools import lru_cache
from itertools import accumulate
from math import isclose, isfinite, ceil, sqrt
from pathlib import Path
from random import Random
import gzip
import json

import engine as legacy
import engine_verify
from engine import History, RUNS, summary
from engine_rules import (rules, phase, canonical, event_key, features, token, next_pair, predict,
                          aggregate, context_keys, smooth)

VERSION="global-delivery-1"
NAMES=("Gradient boosting","Bayesian","Sequential","State bootstrap","Context")
INCREMENTS=(2,3,5,6,10,12,15,20)
CHECKPOINTS=(5,6,10,12,15,20,25,30,35,40,45,50)

@lru_cache(maxsize=1)
def models():
    path=Path(__file__).with_name("engine_models.json.gz")
    if not path.exists():return {}
    with gzip.open(path,"rt",encoding="utf8") as src:return json.load(src)

@lru_cache(maxsize=1)
def interval_params():
    return json.loads(Path(__file__).with_name('engine_intervals.json').read_bytes())
def conformal(key,date,interval,score,remaining):
    path=Path(__file__).with_name("engine_intervals.json")
    if date<"2025-01-01" or not path.exists():return None
    entry=interval_params().get(key)
    if not entry or entry["calibration"]<30:return None
    extra=ceil(entry["q"]*sqrt(remaining))
    return dict(low=max(score,interval["low"]-extra),high=interval["high"]+extra,
                calibration=entry["calibration"],target=.8)

def event(b):
    item=legacy.event(b)
    wide,nb=b.get("wide",0),b.get("noball",0)
    if (type(wide) is not int or type(nb) is not int or min(wide,nb)<0 or wide+nb>b["extras"]
            or (wide and (nb or b["bat"])) or ((wide or nb) and b["legal"])):
        raise ValueError("Conflicting delivery fields")
    return item

def state(balls,cfg,target):
    if target is not None and (type(target) is not int or target <= 0):raise ValueError("Invalid target")
    n=score=lost=stand=current=0
    free=False
    seq="--"
    done=False
    for b in balls:
        if done:raise ValueError("Delivery after innings end")
        r,_,legal,w,_=event(b)
        n+=legal
        score+=r
        lost+=w
        stand=0 if w else stand+r
        current=0 if legal and n%cfg[1]==0 else current+r
        free=bool(b.get("noball") or (free and not legal))
        seq=seq[-1]+token(b)
        done=lost>=10 or n>=cfg[0] or target is not None and score>=target
    return None if done else (score,n,lost,stand,current,free,seq)

def to_key(k):
    r,a,l,w,e=k
    return (r,a,int(l),int(w),e,0,0,int(a in (4,6)),0)

def probabilities(dist):
    p=dict.fromkeys((*RUNS,"wicket","extras","wide","noball","other_extras","unknown_extra","boundary"),0.)
    for (r,a,l,w,e,wide,nb,boundary,_),mass in dist.items():
        p[str(r) if str(r) in RUNS else "other"]+=mass
        if w:p["wicket"]+=mass
        if boundary:p["boundary"]+=mass
        if e:
            p["extras"]+=mass
            if wide:p["wide"]+=mass
            if nb:p["noball"]+=mass
            if e>wide+nb:p["other_extras" if l or nb or wide else "unknown_extra"]+=mass
    return p

def normalize(dist):
    total=sum(dist.values())
    if total<=0:raise ValueError("No valid support")
    return {k:v/total for k,v in dist.items() if v>0}

def adjust(dist,free,wicket=None):
    """Free hits permit only exceptional dismissals. Preserve modeled wicket marginal."""
    valid={k:v for k,v in dist.items() if not free or not k[3] or k[8]}
    if wicket is None:return normalize(valid)
    yes=sum(v for k,v in valid.items() if k[3])
    no=sum(valid.values())-yes
    if not yes or not no:return normalize(valid)
    return {k:v*(wicket/yes if k[3] else (1-wicket)/no) for k,v in valid.items()}

def chase_event(k,need):
    r,a,l,w,e,wide,nb,boundary,exception=k
    if r<need:return k
    # The chase can finish on the award alone. Credit ordinary walks only up to the winning run.
    if nb>=need:return (nb,0,0,0,nb,0,nb,0,0)
    if wide and need==1:return (1,0,0,0,1,1,0,0,0)
    if boundary or wide>=5:return (r,a,l,0,e,wide,nb,boundary,0)
    a=min(a,need-nb)
    return (need,a,l,0,need-a,min(wide,need),nb,0,0)

def cap(dist,need):
    out=Counter()
    for k,p in dist.items():out[chase_event(k,need)]+=p
    return normalize(out)

def sampler(dist):
    keys=tuple(dist)
    cdf=list(accumulate(dist.values()))
    cdf[-1]=1.
    return keys,cdf

def bowling_plan(balls,n,cfg):
    """Use observed rotation with anonymous relief slots when planned selection is unknown."""
    unit=cfg[1]
    cap=cfg[0]//5
    counts=Counter()
    used=0
    plan={}
    for b in balls:
        key=b.get("bowler_id") or b.get("bowler") or "observed"
        plan[used//unit]=key
        counts[key]+=b["legal"]
        used+=b["legal"]
    roster=list(counts)
    roster.extend("reserve-"+str(i) for i in range(5))
    for i in range(n//unit,cfg[0]//unit):
        if i in plan:
            counts[plan[i]]+=unit-n%unit
            continue
        chosen=next((a for a in roster if counts[a]+unit<=cap and a!=plan.get(i-1)),None)
        if chosen is None:raise ValueError("No eligible bowler")
        plan[i]=chosen
        counts[chosen]+=unit
        roster.remove(chosen)
        roster.append(chosen)
    return plan

@lru_cache(maxsize=1)
def review_wickets():
    return json.loads(Path(__file__).with_name('wicket_review.json').read_bytes())['groups']

def prepare(balls,fmt,target,history,gender,date,competition,venue,team,news_offset=0,prospective=False):
    fmt=canonical(fmt)
    cfg=rules(fmt)
    status=state(balls,cfg,target)
    if status is None:return None
    score,n,lost,stand,current,free,seq=status
    obs=features(cfg,n,score,lost,target,seq,free)
    stage=obs[1]
    last=balls[-1] if balls else {}
    pair=next_pair(last,n,cfg) if last else (None,None,None)
    venue=venue or last.get("venue")
    model=None
    if gender and date and Day.fromisoformat(date)>=Day(2024,1,1):
        model=models().get(fmt+"/"+gender)
    if model:
        ctx=context_keys(venue,team,competition)
        votes=predict(model,obs,ctx,pair)
        weights=model['weights']
        method='ensemble'
        if prospective:
            try:method=review_wickets()[fmt+'/'+gender]['method']
            except (KeyError,OSError,ValueError,TypeError):method='withheld'
        options={'boost':votes[0],'bayes':votes[1],'bootstrap':votes[3],'ensemble':aggregate(model,votes),
                 'pooled':model['rate'],'phase':smooth(model['stats'],stage,model['rate'],200)}
        if method not in options:
            return dict(abstained=True,complete=False,verified=False,probs={},engines=[],warning='No accepted prospective method.')
        raw_q=q=options[method]
        if method!='ensemble':weights=[float(name==method) for name in ('boost','bayes','sequence','bootstrap','context')]
        if news_offset:
            from sports_news import change
            q=change(q,news_offset)
        phases={s:{tuple(k):v for k,v in events} for s,events in model["events"].items()}
        baseline=normalize(phases[stage])
        joint=adjust(baseline,free,q)
        engines=[dict(name=label,wicket=v,weight=weight,status="Holdout evaluated")
                 for label,v,weight in zip(NAMES,votes,weights)]
        warning="Research only. Intervals reflect path variation. The calibrated blend estimates next-ball wickets only."
        if prospective:warning='Private research. Wicket decision from the two-period review · '+method+'.'
        if free:warning+=" Free hit. Rare eligible dismissals can have sparse support."
    elif fmt in ("T20","Hundred") and (history is not None or not date and not gender):
        old=legacy.prepare(balls,fmt,target,history)
        phases={s:{to_key(k):v for k,v in old[9](s,False).items()} for s in ("powerplay","middle","death")}
        baseline={to_key(k):v for k,v in old[8].items()}
        joint=adjust({to_key(k):v for k,v in old[7].items()},free)
        engines=[dict(name=label,wicket=None,weight=0,status="Unavailable") for label in NAMES]
        warning="Illustrative prior only. No fitted ensemble or verified split of illegal extras."
        if history is not None:warning="Historical baseline only. No calibrated blend or verified split of illegal extras."
    else:
        return {"abstained":True,"complete":False,"verified":False,"probs":{},"engines":[],
                "warning":"Insufficient earlier data for this format, gender and date."}
    if target:
        joint=cap(joint,target-score)
        baseline=cap(baseline,target-score)
    probs=probabilities(joint)
    ok,distance=legacy.verify(probs,probabilities(baseline))
    spread=max(votes)-min(votes) if model else None
    if model:
        ok=ok and all(isfinite(x) and 0<=x<=1 for x in votes) and spread<=.15
        ok=ok and all(isfinite(w) and 0<=w<=1 for w in model["weights"]) and isclose(sum(model["weights"]),1.)
        if not isclose(probs["wicket"],q,abs_tol=1e-9):
            warning+=" End-of-chase or free-hit restrictions changed the raw model estimate."
    if not ok:return {"abstained":True,"verified":False,"complete":False,"probs":{},"engines":engines,
                      "warning":"Model disagreement or invalid probability support."}
    result=dict(complete=False,verified=True,probs=probs,disagreement=distance,engine_spread=spread,
                engines=engines,warning=warning,wicket_method=method if model else None,raw_wicket=raw_q if model else None,ensemble_wicket=q if model else None,
                training_events=model["n"] if model else 0)
    return result,status,cfg,pair,model,joint,phases

def next_ball(balls,format="T20",target=None,history=None,*,gender=None,date=None,competition=None,venue=None,team=None):
    prepared=prepare(balls,format,target,history,gender,date,competition,venue,team)
    return prepared[0]["probs"] if isinstance(prepared,tuple) else {}

def forecast(balls,format="T20",target=None,history=None,trials=1000,*,gender=None,date=None,competition=None,venue=None,team=None,news_offset=0,prospective=False):
    if type(trials) is not int or not 1<=trials<=100000:raise ValueError("Invalid trial count")
    prepared=prepare(balls,format,target,history,gender,date,competition,venue,team,news_offset,prospective)
    if prepared is None:return dict(complete=True,verified=False,probs={},engines=[],analysis={"Status":"Innings complete"})
    if isinstance(prepared,dict):return prepared
    return _simulate(prepared,balls,format,target,trials,gender,date)

def _simulate(prepared,balls,format,target,trials,gender,date,paths=None):
    """Share the law of play with isolated condition experiments. Public forecast never supplies paths."""
    result,status,cfg,pair,model,joint,phases=prepared
    score,n,lost,stand,current,free,seq=status
    limit,unit=cfg[:2]
    ends=10 if unit==5 else 6
    stop=n+unit-n%unit
    second=stop+unit
    lengths={str(k):n+unit*k for k in INCREMENTS if n+unit*k<=limit}
    marks={str(k):unit*k for k in CHECKPOINTS if n<unit*k<=limit}
    points=sorted({stop,min(second,limit),limit,*lengths.values(),*marks.values()})
    planned=bowling_plan(balls,n,cfg)
    bowlers=[planned.get(i//unit) for i in range(limit)]
    stages=[phase(i,cfg) for i in range(limit)]
    first=sampler(joint)
    rng=Random(21907)

    @lru_cache(maxsize=None)
    def draw_table(s,fh,a,b,regime=None):
        dist=phases[s]
        q=None
        # Ordinary player wicket rates include dismissals forbidden on a free hit.
        # Keep eligible events at their relative empirical frequencies instead.
        if model and not fh and (a or b):
            prior=probabilities(normalize(dist))["wicket"]
            db=model["stats"]
            q=(prior+smooth(db,"bat"+str(a),prior,150)+smooth(db,"bowl"+str(b),prior,150))/3
        table=adjust(dist,fh,q)
        if paths is not None:table=paths.future(table,s,regime)
        return sampler(table)

    totals={k:[] for k in points}
    dismissals=Counter()
    ropes=Counter()
    reached=Counter()
    next_runs=[]
    wins=ties=all_balls=all_out=remaining=w2=b2=0
    # Optional observation of the same draws, never a second set of model votes.
    probe=path_probe.get()
    if probe is not None:
        probe.update(joint=joint,slots={},five=[],unit=unit,banked=current)
        slots=[dict(legal=i+1,n=0,runs=0,wickets=0) for i in range(n,min(second,limit))]
    for _ in range(trials):
        total,used,out=score,n,lost
        a,z,_=pair
        fh=free
        boundaries=0
        if probe is not None:slot_runs=slot_wickets=0
        keys,cdf=first
        if paths is not None:paths.start()
        if paths is not None and hasattr(paths,'first_table'):
            keys,cdf=paths.first_table()
        for point in points:
            if point==second:
                prior_total,prior_out,prior_b=total,out,boundaries
            while used<point and out<10 and (not target or total<target):
                k=keys[bisect_right(cdf,rng.random())]
                if target and total+k[0]>=target:k=chase_event(k,target-total)
                r,bat,legal,w,e,wide,nb,boundary,exception=k
                if probe is not None and used<second:
                    slot_runs+=r
                    slot_wickets+=w
                    if legal:
                        slot=slots[used-n]
                        slot['n']+=1
                        slot['runs']+=slot_runs
                        slot['wickets']+=slot_wickets
                        slot_runs=slot_wickets=0
                total+=r
                used+=legal
                out+=w
                boundaries+=boundary
                fh=bool(nb or fh and not legal)
                if w:a=None
                if (r-bool(wide)-nb)%2:a,z=z,a
                if legal and used%ends==0:a,z=z,a
                if paths is not None:
                    if used<limit and out<10 and (not target or total<target):
                        regime=paths.regime(used,a,bowlers[used])
                        keys,cdf=draw_table(stages[used],fh,a,bowlers[used],regime)
                elif used<limit:
                    keys,cdf=draw_table(stages[used],fh,a,bowlers[used])
            if point==second:
                next_runs.append(total-prior_total)
                w2+=out>prior_out
                b2+=boundaries>prior_b
            totals[point].append(total)
            if probe is not None and point==n+5*unit:probe['five'].append(out-lost)
            dismissals[point]+=out>lost
            ropes[point]+=boundaries>0
            reached[point]+=used>=point
        wins+=target is not None and total>=target
        ties+=target is not None and total==target-1
        remaining+=10-out
        all_out+=out==10
        all_balls+=used==limit

    def projection(k,offset):
        return dict(summary([v-offset for v in totals[k]]),wicket=dismissals[k]/trials,
                    boundary=ropes[k]/trials,reach=reached[k]/trials)
    if probe is not None:
        probe['slots']=[dict(legal=x['legal'],paths=x['n'],reach=x['n']/trials,
            runs=x['runs']/x['n'] if x['n'] else None,wickets=x['wickets']/x['n'] if x['n'] else None) for x in slots]
    over=projection(stop,score)
    over.update(total=projection(stop,score-current),balls_left=stop-n,scored=current)
    nxt=dict(summary(next_runs),wicket=w2/trials,boundary=b2/trials) if next_runs else None
    increments={label:projection(k,score) for label,k in lengths.items()}
    checkpoints={label:projection(k,0) for label,k in marks.items()}
    finals=totals[limit]
    milestones={str(k):sum(x>=k for x in finals)/trials for k in range((score//25+1)*25,max(finals)+26,25)}
    innings=dict(summary(finals),win=wins/trials if target else None,tie=ties/trials if target else None,
                 loss=(trials-wins-ties)/trials if target else None,remaining_wickets=remaining/trials,
                 expected_wickets_lost=10-remaining/trials,additional_wickets=10-lost-remaining/trials,
                 milestones=milestones,full_length=all_balls/trials,all_out=all_out/trials)
    if model:
        result["warning"]+=" Historical innings ranges often missed the 80% target."
        if paths is None and not target and trials==1000:
            innings["conformal"]=conformal(canonical(format)+"/"+gender,date,innings,score,limit-n)
    analysis={"Phase":f"{phase(n,cfg).title()} · {limit-n} legal balls left · {10-lost} wickets left",
              "Partnership":f"{stand} runs since last wicket",
              "Momentum":f"{sum(b['runs'] for b in balls[-12:])} runs in last {min(len(balls),12)} attempts"}
    if target:analysis["Chase"]=f"Need {target-score} · {(target-score)*unit/(limit-n):.2f} per {unit} balls"
    if free:analysis["Free hit"]="Restricted dismissals on the next attempt"
    result.update(over=over,next_over=nxt,checkpoints=checkpoints,increments=increments,innings=innings,
                  analysis=analysis,trials=trials)
    if not engine_verify.verify(result,score,lost,target):
        return dict(abstained=True,complete=False,verified=False,probs={},engines=[],
                    warning="Forecast failed independent arithmetic checks.")
    return result

