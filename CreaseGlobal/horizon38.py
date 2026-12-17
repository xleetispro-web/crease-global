"""Paired, prefix-only temporal challenges for the settled windows. Research only.

The source ledger includes actual identities for diagnostics. We deliberately
ignore those columns. Predicted identities and frozen forecasts come from the
causal v37 prefix feature receipt. Retrospective match days are not UTC clocks.
"""
import math, time, json, collections as co, datetime as dt
import archive29 as ar, memory37 as m, diagnose37 as ledger, learn37 as learn
import research34 as research, study32
from memory37 import check
REV='checkpoint-38.1'
LAST='2026-10-31'
CUTS=('2026-06-01','2026-08-01','2026-09-01')
# All corrections are incremental to the earlier format/gender-specific estimate.
# B uses previous 24 appearances, C adds the five-game shift, D adds two-year
# head-to-head residuals, E the last ten venue games, five the earlier five
# independent wicket votes and F the numerical Sixth Sense vote and dissent.
ARMS={'B':6,'C':8,'D':10,'E':12,'five':17,'F':19}
PROB=('chase','ball','match')

def init(c,temp=False):
    c.execute('create '+('temp 'if temp else '')+'''table if not exists horizon38(
        id primary key,rev,started,frozen,finished,model,hash,summary,receipts,sha)''')

def candidates(c):
    return list(c.execute("""select b.game,b.version,b.day,b.end,b.g,q.sha,q.n from check37 q
        join books b on b.version=q.version and b.game=q.game join current37 a on a.id=+b.id
        where q.model=? and b.provider='Cricsheet' and b.day>='2026-01-01' and b.end<=?
        order by b.day,b.game""",(ledger.MODEL,LAST)))

def plan(c,books):
    # Recompute expected prefix signatures so superseded match versions, priors
    # or evidence cannot be silently paired with a later checkpoint.
    links={}
    for g in sorted({b[4] for b in books}):
        rec=c.execute("select model,hash from runs where g=? and phase='complete' order by updated desc limit 1",(g,)).fetchone()
        if not rec:continue
        check(ar.digest(rec[0])==rec[1],'Reference digest')
        base=ar.unpack(rec[0])['base']
        for key,day,end,i,sig,n in learn.plan(c,g,base,False):
            links[key]=sig
    return [(*b,links.get(b[0])) for b in books]

def pair(c,a,z,g,day,cache):
    if not a or not z:return 0.,0.,0
    # Compute on demand for the *known* pair only. Never infer an incoming
    # bowler from the ball being predicted, even when an ID is in the ledger.
    date=dt.date.fromisoformat(day)
    try:floor=date.replace(year=date.year-2).isoformat()
    except ValueError:floor=date.replace(year=date.year-2,day=28).isoformat()
    n=r=w=0
    for obj in c.execute("""select b.version,b.hash,b.body from people p
      cross join people q on q.id=p.id cross join books b on b.id=p.id
      cross join current37 a on a.id=+b.id where p.pid=? and q.pid=? and b.g=?
      and b.provider='Cricsheet' and b.end>=? and b.end<? order by b.end,b.game""",(a,z,g,floor,day)):
        key=obj['version']
        if key not in cache:
            table=co.defaultdict(lambda:[0,0,0])
            for inn in m.decoded(obj):
                for row in inn[4]:
                    cell=table[row[0],row[2]]
                    cell[0]+=1;cell[1]+=row[4];cell[2]+=row[8] in m.CREDIT and row[9]==row[0]
            if len(cache)>=96:cache.pop(next(iter(cache)))
            cache[key]=table
        x,y,t=cache[key].get((a,z),(0,0,0))
        n+=x;r+=y;w+=t
    return (r-n)/(n+30),20*(w-.04*n)/(n+30),n

def feature(c,rec,g,day,cache):
    if rec is None:return (0.,)*19,0
    _,_,_,a,z,x,q,_=rec
    check(len(q)==6 and all(0<v<1 for v in q))
    r,w,n=pair(c,a,z,g,day,cache)
    # Scale to comparable ranges before regularization. No fixed vote weights.
    v=[20*(p-.04) for p in q]
    cols=[*x[5:8],*x[9:12],x[8],x[12],r,w,*x[13:15],*v,v[-1]-sum(v[:5])/5]
    return tuple(max(-4.,min(4.,t)) for t in cols),n

def label(k,p,y,teams):
    if k=='ball':
        order=learn.f.BINS
    elif k=='match':
        order=(*teams,'tie')
    elif k=='chase':
        check(y in (0,1) and 0<=p<=1)
        return (1-p,p),int(y)
    else:
        check(isinstance(p,(int,float)) and math.isfinite(p) and p>=0 and y>=0)
        return p,y
    check(len(order)==len(p) and set(p)==set(order) and y in p)
    check(math.isclose(sum(p.values()),1.,abs_tol=1e-7) and min(p.values())>=0)
    return tuple(p[key] for key in order),order.index(y)

