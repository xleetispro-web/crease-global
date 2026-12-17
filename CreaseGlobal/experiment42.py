"""Bounded development experiments. No part-3 records, labels or final-score selection.
The immutable references identify the exact chronological inputs used by the existing six votes.
"""
import collections as co, json, statistics, hashlib, math,time
import archive29 as ar,cycle38 as cy,prior39 as pr,timeline38 as tl,memory37 as m
from engine_rules import logit,sigmoid
from study32 import Score
from train29 import platt
REV='development-42a'
NAMES=['Gradient Boosting','Bayesian','Sequential','State Bootstrap','Context Intelligence','Sixth Sense AI','Combined']
# Each column is calculated only from information available at the previous delivery.
FEATURES=['career','last3','last5','last10','last20','last50','6 months','12 months','24 months',
 'duel career','duel recent','league','venue','league venue','season','pressure','stand','behaviour',
 'vote spread','ground interaction','form interaction','duel interaction','pressure interaction',
 'pitch observation','weather spread','prior contact','season form']
BLOCKS={'form':([1,2],(0,),(1,2,3,4,5,6,7,8,26),20),
        'duel':([2,5],(3,6,8),(9,10),21),
        'league':([6,14],(11,14),(12,13),19),
        'pressure':([11,13],(15,),(16,),22)}
def parts(rows):
    # Reserve a chronological fit and calibration segment inside the development data.
    # Very long formats are capped at whole matches, never sampled by actual outcome.
    a=[r for r in rows if r['part']==1]
    b=[r for r in rows if r['part']==2]
    if len(a)<5 or len(b)<4:return
    d=a[int(len(a)*.65)]['day']
    fit=[r for r in a if r['end']<d][-32:]
    cal=[r for r in a if r['day']>=d][:18]
    test=b[:40]
    if min(len(fit),len(cal))<2:return
    m.check(max(x['end']for x in fit)<min(x['day']for x in cal))
    m.check(max(x['end']for x in cal)<min(x['day']for x in test))
    m.check(len(set(x['game']for x in fit+cal+test))==len(fit+cal+test))
    if sum(r['n']for r in fit+cal+test)>34000:
        return fit[:9],cal[:5],test[:10]
    return fit,cal,test

def sources(c,g):
    z=c.execute("""select e.id,e.sha,e.artifact,j.ref from experiment39 e join jobs38 j on j.id=e.ref
        where e.finished is not null and e.g=? order by e.finished desc limit 1""",(g,)).fetchone()
    if not z:return
    rows=c.execute("""select u.game,u.part,u.sig,u.n,b.id,b.version,b.g,b.day,b.end,b.comp,b.site
        from usage37 u join matrix a on a.sig=u.sig join books b on b.version=a.version join current37 w on w.id=+b.id
        where u.run=? and u.part in (1,2) and b.provider='Cricsheet' order by b.day,b.game""",(z['ref'],)).fetchall()
    split=parts(rows)
    if not split:return
    m.check(ar.digest(z['artifact'])==z['sha'])
    # Only prior snapshots are used. No stored learned corrections, selection or test scores.
    levels=ar.unpack(z['artifact'])['levels']
    refs=[[r['sig']for r in batch]for batch in split]
    return m.ident([REV,z['sha'],refs]),split,levels

def form(c,pid,role,r,season):
    if not pid:return (0.,)*10
    seq=[]
    for end,comp,st,raw in c.execute("""select b.end,b.comp,l.season,p.stats from people p
       cross join books b on b.id=p.id cross join current37 w on w.id=+b.id
       left join league39 l on l.id=b.id where p.pid=? and b.g=? and b.end<? and b.provider='Cricsheet'
       order by b.end,b.game""",(pid,r['g'],r['day'])):
        z=json.loads(raw);n,y=(z[0],z[5])if role==0 else (z[8],z[11])
        if n:seq.append((end,n,y,bool(st and st==season and comp==r['comp'])))
    def risk(series,anchor):
        return (sum(t[2] for t in series)+100*anchor)/(sum(t[1]for t in series)+100)
    full=risk(seq,.04)
    windows=[seq[-k:]for k in (3,5,10,20,50)]
    for k in (6,12,24):
        cut=tl.back(r['day'],k)
        windows.append([x for x in seq if tl.ordinal(x[0])>=cut])
    windows.append([x for x in seq if x[3]])
    return (20*(full-.04),*[20*(risk(v,full)-full)for v in windows])

