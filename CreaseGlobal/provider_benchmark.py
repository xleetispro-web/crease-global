"""Repeatable synthetic payload parsing benchmark. No network, credentials or database."""
from copy import deepcopy
import json
import math
import statistics
import time

import providers as p
from test_providers import sample,iso


def make_case(fmt,n):
    now=1_800_010_000
    cfg,sr,sm=sample(now)
    g=cfg["fixtures"][0]
    overs=p.FORMATS[fmt][0]
    start=iso(now-n*20-180)
    g.update(format=fmt,start=start)
    sr["sport_event"].update(scheduled=start)
    sr["sport_event"]["tournament"]["type"]=fmt.lower()
    summary=sr["sport_event_status"]
    summary["allotted_overs"]=overs
    data=sm["data"]
    data.update(starting_at=start,type=fmt)
    events,balls=sr["timeline"][1:],data["balls"]
    sr["timeline"]=sr["timeline"][:1]
    data["balls"]=[]
    total=legal=lost=0
    for i in range(n):
        # Repeat the synthetic wide, boundary and wicket cases with a one-run code.
        kind=0 if i%37==0 else 2 if i%59==7 else 1
        event=deepcopy(events[kind])
        b=deepcopy(balls[kind])
        when=iso(now-20*(n-i))
        event.update(id=str(i+1),time=when)
        b.update(id=i+1,ball=f"{legal//6}.{legal%6+1}",updated_at=when)
        if kind==1 and i%9!=1:
            g["sportmonks"]["scores"]["4"]=["Single",1,0,0,0,False]
            event["batting_params"]["runs_scored"]=1
            b["score_id"]=4
            b["score"].update(id=4,name="Single",runs=1)
        total+=event["batting_params"]["runs_scored"]+event["bowling_params"]["extra_runs_conceded"]
        legal+=int(kind!=0)
        lost+=int(kind==2)
        event["display_score"]=f"{total}/{lost}"
        sr["timeline"].append(event)
        data["balls"].append(b)
    notation=f"{legal//6}.{legal%6}"
    summary.update(display_score=f"{total}/{lost}",display_overs=notation)
    summary["period_scores"][0].update(home_score=total,home_wickets=lost,allotted_overs=overs)
    data["runs"][0].update(overs=notation,score=total,wickets=lost)
    p.validate(cfg,now)
    return g,json.dumps(sr).encode(),json.dumps(sm).encode()


def measure(g,sr,sm,repeats=101):
    durations={"sportradar":[],"sportmonks":[],"pair":[]}
    for trial in range(repeats+3):
        first=time.perf_counter_ns()
        x=p.sportradar(g,p.loads(sr))
        split=time.perf_counter_ns()
        y=p.sportmonks(g,p.loads(sm))
        x.pop("source")
        y.pop("source")
        p.require(x==y,"synthetic disagreement")
        last=time.perf_counter_ns()
        if trial>=3:
            durations["sportradar"].append((split-first)/1e6)
            durations["sportmonks"].append((last-split)/1e6)
            durations["pair"].append((last-first)/1e6)
    return {name:dict(p50_ms=round(statistics.median(rows),3),
                      p95_ms=round(sorted(rows)[math.ceil(.95*repeats)-1],3))
            for name,rows in durations.items()}


if __name__=="__main__":
    print(json.dumps({fmt:dict(attempts=n,**measure(*make_case(fmt,n)))
                      for fmt,n in (("T10",59),("T20",119),("ODI",299))},indent=2))

