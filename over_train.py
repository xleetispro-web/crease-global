"""Rebuild direct rolling-over candidates, intervals and time-separated research screens."""
from collections import defaultdict
from array import array
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
import math
from pathlib import Path
import subprocess
import sys

import horizons as h
import horizon_fit as fit
import horizon_train as stack
from horizon_data import digest

import over_forecast as fore
from over_forecast import LENGTHS,VERSION

KEYS=tuple(map(str,LENGTHS))
ALL=KEYS+fore.OLD


def examples(m,events):
    """Labels at legal checkpoints are constructed independently of the feature stream."""
    state=h.State(m)
    at=[0]
    total=0
    for runs,legal,_,_ in events:
        total+=runs
        if legal:at.append(total)
    at.extend([total]*(state.limit+1-len(at)))
    sizes=tuple(k*state.unit for k in LENGTHS)
    for event in events:
        if (state.target and state.target-state.score<=3) or state.limit-state.n<sizes[0]:
            break
        labels=[at[state.n+t]-state.score for t in sizes if state.n+t<=state.limit]
        yield state,labels
        state.add(event)


def fit_candidates(path):
    """Fit five separate response columns. An unavailable horizon never supplies a zero label."""
    cells=defaultdict(lambda:[0.]*10)
    size=h.FEATURES
    xx=defaultdict(lambda:[0.]*(size*(size+1)//2))
    xy=[[0.]*size for _ in LENGTHS]
    games=set()
    for m,events in fit.records(path,"","2023"):
        ctx=h.context(m)
        games.add(m["match_id"])
        for s,labels in examples(m,events):
            x,phase,bayes,seq,cohort=s.features()
            parents=(seq[:-2]+seq[-1],cohort.rsplit("/",1)[0])
            # Accumulate in run units. Spans are constant within each group and column.
            n=len(labels)
            a,b,c,d,e=labels+[0]*(5-n)
            for key in ("",phase,bayes,seq,cohort,*parents,*ctx):
                row=cells[key]
                row[0]+=a
                row[1]+=b
                row[2]+=c
                row[3]+=d
                row[4]+=e
                row[4+n]+=1
            gram=xx[n]
            k=0
            for j,v in enumerate(x):
                for u in x[:j+1]:
                    gram[k]+=v*u
                    k+=1
            for row,label in zip(xy,labels):
                if label:
                    for j,v in enumerate(x):
                        row[j]+=label*v
    ridge=[]
    for idx,y in enumerate(xy):
        matrix=[[0.]*size for _ in range(size)]
        for count,gram in xx.items():
            if count<=idx:continue
            k=0
            for i in range(size):
                for j in range(i+1):
                    matrix[i][j]+=gram[k]
                    matrix[j][i]=matrix[i][j]
                    k+=1
        ridge.append(fit.solve(matrix,y))
    table={}
    counts={}
    for key,row in cells.items():
        n=[sum(row[i+5:]) for i in range(5)]
        if key and n[0]<8:continue
        if not key:
            means=[row[i]/n[i] for i in range(5)]
            counts=dict(zip(map(str,LENGTHS),map(int,n)))
        else:
            parent=table.get(key[1:3],table[""]) if key[0] in ("b","q") else table[""]
            strength=200 if key[0] in ("t","v","e") else 40
            means=[(row[i]+strength*parent[i])/(n[i]+strength) for i in range(5)]
        table[key]=means
    return dict(version=VERSION,key=path.stem,train_matches=len(games),train_events=counts,
                ridge=ridge,table=table)


def freeze(model,path):
    data=json.dumps(model,allow_nan=False,separators=(",",":")).encode()
    path.write_bytes(gzip.compress(data,mtime=0))


def fit_only(path):
    print("Fit",path.stem,flush=True)
    freeze(fit_candidates(path),path.with_suffix(".fit.gz"))
    print("Fit complete",path.stem,flush=True)


def invoke(root,mode):
    def run(path):
        subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),str(path),mode],check=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(run,sorted(root.glob("*.jsonl"),key=lambda p:-p.stat().st_size)))


def verify(root):
    manifest=json.loads((root/"manifest.json").read_text())
    if manifest!=json.loads((h.ROOT/"horizon_report.json").read_text())["source"]:
        raise ValueError("Different input snapshot")
    for key,expected in manifest["partitions"].items():
        if digest(root/(key+".jsonl"))!=expected:raise ValueError("Changed extraction")
    return manifest