def load(c,books):
    pools=co.defaultdict(lambda:[[],[],[],[]]);support=co.Counter();cache={};links={}
    for key,ver,day,end,g,digest,n,sig in books:
        part=sum(day>=t for t in CUTS)
        if part<3 and end>=CUTS[part]:continue
        body=c.execute('select body from check37 where game=? and version=? and model=?',(key,ver,ledger.MODEL)).fetchone()[0]
        check(ar.digest(body)==digest,'Checkpoint integrity')
        feat=c.execute('select sha,body from matrix where sig=? and version=?',(sig,ver)).fetchone()
        check(feat and ar.digest(feat[1])==feat[0],'Prefix integrity')
        links[key]=[ver,digest,sig,feat[0],part]
        rows=ar.unpack(body)
        check(len(rows)==n)
        need={(i,j)for i,j,*_ in rows}
        xmap={(z[0],z[1]):z for z in ar.unpack(feat[1]) if (z[0],z[1]) in need}
        inn=m.decoded(c.execute('select hash,body from books where version=?',(ver,)).fetchone())
        teams=[a[0]for a in inn];unit=learn.f.config(g.split('/')[0])[1]
        check(len(teams)==2 and teams[0]!=teams[1])
        snap={}
        for i,j,ph,_,_,k,p,y,_ in rows:
            pos=(i,j)
            if pos not in snap:
                x,count=feature(c,xmap.get(pos),g,day,cache)
                pref=inn[i-1][4][:j-1]
                legal=sum(r[3] for r in pref);score=sum(r[5] for r in pref)
                left=unit-legal%unit
                snap[pos]=(x,score,inn[i-1][2]-legal>=left+unit)
                support['positions']+=1;support['with_features']+=pos in xmap
                support['two_year_pair']+=bool(count)
                if part==3:support['test_pair']+=bool(count)
            x,score,full=snap[pos]
            old,target=label(k,p,y,teams)
            if k=='match':
                winner=2 if inn[0][1]==inn[1][1]else int(inn[1][1]>inn[0][1])
                check(target==winner,'Winner mismatch')
            if k=='chase':check(target==int(inn[1][1]>inn[0][1]),'Chase mismatch')
            low=score if k=='innings'else 0
            high=inn[0][1]+7-(0 if k=='innings'else score) if i==2 else math.inf
            pools[k][part].append((x,old,target,day,key,i,j,low,high,full))
    return pools,dict(support),links

def fit(rows,width=19,arms=ARMS):
    # Ridge on residuals of the fixed forecast. The probability version fits
    # a regularized per-class logit step with a shared score curvature.
    prob=isinstance(rows[0][1],tuple)
    size=len(rows[0][1]) if prob else 1
    gram=[[float(40*(i==j))for j in range(width)]for i in range(width)]
    rhs=[[0.]*width for _ in range(size)]
    for x,p,y,*_ in rows:
        err=[float(y==i)-v for i,v in enumerate(p)] if prob else [y-p]
        weight=max(p)*(1-max(p)) if prob else 1.
        for i,v in enumerate(x):
            if not v:continue
            r=gram[i];u=weight*v
            for j in range(i+1):r[j]+=u*x[j]
            for t,e in zip(rhs,err):t[i]+=v*e
    for i in range(width):
        for j in range(i):gram[j][i]=gram[i][j]
    result={}
    for name,k in arms.items():
        result[name]=[research.solve([r[:k]for r in gram[:k]],b[:k]) for b in rhs]
    return result

def infer(row,beta,gain):
    x,p,y,_,_,_,_,lo,hi,_=row
    if not gain:return p
    part=x[:len(beta[0])]
    if not isinstance(p,tuple):return min(hi,max(lo,p+gain*math.sumprod(part,beta[0])))
    tmp=[v*math.exp(min(5,max(-5,gain*math.sumprod(part,r)))) for v,r in zip(p,beta,strict=True)]
    s=sum(tmp)
    return tuple(v/s for v in tmp)

def error(p,y,k):
    if k in PROB:return (1-2*p[y]+math.sumprod(p,p))/(2 if k=='chase' else 1)
    return abs(y-p)

def measure(rows,k,model):
    beta,gain=model;metric=study32.Score()
    ae=se=bias=0.
    for row in rows:
        q=infer(row,beta,gain);y=row[2]
        if k in PROB:metric.add(q[1]if k=='chase'else list(q),y)
        else:ae+=abs(y-q);se+=(q-y)**2;bias+=q-y
    if k in PROB:return metric.report()
    n=len(rows)
    return dict(n=n,mae=ae/n,rmse=math.sqrt(se/n),bias=bias/n)

