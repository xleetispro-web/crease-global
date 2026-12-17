"""Rebuild the compact next-delivery research models. Only Python stdlib is needed."""
import gzip, hashlib, json, math, sys, zipfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from history import parse
from engine_rules import (rules, features, next_pair, token, predict, aggregate, logit, sigmoid,
                          event_key, context_keys)

def boost(hist,rate):
    """Binomial Newton gradient boosting on compressed histogram rows."""
    data=[(x,n,w) for x,(n,w) in hist.items()]
    intercept=logit(rate)
    trees=[intercept]
    logits=[intercept]*len(data)
    for _ in range(32):
        gs=[[0.]*20 for _ in range(9)]
        hs=[[0.]*20 for _ in range(9)]
        gt=ht=0.
        for l,(x,n,w) in zip(logits,data):
            p=sigmoid(l)
            g=w-p*n
            h=n*p*(1-p)
            gt+=g
            ht+=h
            for j,i in enumerate(x):
                gs[j][i]+=g
                hs[j][i]+=h
        best=None
        for j in range(9):
            g=h=0.
            for i in range(19):
                g+=gs[j][i]
                h+=hs[j][i]
                if min(h,ht-h)<5:continue
                a=g/(h+8)
                b=(gt-g)/(ht-h+8)
                gain=a*g+b*(gt-g)
                if best is None or best[0]<gain:best=(gain,j,i,a*.25,b*.25)
        if not best:break
        _,j,i,a,b=best
        trees.append([j,i,a,b])
        for k,(x,n,w) in enumerate(data):logits[k]+=a if x[j]<=i else b
    return trees

def stack(rows):
    # Frank-Wolfe optimization of out-of-sample binary Brier loss.
    m=5
    gram=[[sum(x[i]*x[j] for x,_ in rows) for j in range(m)] for i in range(m)]
    y=[sum(x[i]*w for x,w in rows) for i in range(m)]
    weights=[1/m]*m
    for iteration in range(256):
        j=min(range(m),key=lambda i:sum(a*b for a,b in zip(gram[i],weights))-y[i])
        step=2/(iteration+2)
        weights=[(1-step)*a+step*(i==j) for i,a in enumerate(weights)]
    return weights

def calibrate(rows,weights):
    indata=[(logit(sum(a*b for a,b in zip(x,weights))),w) for x,w in rows]
    # Penalized likelihood shrinks towards identity for small samples.
    a,b=0.,1.
    for _ in range(10):
        g=-5*a
        k=50*(1-b)
        h,d,t=5.,0.,50.
        for x,w in indata:
            p=sigmoid(a+b*x)
            s=p*(1-p)
            g+=w-p
            k+=(w-p)*x
            h+=s
            d+=x*s
            t+=x*x*s
        det=h*t-d*d
        a+=(g*t-d*k)/det
        b+=(k*h-d*g)/det
    return [a,b] if b>0 else [0.,1.]

def games(z):
    files=[]
    for line in z.read("README.txt").decode().splitlines():
        f=line.split(" - ")
        if len(f)<6 or not f[4].isdigit():continue
        files.append((f[0],f[4]))
    seen=set()
    for day,ident in sorted(files):
        if ident in seen:raise ValueError("duplicate record")
        seen.add(ident)
        yield day,ident

def samples(row):
    cfg=rules(row["format"])
    score=n=lost=0
    seq="--"
    free=False
    pair=(None,None,None)
    context=context_keys(row["venue"],row["team"],row["competition"])
    for ball in row["balls"]:
        obs=features(cfg,n,score,lost,row["target"],seq,free)
        yield ball,obs,pair,context
        n+=ball["legal"]
        score+=ball["runs"]
        lost+=ball["wicket"]
        seq=seq[-1]+token(ball)
        free=bool(ball["noball"] or (free and not ball["legal"]))
        pair=next_pair(ball,n,cfg)

def eligible(parts):
    return len(parts)==2 and all(
        sum(b["legal"] for b in r["balls"])==rules(r["format"])[0] or
        sum(b["wicket"] for b in r["balls"])==10 or
        r["target"] is not None and sum(b["runs"] for b in r["balls"])>=r["target"]
        for r in parts)

