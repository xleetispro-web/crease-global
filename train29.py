"""Background only. Expanding origin, disjoint match dates, separate calibration and testing."""
import time,hashlib,math,random,json,statistics
from collections import defaultdict,Counter
from contextlib import closing
import core,world,make_data,engine_train,engine_rules as er,features29 as f,archive29 as ar,six29 as six
FOLDS=(('2024-12-31','2025-06-30','2025-12-31'),('2025-06-30','2025-12-31','2026-12-31'))
LABELS=(*f.NAMES,'Combined','Phase','Pooled')
def merge(db,group,end):
    tables=f.empty();total=0
    for row in db.execute('select rows,hash,data from shards where cohort=? and cut<=? order by cut,id',(group,end)):
        if ar.digest(row[2])!=row[1]:raise ValueError('Shard integrity')
        for t,part in zip(tables,ar.unpack(row[2]),strict=True):
            for k,v in part.items():
                if k in t:t[k]=[a+b for a,b in zip(t[k],v,strict=True)]
                else:t[k]=v
        total+=row[0]
    if total<5000:return
    hist,roles,seqs,states,ctx,sense,dist,over=tables
    if sense['*'][0]!=total or sum(v[0] for v in hist.values())!=total:raise ValueError('Count mismatch')
    rate=sense['*'][1]/total
    trees=engine_train.boost({tuple(ord(a)-65 for a in x):v for x,v in hist.items()},rate)
    # Whole matches share one deterministic hash bucket. Bootstrap buckets rather than balls.
    rng=random.Random(2901);draws=[[rng.randrange(12) for _ in range(12)] for _ in range(96)]
    by=defaultdict(dict);boot={}
    for k,pair in states.items():
        label,idx=k.split('#');by[label][int(idx)]=pair
    for k,cells in by.items():
        prior=six.rate(sense,k.split('/')[0],rate,200)
        sims=[]
        for sample in draws:
            n=y=0
            for j in sample:
                a,b=cells.get(j,(0,0));n+=a;y+=b
            sims.append((y+250*prior)/(n+250))
        sims.sort();boot[k]=[statistics.mean(sims),sims[2],sims[-3]]
    support=[total,sum(v[0] for k,v in roles.items() if ':' in k),sum(v[0] for v in seqs.values())//3,
       sum(v[0] for v in states.values()),sum(v[0] for k,v in ctx.items() if k.startswith('v')),sense['*'][0]]
    return dict(revision=f.REV,group=group,fit_end=end,rate=rate,trees=trees,roles={k:v for k,v in roles.items() if ':' not in k or v[0]>=2},
        seqs=seqs,boot=boot,context=ctx,six=sense,dist=dist,over=over,total=total,support=support)
def stream(db,src,pin,group,lo,hi):
    for game in db.execute("""select * from audited where cohort=? and day>? and end<=? and excluded='' order by day,game""",(group,lo,hi)):
        sha,obj=ar.source(src,pin,game['game'])
        if game['sha']!=sha:raise ValueError('Mutation')
        parts=list(f.events(obj))
        yield game,obj['info'],parts
def steps(game,info,parts):
    fmt=game['cohort'].split('/')[0]
    for i,(summ,balls,_) in enumerate(parts,1):
        s=f.State(fmt,i,parts[0][0][1]+1 if i==2 and f.config(fmt) else None)
        ctx=six.context(game['ground'],game['competition'],summ[0],i,info.get('toss',{}).get('winner'))
        limits=f.targets(balls,s.unit)
        for j,b in enumerate(balls):
            yield s,ctx,b,j+1,limits
            s.update(b)
def mixture(gram,rhs,omit=-1):
    allowed=[j for j in range(6) if j!=omit]
    first=min(allowed,key=lambda j:gram[j][j]-2*rhs[j])
    w=[float(i==first) for i in range(6)]
    for _ in range(200):
        grad=[math.sumprod(x,w)-y for x,y in zip(gram,rhs)]
        j=min(allowed,key=grad.__getitem__)
        gap=math.sumprod(w,grad)-grad[j]
        if gap<1e-10:break
        direction=[(i==j)-a for i,a in enumerate(w)]
        den=math.sumprod(direction,[math.sumprod(direction,row) for row in gram])
        step=min(1.,gap/max(den,1e-14))
        w=[x+step*v for x,v in zip(w,direction)]
    return w
def platt(series):
    # Aggregated logits give bounded memory. Monotonicity and identity shrinkage are fixed before testing.
    a=0.;b=1.
    for _ in range(10):
        ga=-5*a;gb=50*(1-b);aa=5.;ab=0.;bb=50.
        for k,(n,y) in series.items():
            x=k/1000;q=er.sigmoid(a+b*x);h=n*q*(1-q)
            ga+=y-n*q;gb+=(y-n*q)*x;aa+=h;ab+=x*h;bb+=x*x*h
        det=aa*bb-ab*ab
        a+=(ga*bb-gb*ab)/det;b+=(gb*aa-ga*ab)/det
    return [a,b] if 0<b<=4 else [0.,1.]
