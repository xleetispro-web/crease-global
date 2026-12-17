"""Optimized primary path for reviewed forecasts. The historical engine remains byte-identical.
The original independent proof path and replay scorebook remain pinned to engine_global.
"""
import timing42
from time import perf_counter_ns
from engine_global import (CHECKPOINTS, Counter, Day, INCREMENTS, NAMES, Random, adjust, aggregate, bisect_right, bowling_plan, canonical, cap, chase_event, conformal, context_keys, engine_verify, features, isclose, isfinite, legacy, lru_cache, models, next_pair, normalize, path_probe, phase, predict, probabilities, review_wickets, rules, sampler, smooth, state, summary, to_key)

def prepare(balls,fmt,target,history,gender,date,competition,venue,team,news_offset=0,prospective=False):
    feature_start=perf_counter_ns()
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
        # Only review17.run owns a primary probe. Exclude later independent proof reruns.
        primary=path_probe.get() is not None
        if primary:timing42.elapsed('Feature retrieval',feature_start)
        votes=predict(model,obs,ctx,pair)
        weights=model['weights']
        method='ensemble'
        if prospective:
            try:method=review_wickets()[fmt+'/'+gender]['method']
            except (KeyError,OSError,ValueError,TypeError):method='withheld'
        if primary:blending=perf_counter_ns()
        combined=aggregate(model,votes)
        if primary:timing42.elapsed('Ensemble inference',blending)
        options={'boost':votes[0],'bayes':votes[1],'bootstrap':votes[3],'ensemble':combined,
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

def forecast(balls,format="T20",target=None,history=None,trials=1000,*,gender=None,date=None,competition=None,venue=None,team=None,news_offset=0,prospective=False):
    if type(trials) is not int or not 1<=trials<=100000:raise ValueError("Invalid trial count")
    prepared=prepare(balls,format,target,history,gender,date,competition,venue,team,news_offset,prospective)
    if prepared is None:return dict(complete=True,verified=False,probs={},engines=[],analysis={"Status":"Innings complete"})
    if isinstance(prepared,dict):return prepared
    with timing42.span('Simulation'):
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
    draw=rng.random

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

    # Only the two current batters or an anonymous replacement can face a future
    # ball. Compile this small transition table once per call and share it across
    # paths. Never reuse a table across model versions, scorecards or requests.
    # The conditional simulator retains its original path-dependent sampler.
    static=paths is None and trials>=100
    if static:
        def compact(sample):
            entries,cdf=sample
            return tuple((k[0],k[2],k[3],k[6],k[7],(k[0]-bool(k[5])-k[6])%2,k) for k in entries),cdf
        first=compact(first)
        batters=(None,pair[0],pair[1])
        schedule=[None]*limit
        buckets={}
        for used in range(n,limit):
            group=(stages[used],bowlers[used])
            if group not in buckets:buckets[group]=[None]*6
            schedule[used]=buckets[group]
        change=[int(t%ends==0)for t in range(limit+1)]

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
        if static:a,z=1,2
        else:a,z,_=pair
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
                sample=keys[bisect_right(cdf,draw())]
                if static:
                    r,legal,w,nb,boundary,swap,k=sample
                    if target and total+r>=target:
                        r,bat,legal,w,e,wide,nb,boundary,exception=chase_event(k,target-total)
                else:
                    k=sample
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
                if static:
                    if used==limit or out==10 or target and total>=target:continue
                    fh=bool(nb or fh and not legal)
                    if w:a=0
                    if swap^(legal and change[used]):a,z=z,a
                    options=schedule[used]
                    idx=a+3 if fh else a
                    table=options[idx]
                    if table is None:
                        table=options[idx]=compact(draw_table(stages[used],fh,batters[a],bowlers[used]))
                    keys,cdf=table
                    continue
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
