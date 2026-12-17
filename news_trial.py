"""One prospective news experiment. Frozen baseline, three ablations, never a production override."""
import datetime as dt, math, time, json, statistics as st
from collections import Counter,defaultdict
import condition_ledger as journal
DAY=86400
TASKS=('wicket','runs')
VARIANTS=('facts','opinions','joint')
def cohort(meta):return meta['format']+' · '+meta['gender']
def keyset(x,variant):
    f=list(x.get('facts',())) if variant!='opinions' else []
    e=list(x.get('opinions',())) if variant!='facts' else []
    # Explicit interactions, no invented signs. Require separate support for every combination.
    return sorted(set(f+e+[a+'|'+b for i,a in enumerate(sorted(f+e)) for b in sorted(f+e)[i+1:]]))[:60]
def clip(p):return min(1-1e-8,max(1e-8,p))
def bce(p,y):return -math.log(clip(p if y else 1-p))
def value(row,spec,task):
    b=row['base'][task]
    if not spec:return b
    beta=spec[task]
    delta=sum(beta.get(k,0.) for k in keyset(row,spec['variant']))
    if task=='wicket':
        q=clip(b)
        return 1/(1+math.exp(-math.log(q/(1-q))-max(-2.,min(2.,delta)))) if delta else b
    return min(25.,max(0.,b+delta))
def ablations(row,spec,tasks=TASKS):
    """Omit one active tag and all its interactions. Keep the same 60-term cap and cohort."""
    if not spec:return {}
    keys=keyset(row,spec['variant'])
    out={}
    for tag in sorted(set(row['facts']+row['opinions'])):
        disabled={k for k in keys if tag in k.split('|')}
        paired={}
        for t in tasks:
            if not any(spec[t].get(k) for k in disabled):continue
            frozen={k:spec[t][k] for k in keys if k not in disabled and k in spec[t]}
            paired[t]=value(row,dict(variant=spec['variant'],**{t:frozen}),t)
        if paired:out[tag]=paired
    return out

def by_feature(rows,spec):
    """Same observations, equal date weights. Diagnostic only after the winner is frozen."""
    groups=defaultdict(lambda:defaultdict(list))
    for row in rows:
        for tag,omitted in ablations(row,spec).items():
            for t,q in omitted.items():
                y=row['actual'][t]
                p=value(row,spec,t)
                def losses(z):return ((z-y)**2,bce(z,y)) if t=='wicket' else (abs(z-y),)
                groups[tag,t][row['day']].append((row['game'],losses(p),losses(q)))
    report={}
    for (tag,t),days in groups.items():
        names=('brier','log_loss') if t=='wicket' else ('MAE',)
        def average(j):
            return {k:st.fmean(st.fmean(r[j][i] for r in records) for records in days.values())
                    for i,k in enumerate(names)}
        report.setdefault(tag,{})[t]=dict(days=len(days),games=len({r[0] for v in days.values() for r in v}),
            rows=sum(map(len,days.values())),with_feature=average(1),without_feature=average(2))
    return report

def fit(rows,name):
    hits=defaultdict(set)
    for r in rows:
        for k in keyset(r,name):hits[k].add(r['game'])
    used={k for k in hits if len(hits[k])>=8}
    if not used:return None
    keys=[tuple(k for k in keyset(r,name) if k in used) for r in rows]
    per=Counter(r['game'] for r in rows)
    result={'variant':name}
    for task in TASKS:
        beta={k:0. for k in sorted(used)}
        for epoch in range(45):
            grad={k:2.*v for k,v in beta.items()}
            for r,names in zip(rows,keys):
                if not names:continue
                p=r['base'][task]
                d=sum(beta[k] for k in names)
                pred=p+d if task=='runs' else 1/(1+math.exp(-math.log(clip(p)/(1-clip(p)))-max(-10,min(10,d))))
                error=(pred-r['actual'][task])/per[r['game']]
                for k in names:grad[k]+=error
            step=1./(2+len(per)*max(1,max(map(len,keys))))
            for k in beta:beta[k]-=step*grad[k]
        result[task]=beta
    return result
def measures(rows,spec):
    groups=defaultdict(list)
    for r in rows:
        y=r['actual']['wicket'];q=value(r,spec,'wicket')
        groups[r['day']].append(((q-y)**2,bce(q,y),abs(value(r,spec,'runs')-r['actual']['runs']),q-y))
    return {day:tuple(st.fmean(x) for x in zip(*pairs)) for day,pairs in groups.items()}
def compare(rows,candidate,incumbent):
    a=measures(rows,candidate);b=measures(rows,incumbent)
    if len(a)<2:return None
    diff=[tuple(a[d][j]-b[d][j] for j in range(3)) for d in a]
    delta=[st.fmean(values) for values in zip(*diff)]
    margin=[st.stdev(values)/math.sqrt(len(a))*2.58 for values in zip(*diff)]
    return dict(days=len(a),games=len({r['game'] for r in rows}),delta=delta,upper=[d+v for d,v in zip(delta,margin)],
                calibration=abs(st.fmean(t[3] for t in a.values())),old_calibration=abs(st.fmean(t[3] for t in b.values())))
def gate(result,strict):
    if not result:return False
    return max(result['upper' if strict else 'delta'])<0 and result['calibration']<=result['old_calibration']+.005
