"""Frozen five-way ensemble, interval calibration and match-clustered release checks."""
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import gzip,json,math,subprocess,sys

import horizons as h
from horizon_data import digest
from horizon_fit import examples,records

Z=1.645
MIN_MATCHES=30
MIN_ATTEMPTS=500

def stream(path,model,year):
    for m,balls in records(path,str(year),str(year+1)):
        ctx=h.context_estimate(m,model)
        for s,span,labels in examples(m,balls):
            rows,base,stage=h.candidates(s,model,ctx)
            yield m,s,span,labels,rows,base,stage

class Stack:
    """Least-squares/Brier simplex stacking using only an accumulated 5 by 5 Gram matrix."""
    def __init__(self):
        self.gram=[[0.]*5 for _ in range(5)]
        self.rhs=[0.]*5
        self.n=0

    def add(self,x,y):
        for i,v in enumerate(x):
            self.rhs[i]+=v*y
            row=self.gram[i]
            for j,u in enumerate(x):row[j]+=v*u

    def solve(self):
        weights=[.2]*5
        for k in range(300):
            grad=[sum(a*b for a,b in zip(row,weights))-y for row,y in zip(self.gram,self.rhs)]
            index=grad.index(min(grad))
            step=2/(k+2)
            weights=[(1-step)*w+step*(index==i) for i,w in enumerate(weights)]
        return weights

def fit_weights(path,model):
    stacks=[Stack() for _ in h.HORIZONS]
    for m,s,span,labels,rows,base,stage in stream(path,model,2023):
        for j,t in enumerate(span):
            if not t:continue
            votes=h.values(s,rows,j,t)
            obj=stacks[j]
            obj.n+=1
            if j==0:
                for k,x in enumerate(zip(*votes)):obj.add(x,int(k==labels[j]))
            else:obj.add(votes,labels[j])
    return {k:dict(weights=obj.solve(),validation=obj.n) for k,obj in zip(h.HORIZONS,stacks)}

def calibration(path,model):
    residuals=[[] for _ in h.HORIZONS]
    numer=[0.]*8
    denom=[0.]*8
    count=[0]*8
    specs=[model["blend"][k] for k in h.HORIZONS]
    for m,s,span,labels,rows,base,stage in stream(path,model,2024):
        for j,t in enumerate(span):
            if not t:continue
            y=labels[j]
            prior=h.values(s,[base],j,t)[0]
            pred=h.mix(h.values(s,rows,j,t),specs[j]["weights"],0.,prior)
            count[j]+=1
            if j==0:
                for k,(p,b) in enumerate(zip(pred,prior)):
                    numer[j]+=((y==k)-p)*(b-p)
                    denom[j]+=(b-p)**2
            elif j==7:
                numer[j]+=(y-pred)*(prior-pred)
                denom[j]+=(prior-pred)**2
            else:residuals[j].append(abs(y-pred)/math.sqrt(t))
    for j,spec in enumerate(specs):
        spec["alpha"]=max(0.,min(1.,numer[j]/denom[j])) if denom[j] else 0.
        spec["calibration"]=count[j]
        r=residuals[j]
        spec["q"]=sorted(r)[min(len(r),math.ceil(.8*(len(r)+1)))-1] if r else None

def losses(j,values,y):
    if j==0:return [sum((v-(k==y))**2 for k,v in enumerate(p)) for p in values]
    if j==7:return [(p-y)**2 for p in values]
    return [abs(p-y) for p in values]

class Score:
    def __init__(self,j):
        self.j=j
        self.n=0
        self.sums=[0.]*10
        self.diffs=defaultdict(lambda:[0.,0.,0.,0.,0])
        self.cover=self.width=self.logloss=0.
        self.split=defaultdict(lambda:[0,0.,0.])

    def add(self,match,s,t,y,p,votes,simple,q):
        j=self.j
        ls=losses(j,[p]+votes+simple,y)
        self.n+=1
        for i,v in enumerate(ls):self.sums[i]+=v
        pair=self.diffs[match]
        for i in range(4):pair[i]+=ls[0]-ls[6+i]
        pair[4]+=1
        by=self.split["chase" if s.target else "first"]
        by[0]+=1
        by[1]+=ls[0]
        if j in (0,7):
            actual=p[y] if j==0 else p if y else 1-p
            self.logloss-=math.log(max(1e-15,actual))
        else:
            a,b=h.interval(p,q,t)
            self.cover+=a<=y<=b
            self.width+=b-a
            by[2]+=a<=y<=b

    def export(self):
        n=self.n
        m=len(self.diffs)
        if not n:raise ValueError("Empty evaluation partition")
        avg=[v/n for v in self.sums]
        # Sandwich estimator for a ratio of sums with one cluster per match.
        comparisons={}
        for i,name in enumerate(h.SIMPLE):
            diff=avg[0]-avg[6+i]
            var=sum((r[i]-diff*r[4])**2 for r in self.diffs.values())*m/max(1,m-1)/n**2
            comparisons[name]=dict(loss=avg[6+i],delta=diff,se=math.sqrt(var),upper=diff+Z*math.sqrt(var))
        best=min(comparisons,key=lambda k:comparisons[k]["loss"])
        discrete=self.j in (0,7)
        return dict(n=n,matches=m,metric="Brier" if discrete else "MAE",loss=avg[0],
                    baseline=best,baseline_loss=comparisons[best]["loss"],comparisons=comparisons,
                    candidates=dict(zip(h.NAMES,avg[1:6])),
                    coverage=None if discrete else self.cover/n,width=None if discrete else self.width/n,
                    logloss=self.logloss/n if discrete else None,
                    splits={k:dict(n=c,loss=a/c,coverage=None if discrete else b/c) for k,(c,a,b) in self.split.items()})

