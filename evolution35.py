"""Replay residuals on a frozen six-engine reference. Never modifies serving weights."""
import collections as co, math, sqlite3, json, time, datetime as dt, threading
from functools import lru_cache
from contextlib import closing
import core, world, make_data, archive29 as ar, features29 as f, six29 as sx
import research34 as r, train29 as tr, study32 as st, engine_rules as er
BASE='2025-12-31'
REV='35a'
GROUPS=(*r.GROUPS,'First-class/male','Test/male','List A/male')
LOCK=threading.Lock()
LAST={}
def storage(ro=False):
    p=core.DATA/'evolution35.db'
    if p.is_symlink() or p.is_junction() or (p.exists() and p.stat().st_nlink!=1):raise ValueError('Storage')
    db=sqlite3.connect(p.as_uri()+('?mode=ro' if ro else '?mode=rwc'),uri=True,timeout=5)
    db.execute('pragma trusted_schema=off')
    if not ro:db.executescript("""
    create table if not exists samples(id primary key,game,cohort,day,end,source,stamp,n,sha,body);
    create table if not exists candidates(id primary key,g,stamp,base,cut,signature,sha,model,summary);
    create table if not exists faults(id,game,stamp,n,sha,body,primary key(id,game));
    create table if not exists selected(g primary key,id,prior);
    create table if not exists progress(g primary key,stamp,state);
    """)
    return db
def change(seq,role):
    """Scan just 3 predeclared splits of the latest 20 match rates, Bonferroni conservative."""
    i=0 if role=='bat' else 3
    x=[v[i]/v[i+1] for v in seq if v[i+1]]
    if len(x)<10:return (0.,0.,0.)
    def part(v):
        n=len(v);a=sum(v)/n
        return a,sum((y-a)**2 for y in v)/(n*(n-1))
    best=(0.,0.,0.)
    for k in (5,8,10):
        if len(x)<k+5:continue
        a,u=part(x[:k]);b,v=part(x[k:])
        se=math.sqrt(u+v)
        z=(a-b)/max(.05,se)
        if abs(z)>abs(best[0]):best=(z,k,a-b)
    return best
@lru_cache(4096)
def form(seq,role):
    z,k,d=change(seq,role)
    i=0 if role=='bat' else 3
    halve=k if abs(z)>3.5 else 12
    n=y=t=0.
    for j,row in enumerate(seq):
        w=2**(-j/halve)
        n+=w*row[i+1];y+=w*row[i+2];t+=w*row[i]
    return [(t-n*1.2)/(n+45),20*(y-n*.04)/(n+75),min(1,n/200),d if abs(z)>3.5 else 0.]
class Prefix:
    def __init__(self):
        self.recent=co.deque(maxlen=18);self.streak=self.stand=self.runs=self.switch=0
        self.last=None;self.over={}
    def add(self,b):
        r=b['runs'];z=b.get('bowler_id')
        self.recent.append((r==0,r in (1,3),bool(b.get('boundary')),b['wicket']))
        self.streak=self.streak+1 if r==0 else 0
        if b['wicket']:self.stand=self.runs=0
        else:self.stand+=int(b['legal']);self.runs+=r
        if z and z!=self.last:
            self.switch=int(z not in self.over)
            self.over[z]=1;self.last=z
    def features(self,s):
        x=[self.streak/4,self.stand/40,(self.runs-self.stand*1.2)/(self.stand+6),self.switch]
        v=list(self.recent)
        for k in (6,12,18):
            rows=v[-k:]
            x.extend((sum(t)-len(rows)*p)/(len(rows)+4)*3 for t,p in zip(zip(*rows),(.4,.36,.15,.045))) if rows else x.extend([0.]*4)
        return x
def inputs(m,s,site,obs,before,profiles):
    a,_,b=s.pair;ph=obs[1];base=sx.rate(m['six'],ph,m['rate'],200)
    stress=(min(24,max(0,(s.target-s.score)*6/max(1,s.cfg[0]-s.n)))-8)/8 if s.target else 0.
    context=[50*(sx.rate(m['context'],k,base,400)-base) for k in site[:3]]
    bat,arm=[form(p,k) for p,k in zip(profiles,('bat','bowl'))]
    pair=40*(sx.rate(m['roles'],a+':'+b,base,80)-base) if a and b else 0.
    fatigue=s.n/s.cfg[0] if s.cfg else math.log1p(s.n)/7
    dyn=before.features(s)
    x=[1.,float(s.i-1),stress,fatigue,s.lost/10]+dyn+bat+arm+context+[pair,pair*(bat[0]-arm[0]),pair*stress,
        context[0]*bat[0],context[0]*arm[0],stress*dyn[0],stress*dyn[-1],float(s.seq[-1]=='W')]
    return [round(max(-3.,min(3.,z)),6) for z in x]
