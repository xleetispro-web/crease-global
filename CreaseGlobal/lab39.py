"""One new hypothesis per eligible, completed parent cohort. All candidates run at zero customer weight."""
import math,time,json,os,collections as co,datetime as dt,sqlite3
import prior39 as pr,archive29 as ar,cycle38 as cy,adjust38 as ad,timeline38 as tl,learn37 as l
import memory37 as m,train29 as train,engine_rules as er,study32 as st,research34 as research,loop29,core
from memory37 import check,event
REV='league-delta39a'
def init(c):
    c.executescript("""
      create table if not exists experiment39(id primary key,ref,g,queued,frozen,finished,sha,artifact,result,decision);
      create index if not exists latest39 on experiment39(g,finished);
      create table if not exists tests39(job,game,n,stamp,sha,body,primary key(job,game)) without rowid;
      create table if not exists windows39(id primary key,ref,stamp,sha,body,report);
      create table if not exists forward39(job primary key,stamp,state,report);
    """)
def plan(c):
    import network39 as net,league39,signals39
    init(c)
    if not c.execute("select 1 from sqlite_master where name='jobs38'").fetchone():return
    parents=c.execute("""select j.* from jobs38 j where stage='complete' and j.ref=(select r.id from runs r
        where r.g=j.g and r.phase='complete' order by updated desc limit 1) order by g""").fetchall()
    for v in parents:
        job=m.ident([REV,pr.REV,league39.REV,signals39.REV,v['id'],v['hash']])
        if c.execute("select 1 from experiment39 where id=?",(job,)).fetchone():continue
        if c.execute("""select 1 from books b join current37 a on a.id=+b.id
           left join league39 l on l.id=b.id left join signals39 s on s.id=b.id
           where b.provider='Cricsheet' and b.g=? and (l.id is null or s.id is null) limit 1""",(v['g'],)).fetchone():continue
        with c:
            c.execute("insert into experiment39(id,ref,g,queued)values(?,?,?,?)",(job,v['id'],v['g'],time.time()))
            net.add(c,'research',job)
            event(c,'candidate39',job,parent=v['hash'],group=v['g'],pid=os.getpid())
    if c.execute("select 1 from queue39 where lane in ('signals','league') and state in ('Running','Ready','Retry')").fetchone():return
    if c.execute("select 1 from sqlite_master where name='horizon38'").fetchone():
        h=c.execute("select id,hash from horizon38 order by finished desc limit 1").fetchone()
        if h and len(parents) and all(c.execute("select finished from experiment39 where ref=? and finished is not null",(p['id'],)).fetchone()for p in parents):
            k='windows/'+m.ident([REV,*h])
            net.add(c,'research',k)
def raw(t,parent,rec,row,v):
    _,_,ph,a,z,x,q,y=row
    if t['targets']:
        fields=dict(l.features_for(row,rec))
        x=x+[int(fields.get(k)==b)for (k,b),_,_ in t['targets']]
    logits=[er.logit(p)+math.sumprod(x,w)for p,w in zip(q,t['beta'],strict=True)]
    return logits,[z+math.sumprod(v,w) for z,w in zip(logits,parent['weights'][-1],strict=True)]
def reference(t,parent,ph,q,pair):
    logits,full=pair
    fixed=ad.control(t,q,logits)
    vals=[er.sigmoid(a+b*p)for (a,b),p in zip(parent['cal'][-1],full)]
    return ad.final(fixed,vals,ph,parent)
def stream(c,rows,part,t,parent,snap):
    for rec in rows:
        if rec['part']!=part:continue
        frames=m.decoded(c.execute('select hash,body from books where id=?',(rec['id'],)).fetchone())
        data=cy.matrix(c,rec);view=cy.cached(c,rec)
        for row,v,x in pr.positions(frames,data,snap[rec['game']],view):
            yield rec,row,x,raw(t,parent,rec,row,v)