def calibrate(m,stream,cut):
    from array import array
    cache=array('d');bins=[defaultdict(lambda:[0,0]) for _ in range(6)]
    gn=hit=count=free=0;run_num=run_den=over_num=over_den=0.
    for game,info,parts in stream:
        gn+=1
        for s,ctx,b,pos,bounds in steps(game,info,parts):
            if s.free:free+=1;continue
            obs=s.features();ph=obs[1];mom,sit=obs[-2:]
            if ph not in m['dist']:continue
            votes,_=six.raw(m,obs,s,ctx)
            y=b['wicket'];count+=1;hit+=y
            cache.extend(votes);cache.append(y)
            for x,series in zip(votes,bins):
                a=series[round(1000*er.logit(x))];a[0]+=1;a[1]+=y
            base,alt=six.run_rates(m,ph,mom,sit)
            idx=f.RUN.get(b['runs'],6)
            for j in range(7):
                z=alt[j]-base[j];run_num+=z*((idx==j)-base[j]);run_den+=z*z
            stop=s.n+s.unit-s.n%s.unit
            if s.cfg and stop<s.cfg[0] and (ref:=six.over_rates(m,ph,mom)):
                z=ref[1][1]-ref[0][1]
                over_num+=z*(f.tail(bounds,stop,s.unit)[1]-ref[0][1]);over_den+=z*z
    if count<2500 or hit<40 or gn<8:return False
    coef=[platt(t) for t in bins];gram=[[0.]*6 for i in range(6)];rhs=[0.]*6
    for k in range(0,len(cache),7):
        votes=six.adjust(cache[k:k+6],coef);y=cache[k+6]
        for j,x in enumerate(votes):
            rhs[j]+=y*x
            row=gram[j]
            for i,v in enumerate(votes):row[i]+=x*v
    bound=lambda x,y:max(0.,min(1.,x/y)) if y else 0.
    m.update(through=cut,coeff=coef,weights=mixture(gram,rhs),ablated=[mixture(gram,rhs,k) for k in range(6)],
        calibration=count,cal_matches=gn,cal_free=free,run_mix=bound(run_num,run_den),over_mix=bound(over_num,over_den))
    m['versions']=[ar.digest(ar.pack([f.REV,m['group'],cut,m[k],m['rate'],m['coeff'][i]])) for i,k in enumerate(('trees','roles','seqs','boot','context','six'))]
    return True

class Score:
    def __init__(self):
        self.n=self.y=0;self.b=self.loss=self.pp=0.;self.hit=0;self.bins=[[0,0.] for _ in range(10)]
    def add(self,p,y):
        self.n+=1;self.y+=y;self.b+=(p-y)**2;self.pp+=p;self.hit+=int((p>=.5)==bool(y))
        self.loss-=math.log(max(1e-12,p if y else 1-p))
        k=self.bins[min(9,int(10*p))];k[0]+=1;k[1]+=p-y
    def result(self,base=None):
        n=self.n
        if not n:return {}
        return dict(n=n,events=self.y,brier=self.b/n,logloss=self.loss/n,bias=(self.pp-self.y)/n,
            hit=self.hit/n,ece=sum(abs(x[1]) for x in self.bins)/n,skill=1-self.b/base.b if base and base.b else None)
def cluster(pairs):
    if len(pairs)<2:return None
    rng=random.Random(29)
    samples=[]
    for i in range(600):
        d=rng.choices(pairs,k=len(pairs));samples.append(sum(x for x,n in d)/sum(n for x,n in d))
    samples.sort()
    return [samples[15],samples[584]]
