"""Incremental, date-purged replay. Read-only access to the six historical reference engines."""
import math, time, collections as co, heapq, json, hashlib, datetime as dt
from contextlib import closing
import history36 as h, core, features29 as f, evolution35 as e, six29 as sx, train29 as tr, archive29 as ar
import world, make_data, research34 as r, study32 as st, engine_rules as er
CUT='2026-12-16'
REV='36.1'
class Seen:
    def __init__(self):
        self.a={};self.b={};self.j=0
    def add(self,d):
        self.j+=1
        for p,bank in ((d.get('batter_id'),self.a),(d.get('bowler_id'),self.b)):
            if not p:continue
            v=bank.setdefault(p,[0,0,0,0,0,0])
            v[0]+=int(d['legal']);v[1]+=d['runs'] if bank is self.b else d['bat']
            v[2]+=int(d['wicket']);v[3]=v[3]+1 if not d['runs'] else 0
            v[4]+=int(d.get('boundary',d.get('bat') in (4,6) and not d.get('non_boundary')));v[5]=self.j
def covariates(seen,lookup,today,s,ph,ground,comp,side,opp):
    a,other,b=s.pair
    a=a or '';b=b or ''
    n,r,_,dry,bound,_=seen.a.get(a,(0,)*6)
    z,t,w,wait,_,last=seen.b.get(b,(0,)*6)
    p=seen.a.get(other,(0,))[0]
    left=s.target-s.score if s.target else None
    remain=max(1,s.cfg[0]-s.n) if s.cfg else None
    need=min(4,left/remain) if left else 0.
    x=[1.,int(s.i>1),s.lost/10,s.n/s.cfg[0] if s.cfg else math.log1p(s.n)/7,
       int(bool(left)),need,int(bool(left and left<=6)),int(bool(left and left<=2)),int(bool(left and left<remain)),
       int(bool(left and left>3*remain)),need*s.lost/10,int(bool(remain and remain<=6)),int(remain==1),int(s.lost==9)]
    x.extend([int(n==0),int(n<6),math.log1p(n)/3,(r-1.2*n)/(n+6),dry/4,bound/(n+3)*4,
              math.log1p(p)/3,math.log1p(z)/3,(t-1.2*z)/(z+6),10*w/(z+12),wait/5,int(not b),
              int(bool(last and seen.j-last>12)),need*(n<6)])
    def rates(k,shrink):
        v=lookup(k)
        if not v:return (0.,)*5
        _,m,y,r,bd,dots,u,vw,vr=v
        d=h.decay(today-v[0])
        return (20*(y-.045*m)/(m+shrink),(r-1.2*m)/(m+shrink),3*(dots-.4*m)/(m+shrink),
                20*(vw-.045*u)*d/(u*d+shrink),(vr-1.2*u)*d/(u*d+shrink))
    at=rates('a'+a,90);bo=rates('b'+b,90)
    x.extend(at[:3]+bo[:3])
    x.extend([at[3]-at[0],at[4]-at[1],bo[3]-bo[0],bo[4]-bo[1],at[3]*need,bo[3]*need])
    x.extend(rates('v'+a+'/'+ph,60)[:2]+rates('u'+b+'/'+ph,60)[:2])
    x.extend(rates('p'+a+'/'+b,24)[:3])
    suffix='/'+str(s.i)+'/'+ph
    venue=rates('g'+ground+suffix,300)
    x.extend([*venue,venue[1]*need,venue[0]*(n<6)])
    x.extend(rates('c'+comp+suffix,450)[:3]+rates('t'+side+suffix,300)[:2]+rates('d'+opp+suffix,300)[:2])
    return [round(min(4.,max(-4.,v)),5) for v in x]
BLOCKS={'pressure':(4,14),'player state':(14,28),'career':(28,34),'adaptive form':(34,40),
        'role by phase':(40,44),'matchup':(44,47),'ground':(47,54),'competition & team':(54,61)}
