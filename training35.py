"""Last-date prospective fits. Isolated from all benchmark readers and live champions."""
import core,world,archive29 as ar,train29 as tr,features29 as f,math,time,sqlite3,json,threading,datetime as dt
from contextlib import closing
from collections import defaultdict
LOCK=threading.Lock()
HALVES=(None,20,10,5,3)
REV='players-v1'
def connect(ro=False):
    p=core.DATA/'training35.db'
    if p.is_symlink() or p.is_junction() or (p.exists() and p.stat().st_nlink!=1):raise ValueError()
    c=sqlite3.connect(p.as_uri()+('?mode=ro' if ro else '?mode=rwc'),uri=True,timeout=8)
    c.execute('pragma trusted_schema=off')
    if not ro:c.executescript("""
    create table if not exists fitted(g primary key,signature,stamp,through,version,n,support,model);
    create table if not exists learning(g primary key,signature,stamp,through,results);
    create table if not exists ability(pid,g,role,last,n,balls,rate,uncertainty,run_rate,boundary_or_dot,horizon,primary key(pid,g,role));
    create table if not exists history(g,signature,stamp,through,version,n,primary key(g,signature));
    """)
    return c
def learn(c,src,g,ident,through,games):
    # Select decay on pre-2026 appearances, evaluate 2026 by predict-then-update.
    fmt,gender=g.split('/')
    records=defaultdict(list)
    for row in src.execute("""select pid,id,end,r,b,outs,bounds,conceded,legal,wkts,dots from games join stats using(id)
        where format=? and gender=? and pid is not null order by end,id""",(fmt,gender)):
        if row[1] in games and row[0]:records[row[0]].append(tuple(row[2:]))
    report={}
    for role,ix in [('bat',1),('bowl',5)]:
        out=[];rate=.04
        # Universal weak prior used for both controls. Never estimate it on the test window.
        totals=[[0,0.,0.] for _ in HALVES];test=[[0,0.,0.] for _ in HALVES]
        state={};decay=[1 if v is None else 2**(-1/v)for v in HALVES]
        for after in (False,True):
            for pid,history in records.items():
                seq=[v for v in history if (v[0]>'2025-12-31')==after and v[ix+1]>0 and 0<=v[ix+2]<=v[ix+1]]
                if not seq:continue
                prior=state.setdefault(pid,[0,None,[[0.,0.,0.,0.]for _ in HALVES]])
                for row in seq:
                    end=row[0];runs,n,k,b=row[ix:ix+4]
                    for a,w,loss in zip(prior[2],decay,test if after else totals):
                        p=(a[2]+40*rate)/(a[1]+40)
                        if prior[0] and prior[1]<end:
                            loss[0]+=n;loss[1]+=k*(1-p)**2+(n-k)*p**2
                            loss[2]-=k*math.log(p)+(n-k)*math.log1p(-p)
                        for i,y in enumerate((runs,n,k,b)):a[i]=a[i]*w+y
                    prior[0]+=1;prior[1]=end
            if not after:idx=min((i for i,v in enumerate(totals)if v[1]<=totals[0][1]),key=lambda i:totals[i][2])
        for pid,(n,last,arms)in state.items():
            runs,a,k,b=arms[idx];q=(k+40*rate)/(a+40)
            out.append((pid,g,role,last,n,round(a,3),q,math.sqrt(q*(1-q)/(a+41)),runs/a,b/a,HALVES[idx]))
        def score(t):
            n,x,y=t
            return [n,x/n,y/n] if n else [0,None,None]
        report[role]=dict(players=len(out),appearances=sum(a[4]for a in out),half=HALVES[idx],fit=score(totals[idx]),control=score(test[0]),test=score(test[idx]))
        c.executemany('insert into ability values(?,?,?,?,?,?,?,?,?,?,?)',out)
    c.execute('insert or replace into learning values(?,?,?,?,?)',(g,ident,time.time(),through,json.dumps(report)))
def run(verbose=False):
    if (core.DATA/'server35.flag').exists() or not LOCK.acquire(False):return 'Held'
    try:
        with closing(connect())as c,closing(ar.connect(core.DATA,True))as db,world.database()as src:
            src.execute('begin')
            if ar.read(db,'blocked') or ar.read(db,'protocol')!=f.REV or not (ar.read(db,'progress')or{}).get('complete'):return 'Collecting'
            bad={x[0]for x in src.execute('select id from revisions')}
            for g, in db.execute('select distinct cohort from shards order by cohort'):
                games={k:d for k,d in db.execute("select game,end from audited where excluded='' and cohort=?",(g,))}
                if not games or bad.intersection(games):continue
                day=max(games.values())
                if day>=dt.datetime.now(dt.timezone.utc).date().isoformat():continue
                shards=[list(t) for t in db.execute('select cut,hash,rows from shards where cohort=? order by cut,id',(g,))]
                sig=ar.digest(ar.pack([REV,f.REV,g,shards]))
                if c.execute('select 1 from fitted join learning using(g,signature) where g=? and signature=?',(g,sig)).fetchone():continue
                model=tr.merge(db,g,shards[-1][0])
                if model is None:continue
                if sum(t[2]for t in shards)!=model['total']:raise ValueError('Rows')
                model.update(through=day,prospective_only=True,signature=sig)
                raw=ar.pack(model);ver=ar.digest(raw);now=time.time()
                with c:
                    c.execute('delete from ability where g=?',(g,))
                    learn(c,src,g,sig,day,games)
                    if ar.read(db,'blocked') or shards!=[list(t) for t in db.execute('select cut,hash,rows from shards where cohort=? order by cut,id',(g,))]:raise ValueError('New revision')
                    c.execute('insert or replace into fitted values(?,?,?,?,?,?,?,?)',(g,sig,now,day,ver,model['total'],json.dumps(model['support']),raw))
                    c.execute('insert or ignore into history values(?,?,?,?,?,?)',(g,sig,now,day,ver,model['total']))
                if verbose:print(g,day,model['support'],flush=True)
        return 'Checked'
    finally:LOCK.release()
def report():
    if not (core.DATA/'training35.db').exists():return {}
    with closing(connect(True))as c:
        people=c.execute('select count(distinct pid),count(*) from ability').fetchone()
        rows=[dict(group=g,stamp=t,through=end,version=v,n=n,support=json.loads(s),player=json.loads(j))for g,t,end,v,n,s,j in c.execute('select g,f.stamp,f.through,version,n,support,results from fitted f join learning using(g,signature) order by g')]
        return dict(players=people,groups=rows,counts=[sum(v['support'][i] for v in rows)for i in range(6)])
def person(pid,fmt,day):
    if not (core.DATA/'training35.db').exists():return []
    with closing(connect(True))as c:
        return c.execute("""select g,role,last,n,round(balls,1),round(100*rate,3),round(100*uncertainty,3),round(run_rate,3),round(100*boundary_or_dot,2),coalesce(horizon,'Career') from ability join learning using(g) where pid=? and g like ? and through<?""",(pid,fmt+'/%',day)).fetchall()