def evaluate(m,source):
    allscores=[Score() for _ in LABELS];rawscores=[Score() for _ in f.NAMES]
    dropped=[0.]*6;phase=defaultdict(lambda:[Score() for _ in LABELS]);details={};season={}
    scenarios=defaultdict(lambda:[0]+[0.]*7)
    n=free=miss=0;run_b=run_ref=run_loss=run_hit=0.;over=Score();over_ref=Score();mae=0.
    for game,info,parts in source:
        wpl=game['competition']==f.WPL and game['day'].startswith('2026')
        key=game['game'];stats=[Score() for _ in LABELS];receipts=[]
        for state,ctx,ball,position,bounds in steps(game,info,parts):
            obs=state.features();ph=obs[1];mom,sit=obs[-2:]
            if ph not in m['dist'] or state.free:
                if wpl:receipts.append([state.i,position,ball['runs'],ball['wicket'],None])
                free+=int(state.free);miss+=int(not state.free);continue
            raw,ref=six.raw(m,obs,state,ctx)
            votes=six.adjust(raw,m['coeff']);combined=math.sumprod(votes,m['weights'])
            y=ball['wicket'];values=(*votes,combined,ref,m['rate'])
            for j,p in enumerate(values):
                allscores[j].add(p,y);stats[j].add(p,y);phase[ph][j].add(p,y)
            for j,score in enumerate(rawscores):
                score.add(raw[j],y);dropped[j]+=(math.sumprod(votes,m['ablated'][j])-y)**2
            p,q=six.run_rates(m,ph,mom,sit)
            idx=f.RUN.get(ball['runs'],6);n+=1
            run_b+=1-2*q[idx]+math.sumprod(q[:7],q[:7]);run_ref+=1-2*p[idx]+math.sumprod(p[:7],p[:7])
            run_loss-=math.log(max(1e-12,q[idx]));run_hit+=max(range(7),key=q.__getitem__)==idx
            stop=state.n+state.unit-state.n%state.unit
            if state.cfg and stop<state.cfg[0] and (rates:=six.over_rates(m,ph,mom)):
                future,hit=f.tail(bounds,stop,state.unit)
                over.add(rates[1][1],hit);over_ref.add(rates[0][1],hit);mae+=abs(future-rates[1][0])
            if wpl:
                receipts.append([state.i,position,ball['runs'],y,values,q[:7],state.n,ph,state.score,state.lost])
            if game['day']>='2026':
                for kind,token in [('batter',state.pair[0]),('bowler',state.pair[2]),('venue',game['ground']),('competition',game['competition'])]:
                    if not token:continue
                    r=scenarios[(kind,token)];r[0]+=1
                    for i in range(7):r[i+1]+=(values[i]-y)**2
        if stats[0].n:details[key]=[game['day'],stats[0].n,stats[0].y,[x.b for x in stats],[x.loss for x in stats]]
        if wpl:season[key]=dict(teams=info['teams'],date=game['day'],ground=game['ground'],score=[t[0] for t in parts],attempts=game['attempts'],receipts=receipts)
    if n==0:return None
    def report(g):return {name:x.result(g[7]) for name,x in zip(LABELS,g)}
    changes=defaultdict(lambda:[0.,0])
    for day,num,y,losses,_ in details.values():
        changes[day][0]+=losses[6]-losses[7];changes[day][1]+=num
    conditions=[]
    for kind in ('competition','venue','batter','bowler'):
        for (what,name),v in sorted(((k,v) for k,v in scenarios.items() if k[0]==kind and v[0]>=80),key=lambda x:-x[1][0])[:16]:
            conditions.append([kind,name,v[0],*[x/v[0] for x in v[1:]]])
    rep=dict(scores=report(allscores),phases={k:report(x) for k,x in phase.items()},raw=[x.result() for x in rawscores],
        ablation=[(v-allscores[6].b)/n for v in dropped],ci=cluster(list(changes.values())),dates=len(changes),
        test=n,matches=len(details),free=free,unsupported=miss,runs=dict(n=n,brier=run_b/n,baseline=run_ref/n,loss=run_loss/n,hit=run_hit/n),
        nextover=dict(prob=over.result(over_ref),baseline=over_ref.result(),mae=mae/over.n if over.n else None),
        conditions=conditions,fit=m['total'],support=m['support'],cal=m['calibration'],cal_games=m['cal_matches'],weights=m['weights'],
        versions=m['versions'],run_mix=m['run_mix'],over_mix=m['over_mix'],fit_end=m['fit_end'],through=m['through'])
    return rep,details,season

def build(data,budget=1400,verbose=False):
    from feedback28 import memory
    t=time.time();cpu=time.process_time()
    with closing(ar.connect(data)) as db,world.database() as src,make_data.database() as pin:
        if not ar.read(db,'progress')['complete']:return
        groups=sorted([x[0] for x in db.execute("select distinct cohort from shards")],key=lambda x:(x!='T20/female',x))
        for group in groups:
            for fit,cal,test in FOLDS:
                job=group+'@'+cal
                if ar.read(db,job):continue
                wall=time.time()
                m=merge(db,group,fit)
                result=None
                if m and calibrate(m,stream(db,src,pin,group,fit,cal),cal):
                    result=evaluate(m,stream(db,src,pin,group,cal,test))
                with db:
                    if result:
                        rep,details,season=result
                        blob=ar.pack(m);version=ar.digest(blob)
                        rep['seconds']=round(time.time()-wall,2)
                        db.execute('insert or ignore into models values(?,?,?,?,?,?,?,?,?)',(group,cal,version,time.time(),m['total'],m['calibration'],rep['test'],blob,ar.pack(rep)))
                        db.executemany('insert or ignore into validation29 values(?,?,?)',[(k,version,ar.pack(v)) for k,v in details.items()])
                        db.executemany('insert or ignore into league values(?,?,?)',[(k,version,ar.pack(v)) for k,v in season.items()])
                        db.execute('insert into lifecycle values(?,?,?,?)',(time.time(),group,version,'Shadow only'))
                        status=dict(version=version,n=rep['test'])
                    else:status=dict(held='Insufficient dated training, calibration or comparison support')
                    ar.save(db,job,status)
                    ar.save(db,'fit',dict(at=time.time(),job=job,complete=False,peak=memory(),elapsed=time.time()-t,cpu=time.process_time()-cpu))
                if verbose:print(job,status,round(time.time()-t,2),flush=True)
                if time.time()-t>budget:return
        with db:
            prev=ar.read(db,'fit')
            if not prev or not prev['complete']:ar.save(db,'fit',dict(at=time.time(),complete=True,peak=memory(),elapsed=time.time()-t,cpu=time.process_time()-cpu))
if __name__=='__main__':build(core.DATA,verbose=True)