def samples(c,batch,levels,stop):
    records=[]
    for r in batch:
        if stop():raise InterruptedError()
        m.check(r['part'] in (1,2))
        meta=levels[r['game']]
        m.check(meta['before']==r['day'])
        # This experiment is scoped to durable scorebook facts. No reuse of expired third-party fields.
        book=m.decoded(c.execute('select hash,body from books where id=?',(r['id'],)).fetchone())
        rows=cy.matrix(c,r);view=cy.cached(c,r);cache={}
        def get(pid,k):
            if (pid,k)not in cache:cache[pid,k]=form(c,pid,k,r,meta['season'])
            return cache[pid,k]
        for row,v,t in pr.positions(book,rows,meta,view):
            inn,j,phase,bat,bowl,x,q,y=row
            m.check(y in (0,1) and len(q)==6 and all(0<a<1 for a in q))
            a=[u+w for u,w in zip(get(bat,0),get(bowl,1))]
            pair=view['duels'].get((bat or '')+'/'+(bowl or ''),[0.]*4)
            ground=view['ground'][str(inn)][1]
            f=(*a[:9],pair[0],pair[1],t[3],ground,t[7],t[11],t[17],t[19],
               t[22]+t[23],t[26],ground*t[3],a[0]*a[3],a[3]*pair[1],t[17]*t[19],
               0.,0.,0.,a[9])
            # No technical, pitch or forecast effect credited without source-specific permission.
            records.append((r['game'],r['day'],r['comp'],phase,y,q,f))
    m.check(len(records)==sum(r['n']for r in batch))
    return records
def metrics(pred):
    z=Score()
    for p,y in pred:z.add(p,y)
    return z.report()
def fit(rows):
    # Shrunk independent residual slopes for a small, fixed screening grid.
    n=len(FEATURES)
    num=[0.]*n;den=[15.]*n;count=[0]*n
    for *_,y,q,x in rows:
        p=sum(q)/6
        for j,v in enumerate(x):
            if v:
                num[j]+=v*(y-p);den[j]+=p*(1-p)*v*v;count[j]+=1
    return [max(-1.,min(1.,a/b))if k>=100 else 0. for a,b,k in zip(num,den,count)],count
def delta(w,x,cols):
    return max(-1.,min(1.,sum(w[j]*x[j] for j in cols)))
def paired(diff,tests=1):
    n=sum(v[0]for v in diff.values());k=len(diff)
    if not n:return [0,None,None,None]
    mu=sum(v[1]for v in diff.values())/n
    if k<12:return [k,mu,None,None]
    radius=statistics.NormalDist().inv_cdf(1-.025/tests)*math.sqrt(k/(k-1)*sum((d-mu*b)**2 for b,d in diff.values()))/n
    return [k,mu,mu-radius,mu+radius]
