"""Paired temporal challengers. Reuse the fitted 20.17 linear predictors, not their later labels."""
import core,math,json,time,collections as co,os,statistics
import cycle38 as cy,timeline38 as tl,memory37 as m,archive29 as ar,learn37 as l,study32 as st
import research34 as r,engine_rules as er,train29 as tr,evolution35 as ev,loop29
from memory37 import check,event
# Nested models refit on identical fitting positions. Raw base coefficients were fitted on this partition only.
WIDTHS=(6,14,18,22,35)
def stream(c,rows,part,t):
    for rec in rows:
        if rec['part']!=part:continue
        view=cy.cached(c,rec);data=cy.matrix(c,rec)
        for row in data:
            inn,j,ph,a,z,x,q,y=row
            v=tl.vector(view,a,z,inn,x,q)
            if t['targets']:
                fields=dict(l.features_for(row,rec))
                x=x+[int(fields.get(k)==b)for (k,b),_,_ in t['targets']]
            raw=[er.logit(p)+math.sumprod(x,w)for p,w in zip(q,t['beta'],strict=True)]
            yield rec,inn,j,ph,v,raw,q,y
def control(t,q,raw):
    return [q[i]if k==0 else er.sigmoid(b if k==1 else t['cal'][i][0]+t['cal'][i][1]*b)for i,(k,b)in enumerate(zip(t['choice'],raw))]
def fit(c,rows,t):
    d=WIDTHS[-1];gram=[[float(45*(i==k)) for i in range(d)]for k in range(d)]
    rhs=[[0.]*d for _ in range(6)];n=0
    # One penalized information step about each frozen fit with pooled curvature.
    for rec,i,j,ph,x,raw,q,y in stream(c,rows,0,t):
        check(len(x)==d)
        p=[er.sigmoid(z)for z in raw];avg=sum(p)/6;h=avg*(1-avg)
        for k,a in enumerate(x):
            if not a:continue
            g=gram[k];b=h*a
            for w in range(k+1):g[w]+=b*x[w]
            for u,v in enumerate(p):rhs[u][k]+=a*(y-v)
        n+=1
    for k in range(d):
        for i in range(k):gram[i][k]=gram[k][i]
    check(n==t['fit'])
    return [[r.solve([z[:size]for z in gram[:size]],v[:size])for v in rhs]for size in WIDTHS]
def logits(raw,x,weights):
    for d,w in zip(WIDTHS,weights):
        sub=x[:d]
        yield [b+math.sumprod(sub,v)for b,v in zip(raw,w)]
def calibrate(c,rows,t,weights):
    hist=[[co.defaultdict(lambda:[0,0])for _ in range(6)]for _ in weights]
    for _,_,_,_,x,raw,q,y in stream(c,rows,1,t):
        for bins,vals in zip(hist,logits(raw,x,weights)):
            for a,b in zip(bins,vals):
                v=a[round(1000*b)];v[0]+=1;v[1]+=y
    return [[tr.platt(h)for h in a]for a in hist]
def predicted(old,raw,x,art):
    yield old
    for vals,cal in zip(logits(raw,x,art['weights']),art['cal']):
        yield [er.sigmoid(a+b*p) for (a,b),p in zip(cal,vals)]
def bundle():
    return [[st.Score()for _ in range(7)]for _ in range(6)]
def mix(c,rows,t,art):
    # Compare on a separate validation interval. No test-date selection.
    scores=bundle();parts=co.defaultdict(list);w=t['weights']['all']
    for _,_,_,ph,x,raw,q,y in stream(c,rows,2,t):
        old=control(t,q,raw)
        for k,p in enumerate(predicted(old,raw,x,art)):
            for s,z in zip(scores[k],p):s.add(z,y)
            scores[k][6].add(math.sumprod(p,w),y)
        parts[ph].append((old,p,y))
    select=[]
    for i in range(6):
        before=scores[0][i].report()
        choices=[u[i].report()for u in scores]
        # Pre-specified full model vs incumbent for each component. B-E are attribution probes.
        select.append(5 if all(choices[5][k]<=before[k]for k in ('brier','loss','ece'))else 0)
    def blend(data):
        cols=list(zip(*[tuple(v[bool(pick)][i] for i,pick in enumerate(select))for v in data]))
        y=[z[2]for z in data]
        return tr.mixture([[math.sumprod(a,b)for b in cols]for a in cols],[math.sumprod(a,y)for a in cols])
    allrows=[v for seq in parts.values()for v in seq];out={'all':blend(allrows)}
    for k,seq in parts.items():
        if len(seq)>=1200 and sum(z[2]for z in seq)>=40:
            out[k]=blend(seq)
    art.update(select=select,mixture=out,validation=[[v.report()for v in line]for line in scores])
