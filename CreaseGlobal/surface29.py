"""Conditions first. Ground scoring environment is a proxy, never an observation of today's strip."""
import math,time,itertools,statistics
from collections import defaultdict
from contextlib import closing
import core,archive29 as ar,features29 as f,engine_global as eg,engine_rules as er
GROUPS=('T20/male','T20/female','ODI/male','ODI/female')
START='2019-01-01'
PHASES=('powerplay','middle','death')
def keys(ground,phase,inn):
    return ('pool','v/'+ground,'p/'+phase,'g/'+ground+'/'+phase+'/'+str(inn))
def profile(get,ground,phase,inn):
    pool,venue,standard,cell=[get(k) for k in keys(ground,phase,inn)]
    def edge(row,base,k):
        n,r,w,d=row
        return [(v-n*x)/(k+n) for v,x in zip((r,w,d),base)]
    def mean(row):return [v/max(1,row[0]) for v in row[1:]]
    delta=edge(venue,mean(pool),700)
    # Compare scoring conditions with the cohort's historical median-like central band,
    # using only completed earlier dates, never the target innings or its final score.
    tag=None if venue[0]<600 else ('lower' if delta[0]<-.06 else 'higher' if delta[0]>.06 else 'similar')
    return tag,delta+edge(cell,mean(standard),400),venue,cell,mean(pool),mean(standard)
def roles(a,b,tag):
    r=['a/'+a if a else '', 'b/'+b if b else '']
    return [k+'/'+tag if tag and k else '' for k in r]+r+['x/'+a+'/'+b if a and b else '']
def vector(env,s,phase,a,b,get,form):
    tag,delta,venue,cell,pool,standard=env
    # Prefix evidence before this attempt. No next-player identity after a wicket/over.
    n=s.n
    z=delta+[(s.score-n*pool[0])/(36+n),(s.lost-n*pool[1])/(36+n),
        (s.recent-len(s.last)*standard[0])/(12+len(s.last)),(s.dots-len(s.last)*standard[2])/(12+len(s.last))]
    counts=[];ids=roles(a,b,tag)
    for j,k in enumerate(ids):
        m,r,w,d=get(k);counts.append(m)
        z.extend(((r-m*pool[0])/(m+60),(w-m*pool[1])/(m+60),(d-m*pool[2])/(m+60)))
    for k in ids[2:4]:
        for t in (5,10,20):
            m,r,w,d=form(k,t)
            z.extend(((r-m*pool[0])/(m+60),(w-m*pool[1])/(m+60)))
    return z,counts

def score(params,q,z):
    return er.sigmoid(er.logit(q)+params[0]+math.sumprod(z[:len(params)-1],params[1:]))
def form(rows,t):
    return [sum(row[i] for row in rows[-t:]) for i in (2,3,4,5)]
from functools import lru_cache
@lru_cache(maxsize=512)
def aggregate(path,group,last,day,k):
    with closing(ar.connect(path,True)) as db:
        db.execute('pragma busy_timeout=45')
        row=db.execute('select values29 from surface29 where cohort=? and feature=?',(group,k)).fetchone()
    if not row:return [0]*4
    a=b=c=d=0
    for stamp,_,n,r,w,z in ar.unpack(row[0]):
        if stamp>=day:break
        a+=n;b+=r;c+=w;d+=z
    return [a,b,c,d]
def read(db,group,day,last=None):
    recent={};zero=[0]*4
    def entries(k):
        if k not in recent:
            r=db.execute('select values29 from surface29 where cohort=? and feature=?',(group,k)).fetchone() if k else None
            recent[k]=[x for x in ar.unpack(r[0]) if x[0]<day] if r else []
        return recent[k]
    def get(k):
        if last and (k=='pool' or k.startswith(('v/','p/','g/'))):
            return aggregate(core.DATA,group,last,day,k)
        rows=entries(k)
        return [sum(x[i] for x in rows) for i in (2,3,4,5)] if rows else zero
    return get,lambda k,t:form(entries(k),t)
def shadow(group,day,ground,s,phase,q,live,at,derived=None):
    if group not in GROUPS or not ground or day<'2026-01-01' or not 0<q<1:return {}
    with closing(ar.connect(core.DATA,True)) as db:
        db.execute('pragma busy_timeout=45');db.execute('begin')
        card=ar.read(db,'surface/'+group)
        if not card or ar.read(db,'blocked') or day<=card['through'] or live and card['trained']>at:return {}
        if card.get('held') or s.target and s.target-s.score<10:return {}
        get,recent=read(db,group,day,card['last'])
        env=profile(get,ground,phase,s.i);a,_,b=s.pair
        z,n=vector(env,s,phase,a,b,get,recent)
        if not env[2][0]:return {}
        if derived is not None:derived.extend([env[2][0],*n,*z])
        params=card['params']
        if ar.digest(__import__("zlib").decompress(ar.pack(params)))!=card['version']:return {}
        votes=[score(p,q,z) for p in params]
        return dict(version=card['version'],baseline=q,estimates=votes,tag=env[0],prior=env[2],phase=env[3],
           support=n,cut=day,weight=0,weather_used=False,strip_used=False,estimate=votes[-1],
           scope='Ground history proxy',selected=card['selected'],last=min(card['last'],day),labels=card['labels'],
           tuned=votes[card['selected']],history_n=card['test'],history=card['comparison'][-1]['brier'])