def build(c,g,end):
    with closing(ar.connect(core.DATA,True))as db,world.database()as src,make_data.database()as pin:
        if ar.read(db,'blocked') or ar.read(db,'protocol')!=f.REV:raise ValueError('Blocked')
        v,m=db.execute("select version,data from models where cohort=? and fold=? order by stamp limit 1",(g,BASE)).fetchone()
        if ar.digest(m)!=v:raise ValueError('Model')
        model=ar.unpack(m)
        if model['through']>BASE:raise ValueError('Date')
        ids=[]
        recall=lru_cache(4096)(lambda day,p,k:r.prior(src,g,day,p,k))
        for game,info,parts in tr.stream(db,src,pin,g,BASE,end):
            day=game['day'];key=game['game']
            ident=r.signature([REV,v,game['sha'],key,day,game['end']]);ids.append(ident)
            old=c.execute('select sha,body from samples where id=?',(ident,)).fetchone()
            if old and ar.digest(old[1])==old[0]:continue
            rows=[]
            for s,site,b,j,_ in tr.steps(game,info,parts):
                if j==1:history=Prefix()
                obs=s.features()
                if not s.free and obs[1] in model['dist']:
                    a,_,z=s.pair
                    x=inputs(model,s,site,obs,history,(recall(day,a,'bat'),recall(day,z,'bowl')))
                    q=sx.adjust(sx.raw(model,obs,s,site)[0],model['coeff'])
                    rows.append([s.i,j,obs[1],a,z,x,q,int(b['wicket']),s.n,s.score,s.lost])
                history.add(b)
            blob=ar.pack([game['ground'],game['competition'],rows])
            with c:c.execute('insert or replace into samples values(?,?,?,?,?,?,?,?,?,?)',(ident,key,g,day,game['end'],game['sha'],time.time(),len(rows),ar.digest(blob),blob))
        return v,model,ids

def rows(c,ids,lo,hi):
    for ident in ids:
        game,day,end,sha,raw=c.execute('select game,day,end,sha,body from samples where id=?',(ident,)).fetchone()
        if day<=lo or end>hi:continue
        if ar.digest(raw)!=sha:raise ValueError('Replay')
        ground,comp,data=ar.unpack(raw)
        yield game,day,ground,comp,data
def cases(c,ids,lo,hi):
    for _,_,_,_,data in rows(c,ids,lo,hi):
        for inn,_,ph,_,_,x,q,y,*_ in data:yield str(inn)+'/'+ph,x,q,y
def train(iterator):
    n=0
    for key,x,q,y in iterator:
        if n==0:
            d=len(x)
            gram=[[float(65*(i==j)) for i in range(d)] for j in range(d)]
            rhs=[[0.]*d for _ in range(6)]
        n+=1
        avg=sum(q)/len(q);h=avg*(1-avg)
        for i,a in enumerate(x):
            if not a:continue
            t=gram[i];v=a*h
            for j in range(i+1):t[j]+=v*x[j]
            for k,z in enumerate(q):rhs[k][i]+=a*(y-z)
    if n<2000:raise ValueError('Collecting')
    for i,row in enumerate(gram):
        for j in range(i):gram[j][i]=row[j]
    return dict(beta=[r.solve(gram,b) for b in rhs],fit=n)
def variants(t,x,q):
    raw=r.predicted(x,q,t['beta'])
    return [q,raw,r.scale(raw,t['cal'])]
def adjust(t,x,q):
    v=variants(t,x,q)
    return [v[j][i] for i,j in enumerate(t['choice'])]
def winner(row):
    a=[s.report() for s in row]
    return min((j for j,b in enumerate(a) if all(b[k]<=a[0][k] for k in ('brier','loss','ece'))),key=lambda j:a[j]['loss'])
def calibrate(t,iterator):
    bins=[co.defaultdict(lambda:[0,0]) for _ in range(6)]
    n=0
    for _,x,q,y in iterator:
        n+=1
        for p,v in zip(r.predicted(x,q,t['beta']),bins):
            a=v[round(er.logit(p)*1000)];a[0]+=1;a[1]+=y
    if n<400:raise ValueError('Collect calibration')
    t.update(cal=[tr.platt(v)for v in bins],calibration=n)