def fit(it):
    d=len(pr.LABELS);gram=[[float(55*(i==j)) for i in range(d)]for j in range(d)]
    rhs=[[0.]*d for _ in range(6)];counts=[0]*d;n=0
    for rec,row,x,(_,raw) in it:
        check(len(x)==d)
        n+=1;p=[er.sigmoid(z)for z in raw];avg=sum(p)/6;h=avg*(1-avg)
        outcome=row[-1]
        for k,a in enumerate(x):
            if not a:continue
            counts[k]+=1;v=a*h;g=gram[k]
            for j in range(k+1):g[j]+=x[j]*v
            for j,rate in enumerate(p):rhs[j][k]+=a*(outcome-rate)
    for i in range(d):
        for j in range(i):gram[j][i]=gram[i][j]
    return n,counts,{name:[research.solve([line[:k] for line in gram[:k]],v[:k]) for v in rhs] for name,k in pr.WIDTHS.items()}
def predict(arm,x,raw):
    w=arm['coef'];a=x[:len(w[0])]
    return [z+math.sumprod(a,b)for z,b in zip(raw,w,strict=True)]
def calibrate(it,coef):
    hist={k:[co.defaultdict(lambda:[0,0])for _ in range(6)]for k in coef}
    arms={k:dict(coef=v)for k,v in coef.items()}
    for rec,row,x,(_,raw) in it:
        for k,arm in arms.items():
            for dist,v in zip(hist[k],predict(arm,x,raw)):
                b=dist[round(v*1000)];b[0]+=1;b[1]+=row[-1]
    for k,h in hist.items():arms[k]['cal']=[train.platt(v)for v in h]
    return arms
def probability(arm,x,raw):
    return [er.sigmoid(a+b*z)for (a,b),z in zip(arm['cal'],predict(arm,x,raw))]
def mix(p,w):return p+[math.sumprod(p,w)]
def custom(p,q,mask,w):
    return mix([q[i]if enabled else p[i] for i,enabled in enumerate(mask)],w)
def weights(parent,phase):return parent['mixture'].get(phase,parent['mixture']['all'])
def validate(it,t,parent,arms):
    obj=[[st.Score()for _ in range(7)]for _ in range(2)]
    for rec,row,x,pair in it:
        ph=row[2];q=row[6];w=weights(parent,ph)
        vals=[reference(t,parent,ph,q,pair),mix(probability(arms['E'],x,pair[1]),w)]
        for series,p in zip(obj,vals):
            for s,v in zip(series,p):s.add(v,row[7])
    metrics=[[s.report()for s in u]for u in obj]
    # No holdout selection. Compare only the predefined full challenger on the validation set.
    return metrics,[all(b[k]<=a[k] for k in ('loss','brier','ece'))for a,b in zip(*metrics)][:6]
def stage(c,k,parent,t,rows,snap,stop):
    def data(part):return stream(c,rows,part,t,parent,snap)
    n,support,coef=fit(data(0));check(n==t['fit'])
    if stop():return
    arms=calibrate(data(1),coef)
    if stop():return
    val,mask=validate(data(2),t,parent,arms)
    model=dict(rev=REV,schema=pr.LABELS,levels=snap,arms=arms,validation=val,mask=mask,fit=n,active=support,
       cases=[(r['game'],r['sig'],r['part'],r['version'])for r in rows],cut=t['cut'],weight=0)
    blob=ar.pack(model)
    with c:
        c.execute("update experiment39 set frozen=?,sha=?,artifact=? where id=?",(time.time(),ar.digest(blob),blob,k))
        event(c,'freeze39',k,sha=ar.digest(blob),pid=os.getpid(),fit=n)
    return model
