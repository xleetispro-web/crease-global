"""Replay comparisons at matched origins. This job never promotes or edits an active model."""
import json,time,math,statistics,random,os
from collections import Counter,defaultdict
from contextlib import closing
from pathlib import Path
from pulse_learning38 import ARM,PROTOCOL
import pulse_archive38 as ar,pulse38,pulse_model38 as model,archive29
from engine_rules import logit,sigmoid
import core
def metric(items):
    if not items:return dict(n=0)
    n=len(items);bins=defaultdict(list)
    for q,y in items:bins[min(int(q*20),19)].append((q,y))
    cal=[[k/20,len(v),sum(z[0] for z in v)/len(v),sum(z[1] for z in v)/len(v)]for k,v in sorted(bins.items())]
    return dict(n=n,hits=sum(y for q,y in items),brier=sum((q-y)**2 for q,y in items)/n,
        logLoss=sum(-math.log(max(1e-9,q if y else 1-q)) for q,y in items)/n,
        ece=sum(z[1]*abs(z[2]-z[3]) for z in cal)/n,bins=cal)
def score(items):
    if not items:return dict(n=0)
    bounds=[v for v in items if v[1]!=None and v[2]!=None]
    return dict(n=len(items),mae=statistics.fmean(abs(y-x) for x,l,h,y in items),intervals=len(bounds),
        coverage=statistics.fmean(l<=y<=h for x,l,h,y in bounds) if bounds else None,
        width=statistics.fmean(h-l for x,l,h,y in bounds) if bounds else None)
def boot(rows,a,b):
    d=defaultdict(lambda:[0,0])
    for r in rows:
        y=r['labels']['wicket'];x=r['pred']
        d[r['game']][0]+=(x[a]-y)**2-(x[b]-y)**2;d[r['game']][1]+=1
    if len(d)<10:return None
    rng=random.Random(3801);vals=[];rows0=list(d.values())
    for i in range(400):
        res=rng.choices(rows0,k=len(d));vals.append(sum(x for x,n in res)/sum(n for x,n in res))
    vals.sort();return [vals[9],vals[389]]
def analog(rows,bank):
    alerts=defaultdict(list);horizons=defaultdict(list);encounters=0;missing=0;counts=Counter()
    for r in rows:
        x=model.joint(r,bank)
        if not x:missing+=1;continue
        encounters+=1
        y=r['labels'];part=x['partition'];ref=r['ref'];sc=r['r']
        out='tie' if y['result']=='tie' else 'defense' if y['result']=='defense' else 'early' if y['earlyWin'] else 'last'
        for k,v in part.items():alerts[k].append((v,int(out==k),r['game']))
        for k,v in x['joint'].items():
            condition={'outBelowPar':y['replyOut'] and y['reply']<ref['par'],
               'highDefense':out=='defense' and y['first']>=ref['high'] and y['first']-y['reply']>=.15*ref['par'],
               'tight':out in ('tie','last') or (out=='defense' and y['first']-y['reply']<=.04*ref['par']),
               'recovery':r['target'] and r['pattern'][0]<=-.10 and y['result']=='chase'}[k]
            if k!='recovery' or (r['target'] and r['pattern'][0]<=-.10):alerts[k].append((v,int(bool(condition)),r['game']))
        for k,q in x['clusters'].items():
            if r['n']+int(k)*6>ar.RULE[r['fmt']][0]:continue
            alerts['2+ wickets / '+k].append((q,int(y[k][1]>=2),r['game']))
            horizons[k].append(x['added'][k]+[y[k][0]])
        counts[r['fmt']]+=1
    results={}
    for k,v in alerts.items():
        # Predeclared warning at >=0.30. Denominator is matches, not forecast positions.
        tp=sum(q>=.30 and bool(y) for q,y,g in v);na=sum(q>=.30 for q,y,g in v);pos=sum(y for q,y,g in v)
        results[k]=dict(metric([(q,y)for q,y,g in v]),alerts=na,precision=tp/na if na else None,recall=tp/pos if pos else None,
            falsePerMatch=(na-tp)/len(set(g for _,_,g in v)),lead='pre-event checkpoint, exact stadium seconds unavailable')
    return dict(evaluated=encounters,abstained=missing,counts=counts,events=results,windows={k:score(v) for k,v in horizons.items()})
def summary(rows,full=False):
    if not rows:return dict(n=0)
    metrics={k:metric([(r['pred'][k],r['labels']['wicket']) for r in rows]) for k in ARM}
    out=dict(n=len(rows),matches=len(set(r['game'] for r in rows)),start=min(r['day'] for r in rows),end=max(r['day'] for r in rows),metrics=metrics)
    if full:
        out['ci95']={k:boot(rows,k,'champion') for k in ARM[1:]}
        out['senseIncrement']=boot(rows,ARM[-1],'both')
        out['engines']={key:metric([(r['votes'][i] if i<5 else r['sense'],r['labels']['wicket']) for r in rows]) for i,key in enumerate(('Gradient','Bayesian','Sequential','Bootstrap','Context','Sixth'))}
        out['runs']={k:score([r['est'][k]+[r['labels'][k][0]] for r in rows if k in r['est']]) for k in ['current','next','2','3','5','innings']}
        out['chase']=metric([(r['est']['chase'][0],int(r['labels']['result']=='chase')) for r in rows if 'chase' in r['est']])
    else:
        for v in metrics.values():v.pop('bins')
    return out