class Fit:
    def __init__(self):
        self.hist=defaultdict(lambda:[0,0])
        self.stats=defaultdict(lambda:[0,0])
        self.events=defaultdict(Counter)
        self.wickets=self.n=0
        self.val=[]
        self.model=None
        self.game_counts=Counter()
        self.results=defaultdict(Counter)
        self.bins=defaultdict(lambda:[0,0.,0])

    def train(self,parts):
        self.game_counts["train"]+=1
        for row in parts:
            for b,(x,s,seq,state),pair,ctx in samples(row):
                self.n+=1
                w=int(b["wicket"])
                self.wickets+=w
                self.hist[x][0]+=1
                self.hist[x][1]+=w
                self.events[s][event_key(b)]+=1
                a,c=b["batter_id"],b["bowler_id"]
                keys=[s,seq,s+seq[-1],state,*ctx]
                if a:keys.append("bat"+a)
                if c:keys.append("bowl"+c)
                if a and c:keys.append(a+":"+c)
                for key in keys:
                    p=self.stats[key]
                    p[0]+=1
                    p[1]+=w

    def validation(self,parts):
        if not self.model:
            if self.n<5000:return
            rate=self.wickets/self.n
            self.model=dict(rate=rate,n=self.n,trees=boost(self.hist,rate),
                           stats={k:v for k,v in self.stats.items() if ":" not in k or v[0]>=5},
                           events={s:list(c.items()) for s,c in self.events.items()},
                           available="2024-01-01")
            self.stats.clear()
            self.hist.clear()
        self.game_counts["validation"]+=1
        for row in parts:
            for b,obs,pair,ctx in samples(row):
                self.val.append((row["date"],predict(self.model,obs,ctx,pair),int(b["wicket"])))

    def test(self,parts):
        if not self.model or not self.val and "weights" not in self.model:return
        if self.val:
            cut=self.val[len(self.val)//2][0]
            early=[(x,w) for d,x,w in self.val if d<cut]
            late=[(x,w) for d,x,w in self.val if d>=cut]
            self.val.clear()
            if min(len(early),len(late))<1500:return
            self.model.update(stack_n=len(early),calibration_n=len(late),calibration_start=cut,
                              weights=stack(early))
            self.model["platt"]=calibrate(late,self.model["weights"])
        self.game_counts["test"]+=1
        for row in parts:
            for b,obs,pair,ctx in samples(row):
                y=int(b["wicket"])
                pred=predict(self.model,obs,ctx,pair)
                p=aggregate(self.model,pred)
                binrow=self.bins[int(p*100)//2]
                binrow[0]+=1
                binrow[1]+=p
                binrow[2]+=y
                raw=sum(a*v for a,v in zip(self.model["weights"],pred))
                for label,v in zip(["boost","bayes","sequence","bootstrap","context","pooled","raw","ensemble"],
                                   (*pred,self.model["rate"],raw,p)):
                    c=self.results[label]
                    c["n"]+=1
                    c["brier"]+=(v-y)**2
                    c["logloss"]-=math.log(v if y else 1-v)

    def report(self):
        if not self.results:return None
        metrics={k:{j:r[j]/r["n"] for j in ("brier","logloss")} for k,r in self.results.items()}
        return dict(matches=self.game_counts,train_events=self.n,stack_events=self.model["stack_n"],
                    calibration_date=self.model["calibration_start"],calibration_events=self.model["calibration_n"],
                    test_events=self.results["ensemble"]["n"],scores=metrics,weights=self.model["weights"],
                    platt=self.model["platt"],calibration={k*2:[n,p/n,w/n] for k,(n,p,w) in sorted(self.bins.items())})

def build(path):
    partitions=defaultdict(Fit)
    skipped=Counter()
    digest=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    with zipfile.ZipFile(path) as z:
        for i,(day,ident) in enumerate(games(z)):
            if i%1000==0:print(i,day,flush=True)
            try:
                raw=json.loads(z.read(ident+".json"))
                rows=parse(raw,ident)
                if rows[0]["date"]!=day:raise ValueError("date mismatch")
                if not eligible(rows):raise ValueError("incomplete")
            except (KeyError,TypeError,ValueError,IndexError) as e:
                skipped[str(e)]+=1
                continue
            key=rows[0]["format"]+"/"+rows[0]["gender"]
            partition=partitions[key]
            if day<"2023-01-01":partition.train(rows)
            elif day<"2024-01-01":partition.validation(rows)
            else:partition.test(rows)
    report=dict(source_sha256=digest,skipped=skipped,partitions={k:f.report() for k,f in partitions.items()})
    models={k:f.model for k,f in partitions.items() if f.report()}
    Path("engine_validation.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    Path("engine_models.json.gz").write_bytes(gzip.compress(json.dumps(models,separators=(",",":"),allow_nan=False).encode(),mtime=0))

if __name__=="__main__":build(sys.argv[1] if len(sys.argv)>1 else "all_json.zip")