def evaluate(c,k,t,parent,rows,model,job):
    arms=model['arms'];scores={name:[st.Score()for i in range(7)] for name in ['base',*arms,'selected']}
    clusters=co.defaultdict(lambda:[0]+[0.]*(len(arms)+1))
    leagues=co.defaultdict(lambda:[0,0.,0.,0.,0.]);logs=co.defaultdict(list);pairs=[]
    for r,row,x,ptr in stream(c,rows,3,t,parent,model['levels']):
        i,j,ph,a,z,_,q,y=row;w=weights(parent,ph)
        old=reference(t,parent,ph,q,ptr)
        votes={'base':old}
        for name,arm in arms.items():votes[name]=mix(probability(arm,x,ptr[1]),w)
        selected=custom(old,votes['E'],model['mask'],w)
        votes['selected']=selected
        for name,p in votes.items():
            for s,v in zip(scores[name],p):s.add(v,y)
        pairs.append((r['day'],r['game'],selected[-1],old[-1],parent['rate'],y))
        ds=clusters[r['day']];ds[0]+=1
        for col,p in enumerate(list(votes.values())[1:],1):ds[col]+=(p[-1]-y)**2-(old[-1]-y)**2
        ds=leagues[r['comp']];ds[0]+=1
        for col,name in enumerate(('base','selected','A','D'),1):ds[col]+=(votes[name][-1]-y)**2
        logs[r['game']].append([i,j,y,old,selected,[votes[a][-1]for a in arms],votes['E'][:6]])
    lines={a:[s.report()for s in arr] for a,arr in scores.items()}
    for current,prev in zip(lines['base'],json.loads(job['report'])['chosen'],strict=True):
        check(all(abs(current[z]-prev[z])<1e-10 for z in ('n','loss','brier','ece')),'Reference mismatch')
    gate=loop29.decision(pairs)
    decision='Hold for independent review' if gate['action']=='Promote research model' and lines['selected'][6]['ece']<=lines['base'][6]['ece'] else 'Retain champion'
    detail=dict(metrics=lines,fit=model['fit'],mask=model['mask'],active=model['active'],days=clusters,leagues=leagues,
                gate=gate,decision=decision,weight=0,parts=[sum(v['n']for v in rows if v['part']==i)for i in range(4)])
    with c:
        for game,data in logs.items():
            body=ar.pack(data)
            c.execute("insert into tests39 values(?,?,?,?,?,?)",(k,game,len(data),time.time(),ar.digest(body),body))
        c.execute("update experiment39 set finished=?,result=?,decision=? where id=?",(time.time(),json.dumps(detail,allow_nan=False),decision,k))
        event(c,'decision39',k,decision=decision,rows=len(pairs),pid=os.getpid())
    return {18:model['fit']}
def execute(c,k,stop):
    if k.startswith('windows/'):
        import ranges39
        return ranges39.run(c,k)
    v=c.execute("select * from experiment39 where id=?",(k,)).fetchone()
    if v['finished']:return {18:0}
    job=c.execute("select * from jobs38 where id=?",(v['ref'],)).fetchone()
    base=c.execute("select * from runs where id=?",(job['ref'],)).fetchone()
    check(ar.digest(base['model'])==base['hash'] and ar.digest(job['artifact'])==job['hash'])
    t=ar.unpack(base['model']);parent=ar.unpack(job['artifact'])
    rows=cy.rowset(c,base['id'])
    check(len(rows)==c.execute('select count(*)from usage37 where run=?',(base['id'],)).fetchone()[0])
    for j in range(3):check(max(r['end']for r in rows if r['part']==j)<min(r['day']for r in rows if r['part']==j+1))
    if v['frozen']:
        check(ar.digest(v['artifact'])==v['sha']);model=ar.unpack(v['artifact'])
        check(model['cases']==[[r['game'],r['sig'],r['part'],r['version']]for r in rows])
    else:model=stage(c,k,parent,t,rows,{r['game']:s for r,s in pr.snapshots(c,rows)},stop)
    if not model or stop():return
    return evaluate(c,k,t,parent,rows,model,job)
