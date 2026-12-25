"""Robust online research, frozen reference → feature receipts → fit → calibrate → mix → test.
No future positions in inputs. Fixed benchmark and the forward reserve are isolated."""
from contextlib import closing
import collections as co,math,json,sqlite3,time,hashlib,statistics,datetime as dt
import memory37 as m,features29 as f,archive29 as ar,study32 as st,train29 as tr,engine_rules as er
import core,six29 as sx,evolution35 as ev,history36 as hist,research34 as r,loop29
from memory37 import check,ident,event
REV='role-path-37a'
BASE='2025-12-31'
LABELS=(*f.NAMES,'Combined')
def init(c):
    c.executescript("""
    create table if not exists matrix(game,sig primary key,g,day,end,version,n,stamp,sha,body);
    create index if not exists sample37 on matrix(g,day,game);
    create table if not exists usage37(run,game,sig,part,n,primary key(run,game)) without rowid;
    create table if not exists anchors(g primary key,ver);
    create table if not exists watch37(id primary key,g,stamp,verdict,record);
    create table if not exists tests37(id primary key,g,run,kind,label,hypothesis,stamp);
    """)
def base_versions(db):
    if ar.read(db,'blocked') or ar.read(db,'protocol')!=f.REV or not(ar.read(db,'progress')or{}).get('complete'):raise ValueError('Archive check')
    result={}
    for g,ver in db.execute('select cohort,version from models where fold=? order by stamp',(BASE,)):result.setdefault(g,ver)
    return result
def reserve(c):
    if not (core.DATA/'deep36.db').exists():return False
    with closing(hist.connect(True)) as d:
        return bool(d.execute("select 1 from seal where decision='Frozen for independent review'").fetchone())
def prior(c,g,day,pid):
    if not pid:return [0.]*8
    # Stats by actual dismissed player, not simply wickets while on strike.
    data=c.execute("""select p.stats from people p cross join books b on p.id=b.id cross join current37 a on a.id=p.id
     where p.pid=? and b.g=? and b.end<? and b.provider='Cricsheet' order by b.end desc,b.game desc limit 24""",(pid,g,day))
    rows=[json.loads(z[0]) for z in data]
    if not rows:return [0.]*8
    v=list(map(sum,zip(*rows)));n=v[0];b=v[8]
    recent=rows[:5];x=list(map(sum,zip(*recent)))
    shift=lambda i,j: (x[i]+1)/(x[j]+25)-(v[i]+1)/(v[j]+25)
    return [20*(v[5]-.04*n)/(n+60),20*(v[16]-.012*n)/(n+60),3*(v[6]-.35*n)/(n+40),15*shift(5,0),
            20*(v[11]-.04*b)/(b+60),20*(v[14]-.012*b)/(b+60),5*(v[13]-.045*b)/(b+40),15*shift(11,8)]
def contextual(c,g,day,site):
    # Ground scoring and dismissal history is a venue proxy only. Timed pitch evidence stays separate.
    earlier=c.execute("""select b.body,b.hash from books b join current37 a on a.id=+b.id where site=? and g=? and end<? and provider='Cricsheet'
      order by end desc,b.game desc limit 10""",(site,g,day))
    y=outs=n=0
    for row in earlier:
        for _,runs,legal,w,_ in m.decoded(row):
            y+=runs;outs+=w;n+=legal
    weather=c.execute("""select features from facts where site=? and day=? and kind='weather' and received<? order by received desc limit 1""",
        (site,day,dt.datetime.fromisoformat(day+'T00:00:00+00:00').timestamp()-14*3600)).fetchone()
    return [(y-1.25*n)/(n+200),20*(outs-.045*n)/(n+200)],json.loads(weather[0]) if weather else None
def commentary(c,day):
    # Never backdate a retrospectively collected annotation.
    stop=dt.datetime.fromisoformat(day+'T00:00:00+00:00').timestamp()-14*3600
    records=co.Counter()
    for a,z,tags in c.execute("""select p.pid,p.bowler,p.features from facts p join books b on b.version=p.version
        join current37 l on l.id=+b.id where p.kind='commentary' and p.received<? and p.day<?""",(stop,day)):
        tags=json.loads(tags)['literal']
        records[a,'bat']+=int('contact/miss'in tags or 'contact/poor'in tags)
        records[z,'bowl']+=int(any(t.startswith(('variation/','length/','movement/'))for t in tags))
    return records
