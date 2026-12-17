"""Rolling shadow training using only the audited first-party Cricsheet archive."""
import core,archive29 as ar,world,make_data,six29 as sx,train29 as tr,features29 as f
import sqlite3,time,math,statistics,json,threading,datetime as dt,collections as co
from contextlib import closing
from functools import lru_cache
import engine_rules as er,study32 as score
REV='34a'
DAY=86400
LOCK=threading.Lock()
def connect(read=False):
    p=core.DATA/'research34.db'
    if p.is_symlink() or p.is_junction() or (p.exists() and p.stat().st_nlink!=1):raise ValueError('Storage')
    db=sqlite3.connect(p.as_uri()+('?mode=ro' if read else '?mode=rwc'),uri=True,timeout=6)
    db.execute('pragma trusted_schema=off')
    if not read:db.executescript("""
    create table if not exists stage(key primary key,sha,data);
    create table if not exists jobs(g primary key,state,stamp,detail);
    create table if not exists results(ver primary key,g,stamp,cut,signature,model,summary);
    create table if not exists selected(g primary key,ver,prior);
    create table if not exists audit(stamp,g,ver,action);
    """)
    return db
def dates(last):
    d=dt.date.fromisoformat(last)
    # Hold out the latest partial month and the entire preceding month.
    def before(day,n):
        x=day.year*12+day.month-1-n
        return dt.date(x//12,x%12+1,1)-dt.timedelta(days=1)
    a,b,c=[before(d,i)for i in (3,2,1)]
    fit=dt.date(a.year,6,30) if a.month>=8 else dt.date(a.year-1,12,31)
    if a.month in (1,7):fit=dt.date(a.year-1,6,30) if a.month==1 else dt.date(a.year-1,12,31)
    return tuple(map(str,[fit,a,b,c,d]))
def source(grp):
    with closing(ar.connect(core.DATA,True))as db:
        if ar.read(db,'blocked') or ar.read(db,'protocol')!=f.REV:raise ValueError('Archive blocked')
        rows=[list(r)for r in db.execute("select cut,hash,rows from shards where cohort=? order by cut,id",(grp,))]
        games=[list(r)for r in db.execute("select game,sha,day,end from audited where excluded='' and cohort=? order by day,game",(grp,))]
    end=max(r[3]for r in games)
    if end>dt.date.today().isoformat():raise ValueError('Future match')
    return dates(end),rows,games
def signature(seq):return ar.digest(ar.pack(seq))
def stage(db,key,fn):
    r=db.execute('select sha,data from stage where key=?',(key,)).fetchone()
    if r and ar.digest(r[1])==r[0]:return ar.unpack(r[1])
    model=fn()
    if not model:raise ValueError('Insufficient data')
    raw=ar.pack(model)
    with db:db.execute('insert or replace into stage values(?,?,?)',(key,ar.digest(raw),raw))
    return model
def base(db,g,split,rows,games):
    hi,cut=split[:2]
    key=signature([REV,g,hi,[r for r in rows if r[0]<=hi]])
    with closing(ar.connect(core.DATA,True))as store:
        m=stage(db,key,lambda:tr.merge(store,g,hi))
        def prepare():
            with world.database()as src,make_data.database()as pin:
                if tr.calibrate(m,tr.stream(store,src,pin,g,hi,cut),cut):return m
        return stage(db,signature([key,cut,[r for r in games if hi<r[2] and r[3]<=cut]]),prepare)

WINDOWS=(3,5,10,20)
def prior(src,g,day,pid,role):
    if not pid:return ()
    fmt,gender=g.split('/')
    key='(b>0 or outs>0)' if role=='bat' else 'legal>0'
    return tuple(tuple(r) for r in src.execute(f"""select r,b,outs,conceded,legal,wkts from stats join games using(id)
        where pid=? and format=? and gender=? and end<? and {key} and id not in (select id from revisions)
        order by end desc,id desc limit 20""",(pid,fmt,gender,day)))
def form(rows,role,w):
    rr=rows[:w];i=0 if role=='bat' else 3
    r,n,k=(sum(x[j] for x in rr)for j in range(i,i+3))
    return [(r-1.2*n)/(n+30),20*(k-.04*n)/(n+40)]
def change(rows,role):
    # Non-overlapping blocks. Approximate rate interval uses independent match averages.
    i=0 if role=='bat' else 3
    v=[x[i]/x[i+1]for x in rows if x[i+1]]
    if len(v)<20:return None
    a,b=v[:10],v[10:20]
    d=statistics.mean(a)-statistics.mean(b)
    se=math.sqrt((statistics.variance(a)+statistics.variance(b))/10)
    return dict(delta=d,lo=d-2.27*se,hi=d+2.27*se,signal='Higher' if d>2.27*se else 'Lower' if d<-2.27*se else 'Unclear')
def inputs(m,obs,s,site,profiles):
    a,_,z=s.pair
    ph=obs[1];base=sx.rate(m['six'],ph,m['rate'],200)
    bat,bowl=profiles
    venue=sx.rate(m['context'],site[0],base,400)
    pair=sx.rate(m['roles'],a+':'+z,base,80) if a and z else base
    pace=(s.recent-1.2*len(s.last))/(len(s.last)+4)
    stress=(min(24,max(0,(s.target-s.score)*6/max(1,s.cfg[0]-s.n)))-8)/8 if s.target and s.cfg else 0.
    features=[1.,pace,s.dots/12,s.wickets/3,stress,s.lost/10,(venue-base)*50,(pair-base)*40]
    for n in WINDOWS:features+=form(bat,'bat',n)+form(bowl,'bowl',n)
    features.extend([features[8]-features[20],features[10]-features[22],features[6]*features[20],features[7]*stress])
    return [max(-3.,min(3.,x))for x in features]
def examples(g,m,prev,lo,hi):
    with closing(ar.connect(core.DATA,True))as db,world.database()as src,make_data.database()as pin:
        recall=lru_cache(4096)(lambda day,k,role: prior(src,g,day,k,role))
        for game,info,parts in tr.stream(db,src,pin,g,lo,hi):
            day=game['day']
            for s,site,b,j,_ in tr.steps(game,info,parts):
                if s.free:continue
                obs=s.features()
                if obs[1] not in m['dist'] or obs[1] not in prev['dist']:continue
                q=sx.adjust(sx.raw(m,obs,s,site)[0],m['coeff'])
                p=sx.adjust(sx.raw(prev,obs,s,site)[0],prev['coeff']) if prev!=None and prev is not m else None
                a,_,z=s.pair
                x=inputs(m,obs,s,site,(recall(day,a,'bat'),recall(day,z,'bowl')))
                yield x,q,b['wicket'],p,game['game'],day,a,z
def solve(gram,rhs):
    n=len(rhs)
    M=[row[:]+[y]for row,y in zip(gram,rhs)]
    for j in range(n):
        pivot=M[j][j]
        if not pivot>0:raise ValueError('Degenerate fit')
        M[j]=[v/pivot for v in M[j]]
        for i in range(n):
            if i!=j:
                x=M[i][j]
                M[i]=[v-x*w for v,w in zip(M[i],M[j])]
    return [row[-1]for row in M]
def fit(g,m,d):
    # Regularized single Newton step for each engine with a shared curvature approximation.
    size=28
    gram=[[float(50*(i==j))for i in range(size)]for j in range(size)]
    rhs=[[0.]*size for _ in range(6)]
    people=set();n=0
    for x,q,y,_,game,day,a,z in examples(g,m,m,*d[:2]):
        n+=1;people.update((a,z));p=sum(q)/6;h=p*(1-p)
        for i,v in enumerate(x):
            if not v:continue
            row=gram[i];hv=h*v
            for j in range(i+1):row[j]+=hv*x[j]
            for k,b in enumerate(q):rhs[k][i]+=v*(y-b)
    for i,row in enumerate(gram):
        for j in range(i):gram[j][i]=row[j]
    return dict(n=n,players=len(people-{None,''}),beta=[solve(gram,r)for r in rhs])
def predicted(x,q,beta):
    return [er.sigmoid(er.logit(p)+math.sumprod(x,w)) for p,w in zip(q,beta,strict=True)]
def scale(q,pairs):
    return [er.sigmoid(a+b*er.logit(x))for x,(a,b) in zip(q,pairs,strict=True)]
def variants(x,q,r):
    plus=predicted(x,q,r['beta'])
    return [q,plus,scale(q,r['base']),scale(plus,r['plus'])]
def calibrate(g,m,r,d):
    bins=[co.defaultdict(lambda:[0,0])for _ in range(12)]
    n=hit=0
    for x,q,y,*_ in examples(g,m,m,d[1],d[2]):
        n+=1;hit+=y
        for b,p in zip(bins,q+predicted(x,q,r['beta'])):
            v=b[round(er.logit(p)*1000)];v[0]+=1;v[1]+=y
    if n<400 or hit<12:raise ValueError('Collect calibration')
    return dict(base=[tr.platt(v)for v in bins[:6]],plus=[tr.platt(v)for v in bins[6:]],cal=n)
def choose(g,m,r,d):
    scores=[[score.Score()for _ in range(4)]for _ in range(6)]
    n=hit=0
    for x,q,y,*_ in examples(g,m,m,d[2],d[3]):
        n+=1;hit+=y
        for j,v in enumerate(variants(x,q,r)):
            for k,p in enumerate(v):scores[k][j].add(p,y)
    if n<400 or hit<12:raise ValueError('Collect selection')
    def pick(row):
        z=[v.report()for v in row]
        return min((i for i,v in enumerate(z)if all(v[key]<=z[0][key] for key in ('brier','loss','ece'))),key=lambda i:z[i]['loss'])
    return dict(pick=[pick(row) for row in scores],selection=n)
def predict(x,q,r):
    v=variants(x,q,r)
    return [v[j][i]for i,j in enumerate(r['pick'])]
def evaluate(g,m,r,old,d):
    scores=[[score.Score()for _ in range(6)]for _ in range(7)]
    games=co.defaultdict(lambda:[0,0.,0.]);byday=co.defaultdict(lambda:[0.,0]);hits=0
    for x,q,y,p,game,day,a,z in examples(g,m,old,d[3],d[4]):
        hits+=y
        vv=variants(x,q,r)
        picked=[vv[j][i]for i,j in enumerate(r['pick'])]
        for j,v in enumerate([p,*vv,picked]):
            combined=math.sumprod(old['weights'] if j==0 else m['weights'],v)
            for k,z in enumerate([*v,combined]):scores[k][j].add(z,y)
            if j in (0,5):
                err=(combined-y)**2
                games[game][1 if j==0 else 2]+=err
                byday[day][0]+=err if j else -err
        byday[day][1]+=1;games[game][0]+=1
    if not games:raise ValueError('Collect test')
    return dict(test=scores[0][0].n,events=hits,metrics=[[v.report() for v in row]for row in scores],
        games=len(games),errors=sorted(([k,n,a/n,b/n]for k,(n,a,b)in games.items()),key=lambda a:a[2]-a[3]),
        interval=tr.cluster(list(byday.values())),days=len(byday))


GROUPS=('T20/male','T20/female','ODI/male','ODI/female')
def job(c,g,state,detail=''):
    with c:c.execute('insert or replace into jobs values(?,?,?,?)',(g,state,time.time(),detail))
def switch(c,g,v,action):
    row=c.execute('select model from results where g=? and ver=?',(g,v)).fetchone()
    if not row or ar.digest(row[0])!=v:raise ValueError('Integrity')
    old=c.execute('select ver from selected where g=?',(g,)).fetchone()
    if old and old[0]==v:return
    c.execute('insert or replace into selected values(?,?,?)',(g,v,old[0] if old else None))
    c.execute('insert into audit values(?,?,?,?)',(time.time(),g,v,action))
def recover(c,g):
    row=c.execute('select ver,prior from selected where g=?',(g,)).fetchone()
    if not row:return
    raw=c.execute('select model from results where ver=?',(row[0],)).fetchone()
    if raw and ar.digest(raw[0])==row[0]:return
    with c:
        if row[1]:
            switch(c,g,row[1],'Integrity rollback')
            c.execute('update selected set prior=null where g=?',(g,))
        else:
            c.execute('delete from selected where g=?',(g,))
            c.execute('insert into audit values(?,?,?,?)',(time.time(),g,row[0],'Revert to frozen baseline'))
def cycle(c,g):
    recover(c,g)
    d,rows,games=source(g);sig=signature([REV,g,d,rows,games])
    if c.execute('select 1 from results where g=? and signature=?',(g,sig)).fetchone():return 'Unchanged'
    prev=c.execute('select stamp,summary from results where g=? order by stamp desc limit 1',(g,)).fetchone()
    if prev:
        prior=json.loads(prev[1])
        if len(games)-prior['archive']<12 or time.time()<prev[0]+7*DAY:return 'Collecting'
    job(c,g,'Base fitting',sig[:12])
    m=base(c,g,d,rows,games)
    with closing(ar.connect(core.DATA,True))as db:
        version,raw=db.execute("select version,data from models where cohort=? and fold='2025-12-31' order by stamp limit 1",(g,)).fetchone()
    if ar.digest(raw)!=version:raise ValueError('Old model')
    old=ar.unpack(raw)
    if old['through']>=d[0]:raise ValueError('Overlap')
    key=signature([REV,g,d[:4],[r for r in games if r[2]<=d[3]]])
    job(c,g,'Form fitting')
    r=stage(c,key+'fit',lambda:fit(g,m,d))
    job(c,g,'Calibration')
    r.update(stage(c,key+'cal',lambda:calibrate(g,m,r,d)))
    r.update(stage(c,key+'pick',lambda:choose(g,m,r,d)))
    job(c,g,'Testing')
    result=evaluate(g,m,r,old,d)
    if source(g)!=(d,rows,games):raise ValueError('New revision')
    blob=ar.pack(dict(model=m,form=r,cut=d[-1],signature=sig))
    v=ar.digest(blob);now=time.time()
    result.update(group=g,version=v,stamp=now,original=version,split=d,archive=len(games),support=m['support'],trained=m['total'],
        additional=m['total']-old['total'],fresh=sum(n for end,h,n in rows if '2025-12-31'<end<=d[0]),
        weights=m['weights'],prior=old['total'],**{k:r[k] for k in ('n','players','cal','selection','pick')})
    with c:
        c.execute('insert into results values(?,?,?,?,?,?,?)',(v,g,now,d[-1],sig,blob,json.dumps(result,allow_nan=False)))
        switch(c,g,v,'Prospective shadow only')
        c.execute('insert or replace into jobs values(?,?,?,?)',(g,'Completed',now,v[:12]))
    return 'Completed'
def run(offline_test=False):
    if not LOCK.acquire(False):return 'Busy'
    try:
        if not offline_test:
            import worker
            if worker.offline():return 'Disabled'
            with core.db()as db:
                if db.execute('select paused from live_controls').fetchone()[0]:return 'Paused'
        with closing(connect())as c:
            for g in GROUPS:
                try:
                    result=cycle(c,g)
                    if offline_test:print(g,result,flush=True)
                except Exception as e:
                    job(c,g,'Retry',type(e).__name__+(' '+str(e) if str(e)in ('Collect selection','Collect calibration','Collect test')else ''))
                    if offline_test:print(g,type(e).__name__,str(e)[:100],flush=True)
                    if not isinstance(e,ValueError) and offline_test:raise
        return 'Checked'
    finally:LOCK.release()


@lru_cache(3)
def artifact(path,v):
    if path!=core.DATA:raise ValueError('Profile change')
    with closing(connect(True))as c:
        blob=c.execute("select model from results where ver=?",(v,)).fetchone()[0]
    if ar.digest(blob)!=v:raise ValueError('Model integrity')
    return ar.unpack(blob)
def valid(t,state,issued):
    return (t and state and t.get('state')==state and t.get('weight')==0 and t.get('version')
        and t['trained']<=t['built']<=issued and t['cut']<t['day'] and len(t['p'])==len(t['weights'])==6
        and all(0<v<1 for v in t['p']) and all(0<=w<=1 for w in t['weights'])
        and abs(sum(t['weights'])-1)<1e-9 and abs(math.sumprod(t['p'],t['weights'])-t['blend'])<1e-10)
def shadow(group,day,s,obs,site,state,now):
    if group not in GROUPS or not (core.DATA/'research34.db').is_file():return
    with closing(ar.connect(core.DATA,True))as src:
        if ar.read(src,'blocked'):return
    with closing(connect(True))as c:
        row=c.execute("select r.ver,r.cut,r.stamp from selected s join results r using(ver,g) where g=?",(group,)).fetchone()
        if not row or row[1]>=day or row[2]>now:return
    version,cut,trained=row
    value=artifact(core.DATA,version);m=value['model'];r=value['form']
    if m['group']!=group or value['cut']!=cut or obs[1] not in m['dist']:return
    a,_,z=s.pair
    with world.database()as db:
        profiles=[prior(db,group,day,a,'bat'),prior(db,group,day,z,'bowl')]
    x=inputs(m,obs,s,site,profiles)
    q=sx.adjust(sx.raw(m,obs,s,site)[0],m['coeff'])
    p=predict(x,q,r);weights=m['weights']
    return dict(state=state,version=version,weight=0,trained=trained,built=time.time(),day=day,cut=cut,
        p=p,weights=weights,blend=math.sumprod(p,weights),control=q,pick=r['pick'],
        known=[bool(a),bool(z)],support=list(map(len,profiles)),change=[change(v,k)for v,k in zip(profiles,('bat','bowl'))],
        recent=list(x[1:6]),venue_proxy=x[6],matchup=x[7])
def govern(cases,token,now):
    """Only signed, settled pairs from the independent ledger. Promotions are research-only."""
    import loop29
    if not token or not (core.DATA/'research34.db').exists():return
    with closing(connect())as c,c:
        c.execute('create table if not exists decisions(ver primary key,token,stamp,body)')
        for version,rows in cases.items():
            if not rows:continue
            selected=c.execute('select g,prior from selected where ver=?',(version,)).fetchone()
            if not selected:continue
            g,previous=selected
            record=c.execute('select body from decisions where ver=? and token=?',(version,token)).fetchone()
            prev=json.loads(record[0])if record else {}
            start=prev.get('promoted')
            sample=[v for v in rows if not start or v[0]>start]
            decision=loop29.decision(sample,bool(start))
            if start:decision['promoted']=start
            if decision['action']=='Promote research model':
                decision['promoted']=dt.datetime.fromtimestamp(now,dt.timezone.utc).date().isoformat()
                c.execute('insert into audit values(?,?,?,?)',(now,g,version,'Validated research only'))
            elif decision['action']=='Rollback':
                if previous:
                    switch(c,g,previous,'Performance rollback')
                    c.execute('update selected set prior=null where g=?',(g,))
                else:
                    c.execute('delete from selected where g=?',(g,))
                    c.execute('insert into audit values(?,?,?,?)',(now,g,version,'Rollback to frozen baseline'))
            c.execute('insert or replace into decisions values(?,?,?,?)',(version,token,now,json.dumps(decision)))
LAST={}
def tick():
    start=time.time()
    try:
        state=run()
        LAST.update(at=time.time(),status=state,elapsed=time.time()-start)
    except Exception as exc:LAST.update(at=time.time(),status='Retry '+type(exc).__name__)
    return dict(LAST)
def report():
    if not (core.DATA/'research34.db').exists():return {}
    with closing(connect(True)) as c:
        rows=[]
        for body,cur in c.execute("select summary,s.ver from results r left join selected s on r.g=s.g where r.stamp=(select max(stamp) from results where g=r.g) order by r.g"):
            r=json.loads(body);r['errors']=r['errors'][-3:];r['active']=cur
            r['next']=r['stamp']+7*DAY
            rows.append(r)
        windows=c.execute("select data,sha from stage where key='horizons34'").fetchone()
        data=ar.unpack(windows[0])['results'] if windows and ar.digest(windows[0])==windows[1] else {}
        return dict(check=dict(LAST),groups=rows,queue=[list(v)for v in c.execute("select * from jobs")],
             lifecycle=[list(v)for v in c.execute('select stamp,g,substr(ver,1,12),action from audit order by stamp desc limit 8')],windows=data)