def stream(path,model,year):
    for m,events in fit.records(path,str(year),str(year+1)):
        ctx=h.context_estimate(m,model)
        for s,y in examples(m,events):
            for item,label in zip(fore.estimates(s,model,ctx),y,strict=True):
                yield m["match_id"],s,*item,label


def weights(path,model):
    solvers={k:stack.Stack() for k in KEYS}
    for _,_,key,_,votes,_,_,y in stream(path,model,2023):
        obj=solvers[key]
        obj.add(votes,y)
        obj.n+=1
    return {k:dict(weights=v.solve(),validation=v.n) for k,v in solvers.items()}


def predictions(path,model,year):
    for game,s,key,span,votes,pooled,phase,y in stream(path,model,year):
        spec=model["blend"][key]
        value=sum(v*w for v,w in zip(votes,spec["weights"],strict=True))
        yield game,s,key,span,votes,pooled,phase,y,value


def original(path,year):
    """Evaluate original run candidates on the same partitions without touching those model files."""
    old=h.load(path.stem)
    for _,s,spans,labels,rows,_,_ in stack.stream(path,old,year):
        for j in range(1,7):
            if spans[j]:
                yield s,h.HORIZONS[j],spans[j],h.values(s,rows,j,spans[j]),labels[j]


def quantile(v):
    if not v:raise ValueError("No calibration support")
    return sorted(v)[min(len(v),math.ceil(.8*(len(v)+1)))-1]


def calibrate(path,model):
    residuals={k:[array("d") for _ in range(5)] for k in ALL}
    blend={k:array("d") for k in KEYS}
    def record(k,t,votes,y):
        scale=math.sqrt(t)
        for r,v in zip(residuals[k],votes,strict=True):
            r.append(abs(v-y)/scale)
    for _,_,k,t,votes,_,_,y,value in predictions(path,model,2024):
        record(k,t,votes,y)
        blend[k].append(abs(value-y)/math.sqrt(t))
    for _,k,t,votes,y in original(path,2024):
        record(k,t,votes,y)
    for k,r in blend.items():
        model["blend"][k].update(q=quantile(r),calibration=len(r))
    return {k:dict(q=[quantile(r) for r in rs],calibration=len(rs[0])) for k,rs in residuals.items()}


class RollingScore(stack.Score):
    def __init__(self):
        super().__init__(1)
        self.groups=defaultdict(set)
        self.divergent=0

    def observe(self,game,s,t,y,value,votes,pooled,phase,q):
        cap=s.target-s.score+6 if s.target else 10*t
        pace=(s.score+12*pooled/t)/(s.n+12)
        recent=(s.recent+6*pooled/t)/(sum(b[1] for b in s.last)+6)
        simple=[min(cap,v) for v in (pooled,phase,t*pace,t*recent)]
        if max(votes)-min(votes)>2*math.sqrt(t):self.divergent+=1
        kind="chase" if s.target else "first"
        self.groups[kind].add(game)
        self.add(game,s,t,y,value,votes,simple,q)
        # The served chase range cannot extend beyond the model's winning-run allowance.
        if s.target:
            lo,hi=h.interval(value,q,t)
            if hi>cap:
                self.width-=hi-cap
                if cap<y<=hi:
                    self.cover-=1
                    self.split[kind][2]-=1

    def export(self):
        result=super().export()
        result["divergent"]=self.divergent
        result["supported"]={}
        for kind in ("first","chase"):
            row=result["splits"].get(kind,{})
            row["matches"]=len(self.groups[kind])
            result["supported"][kind]=(row["matches"]>=20 and row.get("n",0)>=100 and row["coverage"]>=.75)
        return result


