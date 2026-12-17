"""Chronological training, calibration and screening for match_forecast."""
from bisect import bisect_right
from collections import Counter,defaultdict,deque
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
import math,json,gzip,subprocess,sys

from match_data import digest
import match_forecast as mf

BASES={
    "strength":("neutral","rating","recent","form"),
    "rating":("neutral","recent","form"),
    "full":("neutral","defend","rating","recent","form","score","resource"),
    "resource":("neutral","defend","rating","recent","form","score"),
    "score":("neutral","defend","rating","recent","form"),
    "regression":("simple","pace","par")}
CHOICES={"pre":["strength","rating"],"first":["full","resource","score"],"total":["regression"]}

def shrink(values,n=8):
    return sum(values)/(len(values)+n)

class History:
    def __init__(self):
        self.timeline=defaultdict(list)
        self.windows=defaultdict(lambda:deque(maxlen=24))
        self.scores=defaultdict(lambda:deque(maxlen=120))

    def settle(self,day,fmt,first,second,venue,scope,total,outcome):
        current=day+2
        par=mf.PAR[fmt]
        groups=("g","s"+scope)
        for key in groups:
            history=self.scores[key]
            history.append((total,outcome))
            par=(sum(x for x,y in history)+10*par)/(len(history)+10)
            defence=(sum(y for x,y in history)+10)/(len(history)+20)
            self.timeline[key].append([current,par,defence])
        margin=(total-par)/mf.SCALE[fmt]
        self.windows["bat",first].append(margin)
        self.windows["field",second].append(margin)
        self.windows["venue",venue].append(margin)
        self.timeline["v"+venue].append([current,shrink(self.windows["venue",venue])])
        u=mf.team(self.timeline,first,current)
        v=mf.team(self.timeline,second,current)
        ds=.19*(outcome-mf.sigmoid(u[0]-v[0]))
        df=.48*(outcome-mf.sigmoid(u[1]-v[1]))
        for team,prior,sign,result in ((first,u,1,outcome),(second,v,-1,1-outcome)):
            form=self.windows["form",team]
            form.append(result)
            strength=math.log((sum(form)+3)/(len(form)-sum(form)+3))
            self.windows["margin",team].append(sign*margin)
            self.timeline["t"+team].append([current,prior[0]+sign*ds,prior[1]+sign*df,strength,
                shrink(self.windows["margin",team]),shrink(self.windows["bat",team]),
                shrink(self.windows["field",team]),prior[6]+1])

    def compact(self):
        # Keep one seed and later snapshots for on-demand historical lookup.
        return {k:v[max(0,bisect_right(v,mf.START,key=lambda r:r[0])-1):] for k,v in self.timeline.items()}

def records(path,state,start,stop):
    with path.open(encoding="utf8") as f:
        for line in f:
            ident,stamp,fmt,gender,a,b,venue,scope,balls,total,chase=json.loads(line)
            if stamp>=stop:break
            if stamp<start:continue
            day=date.fromisoformat(stamp).toordinal()
            outcome=1. if total>chase else .5 if total==chase else 0.
            ctx=mf.context(state.timeline,fmt,day,a,b,venue,scope)
            # Perform training or scoring before releasing the completed result.
            yield ident,fmt,gender,ctx,balls,total,outcome
            state.settle(day,fmt,a,b,venue,scope,total,outcome)