def split(day,end,g):
    if day>CUT:return 'future'
    if end>CUT:return 'purge'
    # First-class has no July fixtures. Use May as its fit boundary.
    for a,b,key in [('2025-12-31','2026-05-31' if g=='First-class/male' else '2026-06-30','fit'),
                    ('2026-05-31' if g=='First-class/male' else '2026-06-30','2026-07-31','cal'),
                    ('2026-07-31','2026-08-31','tune'),('2026-08-31','2026-09-30','weights'),
                    ('2026-09-30','2026-10-31','select'),('2026-10-31',CUT,'test')]:
        if day>a and end<=b:return key
    return 'purge'
def setup(c):
    c.executescript("""
    create table if not exists profiles(g,k,v,primary key(g,k)) without rowid;
    create table if not exists latest(g primary key,sig,stamp,through,n,count);
    create table if not exists eval36(g,rev,data,primary key(g,rev));
    """)
def materialize(c,db,ec,src,pin,g):
    srcrows=h.source(db,g)
    sig=h.sign([h.REV,REV,g,srcrows])
    old=c.execute('select sig from latest where g=?',(g,)).fetchone()
    if old and old[0]==sig:return
    bank,chain,n=h.prior(c,src,pin,g,srcrows)
    fmt=g.split('/')[0];valid=g in e.GROUPS
    if valid:
        base=db.execute("select version from models where cohort=? and fold=? order by stamp limit 1",(g,h.CUT)).fetchone()[0]
    pending=[]
    def release(until):
        nonlocal chain
        while pending and pending[0][0]<until:
            end,k,source,patch=heapq.heappop(pending)
            h.update(bank,patch,h.stamp(end));chain=h.sign([chain,source])
    for row in sorted((z for z in srcrows if z[2]>h.CUT),key=lambda z:(z[1],z[0])):
        k,day,end,ground,comp,sha,attempts=row
        release(day)
        obj=h.get(src,pin,row)
        if valid:
            rid=r.signature([e.REV,base,sha,k,day,end])
            schema=h.sign([REV,chain,rid,g,ground,comp])
            exists=c.execute('select sha,body from events where game=? and schema=?',(k,schema)).fetchone()
            if not exists or ar.digest(exists[1])!=exists[0]:
                old=ec.execute('select sha,body from samples where id=?',(rid,)).fetchone()
                if not old or ar.digest(old[1])!=old[0]:raise ValueError('Waiting for replay cache')
                gg,cc,data=ar.unpack(old[1])
                if (gg,cc)!=(ground,comp):raise ValueError('Site')
                parts=list(f.events(obj));out=[];today=h.stamp(day)
                for s,_,b,j,_ in tr.steps(dict(cohort=g,ground=ground,competition=comp),obj['info'],parts):
                    if j==1:
                        seen=Seen();side=parts[s.i-1][0][0];opp=next(a for a in obj['info']['teams']if a!=side)
                    if len(out)<len(data) and data[len(out)][:2]==[s.i,j]:
                        _,_,ph,a,z,_,q,y,u,v,w=data[len(out)]
                        if (a,z,u,v,w,ph,y)!=(s.pair[0],s.pair[2],s.n,s.score,s.lost,s.features()[1],b['wicket']):raise ValueError('Alignment')
                        x=covariates(seen,bank.get,today,s,ph,ground,comp,side,opp)
                        out.append([str(s.i)+'/'+ph,x,q,y])
                    seen.add(b)
                if len(out)!=len(data):raise ValueError('Missing rows')
                raw=ar.pack([rid,out])
                with c:c.execute('insert or replace into events values(?,?,?,?,?,?,?,?,?)',(k,schema,day,end,g,time.time(),len(out),ar.digest(raw),raw))
            if day>CUT:
                import weather36
                weather36.setup(c)
                if c.execute("select 1 from weather where venue=? and day=? and status='OK'",(ground,day)).fetchone():
                    weather36.link(c,g,k,day,ground,schema,load(c,(k,day,schema))[1])
        heapq.heappush(pending,(end,k,row,h.aggregate(row,obj,fmt)));n+=attempts
    release('9999-12-31')
    with c:
        c.execute('delete from profiles where g=?',(g,))
        c.executemany('insert into profiles values(?,?,?)',((g,k,json.dumps(v,separators=(',',':')))for k,v in bank.items()))
        c.execute('insert or replace into latest values(?,?,?,?,?,?)',(g,sig,time.time(),srcrows[-1][2],n,len(bank)))
