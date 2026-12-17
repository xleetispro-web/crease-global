"""Archive-only outcome calibration. Reuse independently settled pre-ball receipts."""
from pathlib import Path
from collections import defaultdict
from statistics import median,fmean
from contextlib import closing
import archive29 as ar,study32 as st,core,math,json
def run():
    data=core.DATA
    records=defaultdict(list);games=set()
    with closing(ar.connect(data,True)) as db:
        audited={k:h for k,h in db.execute("select game,sha from audited where excluded='' and day>='2026-01-01'")}
        if ar.read(db,'blocked'):raise ValueError('Hold')
    for path in sorted((data/'windows30').glob('*.bin')):
        v=ar.unpack(path.read_bytes());key=v['game']
        if key in games or path.stem!=key or v['source']!=audited.get(key):raise ValueError('Duplicate or changed game')
        games.add(key)
        date=v['day'];fold=0 if date<'2026-07-01' else 1 if date<'2026-09-01' else 2 if date<'2026-11-01' else 3
        for n,j,label,items in v['rows']:
            if not label:continue
            for k,r in items.items():
                if k in ('current_total','chase'):continue
                group=(v['group'],n,label)
                if k in ('match','ball'):
                    p,y=r
                    records[k].append((fold,group,list(p.values()),list(p).index(y)))
                else:records[k].append((fold,group,*r))
    results={};parameters={}
    for k,allrows in records.items():
        parts=[[(g,*z)for i,g,*z in allrows if i==h] for h in range(4)]
        fit,cal,sel,test=parts
        if min(map(len,parts))<40:continue
        sizes=list(map(len,parts))
        if k in ('ball','match'):
            # Temperature candidates from fit. Independent calibration checks shrinkage before the selection gate.
            def metric(rows,temp):
                s=st.Score()
                for _,p,y in rows:
                    a=[u**temp for u in p];total=sum(a)
                    s.add([u/total for u in a],y)
                return s.report()
            initial=min([.75,.9,1.,1.1,1.25],key=lambda x:metric(fit,x)['loss'])
            t=min([initial,1.,(initial+1)/2],key=lambda x:metric(cal,x)['loss'])
            a,b=metric(sel,1.),metric(sel,t)
            if any(b[key]>a[key] for key in ('loss','ece','brier')):t=1.
            naive=st.Score()
            # The team order can vary by innings. An exchangeable two-side baseline avoids label hindsight.
            counts=[1.]*len(fit[0][1])
            for _,p,y in fit:counts[y]+=1
            for _,p,y in test:
                prior=[v/sum(counts) for v in counts] if k=='ball' else [1/len(p)]*len(p)
                naive.add(prior,y)
            results[k]=dict(counts=sizes,before=metric(test,1.),after=metric(test,t),temperature=t,naive=naive.report())
            parameters[k]=t
            continue
        by=defaultdict(list)
        for g,p,y,*_ in fit:by[g].append(y-p)
        adj={g:median(z)for g,z in by.items()if len(z)>=40}
        def error(rows,w):return fmean(abs(max(0,p+w*adj.get(g,0))-y)for g,p,y,*_ in rows)
        w=min([0,.5,1],key=lambda x:error(cal,x))
        if error(sel,w)>=error(sel,0):w=0
        def measure(w):
            inside=[max(0,lo+w*adj.get(g,0))<=y<=hi+w*adj.get(g,0) for g,p,y,lo,hi in test if lo is not None and hi is not None]
            return dict(mae=error(test,w),coverage=fmean(inside)if inside else None,bands=len(inside))
        estimates=defaultdict(list)
        for g,p,y,*_ in fit:estimates[g].append(y)
        prior={g:median(row)for g,row in estimates.items() if len(row)>=40}
        pooled=median(y for g,p,y,*_ in fit)
        naive=fmean(abs(prior.get(g,pooled)-y)for g,p,y,*_ in test)
        results[k]=dict(counts=sizes,before=measure(0),after=measure(w),scale=w,naive=naive)
        parameters[k]=[[list(g),v*w]for g,v in adj.items()]
    return dict(games=len(games),results=results,parameters=parameters)
if __name__=='__main__':
    core.DATA=Path('../study29').resolve()
    res=run()
    Path('../horizons34.json').write_text(json.dumps(res,allow_nan=False))
    print(res['games'],[(k,r['counts'][-1],r.get('scale',r.get('temperature')))for k,r in res['results'].items()])