def weights(t,iterator):
    groups=co.defaultdict(list);allrows=[];s=[[st.Score() for _ in range(3)]for _ in range(6)]
    for key,x,q,y in iterator:
        v=variants(t,x,q)
        for i,row in enumerate(s):
            for a,b in zip(row,v):a.add(b[i],y)
        allrows.append((key,v,y))
    if len(allrows)<400:raise ValueError('Collect weights')
    pick=[winner(v)for v in s]
    for key,v,y in allrows:
        a=[v[j][i] for i,j in enumerate(pick)]
        for k in (key,'all'):groups[k].append((a,y))
    def fit(data):
        y=[b for a,b in data];cols=list(zip(*(a for a,b in data)))
        return tr.mixture([[math.sumprod(a,b)for b in cols]for a in cols],[math.sumprod(a,y) for a in cols])
    t.update(choice=pick,weights={k:fit(z) for k,z in groups.items() if k=='all' or len(z)>=900 and sum(y for _,y in z)>=30},weight_rows=len(allrows))
def select(t,iterator):
    scores=co.defaultdict(lambda:[st.Score(),st.Score()]);n=0
    for k,x,q,y in iterator:
        n+=1
        p=adjust(t,x,q)
        for item,key in zip(scores[k],('all',k)):item.add(math.sumprod(p,t['weights'].get(key,t['weights']['all'])),y)
    if n<400:raise ValueError('Collect selection')
    t.update(regimes=[k for k,v in scores.items()if k in t['weights'] and v[0].n>=400 and winner(v)],selection=n)
def infer(t,key,x,q):
    p=adjust(t,x,q)
    w=t['weights'][key if key in t['regimes'] else 'all']
    return p,w,math.sumprod(p,w)
BLOCKS={'recent':(5,21),'form':(21,29),'venue':(29,30),'team+competition':(30,32),'matchup':(32,35)}
def evaluate(c,ids,lo,hi,model,t,ver):
    stats=[[st.Score()for _ in range(3)]for _ in range(7)]
    baseline=st.Score();diff=co.defaultdict(lambda:[0.,0]);bad=co.defaultdict(lambda:[0,0.,0.,0.])
    ablate={k:st.Score()for k in BLOCKS}
    ng=0;events=0
    for game,day,ground,comp,data in rows(c,ids,lo,hi):
        faults=[];ng+=1
        for i,(inn,j,ph,a,z,x,q,y,*_) in enumerate(data):
            events+=y;key=str(inn)+'/'+ph
            old=math.sumprod(q,model['weights'])
            p,w,new=infer(t,key,x,q)
            raw=r.predicted(x,q,t['beta'])
            for row,b,m,h in zip(stats,q+[old],raw+[math.sumprod(model['weights'],raw)],p+[new]):
                row[0].add(b,y);row[1].add(m,y);row[2].add(h,y)
            baseline.add(model['rate'],y)
            diff[day][0]+=(new-y)**2-(old-y)**2;diff[day][1]+=1
            faults.append([i,p,old,new,y,new-y,(new-y)**2,int(new*20),key])
            for k,(start,end) in BLOCKS.items():
                masked=x[:];masked[start:end]=[0.]*(end-start)
                if k=='venue':masked[35:37]=[0.,0.]
                if k=='form':masked[33]=masked[35]=masked[36]=0.
                if k=='recent':masked[37:39]=[0.,0.]
                ablate[k].add(infer(t,key,masked,q)[2],y)
            for k,name in zip(('phase','venue','competition','batter','bowler'),(key,ground,comp,a,z)):
                if name:
                    b=bad[(k,name)];b[0]+=1;b[1]+=new-y;b[2]+=(new-y)**2;b[3]+=(old-y)**2
        blob=ar.pack(faults)
        with c:c.execute('insert or replace into faults values(?,?,?,?,?,?)',(ver,game,time.time(),len(faults),ar.digest(blob),blob))
    if not baseline.n:raise ValueError('Collect test')
    high=[]
    for kind in ('phase','venue','competition','batter','bowler'):
        v=[[k,b,n,e/n,z/n,y/n]for (k,b),(n,e,z,y)in bad.items() if k==kind and n>=100]
        high+=sorted(v,key=lambda a:-abs(a[3]))[:3]
    return dict(test=baseline.n,events=events,naive=baseline.report(),games=ng,days=len(diff),interval=tr.cluster(list(diff.values())),
        scores=[[s.report() for s in row]for row in stats],masked={k:s.report() for k,s in ablate.items()},review=high)