def advance(db):
    # Extend role and ground histories after an archive update. Never append a late game out of order.
    import world,make_data,train29
    with world.database() as src,make_data.database() as pin:
        for group in GROUPS:
            card=ar.read(db,'surface/'+group)
            if not card or card.get('held'):continue
            prev=card['last']
            new=db.execute("select min(day) from audited where cohort=? and excluded='' and day>=? and stamp>?",(group,START,card.get('updated',card['trained']))).fetchone()[0]
            if not new:continue
            if new<=prev:
                card['held']='Late historical arrival. Chronological rebuild needed.'
                with db:ar.save(db,'surface/'+group,card)
                continue
            matches=train29.stream(db,src,pin,group,prev,'9999-12-31')
            for day,items in itertools.groupby(matches,key=lambda item:item[0]['day']):
                delta=defaultdict(list)
                get,_=read(db,group,day)
                for g,info,parts in items:
                    if g['end']!=day:continue
                    add=defaultdict(lambda:[0]*4)
                    ground=g['ground'];tag=profile(get,ground,'powerplay',1)[0]
                    for i,(_,balls,_) in enumerate(parts,1):
                        n=0;cfg=f.config(group.split('/')[0])
                        for b in balls:
                            ph=er.phase(n,cfg)
                            for k in (*keys(ground,ph,i),*roles(b['batter_id'],b['bowler_id'],tag)):
                                if k:
                                    row=add[k];row[0]+=1;row[1]+=b['runs'];row[2]+=b['wicket'];row[3]+=b['runs']==0
                            n+=b['legal']
                    for k,v in add.items():delta[k].append([day,g['game'],*v])
                with db:
                    for k,values in delta.items():
                        old=db.execute('select values29 from surface29 where cohort=? and feature=?',(group,k)).fetchone()
                        db.execute('insert or replace into surface29 values(?,?,?)',(group,k,ar.pack((ar.unpack(old[0]) if old else [])+values)))
                    card['last']=day
                    ar.save(db,'surface/'+group,card)
            with db:
                card['updated']=time.time()
                ar.save(db,'surface/'+group,card)

def build(db,group,folder):
    import world,make_data,train29
    from array import array
    # Compact, local, disposable binary experiment matrix. The installed server needs no ML package.
    data=defaultdict(list);totals=defaultdict(lambda:[0]*4)
    def get(k):return totals[k]
    def recent(k,t):return form(data[k],t)
    method=eg.review_wickets()[group]['method']
    assert method in ('boost','ensemble')
    model=eg.models()[group];start=time.time();idx=0;games=0;check=0
    fmt=group.split('/')[0]
    path=folder/(group.replace('/','-')+'.bin')
    with world.database() as src,make_data.database() as pin,path.open('wb') as out:
        matches=train29.stream(db,src,pin,group,'2018-12-31','2026-12-31')
        for day,items in itertools.groupby(matches,key=lambda item:item[0]['day']):
            pending=[]
            for g,info,parts in items:
                if g['end']!=day:continue
                games+=1;ground=g['ground'];gid=g['game'];updates=defaultdict(lambda:[0]*4)
                matrix=array('d')
                for i,(summ,balls,_) in enumerate(parts,1):
                    s=f.State(fmt,i,parts[0][0][1]+1 if i==2 else None)
                    ctx=eg.context_keys(ground,summ[0],g['competition'])
                    heads={}
                    for j,h in enumerate(balls):
                        phase=er.phase(s.n,s.cfg)
                        if phase not in heads:heads[phase]=profile(get,ground,phase,i)
                        env=heads[phase]
                        if day>='2024-01-01' and not s.free and (not s.target or s.target-s.score>=10):
                            obs=er.features(s.cfg,s.n,s.score,s.lost,s.target,s.seq[-2:],False)
                            votes=er.predict(model,obs,ctx,er.next_pair(balls[j-1],s.n,s.cfg) if j else (None,None,None))
                            q=eg.aggregate(model,votes) if method=='ensemble' else votes[0]
                            if j==13 and games%10==0:
                                p=eg.prepare([dict(d,wicket=bool(d['wicket']),extras=d['runs']-d['bat'],non_boundary=False) for d in balls[:j]],fmt,s.target,None,group.split('/')[1],day,g['competition'],ground,summ[0],prospective=True)
                                assert abs(p[0]['probs']['wicket']-q)<1e-9
                                check+=1
                            a,_,b=s.pair
                            z,n=vector(env,s,phase,a,b,get,recent)
                            matrix.extend([float(day.replace('-','')),games,q,int(h['wicket']),env[2][0],*n,*z])
                            idx+=1
                        for name in (*keys(ground,phase,i),*roles(h['batter_id'],h['bowler_id'],env[0])):
                            if not name:continue
                            row=updates[name];row[0]+=1;row[1]+=h['runs'];row[2]+=h['wicket'];row[3]+=h['runs']==0
                        s.update(h)
                matrix.tofile(out)
                pending.append((gid,updates))
            for gid,changes in pending:
                for key,v in changes.items():
                    data[key].append([day,gid,*v])
                    h=totals[key]
                    for j,a in enumerate(v):h[j]+=a
    with db:
        db.execute('create table if not exists surface29(cohort text,feature text,values29 blob,primary key(cohort,feature)) without rowid')
        db.execute('delete from surface29 where cohort=?',(group,))
        db.executemany('insert into surface29 values(?,?,?)',((group,key,ar.pack(v)) for key,v in data.items() if key and v))
        ar.save(db,'mat/'+group,dict(last=day,games=games,checks=check,n=idx,seconds=time.time()-start,peak=__import__('feedback28').memory()))
    print(group,idx,games,check,day,time.time()-start,flush=True)