def run_trial(rows,prior,through):
    # No game spans folds. Fresh test dates are permanently consumed, even after a failed gate.
    dates=sorted(set(r['day'] for r in rows))
    games={r['game'] for r in rows}
    out=dict(games=len(games),rows=len(rows),days=len(dates),reason='Awaiting 50 games, 30 days and 600 eligible positions')
    if len(games)<50 or len(dates)<30 or len(rows)<600:return out,None
    i=int(len(dates)*.55);j=int(len(dates)*.75)
    train=[r for r in rows if r['day']<dates[i]]
    tune=[r for r in rows if dates[i]<=r['day']<dates[j]]
    test=[r for r in rows if r['day']>=dates[j] and r['day']>through]
    out.update(split=[len({r['game'] for r in s}) for s in (train,tune,test)],reason='Awaiting untouched dates and enough games in each fold')
    if any(x<n for x,n in zip(out['split'],[25,8,12])) or len({r['day'] for r in test})<8:return out,None
    folds=[{r['game'] for r in s} for s in (train,tune,test)]
    if any(folds[x]&folds[y] for x,y in [(0,1),(0,2),(1,2)]):return out,None
    if max(r['settled'] for r in train)>=min(r['cut'] for r in tune) or max(r['settled'] for r in tune)>=min(r['cut'] for r in test):
        return dict(out,reason='Overlapping time folds'),None
    variants={k:fit(train,k) for k in VARIANTS}
    screening={k:compare(tune,spec,None) for k,spec in variants.items() if spec}
    qualified=[k for k,v in screening.items() if gate(v,False) and (not prior or gate(compare(tune,variants[k],prior),False))]
    out.update(selection=screening,reason='No candidate cleared selection versus control and incumbent')
    if not qualified:return out,None
    winner=min(qualified,key=lambda k:screening[k]['delta'][0])
    chosen=variants[winner]
    out.update(winner=winner,consumed=max(r['day'] for r in test),
               feature_comparison=by_feature(test,chosen),
               holdout={k:compare(test,spec,None) for k,spec in variants.items() if spec},
               against_incumbent=compare(test,chosen,prior),reason='Untouched evaluation failed one or more safeguards')
    if not gate(out['holdout'][winner],True) or not gate(out['against_incumbent'],True):return out,None
    out.update(reason='Cleared date-clustered Brier, log loss, MAE and calibration screen for research')
    return out,dict(selected=winner,variants=variants)
def digest(row):return journal.SHA(journal.CANON(row))
def append(c,now,name,token,action,through,report,model):
    row=(float(now),name,token,action,through,json.dumps(report,sort_keys=True,allow_nan=False),
         json.dumps(model,sort_keys=True,allow_nan=False))
    c.execute("insert into live_decisions(created,cohort,approval,decision,through_day,report,artifact,proof) values(?,?,?,?,?,?,?,?)",(*row,digest(row)))
def current(c,name,token,now):
    if not token or c.execute('select paused from live_controls').fetchone()[0]:return
    row=c.execute("""select created,cohort,approval,decision,through_day,report,artifact,proof from live_decisions
        where cohort=? and approval=? and decision in ('Shadow','Rollback') order by seq desc limit 1""",(name,token)).fetchone()
    if not row or digest(tuple(row[:-1]))!=row[-1] or row[3]!='Shadow' or not 0<now-row[0]<=DAY*28:return
    return dict(json.loads(row[6]),created=row[0],version=row[-1])
def infer(c,m,base,intel,token,cut):
    row=dict(facts=sorted(intel.get('facts',[])),opinions=sorted(intel.get('opinions',[])),
             base={k:base.get(k) for k in TASKS},version='none',predictions={})
    if not token or not all(type(q) in (float,int) and math.isfinite(q) for q in row['base'].values()):return {}
    model=current(c,cohort(m),token,cut)
    if model:
        row.update(version=model['version'],selected=model['selected'])
        row['without']=ablations(row,model['variants'][model['selected']])
        for name,spec in model['variants'].items():
            if spec:row['predictions'][name]={k:value(row,spec,k) for k in TASKS}
    return row
def learn(data,snapshot,now,eligible):
    """Offline snapshot only. A later grant cannot authorize an earlier forecast."""
    import core
    cfg=journal._policy(data,now)
    if not cfg:return {'reason':'No approved clocks and training permission'}
    token=cfg['token']
    groups=defaultdict(list)
    for r in eligible:
        if r['settled']<=now-2*DAY and r['trial'] and r['authorization']==token:
            groups[cohort(r)].append(dict(r['trial'],actual=r['actual'],game=r['game'],day=r['day'],
                                          settled=r['settled'],cut=r['cut']))
    counts=Counter()
    for name,rows in groups.items():
        previous=current(snapshot,name,token,now)
        prior=previous['variants'][previous['selected']] if previous else None
        through=snapshot.execute('select coalesce(max(through_day),"") from live_decisions where cohort=?',(name,)).fetchone()[0]
        action='Review'
        report,artifact=run_trial(rows,prior,through)
        if previous:
            fresh=[r for r in rows if r['version']==previous['version'] and r['cut']>previous['created']]
            if len({r['day'] for r in fresh})>=8 and len({r['game'] for r in fresh})>=12:
                check=compare(fresh,None,prior)
                if min(check['upper'])<0:
                    action='Rollback';artifact=None
                    report.update(reason='New dates indicate deterioration. Reverted to the frozen baseline.',drift=check)
        if artifact:action='Shadow'
        with core.db() as c:
            c.execute('begin immediate')
            if journal._policy(data,time.time()).get('token')!=token or c.execute('select paused from live_controls').fetchone()[0]:continue
            if c.execute('select coalesce(max(seq),0) from live_decisions where cohort=?',(name,)).fetchone()[0]!=snapshot.execute('select coalesce(max(seq),0) from live_decisions where cohort=?',(name,)).fetchone()[0]:continue
            append(c,time.time(),name,token,action,report.get('consumed',''),report,artifact)
        counts[action]+=1
    return dict(counts)
