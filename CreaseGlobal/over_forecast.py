"""Additive rolling-run estimates. The baseline forecast and ledger are never modified."""
from datetime import date
from functools import lru_cache
import gzip
import hashlib
import json
import math

import horizons as h

VERSION="rolling-overs-1"
LENGTHS=(2,3,5,15,20)
OLD=("current","next","6","10","12","innings")


def estimates(s,model,ctx):
    """Five direct total-run estimates for each span with sufficient scheduled legal balls."""
    x,phase,b,q,c=s.features()
    table=model["table"]
    base=table[""]
    stage=table.get(phase,base)
    bayes=table.get(b,stage)
    seq=table.get(q,table.get(q[:-2]+q[-1],stage))
    analog=table.get(c,table.get(c.rsplit("/",1)[0],stage))
    left=s.limit-s.n
    for j,k in enumerate(LENGTHS):
        span=k*s.unit
        if span>left:break
        cap=s.target-s.score+6 if s.target else 10*span
        ridge=sum(v*w for v,w in zip(x,model["ridge"][j],strict=True))
        votes=[ridge,bayes[j],seq[j],analog[j],.55*stage[j]+.45*ctx[j]]
        yield str(k),span,[max(0.,min(cap,v)) for v in votes],base[j],stage[j]


def band(s,estimate,q,span,offset=0):
    lo,hi=h.interval(estimate,q,span)
    if s.target:hi=min(hi,s.target-s.score+6)
    return [lo+offset,hi+offset]


@lru_cache(maxsize=3)
def load(key):
    if key not in {fmt+"_"+sex for fmt in ("T20","ODI","ListA","Hundred")
                   for sex in ("male","female")}:
        raise ValueError("Unsupported research group")
    raw=(h.ROOT/("over_"+key+".json.gz")).read_bytes()
    obj=json.loads(gzip.decompress(raw))
    if obj["key"]!=key or obj["version"]!=VERSION:raise ValueError("Model mismatch")
    return obj,hashlib.sha256(raw).hexdigest()


@lru_cache(maxsize=1)
def review():
    obj=json.loads((h.ROOT/"over_review.json").read_bytes())
    if obj["version"]!=VERSION or obj["through"]!=h.THROUGH:raise ValueError("Wrong review")
    return obj["groups"]


@lru_cache(maxsize=1)
def audit():
    obj=json.loads((h.ROOT/"over_audit.json").read_bytes())
    if (obj["version"]!=VERSION or obj["start"]!=h.START or obj["through"]!=h.THROUGH
            or obj["trials"]!=1000):
        raise ValueError("Wrong paired audit")
    return obj["groups"]


def paired_guard(row):
    if row["n"]<30:return "Fewer than 30 paired simulation checks."
    if not row["mae"]<row["simulation_mae"]:return "Simulation matched or beat this estimate in the paired review."
    if not row["coverage"]>=.75:return "Interval coverage below 75% in the paired review."
    return ""


def withheld(reason):
    return dict(status="Withheld",reason=reason,value=None,low=None,high=None,
                candidates=[],candidate_intervals=[],weights=[],warning="",spread=None,prior_weight=0.)


def _bands(model,post,name,s,span,values,offset=0):
    if not model["bands"][name]["enabled"] or post and not post["bands"][name]:return []
    quantiles=model["bands"][name]["q"]
    return [band(s,value-offset,q,span,offset) for value,q in zip(values,quantiles,strict=True)]


def _row(s,model,post,name,span,votes):
    row=model["gates"][name]
    spec=model["blend"][name]
    decision=post["gates"][name] if post else row
    stats=withheld(decision["reason"])
    stats.update(n=row["matches"],metric="MAE",loss=row["loss"],baseline_loss=row["baseline_loss"],
                 baseline=row["baseline"],weights=spec["weights"],span=span)
    group="chase" if s.target else "first"
    if s.target and s.target-s.score<=3:
        stats["reason"]="Too few runs required for this approximation."
    elif not row["passed"] or not decision["passed"]:
        pass
    elif not row["supported"][group] or not decision["supported"][group]:
        stats["reason"]="Insufficient innings-specific support or interval coverage."
    elif post and (block:=paired_guard(audit()[model["key"]]["rows"][name])):
        stats["reason"]=block
    else:
        spread=max(votes)-min(votes)
        divergent=spread>2*math.sqrt(span)
        if post and divergent:
            stats["reason"]="Large model disagreement."
            return stats
        weights=spec["weights"]
        if (len(weights)!=5 or not math.isclose(sum(weights),1.)
                or not all(math.isfinite(w) and w>=0 for w in weights+votes)):
            raise ValueError("Invalid candidate")
        value=sum(v*w for v,w in zip(votes,weights,strict=True))
        # Finite-precision simplex weights can put a unanimous capped chase a few ulps above its cap.
        value=max(min(votes),min(max(votes),value))
        lo,hi=band(s,value,spec["q"],span)
        if not lo<=value<=hi:raise ValueError("Invalid range")
        stats.update(status="Enabled",value=value,low=lo,high=hi,candidates=votes,spread=spread,
                     candidate_intervals=_bands(model,post,name,s,span,votes),
                     warning="Candidates diverge. Use caution." if divergent else "")
        if post:
            comparison=audit()[model["key"]]["rows"][name]
            stats["paired_review"]=comparison
            stats["reason"]+=" Paired simulation advantage uncertain." if comparison["upper"]>=0 else " Lower error in the paired simulation review."
    return stats