def evaluate(path,model,year):
    scores=[Score(j) for j in range(8)]
    specs=[model["blend"][k] for k in h.HORIZONS]
    for m,s,span,labels,rows,base,stage in stream(path,model,year):
        baselines=h.simple(s,base,stage)
        for j,t in enumerate(span):
            if not t:continue
            votes=h.values(s,rows,j,t)
            simple=h.values(s,baselines,j,t)
            spec=specs[j]
            pred=h.mix(votes,spec["weights"],spec["alpha"],simple[0])
            scores[j].add(m["match_id"],s,t,labels[j],pred,votes,simple,spec["q"])
    return {k:s.export() for k,s in zip(h.HORIZONS,scores)}

def gate(row,spec):
    row["passed"]=False
    if (row["matches"]<MIN_MATCHES or min(row["n"],spec["validation"],spec["calibration"])<MIN_ATTEMPTS):
        row["reason"]="Small comparison sample."
    elif row["loss"]>=row["baseline_loss"]:
        row["reason"]="A simple baseline matched or beat the blend."
    elif any(v["upper"]>=0 for v in row["comparisons"].values()):
        row["reason"]="Advantage uncertain after grouping by match."
    elif row["coverage"] is not None and row["coverage"]<.75:
        row["reason"]="Interval coverage below the research threshold."
    else:
        row["passed"]=True
        row["reason"]="Passed the 2025 research screen."

def build(path):
    key=path.stem
    print("Weights",key,flush=True)
    model=json.loads(gzip.decompress(path.with_suffix(".fit.gz").read_bytes()))
    model["blend"]=fit_weights(path,model)
    print("Calibration",key,flush=True)
    calibration(path,model)
    print("Gate",key,flush=True)
    model["gates"]=evaluate(path,model,2025)
    for k,row in model["gates"].items():gate(row,model["blend"][k])
    # Freeze model bytes, including all decisions, before opening test observations.
    artifact=path.with_suffix(".model.gz")
    artifact.write_bytes(gzip.compress(json.dumps(model,allow_nan=False,separators=(",",":")).encode(),mtime=0))
    print("Frozen test",key,flush=True)
    frozen=json.loads(gzip.decompress(artifact.read_bytes()))
    report=dict(train_events=frozen["train_events"],train_innings=frozen["train_innings"],
                blend=frozen["blend"],gates=frozen["gates"],artifact_sha256=digest(artifact),
                test=evaluate(path,frozen,2026))
    path.with_suffix(".report.json").write_text(json.dumps(report,allow_nan=False))
    print("Done",key,flush=True)

def package(root):
    manifest=json.loads((root/"manifest.json").read_text())
    groups={}
    through=h.THROUGH
    review={}
    for key,sha in sorted(manifest["partitions"].items()):
        data=root/(key+".jsonl")
        if digest(data)!=sha:raise ValueError("Changed extraction")
        groups[key]=json.loads(data.with_suffix(".report.json").read_text())
        record=groups[key]
        future={}
        for label,test in record["test"].items():
            decision=dict(test)
            gate(decision,record["blend"][label])
            if not record["gates"][label]["passed"]:
                decision.update(passed=False,reason="Did not pass the 2025 research screen.")
            elif decision["passed"]:
                decision["reason"]="Passed the 2025 and 2026 research screens."
            else:
                decision["reason"]="2026 review withheld this horizon. "+decision["reason"]
            future[label]={k:decision[k] for k in ("passed","reason")}
        record["future"]=future
        review[key]=future
        src=data.with_suffix(".model.gz")
        if digest(src)!=groups[key]["artifact_sha256"]:raise ValueError("Changed model")
        (h.ROOT/("horizon_"+key+".json.gz")).write_bytes(src.read_bytes())
    report=dict(version=h.VERSION,source=manifest,names=h.NAMES,groups=groups,through=through,
                protocol=dict(fit="through 2022",weights=2023,calibration=2024,gate=2025,test=2026,
                              min_matches=MIN_MATCHES,min_attempts=MIN_ATTEMPTS,z=Z))
    (h.ROOT/"horizon_report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    (h.ROOT/"horizon_review.json").write_text(json.dumps(dict(version=h.VERSION,through=through,groups=review),indent=2))

if __name__=="__main__":
    arg=Path(sys.argv[1]).resolve()
    if arg.is_file():build(arg)
    else:
        if "--package" not in sys.argv:
            def invoke(p):subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),str(p)],check=True)
            with ThreadPoolExecutor(3) as pool:
                list(pool.map(invoke,sorted(arg.glob("*.jsonl"),key=lambda f:-f.stat().st_size)))
        package(arg)