def discover(rows):
    # Three training-only trajectory clusters. No names, no prediction input.
    points=[(r['pattern'][0],r['pattern'][4],r['pattern'][5],r['pattern'][6]) for r in rows]
    if len(points)<300:return {'held':'support'}
    def classify(p,c):return min(range(len(c)),key=lambda j:math.dist(p,c[j]))
    def fit(pts):
        centers=sorted(pts)[::max(1,len(pts)//3)][:3]
        for _ in range(6):
            bags=[[] for _ in centers]
            for p in pts:bags[classify(p,centers)].append(p)
            centers=[tuple(map(statistics.fmean,zip(*g))) if g else c for g,c in zip(bags,centers)]
        return centers
    a,b=fit(points[::2]),fit(points[1::2])
    import itertools
    test=[(classify(p,a),classify(p,b)) for p in points]
    return dict(training=len(points),agreement=max(sum(u==perm[v] for u,v in test) for perm in itertools.permutations(range(3)))/len(points),
           status='Unnamed shadow clusters. Season stability and incremental value unproven.')
def save(folder,report,artifact):
    dest=Path(folder);dest.mkdir(parents=True,exist_ok=True)
    for name,data in [('audit',report),('model',artifact),('registry',pulse38.registry())]:
        obj=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
        path=dest/(name+'-'+ar.digest(data)+'.json')
        if not path.exists():
            tmp=path.with_suffix('.new');tmp.write_bytes(obj);os.replace(tmp,path)
        if path.read_bytes()!=obj:raise ValueError('Immutable object mismatch')
        temp=dest/(name+'.tmp');temp.write_text(path.name);os.replace(temp,dest/(name+'.current'))
def run(folder,out):
    if (core.DATA/'server35.flag').exists():raise ValueError('Laptop only')
    with closing(ar.open_db(folder)) as db:
        info={k:json.loads(v) for k,v in db.execute('select step,info from checkpoints')}
        if info['origins']['done']!=info['origins']['total']:raise ValueError('Pending snapshots')
        meta=info['protocol'];rev=meta['revision']
        rows=[];miss=0
        for v, in db.execute('select packet from snapshots where ver=? order by id',(rev,)):
            part=archive29.unpack(v);miss+=part['abstained'];rows+=part['rows']
        for r in rows:r['ref']=pulse38.reference(r['fmt'],r['group'].split('/')[1],r['scope'])
        rows.sort(key=lambda r:(r['day'],r['game'],r['i'],r['n']))
        report=dict(protocol=meta,archive=info['archive'],origins=info['origins'],abstained=miss,roll=[],joint220={},decision='Hold · zero production weight. No independent prospective gate.',created=time.time())
        for fmt in ('T20','ODI'):
            for gender in ('male','female'):
                report['joint220'][fmt+'/'+gender]=pulse38.joint_query(ar.records(db),fmt,gender)
        for start,cal,test,end in [('2026-01','2026-04','2026-06','2026-09'),('2026-01','2026-07','2026-09','2027-01')]:
            train=[r for r in rows if start<=r['day'] and r['available']<cal]
            valid=[r for r in rows if cal<=r['day'] and r['available']<test]
            testrows=[r for r in rows if test<=r['day']<end]
            if min(map(len,(train,valid,testrows)))<100:raise ValueError('Insufficient fold')
            fits={}
            for fmt in ('T20','ODI'):
                tr=[r for r in train if r['fmt']==fmt];va=[r for r in valid if r['fmt']==fmt]
                if len(tr)<120 or len(va)<30:continue
                fit=fits[fmt]=model.train(tr,va)
                for r in testrows:
                    if r['fmt']==fmt:r['pred']=model.predict(r,fit)
            testrows=[r for r in testrows if r['fmt'] in fits]
            report['roll'].append(dict(train=len(train),cal=len(valid),trainBefore=cal,testFrom=test,results=summary(testrows),
                scale={fmt:{arm:z[1] for arm,z in fit.items()} for fmt,fit in fits.items()}))
        report['primary']=summary(testrows,True)
        report['afterVeto']=summary([r for r in testrows if r['day']>=PROTOCOL['final']],True)
        report['discovery']=discover(train)
        report['slices']={}
        for key in ('fmt','group','scope','band','phase','mapped','competition'):
            for value in sorted(set(r[key] for r in testrows)):
                subset=[r for r in testrows if r[key]==value]
                report['slices'][key+'/'+str(value)]=summary(subset,key=='fmt')
        report['patterns']={z['id']:summary([r for r in testrows if z['id'] in r['tags']]) for z in pulse38.registry()}
        bank=model.build_bank(train)
        report['joint']={k:analog([r for r in testrows if r['fmt']==k],bank) for k in ('T20','ODI')}
        artifact=dict(version=rev,model=fits,through='2026-08-31',scope='Shadow only',productionWeight=0,
            signatures=meta,bank=[[list(k),z] for k,z in bank.items()])
        save(out,report,artifact)
        ar.log(db,'evaluation',{'version':rev,'model':ar.digest(artifact),'report':ar.digest(report),'n':len(testrows)})
        return report