def forecast(m,balls,p):
    """Call after baseline oversight. Use the same verified prefix and origin as p['expanded']."""
    result=dict(version=VERSION,status="Unavailable",group=None,names=list(h.NAMES),scope=None,
                horizons={},candidate_intervals={},warning="Requires a compatible, verified dated match.")
    try:
        if (p.get("verified") is not True or p.get("complete") or p.get("abstained")
                or m.get("gender") not in ("male","female")
                or date.fromisoformat(m["date"])<date.fromisoformat(h.START)
                or any(m.get(k) for k in ("reason","super_over","revised","interrupted","declared","method"))):
            return result
        s=h.State(m)
        banked=0
        for b in balls:
            h.event(b)
            s.add((b["runs"],int(b["legal"]),int(b["wicket"]),int(bool(b.get("noball")))))
            banked=0 if b["legal"] and s.n%s.unit==0 else banked+b["runs"]
        if s.complete:return dict(result,status="Complete",warning="Innings complete.")
        if "clock" in p and p["clock"]!=dict(score=s.score,legal=s.n,lost=s.lost):
            return result
        key=h.group(m)
        future=(date.fromisoformat(m["date"])>date.fromisoformat(h.THROUGH)
                or m.get("origin")=="Live" or m.get("status")=="Live")
        scope="Post-test research" if future else "2026 retrospective"
        expanded=p["expanded"]
        if (expanded["version"]!=h.VERSION or expanded["scope"]!=scope or expanded["group"]!=key
                or expanded["status"] not in ("Enabled","Withheld")):
            return result
        model,digest=load(key)
        post=review()[key] if future else None
        if post and post["artifact_sha256"]!=digest:return result
        intervals={}
        original=expanded["horizons"]
        for name,span in zip(h.HORIZONS,s.spans(),strict=True):
            old=original.get(name,{})
            if (name in OLD and span and old.get("status")=="Enabled"
                    and old.get("low") is not None and old.get("high") is not None):
                intervals[name]=_bands(model,post,name,s,span,old["candidates"],s.score if name=="innings" else 0)
        rows={}
        current=original.get("current",{})
        if "current" in intervals:
            total=dict(current)
            total.update(value=banked+current["value"],low=banked+current["low"],high=banked+current["high"],
                         candidates=[banked+v for v in current["candidates"]],scored=banked,span=s.unit-s.n%s.unit,
                         candidate_intervals=[[lo+banked,hi+banked] for lo,hi in intervals["current"]])
            total["reason"]="Current over remainder plus the runs already scored. Same model and absolute error."
            rows["current_total"]=total
        else:
            rows["current_total"]=withheld(current.get("reason","Current over estimate unavailable."))
        for name,span,votes,_,_ in estimates(s,model,h.context_estimate(m,model)):
            rows[name]=_row(s,model,post,name,span,votes)
        for k in LENGTHS:
            if str(k) not in rows:
                rows[str(k)]=withheld("Too few scheduled legal balls remain.")
        for name,row in rows.items():
            if row["status"]=="Enabled":
                intervals[name]=row["candidate_intervals"]
        return dict(result,status="Enabled" if any(r["status"]=="Enabled" for r in rows.values()) else "Withheld",
                    group=key,scope=scope,horizons=rows,candidate_intervals=intervals,
                    warning="Historical research. Rolling additions begin now. Ranges target 80% marginal coverage.")
    except (OSError,ValueError,TypeError,KeyError,AttributeError,IndexError,ArithmeticError,EOFError):
        return result