class Prefix:
    def __init__(self):
        self.balls=co.Counter();self.pairs=co.Counter();self.bound=co.Counter();self.dot=co.Counter()
        self.tail=co.deque(maxlen=8)
    def add(self,b):
        a,z=b.get('batter_id'),b.get('bowler_id')
        self.balls[a]+=int(not b.get('wide'));self.pairs[a,z]+=1
        self.bound[a]+=int(b.get('bat')in (4,6)and not b.get('non_boundary'))
        self.dot[z]+=int(b['runs']==0);self.tail.append((b['runs'],int(b['wicket'])))
    def vector(self,s,profile,venue,met,words):
        a,_,z=s.pair
        old=profile(a)[:4]+profile(z)[4:]
        need=min(4.,(s.target-s.score)/max(1,s.cfg[0]-s.n))if s.target else 0.
        rate=sum(x[0]for x in self.tail)/max(len(self.tail),4)
        x=[1.,s.lost/10,need,int(bool(s.target and s.target-s.score<=6)),s.n/s.cfg[0] if s.cfg else math.log1p(s.n)/7,
          *old,*venue,venue[0]*need,float(self.balls[a]<5),self.bound[a]/(self.balls[a]+4),
          min(self.pairs[a,z],20)/10 if a and z else 0.,min(30,self.dot[z])/12 if z else 0.,rate/2,
          old[1]*old[5],old[3]*need,old[7]*venue[1],float(bool(met)),met[5] if met else 0.,met[2]*venue[0] if met else 0.,
          math.log1p(words[a,'bat']),math.log1p(words[z,'bowl'])]
        return [round(max(-4.,min(4.,v)),5)for v in x]
def delivery(raw):
    a,p,z,ok,v,y,wide,nb,method,victim,bound=raw
    return dict(batter_id=a,bowler_id=z,non_striker_id=p,legal=ok,bat=v,runs=y,wide=wide,noball=nb,
                non_boundary=bool(v in(4,6)and not bound),wicket=int(bool(method)))
def build(c,b,sig,base,ec):
    g=b['g'];day=b['day'];key=b['game'];fmt=g.split('/')[0];frames=m.decoded(b)
    prior_cache={}
    def get(pid):
        if pid not in prior_cache:prior_cache[pid]=prior(c,g,day,pid)
        return prior_cache[pid]
    venue,met=contextual(c,g,day,b['site']);words=commentary(c,day)
    rid=r.signature([ev.REV,base,b['sha'],key,day,b['end']])
    cache=ec.execute("select sha,body from samples where id=?",(rid,)).fetchone()if ec else None
    if cache:
        check(ar.digest(cache[1])==cache[0])
        ground,comp,data=ar.unpack(cache[1])
        check((ground,comp)==(b['ground'],b['comp']))
        qmap={(row[0],row[1]):row for row in data}
    else:
        model=sx.cached(core.DATA,base)[0]
        check(model['group']==g and model['through']<=BASE)
    out=[]
    for inn,(team,runs,n,w,rows) in enumerate(frames,1):
        s=f.State(fmt,inn,frames[0][1]+1 if inn==2 and f.config(fmt)else None)
        prefix=Prefix();site=sx.context(b['ground'],b['comp'],team,inn,None)
        for j,raw in enumerate(rows,1):
            ball=delivery(raw)
            if not s.free:
                if cache:
                    row=qmap.get((inn,j))
                    if row:
                        _,_,ph,a,z,_,q,y,legal,total,lost=row
                        check((a,z,legal,total,lost,y)==(s.pair[0],s.pair[2],s.n,s.score,s.lost,ball['wicket']),'Prefix mismatch')
                    else:q=None
                else:
                    obs=s.features();ph=obs[1];a,_,z=s.pair;y=ball['wicket']
                    q=sx.adjust(sx.raw(model,obs,s,site)[0],model['coeff'])if ph in model['dist']else None
                if q:
                    x=prefix.vector(s,get,venue,met,words)
                    out.append([inn,j,ph,a,z,x,q,y])
            prefix.add(ball);s.update(ball)
    if cache:check(len(out)==len(data))
    blob=ar.pack(out)
    with c:c.execute('insert into matrix values(?,?,?,?,?,?,?,?,?,?)',(key,sig,g,day,b['end'],b['version'],len(out),time.time(),ar.digest(blob),blob))