def candidate(k,parts,width=19,arms=ARMS):
    train,cal,val,_=parts
    raw=fit(train,width,arms)
    models={'A':([],0)}
    for name,beta in raw.items():
        def loss(gain):
            return sum(error(infer(row,beta,gain),row[2],k)for row in cal)
        # Report a fitted estimate even when validation keeps the reference.
        models[name]=(beta,min((.25,.5,1.),key=loss))
    metrics={a:measure(val,k,model)for a,model in models.items()}
    axes=('brier','loss','ece')if k in PROB else ('mae','rmse')
    safe=[a for a,v in metrics.items() if all(v[t]<=metrics['A'][t]for t in axes)]
    return dict(selected=min(safe,key=lambda a:metrics[a][axes[0]]),models=models,validation=metrics)

def compare(rows,k,model,store):
    # Cluster on calendar day to account for repeated positions per game.
    groups=co.defaultdict(lambda:[0.,0])
    for row in rows:
        x,p,y,day,game,i,j,*_=row;q=infer(row,*model)
        d=error(q,y,k)-error(p,y,k)
        groups[day][0]+=d;groups[day][1]+=1
        store.append((game,i,j,p,q,y,d))
    n=len(rows);days=len(groups);delta=sum(v[0]for v in groups.values())/n
    se=None
    if days>=10:
        se=math.sqrt(days/(days-1)*sum((err-delta*count)**2 for err,count in groups.values()))/n
    return dict(days=days,delta=delta,day_cluster_se=se)

def run(c,temp=False):
    """Only recompute on a changed version or an amended eligible ledger."""
    init(c,temp)
    books=candidates(c)
    if not books:return 'Waiting for checkpoints'
    linked=plan(c,books)
    sig=m.ident([REV,linked])
    stored=c.execute('select model,hash,receipts,sha from horizon38 where id=?',(sig,)).fetchone()
    if stored:
        check(ar.digest(stored[0])==stored[1] and ar.digest(stored[2])==stored[3],'Corrupt window model')
        return 'Unchanged'
    if any(not z[-1]for z in linked):return 'Waiting for prefix matrix'
    known={v[0]for v in c.execute('select sig from matrix')}
    if any(z[-1]not in known for z in linked):return 'Waiting for prefix matrix'
    start=time.time()
    pools,support,links=load(c,linked)
    models={}
    held={}
    for k,parts in pools.items():
        sizes=list(map(len,parts))
        if min(sizes)<200 or min(len({z[3]for z in part})for part in parts)<10:
            held[k]=sizes;continue
        models[k]=candidate(k,parts)
    if not models:return 'Insufficient support'
    blob=ar.pack(dict(links=links,models=models,revision=REV,cuts=CUTS))
    frozen=time.time()
    logs={};metrics={}
    for k,spec in models.items():
        parts=pools[k];test=parts[-1];store=[]
        arms={a:measure(test,k,model) for a,model in spec['models'].items()}
        selected=spec['selected']
        change=compare(test,k,spec['models'][selected],store)
        logs[k]=store
        metrics[k]=dict(counts=list(map(len,parts)),selected=selected,before=arms['A'],after=arms[selected],
             arms=arms,paired=change,games=len({v[4]for v in test}))
        if k=='next':
            complete=[r for r in test if r[-1]]
            if complete:metrics[k]['complete_only']={a:measure(complete,k,model)for a,model in spec['models'].items()}
    receipts=ar.pack(logs)
    check(linked==plan(c,candidates(c)),'Memory changed')
    stamp=time.time()
    result=dict(status='Historical research only',id=sig,stamp=stamp,model=ar.digest(blob),rev=REV,
        cutoff=LAST,cuts=CUTS,elapsed=stamp-start,games=len(links),support=support,
        rows=sum(len(a)for a in logs.values()),metrics=metrics,held=held,weight=0)
    with c:
        c.execute('insert or ignore into horizon38 values(?,?,?,?,?,?,?,?,?,?)',
            (sig,REV,start,frozen,stamp,blob,result['model'],json.dumps(result,allow_nan=False),receipts,ar.digest(receipts)))
    return 'Checked'

def report(c):
    if not c.execute("select 1 from sqlite_master where name='horizon38' union all select 1 from sqlite_temp_master where name='horizon38'").fetchone():return {}
    row=c.execute('select summary from horizon38 where rev=? order by finished desc limit 1',(REV,)).fetchone()
    return json.loads(row[0]) if row else {}