def evaluate(path,model,year):
    counts={key:[0]*6 for key in ALL}
    def record(s,key,t,votes,y):
        stats=counts[key]
        stats[0]+=1
        for i,(v,q) in enumerate(zip(votes,model["bands"][key]["q"],strict=True),1):
            lo,hi=fore.band(s,v,q,t)
            stats[i]+=lo<=y<=hi
    scores={key:RollingScore() for key in KEYS}
    for game,s,key,t,votes,base,stage,y,value in predictions(path,model,year):
        scores[key].observe(game,s,t,y,value,votes,base,stage,model["blend"][key]["q"])
        record(s,key,t,votes,y)
    for args in original(path,year):
        record(*args)
    bands={}
    for key,(n,*covered) in counts.items():
        rates=[v/n for v in covered]
        enabled=min(n,model["bands"][key]["calibration"])>=stack.MIN_ATTEMPTS and min(rates)>=.75
        bands[key]=dict(n=n,coverage=rates,enabled=enabled)
    return {k:v.export() for k,v in scores.items()},bands


def build(path):
    key=path.stem
    model=json.loads(gzip.decompress(path.with_suffix(".fit.gz").read_bytes()))
    if model["version"]!=VERSION or model["key"]!=key:raise ValueError("Mismatched fit")
    print("Stacking",key,flush=True)
    model["blend"]=weights(path,model)
    print("Calibration",key,flush=True)
    model["bands"]=calibrate(path,model)
    print("Screen",key,flush=True)
    model["gates"],bands=evaluate(path,model,2025)
    for k,stats in bands.items():
        model["bands"][k].update(stats)
    for k,row in model["gates"].items():
        stack.gate(row,model["blend"][k])
    artifact=path.with_suffix(".model.gz")
    freeze(model,artifact)
    frozen=json.loads(gzip.decompress(artifact.read_bytes()))
    sha=digest(artifact)
    print("Frozen out-of-time evaluation",key,flush=True)
    test,bands=evaluate(path,frozen,2026)
    post={}
    for k,row in test.items():
        decision=dict(row)
        stack.gate(decision,frozen["blend"][k])
        if not frozen["gates"][k]["passed"]:
            decision.update(passed=False,reason="Did not pass the 2025 research screen.")
        elif decision["passed"]:
            decision["reason"]="Passed the 2025 and 2026 research screens."
        else:
            decision["reason"]="2026 review withheld this horizon. "+decision["reason"]
        post[k]={name:decision[name] for name in ("passed","reason","supported")}
    future=dict(artifact_sha256=sha,gates=post,bands={k:r["enabled"] for k,r in bands.items()})
    report={name:frozen[name] for name in ("train_events","train_matches","blend","gates","bands")}
    report.update(artifact_sha256=sha,test=test,test_bands=bands,future=future)
    path.with_suffix(".report.json").write_text(json.dumps(report,allow_nan=False))
    print("Done",key,flush=True)


def package(root):
    source=verify(root)
    groups={}
    for key in sorted(source["partitions"]):
        report=json.loads((root/(key+".report.json")).read_text())
        artifact=root/(key+".model.gz")
        if digest(artifact)!=report["artifact_sha256"]:raise ValueError("Changed model")
        groups[key]=report
        (h.ROOT/("over_"+key+".json.gz")).write_bytes(artifact.read_bytes())
    protocol=dict(fit="through 2022",stack=2023,calibration=2024,gate=2025,test=2026,
                  min_matches=stack.MIN_MATCHES,min_attempts=stack.MIN_ATTEMPTS,z=stack.Z,
                  interval_target=.8,min_coverage=.75,min_split_matches=20,min_split_attempts=100)
    report=dict(version=VERSION,through=h.THROUGH,names=h.NAMES,groups=groups,source=source,protocol=protocol)
    review=dict(version=VERSION,through=h.THROUGH,groups={k:r["future"] for k,r in groups.items()})
    (h.ROOT/"over_report.json").write_text(json.dumps(report,allow_nan=False,indent=2))
    (h.ROOT/"over_review.json").write_text(json.dumps(review,allow_nan=False,indent=2))


if __name__=="__main__":
    arg=Path(sys.argv[1]).resolve()
    mode=sys.argv[2] if len(sys.argv)>2 else "--all"
    if arg.is_file():
        if mode=="--fit":fit_only(arg)
        elif mode=="--evaluate":build(arg)
        else:raise ValueError("Pass the extraction directory.")
    else:
        verify(arg)
        if mode in ("--all","--fit"):invoke(arg,"--fit")
        if mode in ("--all","--evaluate"):invoke(arg,"--evaluate")
        if mode in ("--all","--evaluate","--package"):package(arg)