def plan(c,g,base,opened):
    items=list(c.execute("""select b.id,b.game,b.day,b.end,b.version,b.n,b.site from books b join current37 a on a.id=+b.id
      where b.g=? and provider='Cricsheet' order by b.end,b.game""",(g,)))
    # Include every version that could influence the prior, never a later result.
    chain=hashlib.sha256();i=0;out=[]
    for b in sorted(items,key=lambda x:(x['day'],x['game'])):
        day=b['day']
        # A revised identity can only contribute as a prior after its review day.
        if b['game'] in ('1130677','1229824','1563762') and b['end']>day:continue
        if day<=BASE or not (opened(g,b['end'])if callable(opened)else opened or b['end']<='2026-10-31'):continue
        while i<len(items)and items[i]['end']<day:
            chain.update(items[i]['version'].encode());i+=1
        cutoff=dt.datetime.fromisoformat(day+'T00:00:00+00:00').timestamp()-14*3600
        links=[a[0]for a in c.execute("""select proof from facts where received<? and
            ((kind='weather' and site=? and day=?) or (kind='commentary' and day<?))order by proof""",(cutoff,b['site'],day,day))]
        sig=ident([REV,base,chain.hexdigest(),b['version'],links])
        out.append([b['game'],b['day'],b['end'],b['id'],sig,b['n']])
    return out
def materialize(c,g,items,ver,stop):
    import os
    available=set(v[0]for v in c.execute('select sig from matrix where g=?',(g,)))
    added=0
    with closing(ev.storage(True)if (core.DATA/'evolution35.db').is_file()else sqlite3.connect(':memory:'))as ec:
        for game,day,end,bid,sig,n in items:
            if sig in available:continue
            if stop():return False
            book=c.execute('select * from books where id=?',(bid,)).fetchone()
            build(c,book,sig,ver,ec if (core.DATA/'evolution35.db').is_file()else None)
            added+=1
        if added:
            with c:event(c,'features',g,new_games=added)
    return True

def split(items):
    dates=sorted({z[1]for z in items})
    if len(dates)<12:return None
    cuts=[dates[int(len(dates)*share)]for share in (.55,.7,.85)]
    by=co.defaultdict(list)
    for row in items:
        p=sum(row[1]>=d for d in cuts)
        if p==3 or row[2]<cuts[p]:by[p].append(row)
    if any(sum(row[5]for row in by[i])<minimum for i,minimum in enumerate((2000,450,450,450))):return None
    return cuts,[by[i]for i in range(4)]
def read(c,row):
    b=c.execute('select sha,body from matrix where sig=? and version=(select version from books where id=?)',(row[4],row[3])).fetchone()
    check(b and ar.digest(b[1])==b[0],'Feature receipt')
    return ar.unpack(b[1])
def subset(c,part):
    for row in part:
        for n,j,ph,a,z,x,q,y in read(c,row):yield ph,x,q,y
def fit(rows):
    count=0
    for ph,x,q,y in rows:
        if not count:
            size=len(x);gram=[[float(45*(i==j))for i in range(size)]for j in range(size)];rhs=[[0.]*size for _ in range(6)]
        count+=1
        avg=sum(q)/6;h=avg*(1-avg)
        for i,a in enumerate(x):
            if not a:continue
            t=gram[i];v=a*h
            for j in range(i+1):t[j]+=v*x[j]
            for k,z in enumerate(q):rhs[k][i]+=a*(y-z)
    check(count>=2000,'Insufficient innovations')
    for i in range(size):
        for j in range(i):gram[j][i]=gram[i][j]
    return dict(beta=[r.solve(gram,z)for z in rhs],fit=count)
def target(rows):
    # Identify systematic miscalibration on earlier dates only. Independent dates, conservative family-wise screen.
    for key,days in rows.items():
        n=sum(v[0]for v in days.values())
        if len(days)<16 or n<300:continue
        gaps=[bias/count for count,bias in days.values()]
        avg=statistics.fmean(gaps);se=statistics.stdev(gaps)/math.sqrt(len(days))
        if abs(avg)>max(.002,5.5*se):yield key,n,avg
def features_for(row,book):
    n,j,ph,a,z,x,q,y=row
    return [('batter',a),('bowler',z),('ground',book['site']),('competition',book['comp']),('phase',ph),
            ('weather','small spread'if x[25]<.15 else 'larger spread')if x[24]else ('weather',None),
            ('venue proxy','above reference' if x[13]>0 else 'below reference')if x[13]else ('venue proxy',None)]
