"""Streaming sufficient statistics and multi-response ridge fitting, through 2022."""
import gzip,json,operator,sys
from collections import defaultdict
from pathlib import Path
import horizons as h

def records(path,start,end):
    with path.open(encoding="utf8") as f:
        for line in f:
            m,balls=json.loads(line)
            if m["date"]>=end:break
            if m["date"]>=start:yield m,balls

def examples(m,balls):
    """Outcomes live in a separate array. No label or next participant enters State."""
    s=h.State(m)
    total=0
    at=[0]
    for r,legal,_,_ in balls:
        total+=r
        if legal:at.append(total)
    at.extend([total]*(s.limit+1-len(at)))
    win=int(bool(s.target and total>=s.target))
    for b in balls:
        if s.target and s.target-s.score<=3:break
        span=s.spans()
        n=s.n
        after=n+span[1]
        labels=[h.INDEX.get(b[0],6),at[after]-s.score,
                at[after+s.unit]-at[after] if span[2] else 0,
                at[n+span[3]]-s.score if span[3] else 0,
                at[n+span[4]]-s.score if span[4] else 0,
                at[n+span[5]]-s.score if span[5] else 0,total-s.score,win]
        yield s,span,labels
        s.add(b)

def solve(matrix,rhs):
    n=len(rhs)
    a=[r.copy()+[b] for r,b in zip(matrix,rhs)]
    for i in range(n):
        a[i][i]+=1 if i==0 else 40
        # Positive-definite regularized normal equations.
    for i in range(n):
        a[i]=[v/a[i][i] for v in a[i]]
        for j in range(n):
            if j!=i:
                scale=a[j][i]
                a[j]=[u-scale*v for u,v in zip(a[j],a[i])]
    return [r[-1] for r in a]

def fit(path):
    db=defaultdict(lambda:[0.]*20)
    size=h.FEATURES
    xx=defaultdict(lambda:[0.]*(size*(size+1)//2))
    xy=[[0.]*size for _ in range(h.DIM)]
    count=0
    games=0
    for m,balls in records(path,"","2023"):
        ctx=h.context(m)
        games+=1
        for s,span,y in examples(m,balls):
            count+=1
            x,phase,bayes,seq,cohort=s.features()
            parents=(seq[:-2]+seq[-1],cohort.rsplit("/",1)[0])
            _,a,b,c,d,e,f,g=span
            _,current,nxt,six,ten,twelve,final,win=y
            current/=a
            if b:nxt/=b
            if c:six/=c
            if d:ten/=d
            if e:twelve/=e
            final/=f
            for name in ("",phase,bayes,seq,cohort,*parents,*ctx):
                row=db[name]
                row[y[0]]+=1
                row[7]+=current
                row[8]+=nxt
                row[9]+=six
                row[10]+=ten
                row[11]+=twelve
                row[12]+=final
                row[13]+=win
                row[14]+=1
                row[15]+=bool(b)
                row[16]+=bool(c)
                row[17]+=bool(d)
                row[18]+=bool(e)
                row[19]+=g
            k=(5 if e else 4 if d else 3 if c else 2 if b else 1,g)
            entries=xx[k]
            i=0
            for j,v in enumerate(x):
                for t in x[:j+1]:
                    entries[i]+=v*t
                    i+=1
            xy[y[0]]=list(map(operator.add,xy[y[0]],x))
            for index,z in enumerate((current,nxt,six,ten,twelve,final,win),7):
                if z:
                    row=xy[index]
                    for j,v in enumerate(x):row[j]+=v*z
    ridge=[]
    for i in range(h.DIM):
        mat=[[0.]*size for _ in range(size)]
        for (last,chase),entries in xx.items():
            if 8<=i<=11 and last<i-6 or i==13 and not chase:continue
            offset=0
            for j in range(size):
                for k in range(j+1):
                    mat[j][k]+=entries[offset]
                    mat[k][j]=mat[j][k]
                    offset+=1
        ridge.append(solve(mat,xy[i]))
    table={}
    for key,row in db.items():
        # Parent appears before its descendants except the single-token sequence
        # and coarse pressure tables, which share the phase/pooled hyper-prior.
        if not key:
            mean=[row[i]/row[h.COUNTS[i]] for i in range(h.DIM)]
        else:
            if row[14]<8:continue
            parent=table.get(key[1:3],table[""]) if key[0] in ("b","q") else table[""]
            strength=200 if key[0] in ("t","v","e") else 40
            mean=[(row[i]+strength*parent[i])/(row[h.COUNTS[i]]+strength) for i in range(h.DIM)]
        mean[:7]=h.normalize(mean[:7])
        table[key]=mean
    return dict(key=path.stem,version=h.VERSION,ridge=ridge,table=table,train_events=count,
                train_innings=games,format=m["format"],gender=m["gender"])

def run(path):
    result=fit(path)
    path.with_suffix(".fit.gz").write_bytes(gzip.compress(json.dumps(result,allow_nan=False).encode(),mtime=0))
    print(path.stem,result["train_events"],flush=True)

if __name__=="__main__":
    from concurrent.futures import ThreadPoolExecutor
    import subprocess
    root=Path(sys.argv[1])
    if root.is_file():run(root)
    else:
        def invoke(p):subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),str(p)],check=True)
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(invoke,sorted(root.glob("*.jsonl"),key=lambda f:-f.stat().st_size)))