def prepare():
    with closing(h.connect())as c,closing(ar.connect(core.DATA,True))as db,closing(e.storage(True))as ec,world.database()as src,make_data.database()as pin:
        setup(c)
        for g, in db.execute('select distinct cohort from shards order by cohort'):
            materialize(c,db,ec,src,pin,g)
            print(g,c.execute('select n,count from latest where g=?',(g,)).fetchone(),flush=True)

def index(c,db,g):
    rows=h.source(db,g);chain=h.source_id(g,rows)
    prior=iter(z for z in rows if z[2]>h.CUT);nextrow=next(prior,None)
    base=db.execute("select version from models where cohort=? and fold=? order by stamp limit 1",(g,h.CUT)).fetchone()[0]
    chunks=co.defaultdict(list)
    for row in sorted((z for z in rows if z[1]>h.CUT),key=lambda z:(z[1],z[0])):
        k,day,end,ground,comp,sha,_=row
        while nextrow and nextrow[2]<day:
            chain=h.sign([chain,nextrow]);nextrow=next(prior,None)
        rid=r.signature([e.REV,base,sha,k,day,end])
        schema=h.sign([REV,chain,rid,g,ground,comp])
        chunks[split(day,end,g)].append([k,day,schema])
    return base,chunks
def load(c,meta):
    game,day,schema=meta
    row=c.execute('select sha,body from events where game=? and day=? and schema=?',(game,day,schema)).fetchone()
    if not row or ar.digest(row[1])!=row[0]:raise ValueError('Replay digest')
    return ar.unpack(row[1])
def examples(c,subset):
    for meta in subset:yield from load(c,meta)[1]
def gram(rows):
    d=61;M=[[0.]*d for _ in range(d)];Y=[[0.]*d for i in range(6)];n=0
    for _,x,q,y in rows:
        if len(x)!=d:raise ValueError('Features')
        avg=sum(q)/6;w=avg*(1-avg);n+=1
        for j,a in enumerate(x):
            if not a:continue
            v=a*w;t=M[j]
            for i in range(j+1):t[i]+=x[i]*v
            for k,z in enumerate(q):Y[k][j]+=a*(y-z)
    if n<2000:raise ValueError('Need fit rows')
    for i in range(d):
        for j in range(i):M[j][i]=M[i][j]
    return M,Y,n
def coeff(M,Y,penalty,drop=()):
    keep=[j for j in range(len(M))if j not in drop]
    gram=[[M[i][j]+(penalty if i==j else 0) for j in keep]for i in keep]
    b=[]
    for y in Y:
        vals=dict(zip(keep,r.solve(gram,[y[j]for j in keep])))
        b.append([vals.get(j,0.) for j in range(len(y))])
    return b