def diagnose(c,items):
    # Use only the training window to select targeted corrections.
    acc=co.defaultdict(lambda:co.defaultdict(lambda:[0,0.]))
    for row in items:
        book=c.execute('select comp,site from books where id=?',(row[3],)).fetchone()
        for item in read(c,row):
            delta=item[-1]-sum(item[-2])/6
            for k,x in features_for(item,book):
                if x:
                    v=acc[k,x][row[1]];v[0]+=1;v[1]+=delta
    return sorted(target(acc),key=lambda v:-abs(v[2]))[:6]
def enriched(c,items,targets):
    if not targets:
        yield from subset(c,items);return
    for row in items:
        book=c.execute('select comp,site from books where id=?',(row[3],)).fetchone()
        for item in read(c,row):
            n,j,ph,a,z,x,q,y=item
            fields=dict(features_for(item,book))
            yield ph,x+[int(fields.get(k)==v)for (k,v),_,_ in targets],q,y
def fit_job(c,run,g,base,parts,cut):
    targets=diagnose(c,parts[0])
    t=fit(enriched(c,parts[0],targets));t.update(targets=targets,base=base,group=g,schema=REV,cut=cut)
    ev.calibrate(t,enriched(c,parts[1],targets))
    ev.weights(t,enriched(c,parts[2],targets))
    # Use pooled weights only. A phase weight needs a further independent selection window.
    t.update(regimes=[])
    blob=ar.pack(t)
    with c:
        for (kind,label),n,bias in targets:
            c.execute("insert or ignore into tests37 values(?,?,?,?,?,?,?)",(ident([run,kind,label]),g,run,kind,label,
                       json.dumps(dict(rule='pre-test residual indicator',support=n,bias=bias)),time.time()))
        c.execute("update runs set phase='frozen',updated=?,model=?,hash=? where id=?",(time.time(),blob,ar.digest(blob),run))
        event(c,'freeze',run,worker=__import__('os').getpid(),fit=t['fit'],cal=t['calibration'],weights=t['weight_rows'],targets=len(targets),sha=ar.digest(blob))
def validation(c,run,parts):
    data=c.execute('select * from runs where id=?',(run,)).fetchone()
    check(data['phase']=='frozen' and ar.digest(data['model'])==data['hash'],'Frozen artifact')
    t=ar.unpack(data['model']);base=sx.cached(core.DATA,t['base'])[0]
    size=0;corpus=co.defaultdict(lambda:[0,0.,0.]);scores=[[st.Score() for j in range(3)]for i in LABELS]
    paired=[];dates=set();support=co.Counter()
    for row in parts[3]:
        book=c.execute('select site,comp,version from books where id=?',(row[3],)).fetchone()
        logs=[];day=row[1];dates.add(day)
        for item in read(c,row):
            inn,j,ph,a,z,x,q,y=item
            fields=dict(features_for(item,book))
            if t['targets']:x=x+[int(fields.get(k)==v)for (k,v),_,_ in t['targets']]
            p,w,new=ev.infer(t,ph,x,q);before=math.sumprod(q,base['weights'])
            raw=r.predicted(x,q,t['beta'])
            old=q+[before];un=raw+[math.sumprod(raw,base['weights'])];after=p+[new]
            paired.append([day,row[0],new,before,base['rate'],y])
            for cell,probs in zip(scores,zip(old,un,after,strict=True)):
                for s,v in zip(cell,probs):s.add(v,y)
            for kind,label in fields.items():
                if not label:continue
                support[kind]+=1
                for i,v in enumerate(after):
                    a1=corpus[i,kind,label];a1[0]+=1;a1[1]+=(v-y)**2-(old[i]-y)**2;a1[2]+=v-y
            logs.append([inn,j,y,old,un,after]);size+=1
        blob=ar.pack(logs)
        with c:c.execute("insert or replace into logs values(?,?,?,?,?,'wicket',?,?,?)",(run,row[0],book['version'],day,time.time(),len(logs),ar.digest(blob),blob))
    metrics=[[s.report()for s in series]for series in scores]
    gate=loop29.decision(paired)
    lhs,_,rhs=metrics[-1]
    candidate=gate['action']=='Promote research model' and all(rhs[k]<lhs[k]for k in ('brier','loss'))and rhs['ece']<=lhs['ece']
    decision='Await independent live evidence' if candidate else 'Reject replacement'
    output=dict(n=size,days=len(dates),games=len(parts[3]),fit=t['fit'],cal=t['calibration'],mix=t['weight_rows'],scores=metrics,gate=gate,
        targets=len(t['targets']),selection=t['choice'],weights=t['weights']['all'],support=dict(support),independent=False,customer_weight=0)
    with c:
        c.executemany("insert or replace into faults values(?,?,'wicket',?,?,?,?,?,?)",
          ((run,i,k,label,n,d/n,b/n,'descriptive')for (i,k,label),(n,d,b)in corpus.items()))
        c.execute("update runs set phase='complete',updated=?,report=?,decision=? where id=?",
            (time.time(),json.dumps(output,allow_nan=False),decision,run))
        event(c,'decision',run,worker=__import__('os').getpid(),action=decision,rows=size,production=False)