def final(old,p,ph,art):
    vals=[p[i]if k else old[i]for i,k in enumerate(art['select'])]
    w=art['mixture'].get(ph,art['mixture']['all'])
    return vals+[math.sumprod(vals,w)]
def evaluate(c,job,rows,t,art):
    scores=bundle();selected=[st.Score()for _ in range(7)];pairs=[];history=co.defaultdict(list)
    support=co.Counter();scores_by_day=co.defaultdict(lambda:[0,0.,0.])
    oldw=t['weights']['all'];phase=co.defaultdict(lambda:[st.Score()for _ in range(7)])
    for rec,inn,j,ph,x,raw,q,y in stream(c,rows,3,t):
        old=control(t,q,raw);ref=math.sumprod(old,oldw)
        per=[]
        for k,p in enumerate(predicted(old,raw,x,art)):
            for s,z in zip(scores[k],p):s.add(z,y)
            combined=math.sumprod(p,oldw)
            scores[k][6].add(combined,y);per.append(combined)
        vals=final(old,p,ph,art)
        for s,sp,v in zip(selected,phase[ph],vals):s.add(v,y);sp.add(v,y)
        pairs.append((rec['day'],rec['game'],vals[-1],ref,art['rate'],y))
        support['prior pair']+=int(x[14]!=0 or x[16]!=0)
        support['two years']+=int(x[16]>0)
        support['venue change']+=int(any(x[18:22]))
        support['technical']+=int(any(x[31:34]))
        history[rec['game']].append([inn,j,y,old+[ref],vals,p,per])
        a=scores_by_day[rec['day']];a[0]+=1;a[1]+=(vals[-1]-y)**2-(ref-y)**2;a[2]+=(per[3]-y)**2-(per[2]-y)**2
    rep=[[s.report()for s in line]for line in scores];current=[v.report()for v in selected]
    # Compare the reference to the immutable ledger before recording any research result.
    original=json.loads(c.execute("select report from runs where id=?",(art['ref'],)).fetchone()[0])
    for k,line in enumerate(rep[0]):
        check(all(abs(line[name]-original['scores'][k][2][name])<1e-10 for name in ('n','brier','loss','ece')),'Different positions')
    gate=loop29.decision(pairs)
    decision='Hold for prospective evidence'if gate['action']=='Promote research model' and current[-1]['ece']<=rep[0][-1]['ece']else 'Retain champion'
    report=dict(scores=rep,chosen=current,gate=gate,support=dict(support),games=len(history),
      phase={k:[s.report()for s in v]for k,v in phase.items()},mix=art['mixture'],select=art['select'],
      days=dict(scores_by_day),customer_weight=0)
    with c:
        for row in rows:
            if row['part']!=3:continue
            h=history[row['game']];blob=ar.pack(h)
            c.execute("insert or replace into scores38 values(?,?,?,?,?,?,?)",(job,row['game'],row['sig'],time.time(),len(h),ar.digest(blob),blob))
        c.execute("update jobs38 set stage='complete',report=?,decision=? where id=?",(json.dumps(report,allow_nan=False),decision,job))
        event(c,'temporal decision',job,pid=os.getpid(),decision=decision,rows=len(pairs))
def run(c,job,ref,rows,stop):
    g=ref['g'];check(ar.digest(ref['model'])==ref['hash'])
    t=ar.unpack(ref['model']);old=c.execute('select *from jobs38 where id=?',(job,)).fetchone()
    if old['stage']!='frozen':
        for i in range(3):
            check(max(v['end']for v in rows if v['part']==i)<min(v['day']for v in rows if v['part']==i+1))
        weights=fit(c,rows,t)
        if stop():return
        import six29 as sx
        art=dict(weights=weights,cal=calibrate(c,rows,t,weights),ref=ref['id'],rate=sx.cached(core.DATA,t['base'])[0]['rate'],
                 schema=cy.REV,view=tl.REV,base=t['base'],group=g,through=t['cut'])
        mix(c,rows,t,art)
        blob=ar.pack(art)
        with c:
            c.execute("update jobs38 set stage='frozen',ready=?,hash=?,artifact=? where id=?",(time.time(),ar.digest(blob),blob,job))
            event(c,'temporal freeze',job,pid=os.getpid(),sha=ar.digest(blob))
    else:
        check(ar.digest(old['artifact'])==old['hash']);art=ar.unpack(old['artifact'])
    if stop():return
    evaluate(c,job,rows,t,art)
