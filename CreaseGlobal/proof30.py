"""Offline, prefix-only re-evaluation of frozen six-engine snapshots. No provider traffic."""
import math,statistics,time,hashlib
from collections import defaultdict
from contextlib import closing
import core,world,make_data,features29 as f,archive29 as ar,train29 as tr,six29 as sx
LABELS=(*f.NAMES,'Combined','Without Sixth','Phase')
TASKS=(*f.BINS,'Dot','Boundary','Wicket','Top category','Over wicket')
def evidence(db):
    totals=[0]*6;hashes=[hashlib.sha256() for _ in totals];shards=0
    for sid,n,h,b in db.execute('select id,rows,hash,data from shards order by id'):
        if ar.digest(b)!=h:raise ValueError('Bad shard')
        grad,roles,seq,boot,ctx,six,dist,over=ar.unpack(b)
        def count(table,prefix=''):return sum(v[0] for k,v in table.items() if k.startswith(prefix))
        seen=[count(grad),sum(v[0] for k,v in roles.items() if ':' in k),count(seq)//3,count(boot),count(ctx,'v'),six['*'][0]]
        if count(seq)!=3*n or seen[1]>n or any(v!=n for j,v in enumerate(seen) if j!=1):raise ValueError('Divergent coverage')
        for j,tab in enumerate((grad,roles,seq,boot,ctx,six)):
            hashes[j].update(ar.pack([sid,tab]));totals[j]+=seen[j]
        shards+=1
    expected=db.execute("select sum(attempts) from audited where excluded=''").fetchone()[0]
    if expected!=totals[0] or ar.read(db,'blocked'):raise ValueError('Stale inputs')
    return dict(expected=expected,counts=totals,hashes=[h.hexdigest() for h in hashes],shards=shards)
def book():
    return dict(previous=[tr.Score() for _ in LABELS],current=[tr.Score() for _ in LABELS],
        curves={k:[[0,0.,0,0.] for _ in range(20)] for k in TASKS},
        runs=[0,0,0.,0.],days=defaultdict(lambda:[0,0.,0.,0.,0.]))
def track(b,p,y):
    t=b[min(19,int(20*p))];t[0]+=1;t[1]+=p;t[2]+=y;t[3]+=(p-y)**2
def metrics(model,obs,s,ctx):
    raw,base=sx.raw(model,obs,s,ctx)
    q=sx.adjust(raw,model['coeff'])
    return (*q,math.sumprod(q,model['weights']),math.sumprod(q,model['ablated'][5]),base)
def update(o,day,prev,cur,q,b,over):
    y=int(b['wicket']);k=f.RUN.get(b['runs'],6);top=max(range(7),key=q.__getitem__)
    if not math.isclose(sum(q[:7]),1) or min(q[:9])<0 or max(q[:9])>1:raise ValueError('Not a distribution')
    for m,v in zip(o['current'],cur,strict=True):m.add(v,y)
    if prev:
        for m,v in zip(o['previous'],prev,strict=True):m.add(v,y)
    d=o['days'][day];d[0]+=1
    d[1]+=(cur[6]-y)**2-(cur[7]-y)**2
    d[2]+=math.log((cur[7] if y else 1-cur[7])/(cur[6] if y else 1-cur[6]))
    if prev:
        d[3]+=(cur[6]-y)**2-(prev[6]-y)**2
        d[4]+=math.log((prev[6] if y else 1-prev[6])/(cur[6] if y else 1-cur[6]))
    r=o['runs'];r[0]+=1;r[1]+=top==k
    r[2]+=1-2*q[k]+math.sumprod(q[:7],q[:7]);r[3]-=math.log(max(q[k],1e-12))
    c=o['curves']
    for j,name in enumerate(f.BINS):track(c[name],q[j],int(j==k))
    track(c['Dot'],q[8],int(b['runs']==0 and not y));track(c['Boundary'],q[7],int(b['boundary']))
    track(c['Wicket'],cur[6],y);track(c['Top category'],q[top],int(top==k))
    if over:track(c['Over wicket'],*over)
def finish(o):
    return dict(previous=[s.result() for s in o['previous']],current=[s.result() for s in o['current']],
        runs=o['runs'],curves=o['curves'],days=o['days'])
def calc(data):
    start=time.time()
    with closing(ar.connect(data,True)) as db,world.database() as src,make_data.database() as pin:
        path=data/'proof30'
        path.mkdir(exist_ok=True)
        manifest=evidence(db)
        (path/'audit.bin').write_bytes(ar.pack(manifest))
        print('Verified independent shard counters',manifest['counts'],flush=True)
        for group,version,b,r in db.execute("select cohort,version,data,report from models where fold='2025-12-31' order by trained"):
            card=path/(version+'.bin')
            if card.exists():continue
            if ar.digest(b)!=version:raise ValueError('Version mismatch')
            new=ar.unpack(b);report=ar.unpack(r)
            old=db.execute("select version,data from models where cohort=? and fold='2025-06-30'",(group,)).fetchone()
            if old and ar.digest(old[1])!=old[0]:raise ValueError('Reference mismatch')
            prior=ar.unpack(old[1]) if old else None
            records=book();wpl=book();begin=time.time()
            for game,info,innings in tr.stream(db,src,pin,group,'2025-12-31','2026-12-31'):
                for s,ctx,ball,pos,bounds in tr.steps(game,info,innings):
                    if s.free:continue
                    obs=s.features();_,ph,co,mom,sit=obs
                    if ph not in new['dist']:continue
                    cur=metrics(new,obs,s,ctx);prev=metrics(prior,obs,s,ctx) if prior else None
                    q=sx.run_rates(new,ph,mom,sit)[1];over=None
                    stop=s.n+s.unit-s.n%s.unit
                    if s.cfg and stop<s.cfg[0] and (rates:=sx.over_rates(new,ph,mom)):
                        over=rates[1][1],f.tail(bounds,stop,s.unit)[1]
                    update(records,game['day'],prev,cur,q,ball,over)
                    if game['competition']==f.WPL:update(wpl,game['day'],prev,cur,q,ball,over)
            result=finish(records)
            if report['test']!=result['runs'][0]:raise ValueError('Outcome mismatch')
            for j,name in enumerate(LABELS[:7]):
                if abs(result['current'][j]['brier']-report['scores'][name]['brier'])>1e-10:raise ValueError('Unequal replay')
            result.update(group=group,version=version,prior=old[0] if old else None,fit=report['support'],
                          cal=report['cal'],wpl=finish(wpl) if wpl['runs'][0] else None,seconds=time.time()-begin)
            tmp=card.with_suffix('.partial');tmp.write_bytes(ar.pack(result));tmp.replace(card)
            print(group,report['test'],round(time.time()-start,1),flush=True)
def curve(bins):
    rows=[list(map(sum,zip(*r))) for r in zip(*bins)]
    n=sum(x[0] for x in rows)
    if n==0:return {}
    return dict(n=n,estimated=sum(x[1] for x in rows)/n,observed=sum(x[2] for x in rows)/n,
                ece=sum(abs(x[1]-x[2]) for x in rows)/n,brier=sum(x[3] for x in rows)/n,rows=rows)
def combine(items):
    matched=[i for i in items if i['previous'][0]]
    def score(records,field,j):
        stats=[i[field][j] for i in records];n=sum(x['n'] for x in stats)
        return dict(n=n,**{k:sum(x[k]*x['n'] for x in stats)/n for k in ('brier','logloss','hit','bias')}) if n else {}
    def contrast(records,k):
        d=defaultdict(lambda:[0,0.])
        for i in records:
            for day,row in i['days'].items():d[day][0]+=row[0];d[day][1]+=row[k]
        if not d:return {}
        return dict(delta=sum(v for n,v in d.values())/sum(n for n,v in d.values()),
           band=tr.cluster([(v,n) for n,v in d.values()]),days=len(d))
    n,h,b,l=map(sum,zip(*(i['runs'] for i in items)))
    return dict(n=n,hit=h/n,brier=b/n,logloss=l/n,
       curves={k:curve([i['curves'][k] for i in items]) for k in TASKS},
       models={name:dict(before=score(matched,'previous',j),after=score(matched,'current',j),all=score(items,'current',j)) for j,name in enumerate(LABELS)},
       sixth=contrast(items,1),sixth_log=contrast(items,2),change=contrast(matched,3),change_log=contrast(matched,4))