def positions(fmt,ctx,balls,thin):
    limit=mf.rules(fmt)[0]
    n=runs=lost=0
    for i,(r,legal,w) in enumerate(balls):
        if not thin or i%max(1,limit//10)==0:
            x=mf.first_features(ctx,fmt,limit,n,runs,lost)
            yield x,limit,n,runs
        runs+=r
        lost+=w
        n+=legal

def solve(mat,rhs):
    size=len(rhs)
    aug=[r+[y] for r,y in zip(mat,rhs)]
    for j in range(size):
        pivot=aug[j][j]
        assert pivot>0
        aug[j]=[a/pivot for a in aug[j]]
        for i in range(size):
            if i==j:continue
            c=aug[i][j]
            aug[i]=[a-c*b for a,b in zip(aug[i],aug[j])]
    return [row[-1] for row in aug]

def fit(data,penalty,logistic=True,center=None):
    size=len(data[0][0])
    center=center or [0.]*size
    weights=center.copy()
    for _ in range(8 if logistic else 1):
        a=[[0.]*size for _ in weights]
        rhs=[penalty*(c-w) for c,w in zip(center,weights)]
        for j in range(size):a[j][j]=penalty
        for x,y in data:
            if logistic:
                p=mf.sigmoid(mf.dot(x,weights))
                h=p*(1-p)
            else:p,h=0.,1.
            diff=y-p
            for j,v in enumerate(x):
                rhs[j]+=v*diff
                row=a[j]
                u=v*h
                for i in range(j+1):row[i]+=u*x[i]
        for i in range(size):
            for j in range(i):a[j][i]=a[i][j]
        delta=solve(a,rhs)
        weights=[a+b for a,b in zip(weights,delta)]
        if max(map(abs,delta))<1e-6:break
    return weights

def train(path,state):
    datasets=defaultdict(list)
    matches=ties=0
    for ident,fmt,gender,ctx,balls,total,outcome in records(path,state,"","2024"):
        matches+=1
        ties+=outcome==.5
        if outcome!=.5:datasets["strength"].append((ctx[0],outcome))
        for x,limit,n,runs in positions(fmt,ctx,balls,True):
            if outcome!=.5:
                for key,features in (("full",x),("score",x[:4]),("resource",x[:5])):
                    datasets[key].append((features,outcome))
            r=mf.regress_features(x)
            y=(total-runs-ctx[2]*(1-n/limit))/mf.SCALE[fmt]
            datasets["regression"].append((r,y))
            datasets["simple"].append((r[:4],y))
    assert len(datasets)==6
    coef={}
    for key,data in datasets.items():
        logistic=key not in ("simple","regression")
        coef[key]=fit(data,8 if key=="strength" else 18 if logistic else 10,logistic)
    return dict(version=mf.VERSION,key=fmt+"/"+gender,coefficients=coef,train_matches=matches,
                train_ties=ties,tie=(ties+1)/(matches+100))

def calibrate(path,state,model):
    data=defaultdict(list)
    errors=[[] for _ in range(4)]
    matches=0
    for ident,fmt,gender,ctx,balls,total,outcome in records(path,state,"2024","2025"):
        matches+=1
        if outcome!=.5 and ctx[1]>=3:
            z=mf.logits(ctx,model,calibrated=False)["strength"]
            data["strength"].append(((z,),outcome))
        for x,limit,n,runs in positions(fmt,ctx,balls,False):
            if outcome!=.5 and (ctx[1]>=3 or n*5>=limit):
                odds=mf.logits(ctx,model,x,calibrated=False)
                for k in ("full","score","resource"):data[k].append(((1.,odds[k]),outcome))
            mean=mf.total_estimates(ctx,model,x,fmt,limit,n,runs)["regression"]
            errors[min(3,n*4//limit)].append(abs(mean-total)/math.sqrt(limit-n))
    model["calibration"]={}
    for k,rows in data.items():
        bias,slope=(0.,fit(rows,20,center=[1.])[0]) if k=="strength" else fit(rows,500,center=[0.,1.])
        model["calibration"][k]=[bias,max(.1,min(2.,slope))]
    model["radii"]=[sorted(v)[min(len(v),math.ceil(.8*(len(v)+1)))-1] for v in errors]
    model["calibration_counts"]=list(map(len,errors))
    model["calibration_matches"]=matches

class Measurements:
    def __init__(self):
        self.losses=defaultdict(lambda:defaultdict(lambda:[0.,0.,0]))
        self.bins=defaultdict(lambda:defaultdict(lambda:[0.,0.,0]))
        self.cover=0
        self.width=0
        self.eligible=0
    def outcome(self,key,odds,result,tie):
        index=0 if result==1. else 2 if result==.5 else 1
        for model,z in odds.items():
            probs=mf.probabilities(z,tie)
            x=self.losses[model][key]
            x[0]+=sum((p-(i==index))**2 for i,p in enumerate(probs))
            x[1]-=math.log(probs[index])
            x[2]+=1
            bucket=self.bins[model][int(probs[0]*10)]
            bucket[0]+=probs[0]
            bucket[1]+=index==0
            bucket[2]+=1

    def total(self,key,pred,interval,y):
        for model,v in pred.items():
            x=self.losses[model][key]
            x[0]+=abs(v-y)
            x[2]+=1
        self.cover+=interval["low"]<=y<=interval["high"]
        self.width+=interval["high"]-interval["low"]

    def summary(self,kind):
        scores={}
        for method,rows in self.losses.items():
            n=sum(x[2] for x in rows.values())
            matches=len(rows)
            metric=sum(x[0] for x in rows.values())/n
            if kind=="total":scores[method]=dict(mae=metric)
            else:
                bins={str(k):dict(avg=p/count,observed=y/count,n=count)
                      for k,(p,y,count) in sorted(self.bins[method].items())}
                scores[method]=dict(brier=metric,logloss=sum(x[1] for x in rows.values())/n,
                                    calibration=bins,ece=sum(abs(p-y) for p,y,c in self.bins[method].values())/n)
        paired={}
        for candidate in CHOICES[kind]:
            paired[candidate]={}
            for ref in BASES[candidate]:
                loss="mae" if kind=="total" else "brier"
                delta=scores[candidate][loss]-scores[ref][loss]
                v=sum((x[0]-self.losses[ref][key][0]-delta*x[2])**2
                      for key,x in self.losses[candidate].items())
                se=math.sqrt(v*matches/max(1,matches-1))/n
                paired[candidate][ref]=dict(delta=delta,se=se)
        return dict(n=n,matches=matches,eligible=self.eligible,scores=scores,paired=paired,
                    coverage=self.cover/n if kind=="total" else None,width=self.width/n if kind=="total" else None)

def assess(path,state,model,year):
    pre,first,total_meas=Measurements(),Measurements(),Measurements()
    for ident,fmt,gender,ctx,balls,total,outcome in records(path,state,str(year),str(year+1)):
        pre.eligible+=1
        if ctx[1]>=3:pre.outcome(ident,mf.logits(ctx,model),outcome,model["tie"])
        for x,limit,n,runs in positions(fmt,ctx,balls,False):
            first.eligible+=1
            total_meas.eligible+=1
            if ctx[1]>=3 or n*5>=limit:
                first.outcome(ident,mf.logits(ctx,model,x),outcome,model["tie"])
            scores=mf.total_estimates(ctx,model,x,fmt,limit,n,runs)
            interval=mf.interval(model,n,limit,runs,scores["regression"])
            total_meas.total(ident,scores,interval,total)
    return dict(pre=pre.summary("pre"),first=first.summary("first"),total=total_meas.summary("total"))

def choose(kind,row,prior=None):
    scores=row["scores"]
    metric="mae" if kind=="total" else "brier"
    choices=CHOICES[kind] if prior is None else [prior["method"]]
    for method in choices:
        references=BASES[method]
        best=min(references,key=lambda k:scores[k][metric])
        reason=None
        if prior is not None and not prior["passed"]:reason="Did not pass the 2025 comparison."
        elif row["matches"]<30:reason="Too few matches for this comparison."
        elif scores[method][metric]>=scores[best][metric]:reason="A simpler baseline matched or beat this estimate."
        elif kind=="total":
            if row["coverage"]<.75:reason="Insufficient interval coverage."
        elif scores[method]["logloss"]>=min(scores[k]["logloss"] for k in references):
            reason="Log loss did not improve on every reference."
        else:
            gap=row["paired"][method]["neutral"]
            if gap["delta"]+1.645*gap["se"]>=0:reason="Improvement over equal teams remains uncertain."
        if reason is None:break
    return dict(passed=reason is None,method=method,reason=reason or "Passed the comparison.",
                matches=row["matches"],brier=scores[method].get("brier"),baseline=mf.METHODS[best],
                baseline_brier=scores[best].get("brier"))

def build(path):
    state=History()
    model=train(path,state)
    print("Fit",model["key"],flush=True)
    calibrate(path,state,model)
    selection=assess(path,state,model,2025)
    gates={k:choose(k,v) for k,v in selection.items()}
    model["gates"]=gates
    lock=digest_obj(model)
    print("Frozen",model["key"],[(k,v["method"],v["passed"]) for k,v in gates.items()],flush=True)
    test=assess(path,state,model,2026)
    assert lock==digest_obj(model)
    future={k:choose(k,v,gates[k]) for k,v in test.items()}
    report=dict(train_matches=model["train_matches"],tie=model["tie"],train_ties=model["train_ties"],
                calibration_matches=model["calibration_matches"],selection=selection,test=test,
                gates=gates,future=future,lock_sha256=lock)
    model["timeline"]=state.compact()
    path.with_suffix(".model").write_bytes(gzip.compress(json.dumps(model,allow_nan=False).encode(),mtime=0))
    path.with_suffix(".metrics").write_text(json.dumps(report,allow_nan=False))
    print("Evaluated",model["key"],flush=True)

def digest_obj(value):
    import hashlib
    return hashlib.sha256(json.dumps(value,sort_keys=True,allow_nan=False).encode()).hexdigest()

def package(folder):
    index=json.loads((folder/"index.json").read_bytes())
    groups={}
    report={}
    for name,sha in index["groups"].items():
        path=folder/(name+".jsonl")
        if digest(path)!=sha:raise ValueError("Extraction mismatch")
        model=json.loads(gzip.decompress(path.with_suffix(".model").read_bytes()))
        groups[model["key"]]=model
        report[model["key"]]=json.loads(path.with_suffix(".metrics").read_bytes())
    artifact=mf.ROOT/"match_models.json.gz"
    artifact.write_bytes(gzip.compress(json.dumps(dict(version=mf.VERSION,groups=groups),allow_nan=False,
                                                separators=(",",":")).encode(),mtime=0))
    for name,data in (("match_review.json",{g:r["future"] for g,r in report.items()}),("match_report.json",report)):
        (mf.ROOT/name).write_text(json.dumps(dict(version=mf.VERSION,groups=data,through="2026-12-14",
                                      model_sha256=digest(artifact),source=index),indent=2,allow_nan=False))

if __name__=="__main__":
    path=Path(sys.argv[1]).resolve()
    if path.is_file():build(path)
    else:
        if "--package" not in sys.argv:
            def run(p):subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),str(p)],check=True)
            with ThreadPoolExecutor(3) as pool:list(pool.map(run,sorted(path.glob("*.jsonl"),key=lambda p:-p.stat().st_size)))
        package(path)

