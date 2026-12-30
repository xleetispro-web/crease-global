"""Causal pre-toss and first-innings regulation result estimates. See MATCH.md."""
from bisect import bisect_right
from datetime import date
from functools import lru_cache
from pathlib import Path
import gzip,hashlib,json,math

from engine_rules import canonical,rules
from engine_global import event

VERSION="match-1"
ROOT=Path(__file__).resolve().parent
START=date(2026,1,1).toordinal()
THROUGH=date(2026,12,14).toordinal()
# Weak historical centers, used only for cold populations.
PAR={"T20":145,"Hundred":130,"ODI":245,"List A":245}
SCALE={"T20":32,"Hundred":28,"ODI":52,"List A":52}
METHODS={"rating":"Elo","recent":"Recent Elo","form":"Smoothed form","neutral":"Equal teams",
         "strength":"Team logistic","score":"Score and wickets","resource":"Elo and resources",
         "full":"Team, venue and resources","defend":"Defence frequency",
         "regression":"Dynamic score regression","pace":"Pace extrapolation","par":"Historical par",
         "simple":"Resource regression"}

def sigmoid(x):
    return 1/(1+math.exp(-max(-6.,min(6.,x))))

def dot(x,w):return sum(a*b for a,b in zip(x,w,strict=True))

def lookup(db,key,day,default):
    rows=db.get(key)
    if rows:
        i=bisect_right(rows,day,key=lambda row:row[0])-1
        if i>=0:return rows[i]
    return default

def team(db,name,day):
    settled,slow,fast,form,margin,bat,field,n=lookup(db,"t"+name,day,[day,0,0,0,0,0,0,0])
    age=max(0,day-settled-90)
    decay=math.exp(-age/1200)
    return slow*decay,fast*decay**2,form*decay,margin*decay,bat*decay,field*decay,n

def context(db,fmt,day,first,second,venue,scope=None):
    a=team(db,first,day)
    b=team(db,second,day)
    strength=tuple(a[i]-b[i] for i in range(4))
    _,par,defence=lookup(db,"g",day,[day,PAR[fmt],.5])
    if scope in ("International","Domestic"):
        _,par,defence=lookup(db,"s"+scope,day,[day,par,defence])
    _,surface=lookup(db,"v"+venue,day,[day,0])
    return strength,min(a[6],b[6]),par,defence,surface,a[4],b[5]

def first_features(ctx,fmt,limit,n,score,lost):
    strength,_,par,defence,surface,bat,bowl=ctx
    elo,fast,form,margin=strength
    f=n/limit
    relative=(score-par*f)/SCALE[fmt]
    wickets=(lost-6*f)/3
    full=(1.,f,relative,wickets,elo,fast,form,margin,surface,bat,bowl,f*f,
          f*elo,f*wickets,f*relative,relative*wickets/4,(defence-.5)*5)
    return full

def regress_features(x):
    remaining=1-x[1]
    return tuple(v*remaining for v in x)

def logits(ctx,model,x=None,calibrated=True):
    strength=ctx[0]
    args={"strength":strength} if x is None else {"score":x[:4],"resource":x[:5],"full":x}
    result={"neutral":0.,"rating":strength[0],"recent":strength[1],"form":strength[2]}
    if x is not None:result["defend"]=math.log(ctx[3]/(1-ctx[3]))
    for k,features in args.items():
        z=dot(features,model["coefficients"][k])
        if calibrated:
            a,b=model["calibration"][k]
            z=a+b*z
        result[k]=z
    return result

def probabilities(odds,tie):
    a=sigmoid(odds)*(1-tie)
    return a,1-tie-a,tie

def conditioned(source,win1):
    """Experimental post-fit residual for team one, retaining the frozen tie prior."""
    if not source or source.get("status")!="Enabled" or not math.isfinite(win1):return None
    tie=source["tie"]
    if not 0<=tie<=1 or not 0<=win1<=1-tie:return None
    return dict(status="Shadow",team1=source["team1"],team2=source["team2"],
                win1=win1,win2=1-tie-win1,tie=tie,stage=source.get("stage"),
                method="Joint condition correction of the regulation result",
                reason="Experimental. Historical tie rate retained.")

def total_estimates(ctx,model,x,fmt,limit,n,score):
    par=ctx[2]
    r=regress_features(x)
    center=score+par*(1-n/limit)
    return dict(par=center,pace=score+(limit-n)*(score+12*par/limit)/(n+12),
                simple=max(score,center+SCALE[fmt]*dot(r[:4],model["coefficients"]["simple"])),
                regression=max(score,center+SCALE[fmt]*dot(r,model["coefficients"]["regression"])))