def evaluate(fitrows,cal,val,stop=lambda:False):
    m.check(max(r[1]for r in fitrows)<min(r[1]for r in cal) and max(r[1]for r in cal)<min(r[1]for r in val))
    w,active=fit(fitrows)
    hist=[co.defaultdict(lambda:[0,0])for _ in range(6)]
    for *_,y,q,x in fitrows:
        for i,p in enumerate(q):
            k=hist[i][round(1000*logit(p))];k[0]+=1;k[1]+=y
    coeff=[platt(x)for x in hist]
    def corrected(q):return [sigmoid(a+b*logit(p))for (a,b),p in zip(coeff,q)]
    # Entire choice including the context-specific selector is frozen on the middle segment.
    groups=co.defaultdict(lambda:[Score() for _ in range(12)])
    for game,d,comp,ph,y,q,x in cal:
        out=[*q,*corrected(q)]
        for tag in ('all',ph):
            for s,p in zip(groups[tag],out):s.add(p,y)
    def best(tag,n):
        r=groups[tag]
        if r[0].n<600:r=groups['all']
        return min(range(n),key=lambda i:(r[i].brier,r[i].loss))
    base=best('all',6)
    use={k:best(k,12)for k in groups}
    windows=range(1,9)
    def assess(j):
        return sum((sigmoid(logit(q[base])+delta(w,x,[0,j]))-y)**2 for *_,y,q,x in cal)
    recent=min(windows,key=assess)
    grid={'control':(), 'career':(0,), 'recency':(0,recent), 'static matchup':(9,), 'evolving matchup':(9,10),
          'global venue':(12,), 'league venue':(11,12,13), 'season':(11,12,13,14), 'behaviour':(17,18)}
    for name,(_,left,right,j)in BLOCKS.items():
        if name=='form':right=(recent,26)
        for suffix,cols in [(' left',left),(' right',right),(' joint',(*left,*right,j))]:grid[name+suffix]=cols
    choice=min(grid,key=lambda k:sum((sigmoid(logit(q[base])+delta(w,x,grid[k]))-y)**2 for *_,y,q,x in cal))
    frozen=dict(rev=REV,columns=FEATURES,slopes=w,support=active,coeff=coeff,engine=base,selector=use,
        selected=choice,grid=grid,recent=FEATURES[recent])
    seal=m.ident(frozen)
    scorers={k:Score() for k in grid}
    old=[Score()for _ in range(7)];after=[Score()for _ in range(7)]
    held=co.defaultdict(lambda:co.defaultdict(lambda:[0,0.]))
    slices=co.defaultdict(lambda:[Score()for _ in range(8)])
    for step,(game,d,comp,ph,y,q,x)in enumerate(val):
        if step%256==0 and stop():raise InterruptedError()
        corr=corrected(q);selected=(*q,*corr)[use.get(ph,use['all'])]
        for a,p in zip(old,[*q,q[base]]):a.add(p,y)
        for a,p in zip(after,[*corr,selected]):a.add(p,y)
        for label in ('phase/'+ph,'league/'+comp):
            for a,p in zip(slices[label],[*q,q[base],selected]):a.add(p,y)
        losses={}
        for k,cols in grid.items():
            p=sigmoid(logit(q[base])+delta(w,x,cols))
            scorers[k].add(p,y);losses[k]=(p-y)**2
        def add(k,v):
            cell=held[k][d];cell[0]+=1;cell[1]+=v
        for k,a in losses.items():add(k,a-losses['control'])
        for k in BLOCKS:add('interaction '+k,losses[k+' joint']-losses[k+' left']-losses[k+' right']+losses['control'])
        add('phase selector',(selected-y)**2-losses['control'])
    m.check(m.ident(frozen)==seal)
    scores={k:v.report() for k,v in scorers.items()}
    contrasts={k:paired(v,len(held)*10)for k,v in held.items()}
    findings={}
    for k,v in slices.items():
        if v[0].n<100:continue
        vals=[s.report()for s in v]
        findings[k]=dict(n=vals[0]['n'],best=NAMES[min(range(6),key=lambda i:v[i].brier)],metrics=vals)
    return dict(model=frozen,digest=seal,old=[x.report()for x in old],new=[x.report()for x in after],arms=scores,
       contrasts=contrasts,slices=findings,parts=[len(x) for x in (fitrows,cal,val)],weight=0)
def run(c,g,sig,stop):
    started=time.monotonic();src=sources(c,g)
    if not src or src[0]!=sig:raise ValueError('Superseded input')
    _,split,levels=src
    data=[samples(c,rows,levels,stop)for rows in split]
    report=evaluate(*data,stop)
    report.update(times=[[min(r['day']for r in rows),max(r['end']for r in rows)]for rows in split],
       seconds=time.monotonic()-started,inputs=sig,source='Cricsheet',group=g,
       cases=[[(r['game'],r['sig']) for r in rows]for rows in split])
    return report