def tune(c,parts,stat):
    M,Y,n=stat
    penalties=[16,120]
    fit=[dict(beta=coeff(M,Y,v)) for v in penalties]
    for t in fit:e.calibrate(t,examples(c,parts['cal']))
    vstats=[[st.Score() for j in range(5)]for i in range(6)]
    for _,x,q,y in examples(c,parts['tune']):
        preds=[q]+[a for z in fit for a in e.variants(z,x,q)[1:]]
        for i,row in enumerate(vstats):
            for col,a in zip(row,preds):col.add(a[i],y)
    if vstats[0][0].n<400:raise ValueError('Tuning sample')
    choices=[e.winner(row) for row in vstats]
    weights=[max(0,(i-1)//2) for i in choices]
    t=dict(fit=n,calibration=fit[0]['calibration'],tuning=vstats[0][0].n,penalty=[penalties[j] for j in weights],
           beta=[fit[j]['beta'][i]for i,j in enumerate(weights)],cal=[fit[j]['cal'][i]for i,j in enumerate(weights)],
           choice=[(1 if i%2 else 2)if i else 0 for i in choices])
    groups=co.defaultdict(list)
    for k,x,q,y in examples(c,parts['weights']):
        p=e.adjust(t,x,q)
        for key in (k,'all'):groups[key].append((p,y))
    def blend(cases):
        cols=list(zip(*(p for p,y in cases)));targets=[y for p,y in cases]
        return tr.mixture([[math.sumprod(a,b)for b in cols]for a in cols],[math.sumprod(z,targets)for z in cols])
    t.update(weights={k:blend(rows)for k,rows in groups.items()if len(rows)>=800 and sum(y for _,y in rows)>=25},weight_rows=len(groups['all']))
    if 'all' not in t['weights']:raise ValueError('Weights')
    e.select(t,examples(c,parts['select']))
    # Refit the missing block at the same penalty. Hold choice, calibration transform and mixture fixed.
    t['ablate']={}
    for k,(a,b) in BLOCKS.items():
        dropped=set(range(a,b))
        if k=='pressure':dropped.update((27,38,39,52))
        if k=='player state':dropped.add(53)
        alt=[coeff(M,Y,p,dropped) for p in penalties]
        t['ablate'][k]=[alt[j][i]for i,j in enumerate(weights)]
    return t
def signature(base,parts):
    return h.sign([REV,base,[parts[k]for k in ('fit','cal','tune','weights','select')]])
def freeze(c,db,g):
    base,parts=index(c,db,g)
    sig=signature(base,parts)
    old=c.execute("select id,model from models where signature=? and g=?",(sig,g)).fetchone()
    if old and ar.digest(old[1])==old[0]:return old[0]
    t=tune(c,parts,gram(examples(c,parts['fit'])))
    t.update(schema=REV,base=base,group=g,signature=sig,cut=CUT)
    raw=ar.pack(t);ver=ar.digest(raw)
    with c:
        c.execute('insert into models values(?,?,?,?,?,?,?)',(ver,g,sig,time.time(),CUT,raw,None))
        c.execute('insert or replace into shadow values(?,?,(select id from shadow where g=?))',(g,ver,g))
    return ver
def freeze_all():
    with closing(h.connect())as c,closing(ar.connect(core.DATA,True))as db:
        for g in e.GROUPS:print(g,freeze(c,db,g),flush=True)


def artifact(c,g):
    row=c.execute('select id,stamp,model from models join shadow using(g,id) where g=?',(g,)).fetchone()
    if not row or ar.digest(row[2])!=row[0]:raise ValueError('Artifact')
    ver,when,blob=row
    t=ar.unpack(blob)
    if (t['group'],t['schema'],t['cut'])!=(g,REV,CUT):raise ValueError('Protocol')
    return ver,when,t
class Comparison:
    def __init__(self):
        self.s=[[st.Score() for _ in range(4)]for _ in range(7)]
        self.a={k:st.Score()for k in BLOCKS};self.delta=[co.defaultdict(lambda:[0.,0])for _ in self.s]
        self.ng=0;self.w=0
    def add(self,day,q,prev,raw,nov,y,drop):
        self.w+=y
        for rows,table,values in zip(self.s,self.delta,zip(q,prev,raw,nov,strict=True),strict=True):
            for s,p in zip(rows,values):s.add(p,y)
            d=table[day];d[0]+=(values[3]-y)**2-(values[0]-y)**2;d[1]+=1
        for k,p in drop.items():self.a[k].add(p,y)
    def report(self):
        return dict(scores=[[v.report() for v in row] for row in self.s],interval=[tr.cluster(list(z.values()))for z in self.delta],
                    removed={k:v.report() for k,v in self.a.items()},games=self.ng,days=len(self.delta[0]),events=self.w)
def evaluate(c,db,ec,g,buckets):
    ver,when,t=artifact(c,g);base,parts=index(c,db,g)
    if t['signature']!=signature(base,parts):raise ValueError('Revision')
    old,blob=ec.execute('select id,model from candidates join selected using(id,g) where g=?',(g,)).fetchone()
    if old!=ar.digest(blob):raise ValueError('Prior')
    prev=ar.unpack(blob);m=sx.cached(core.DATA,base)[0]
    if prev['base']!=base or prev['cut']>CUT or m['through']>h.CUT:raise ValueError('Different sample')
    local=Comparison();tallies=co.Counter()
    for meta in parts['test']:
        game,day,_=meta;rid,rows=load(c,meta)
        sha,raw=ec.execute('select sha,body from samples where id=?',(rid,)).fetchone()
        if sha!=ar.digest(raw):raise ValueError('Inputs')
        prior=ar.unpack(raw)[2];logs=[]
        for b in [*buckets,local]:b.ng+=1
        for (key,x,q,y),obs in zip(rows,prior,strict=True):
            if obs[6]!=q or obs[7]!=y:raise ValueError('Changed outcome')
            p,w,new=e.infer(t,key,x,q)
            a,_,before=e.infer(prev,key,obs[5],q)
            raw=r.predicted(x,q,t['beta']);oldblend=math.sumprod(q,m['weights'])
            ref=q+[oldblend];last=a+[before];un=raw+[math.sumprod(raw,m['weights'])];nov=p+[new]
            ab={k:e.infer(dict(t,beta=beta),key,x,q)[2] for k,beta in t['ablate'].items()}
            logs.append([obs[0],obs[1],y,ref,last,un,nov,list(ab.values())])
            for key2,(i,j) in BLOCKS.items():tallies[key2]+=int(any(x[i:j]))
            for b in [*buckets,local]:b.add(day,ref,last,un,nov,y,ab)
        buf=ar.pack(logs)
        with c:c.execute('insert or replace into ledger values(?,?,?,?,?)',(ver,game,len(rows),ar.digest(buf),buf))
    report=dict(local.report(),group=g,id=ver,prior=old,freeze=when,coverage=tallies,**{k:t[k] for k in
             ['fit','calibration','tuning','weight_rows','selection','penalty','choice','weights','regimes','cal']})
    with c:c.execute('update models set report=? where id=?',(json.dumps(report,allow_nan=False),ver))
    return report
def test_all():
    with closing(h.connect())as c,closing(ar.connect(core.DATA,True))as db,closing(e.storage(True))as ec:
        groups=[];fixed=Comparison();total=Comparison()
        for g in e.GROUPS:artifact(c,g)
        for g in e.GROUPS:
            report=evaluate(c,db,ec,g,[fixed,total]if g in r.GROUPS else [total]);groups.append(report)
            print(g,report['scores'][-1][0]['n'],flush=True)
        out=dict(fixed=fixed.report(),total=total.report(),groups=groups)
        if out['fixed']['scores'][-1][0]['n']!=87499:raise ValueError('Reference positions')
        with c:c.execute("insert or replace into eval36 values('combined',?,?)",(REV,json.dumps(out,allow_nan=False)))
        return out

def shadow(group,m,balls,s,site,obs,state,now):
    if group not in e.GROUPS or not state or not (core.DATA/'deep36.db').is_file():return
    day=m['date']
    if day<=CUT:return
    with closing(ar.connect(core.DATA,True))as db:
        if ar.read(db,'blocked') or ar.read(db,'protocol')!=f.REV or not (ar.read(db,'progress')or{}).get('complete'):return
    with closing(h.connect(True))as c:
        c.execute('begin')
        ver,trained,t=artifact(c,group)
        row=c.execute('select through,stamp from latest where g=?',(group,)).fetchone()
        if not row or row[0]>=day or max(trained,row[1])>now:return
        if c.execute("select 1 from jobs where g=? and state<>'Ready'",(group,)).fetchone():return
        if c.execute("select 1 from seal where rev=? and decision='Revision hold'",(REV,)).fetchone():return
        base=sx.cached(core.DATA,t['base'])[0]
        if base['group']!=group or base['through']>h.CUT or obs[1] not in base['dist']:return
        history=Seen()
        for b in balls:history.add(b)
        def lookup(k):
            item=c.execute('select v from profiles where g=? and k=?',(group,k)).fetchone()
            if item:
                v=json.loads(item[0])
                if v[0]>=h.stamp(day):raise ValueError('Late profile')
                return v
        side=m.get('team') or '-'
        others=set(m.get('teams')or [])-{side}
        opp=next(iter(others))if len(others)==1 else m.get('opponent')or '-'
        x=covariates(history,lookup,h.stamp(day),s,obs[1],m.get('venue')or '-',m.get('competition')or '-',side,opp)
    q=sx.adjust(sx.raw(base,obs,s,site)[0],base['coeff'])
    key=str(s.i)+'/'+obs[1];p,w,blend=e.infer(t,key,x,q)
    raw=r.predicted(x,q,t['beta'])
    common=dict(version=ver,trained=max(trained,row[1]),cut=max(CUT,row[0]),day=day,built=time.time(),weight=0,state=state)
    return dict(common,p=p,weights=w,blend=blend,features=x,control=q,source=t['base'],
        raw=dict(common,p=raw,weights=base['weights'],blend=math.sumprod(raw,base['weights'])))
def init_forward(c):
    import weather36
    weather36.setup(c)
    c.executescript("""
    create table if not exists forward(game primary key,g,day,schema,id,sha,body,n,at);
    create table if not exists seal(rev primary key,stamp,versions,decision);
    """)
    versions={g:artifact(c,g)[0] for g in e.GROUPS}
    blob=json.dumps(versions,sort_keys=True)
    with c:c.execute("insert or ignore into seal values(?,?,?,'Collecting')",(REV,time.time(),blob))
    when,expected=c.execute('select stamp,versions from seal where rev=?',(REV,)).fetchone()
    if blob!=expected:raise ValueError('Sealed challenger changed')
    return when
def reserve(c,db):
    import weather36
    when=init_forward(c);eligible={};models={}
    for g in e.GROUPS:
        ver,_,t=artifact(c,g);base,parts=index(c,db,g)
        if signature(base,parts)!=t['signature']:raise ValueError('Changed training archive')
        models[g]=ver,t
        for k,day,schema in parts['future']:
            if weather36.midnight(day)-14*3600>when:eligible[k]=(g,day,schema,ver)
    seen={}
    for key,g,day,schema,v,sha,body in c.execute("select game,g,day,schema,id,sha,body from forward"):
        if eligible.get(key)!=(g,day,schema,v) or sha!=ar.digest(body):raise ValueError('Holdout correction')
        seen[key]=day
    for k,(g,day,schema,ver) in sorted(eligible.items(),key=lambda p:(p[1][1],p[0])):
        if k in seen:continue
        if len(seen)>=75:break
        _,rows=load(c,(k,day,schema));t=models[g][1]
        m=sx.cached(core.DATA,t['base'])[0]
        log=[]
        for key,x,q,y in rows:
            p,w,new=e.infer(t,key,x,q);raw=r.predicted(x,q,t['beta'])
            log.append([y,q+[math.sumprod(q,m['weights'])],p+[new],raw+[math.sumprod(raw,m['weights'])]])
        if not log:continue
        buf=ar.pack(log)
        with c:c.execute('insert into forward values(?,?,?,?,?,?,?,?,?)',(k,g,day,schema,ver,ar.digest(buf),buf,len(log),time.time()))
        seen[k]=day
    decision='Collecting'
    if len(seen)==75:
        decision='Frozen for independent review'
        if not c.execute("select 1 from eval36 where g='forward' and rev=?",(REV,)).fetchone():
            scores=Comparison()
            for day,body in c.execute('select day,body from forward'):
                scores.ng+=1
                for y,q,p,raw in ar.unpack(body):scores.add(day,q,q,raw,p,y,{})
            with c:c.execute("insert into eval36 values('forward',?,?)",(REV,json.dumps(scores.report())))
    with c:c.execute('update seal set decision=? where rev=?',(decision,REV))
    return len(seen)
def weather_study(c,db):
    import incremental31
    days=co.defaultdict(list)
    for g in e.GROUPS:
        base,parts=index(c,db,g)
        for k,day,schema in parts['future']:
            a=c.execute('select sha,body from weather_pairs where game=? and src=?',(k,schema)).fetchone()
            if not a:continue
            if ar.digest(a[1])!=a[0]:raise ValueError('Weather pair')
            for q,y,b,x in ar.unpack(a[1])[1]:days[g].append((day,k,y,q,b,x))
    result={g:incremental31.compare(rows,True)for g,rows in days.items()}
    with c:c.execute("insert or replace into eval36 values('weather',?,?)",(REV,json.dumps(result,allow_nan=False)))
def update():
    import weather36
    if (core.DATA/'server35.flag').exists() or not (core.DATA/'deep36.db').is_file():return 'No local training'
    with closing(h.connect())as c,closing(ar.connect(core.DATA,True))as db,closing(e.storage(True))as ec,world.database()as src,make_data.database()as pin:
        setup(c);init_forward(c)
        if ar.read(db,'blocked') or not (ar.read(db,'progress')or{}).get('complete'):return 'Archive held'
        changed=False
        for g, in db.execute('select distinct cohort from shards order by cohort'):
            rows=h.source(db,g)
            if not rows:continue
            old=c.execute('select sig from latest where g=?',(g,)).fetchone()
            if old and old[0]==h.sign([h.REV,REV,g,rows]):continue
            with c:c.execute("insert or replace into jobs values(?,?,'Checking')",(g,time.time()))
            try:
                if g in e.GROUPS:
                    base,parts=index(c,db,g)
                    if signature(base,parts)!=artifact(c,g)[2]['signature']:raise ValueError('Revised fit')
                materialize(c,db,ec,src,pin,g)
                changed=True
                with c:c.execute("insert or replace into jobs values(?,?,'Ready')",(g,time.time()))
            except Exception as exc:
                with c:c.execute('insert or replace into jobs values(?,?,?)',(g,time.time(),'Hold '+type(exc).__name__))
        try:n=reserve(c,db)
        except ValueError:
            with c:c.execute("update seal set decision='Revision hold' where rev=?",(REV,))
            raise
        if n:
            import windows36
            try:windows36.forward(c,db)
            except Exception as exc:
                with c:c.execute('insert or replace into jobs values(?,?,?)',('checkpoints',time.time(),'Hold '+type(exc).__name__))
            else:
                with c:c.execute("delete from jobs where g='checkpoints'")
        if changed and n>=75:weather_study(c,db)
        return 'Reserved '+str(n)
def tick():
    import worker,manager35,weather36
    if worker.offline() or (core.DATA/'server35.flag').exists()or not (core.DATA/'deep36.db').is_file():return {}
    with core.db() as c:
        if c.execute('select paused from live_controls').fetchone()[0]:return {}
    with manager35.guard():
        state=update()
        with closing(h.connect())as c,closing(ar.connect(core.DATA,True))as db:
            try:weather=weather36.collect(c,db)
            except Exception as exc:weather='Held '+type(exc).__name__
    return dict(state=state,weather=weather)
def report():
    if not (core.DATA/'deep36.db').is_file():return {}
    with closing(h.connect(True))as c:
        groups=c.execute('select g,through,n,count from latest order by g').fetchall()
        data={g:json.loads(b)for g,b in c.execute("select g,data from eval36 where g in ('combined','windows','forward','weather','nextwindows')")}
        return dict(groups=groups,profiles=sum(k[3]for k in groups),n=sum(k[2]for k in groups),models=c.execute('select count(*) from shadow').fetchone()[0],
            jobs=c.execute('select * from jobs').fetchall(),forward=c.execute('select count(*),coalesce(sum(n),0)from forward').fetchone(),
            seal=c.execute('select stamp,decision from seal where rev=?',(REV,)).fetchone(),
            weather=c.execute('select status,count(*)from weather group by status').fetchall(),
            weight=0,**data)