def cycle(c,g):
    original,shards,games=r.source(g);d=original
    if d[0]<=BASE and d[-1]>'2026-10-31':
        d=('2026-06-30','2026-08-31','2026-09-30','2026-10-31',d[-1])
    signature=r.signature([REV,d,g,games,shards])
    a=c.execute('select id,sha,model,summary,stamp from candidates where g=? order by stamp desc limit 1',(g,)).fetchone()
    if a:
        if a[0]!=ar.digest(a[2]) or a[1]!=a[0]:
            with c:
                c.execute('delete from selected where g=? and prior is null',(g,))
                c.execute('update selected set id=prior,prior=null where g=? and prior is not null',(g,))
            raise ValueError('Integrity')
        prior=json.loads(a[3])
        if prior['signature']==signature:return 'Unchanged'
        if d[:4]==tuple(prior['split'][:4]) and len(games)<=prior['archive']:return 'Collecting'
    if (core.DATA/'server35.flag').exists():return 'Server'
    if d[0]<=BASE or not all(any(x[2]>lo and x[3]<=hi for x in games) for lo,hi in zip((BASE,*d),d)):return 'Collecting'
    v,m,ids=build(c,g,d[-1])
    t=train(cases(c,ids,BASE,d[0]))
    calibrate(t,cases(c,ids,*d[:2]))
    weights(t,cases(c,ids,*d[1:3]))
    select(t,cases(c,ids,*d[2:4]))
    t.update(group=g,cut=d[-1],base=v,signature=signature,schema=REV)
    blob=ar.pack(t);ver=ar.digest(blob)
    summary=evaluate(c,ids,d[3],d[4],m,t,ver)
    if r.source(g)!=(original,shards,games):raise ValueError('New revision')
    summary.update({k:v for k,v in t.items() if k not in ('cal','beta')},version=ver,split=d,archive=len(games))
    with c:
        c.execute('insert into candidates values(?,?,?,?,?,?,?,?,?)',(ver,g,time.time(),v,d[-1],signature,ver,blob,json.dumps(summary,allow_nan=False)))
        c.execute('insert or replace into selected values(?,?,?)',(g,ver,a[0]if a else None))
    return 'Completed'
def run(groups=None):
    if not LOCK.acquire(False):return 'Busy'
    try:
        if (core.DATA/'server35.flag').exists():return 'Server'
        with closing(storage())as c:
            for g in groups or GROUPS:
                with c:c.execute('insert or replace into progress values(?,?,?)',(g,time.time(),'Checking'))
                try:state=cycle(c,g)
                except Exception as exc:
                    state='Retry '+type(exc).__name__
                    with c:c.execute('insert or replace into progress values(?,?,?)',(g,time.time(),state))
                    raise
                with c:c.execute('insert or replace into progress values(?,?,?)',(g,time.time(),state))
        return 'Checked'
    finally:LOCK.release()


def tick():
    import worker
    if worker.offline() or (core.DATA/'server35.flag').exists():return dict(state='Offline or server')
    with core.db()as c:
        if c.execute('select paused from live_controls').fetchone()[0]:return dict(state='Paused')
    try:
        import training35,manager35
        with manager35.guard():
            state=run()+' / '+training35.run()
    except Exception as exc:state='Retry '+type(exc).__name__
    LAST.update(state=state,at=time.time())
    return dict(LAST)
def report():
    if not (core.DATA/'evolution35.db').is_file():return {}
    with closing(storage(True))as c:
        groups=[]
        for v,raw,summary in c.execute('select id,model,summary from candidates join selected using(id,g) order by g'):
            if ar.digest(raw)!=v:continue
            groups.append(json.loads(summary))
        return dict(groups=groups,progress=c.execute('select * from progress order by g').fetchall(),last=dict(LAST),
            receipts=c.execute('select sum(n) from faults join selected using(id)').fetchone()[0],
            stored=c.execute('select sum(n) from samples').fetchone()[0])
def shadow(g,day,balls,s,site,obs,state,now):
    if g not in GROUPS or not (core.DATA/'evolution35.db').is_file():return
    with closing(storage(True))as c:
        row=c.execute('select id,stamp,cut,model from candidates join selected using(id,g) where g=?',(g,)).fetchone()
    if not row or row[1]>now or day<=row[2]:return
    ver,stamp,cut,blob=row
    if ar.digest(blob)!=ver:raise ValueError('Artifact')
    t=ar.unpack(blob)
    if (t['schema'],t['group'],t['cut'])!=(REV,g,cut):return
    with closing(ar.connect(core.DATA,True))as db:
        if ar.read(db,'blocked') or ar.read(db,'protocol')!=f.REV:return
    m=sx.cached(core.DATA,t['base'])[0]
    if m['group']!=g or m['through']>BASE or obs[1] not in m['dist']:return
    history=Prefix()
    for b in balls:history.add(b)
    a,_,z=s.pair
    with world.database()as src:profiles=(r.prior(src,g,day,a,'bat'),r.prior(src,g,day,z,'bowl'))
    x=inputs(m,s,site,obs,history,profiles)
    q=sx.adjust(sx.raw(m,obs,s,site)[0],m['coeff'])
    key=str(s.i)+'/'+obs[1]
    p,w,new=infer(t,key,x,q)
    return dict(version=ver,trained=stamp,cut=cut,day=day,built=time.time(),weight=0,state=state,p=p,weights=w,
        blend=new,control=q,regime=key if key in t['regimes'] else 'all',features=x,source=t['base'])