def interval(model,n,limit,score,pred):
    slot=min(3,n*4//limit)
    width=model["radii"][slot]*math.sqrt(limit-n)
    return dict(mean=pred,low=max(score,math.floor(pred-width)),high=math.ceil(pred+width),
                n=model["calibration_counts"][slot])

@lru_cache(maxsize=1)
def artifact():
    data=(ROOT/"match_models.json.gz").read_bytes()
    return hashlib.sha256(data).hexdigest(),json.loads(gzip.decompress(data))

def models():
    obj=artifact()[1]
    if obj["version"]!=VERSION:raise ValueError("Incompatible model")
    return obj["groups"]

def review(key):
    obj=json.loads((ROOT/"match_review.json").read_bytes())
    if (obj["version"]!=VERSION or obj["model_sha256"]!=artifact()[0]
            or date.fromisoformat(obj["through"]).toordinal()!=THROUGH):raise ValueError("Incompatible review")
    return obj["groups"][key]

def teams(meta):
    pair=meta.get("teams")
    if not pair:pair=meta.get("name","").split(" vs ")
    if (not isinstance(pair,(list,tuple)) or len(pair)!=2 or
            not all(isinstance(v,str) and 0<len(v)<=180 and v.strip()==v and v.isprintable() for v in pair)
            or pair[0].casefold()==pair[1].casefold()):
        raise ValueError("Team identity unavailable")
    return tuple(pair)

def forecast(meta,balls):
    out=dict(version=VERSION,status="Unavailable",group=None,stage="Pre-match",scope=None,
             team1=None,team2=None,win1=None,win2=None,tie=None,method=None,
             matches=0,brier=None,baseline=None,baseline_brier=None,score_interval=None,
             reason="Needs two identified teams and a supported, dated regulation match.")
    try:
        if (meta.get("target") is not None or meta.get("number",1)!=1 or
                any(meta.get(k) for k in ("super_over","revised","interrupted","method","declared","reason"))
                or meta.get("origin")=="Synthetic"):return out
        day=date.fromisoformat(meta["date"]).toordinal()
        fmt=canonical(meta["format"])
        gender=meta["gender"]
        if day<START or fmt not in PAR or gender not in ("male","female"):return out
        key=fmt+"/"+gender
        a,b=teams(meta)
        batting=meta.get("team")
        if batting and batting not in (a,b) or balls and not batting:return out
        if not batting:batting=None
        first=batting or a
        second=b if first==a else a
        label="first" if batting else "pre"
        future=day>THROUGH or meta.get("origin")=="Live" or meta.get("status")=="Live"
        out.update(team1=a,team2=b,group=key,stage="First innings" if batting else "Pre-match",
                   scope="Post-test research" if future else "2026 retrospective")
        if day>THROUGH+90:
            out["warning"]="No rating updates since 14 December 2026. Treat current team strength as uncertain."
        if future and day<=THROUGH:
            out.update(reason="Live timestamp predates the review cutoff.")
            return out
        limit=rules(fmt)[0]
        n=score=lost=0
        for ball in balls:
            if n>=limit or lost>=10:return out
            runs,_,legal,wicket,_=event(ball)
            n+=legal
            score+=runs
            lost+=wicket
        if n>=limit or lost>=10:
            out.update(reason="First innings complete. Use the chase model.")
            return out
        model=models()[key]
        if model["key"]!=key or model["version"]!=VERSION:raise ValueError("Incorrect partition")
        gates=review(key) if future else model["gates"]
        ctx=context(model["timeline"],fmt,day,first,second,meta.get("venue") or "",meta.get("scope"))
        x=first_features(ctx,fmt,limit,n,score,lost) if batting else None
        if batting and gates["total"]["passed"] and model["gates"]["total"]["passed"]:
            mean=total_estimates(ctx,model,x,fmt,limit,n,score)["regression"]
            out["score_interval"]=interval(model,n,limit,score,mean)
        decision=gates[label]
        method=decision["method"]
        out.update(status="Withheld",matches=decision["matches"],reason=decision["reason"],
                   brier=decision["brier"],baseline=decision["baseline"],baseline_brier=decision["baseline_brier"])
        locked=model["gates"][label]
        if not decision["passed"] or not locked["passed"] or decision["method"]!=locked["method"]:return out
        if ctx[1]<3 and (not batting or n*5<limit):
            out["reason"]="Insufficient team history before this match."
            return out
        odds=logits(ctx,model,x)
        pa,pb,tie=probabilities(odds[method],model["tie"])
        if first!=a:pa,pb=pb,pa
        if not all(math.isfinite(v) and 0<=v<=1 for v in (pa,pb,tie)) or not math.isclose(pa+pb+tie,1.):return out
        out.update(status="Enabled",method=METHODS[method],win1=pa,win2=pb,tie=tie,
                   reason="Regulation only. Tie probability uses a historical group rate.")
        if batting and method=='full' and 'v'+str(meta.get('venue') or '') in model['timeline']:
            # Remove only the actual venue feature. No extra model call or hypothetical scoreline.
            neutral=list(x);neutral[8]=0.
            without=probabilities(logits(ctx,model,neutral)['full'],tie)[0]
            out['venue76']=dict(team=first,points=round(((pa if first==a else pb)-without)*100,3))
        if batting and method=='full' and 'score' in odds:
            # Compare the same innings, order and frozen tie prior. Never publish the alternative.
            a0,b0,_=probabilities(odds['score'],tie)
            full=pa if first==a else pb
            if (a0-b0)*(2*full+tie-1)<0:out['sensitivity72']='split'
            elif abs(full-a0)>.25:out['sensitivity72']='wide'
        if batting and n*5<limit:
            out.setdefault("warning","Early innings. The reliability screen pools observations across the innings.")
        if decision["matches"]<100:
            out["warning"]=(out.get("warning","")+" Small comparison sample. Calibration is uncertain.").strip()
    except (KeyError,TypeError,ValueError,AttributeError,IndexError,OverflowError,OSError):
        out.update(status="Unavailable",reason="Input or historical model unavailable.",score_interval=None)
    return out