def evidence_floor(c,g,prev):
    # Estimate usable forecasts per attempt from the previous cohort, maintaining the
    # original safety minimums. Increase minimum batch size for expensive reruns.
    import shutil
    valid,total=c.execute("""select sum(u.n),sum(b.n) from usage37 u join matrix a on a.sig=u.sig
        join books b on b.version=a.version where u.run=?""",(prev['id'],)).fetchone()
    floor=max(1000,math.ceil(1000*(total or 1)/max(1,valid or 0)))
    need=5
    if shutil.disk_usage(core.DATA).free<3*1024**3:need=10
    return need,floor
def trigger_evidence(c,g,prev,parts=None):
    # Count changed feature signatures separately from genuinely new match IDs.
    # Neither count is a receipt of a successful fit or an independent outcome.
    games,attempts=evidence_floor(c,g,prev)
    new=[];arrivals=0
    if parts is not None:
        known=dict(c.execute('select game,sig from usage37 where run=?',(prev['id'],)))
        new=[z for part in parts for z in part if known.get(z[0])!=z[4]]
        arrivals=sum(z[0] not in known for z in new)
    return dict(games=games,attempts=attempts,days=3,found=len(new),n=sum(z[5] for z in new),
        dates=len({z[1] for z in new}),newIDs=arrivals,changed=len(new)-arrivals,previous=prev['id'][:16])

def remember_threshold(c,g,d):
    key='threshold39/'+g
    if m.state(c,key)!=d:
        with c:m.store(c,key,d)

def perform(c,g,items,base,stop,one=False):
    if not items:return 'No eligible positions'
    broken=split(items)
    if not broken:return 'Collecting chronological support'
    cuts,parts=broken
    job=ident([REV,g,base,[[r[4]for r in part]for part in parts]])
    last=c.execute("select * from runs where id=?",(job,)).fetchone()
    if last and last['phase']=='complete':
        check(ar.digest(last['model'])==last['hash'],'Model digest')
        remember_threshold(c,g,trigger_evidence(c,g,last))
        return 'Unchanged'
    if not last:
        prev=c.execute("select *from runs where g=? and phase='complete'order by updated desc limit 1",(g,)).fetchone()
        if prev:
            d=trigger_evidence(c,g,prev,parts)
            remember_threshold(c,g,d)
            if d['found']<d['games'] or d['n']<d['attempts'] or d['dates']<d['days']:return 'Accumulating new games'
        with c:
            trigger=dict(revision=c.execute('select max(id) from revisions').fetchone()[0],facts=c.execute('select count(*)from facts').fetchone()[0],
              cause='Eligible memory changed',pid=__import__('os').getpid(),games=len(items))
            c.execute("insert into runs values(?,?,?,?,'queued',?,?,null,null,null,null)",(job,g,time.time(),time.time(),json.dumps(trigger),json.dumps(cuts)))
            event(c,'queued',job,**trigger)
        return 'Queued'
    phase=last['phase'] if last else 'queued'
    if phase=='queued':
        if not materialize(c,g,items,base,stop):return 'Resuming features'
        with c:
            for i,part in enumerate(parts):
                c.executemany("insert or replace into usage37 values(?,?,?,?,(select n from matrix where sig=?))",((job,row[0],row[4],i,row[4])for row in part))
            c.execute("update runs set phase='features',updated=? where id=?",(time.time(),job))
        phase='features'
        if one:return 'Features'
    if stop():return 'Paused'
    if phase=='features':
        fit_job(c,job,g,base,parts,max(row[2]for row in items))
        if one:return 'Frozen'
    if stop():return 'Paused'
    validation(c,job,parts)
    finished=c.execute("select id from runs where id=? and phase='complete'",(job,)).fetchone()
    if finished:remember_threshold(c,g,trigger_evidence(c,g,finished))
    return 'Evaluated'

