"""Pre-issued paired wicket ablations. The sole collector runs inside the signed ledger review.
The outer loop has already checked source independence, timestamps, exact prefix and model lineage.
No new source rights, no public control, no provider calls and no reward for the development set.
"""
import time,math
import core,condition_ledger,meta42 as meta,reward42,control39,lab39,study32
from meta42 import check
REV='conditional-mask42a'
# Disjoint attribution. No direct dew, injury or unsupported technical inference.
COLS={i:set(control39.COLS[i])for i in (6,7,8,10,11,13,14,16,18)}
COLS[14]-=COLS[6]
BLOCKS=((6,14),(11,13),(16,),(18,),(7,),(8,),(10,))
def authorized(now):
    return bool(condition_ledger._policy(core.DATA,now))
def measure(arm,x,logits,weights):
    check(len(x)==32 and len(weights)==len(logits)==6 and abs(sum(weights)-1)<1e-6 and min(weights)>=0)
    # Evaluate fixed contrasts, not per-outcome model selection. Times include assembly and inference.
    def probe(off):
        start=time.perf_counter_ns()
        z=[0. if j in off else value for j,value in enumerate(x)]
        pred=lab39.mix(lab39.probability(arm,z,logits),weights)[-1]
        elapsed=(time.perf_counter_ns()-start)*1e-6
        check(0<pred<1 and elapsed>0)
        return [pred,elapsed]
    out={'full':probe(set())}
    for w in BLOCKS:
        key=','.join(map(str,w))
        out[key]=probe(set().union(*(COLS[i]for i in w)))
        if len(w)>1:
            for i in w:out[str(i)]=probe(COLS[i])
    return dict(rev=REV,values=out,built=time.time(),weight=0)
def receipt(w,game,rows,now,token):
    versions=set();scores={};timings={};n=len(rows);seen=set()
    def metric(key):
        a=scores[key].report()
        return dict(brier=a['brier'],loss=a['loss'],calibration=a['ece'],ms=timings[key]/n)
    first=now;last=0
    for row,vote in rows:
        r=vote['ablation42'];versions.add(vote['version'])
        check(row['authorization']==token and row['game']==game and row['final'] and row['settled']<=now-172800)
        check(r['weight']==vote['weight']==0 and r['rev']==REV and vote['built']<=r['built']<=row['issued']<row['event']<=row['settled'])
        check((row['key'],row['pos'])not in seen)
        seen.add((row['key'],row['pos']))
        first=min(row['issued'],first);last=max(row['event'],last)
        for key,pair in r['values'].items():
            p,ms=pair
            check(0<p<1 and 0<ms<60000)
            if key not in scores:scores[key]=study32.Score()
            scores[key].add(p,row['actual']['wicket'])
            timings[key]=timings.get(key,0.)+ms
    check(len(versions)==1 and all(s.n==n for s in scores.values()))
    a=metric(','.join(map(str,w)));b=metric('full')
    # Do not score or demote a worker when its input never influenced a matched forecast.
    for i in w:
        if not any(v['ablation42']['values'][str(i)][0]!=v['ablation42']['values']['full'][0]for _,v in rows):return None
    # Non-redundant evidence is a matched improvement against both the control and each constituent.
    alone={str(i):metric(str(next(k for k in w if k!=i))) for i in w} if len(w)==2 else {}
    useful=all(b['brier']<v['brier'] and b['loss']<v['loss']for v in [a,*alone.values()])
    return dict(workers=list(w),match=meta.digest(game),task='wicket',version=versions.pop(),strategy=REV,
        source='live',independent=True,authorized=True,integrity=True,stable=True,paired=True,complete=True,
        issued=first,outcome=last,verified=now,n=n,base=a,test=b,alone=alone,
        useful=int(useful),examined=1,successful=n,attempts=n)
def collect(groups,expected,now,policy):
    current=condition_ledger._policy(core.DATA,now)
    check(current and current==policy and current['training_and_retention']is True)
    added=held=0
    with meta.db()as c:
        c.execute('begin immediate')
        for game,rows in groups.items():
            if not rows or len(rows)!=expected.get(game) or any(r['key']not in current['matches']for r,_ in rows):
                held+=1;continue
            if c.execute('select 1 from grants42 where id=?',(meta.digest(game),)).fetchone():continue
            try:
                pending=[receipt(w,game,rows,now,current['token']) for w in BLOCKS]
                pending=[entry for entry in pending if entry is not None]
                for entry in pending:reward42.validate(entry)
            except (TypeError,ValueError,KeyError,ArithmeticError,StopIteration):
                held+=1;continue
            c.execute('insert into grants42 values(?,?,?)',(meta.digest(game),current['token'],now))
            for entry in pending:added+=int(reward42.record(c,entry))
    return dict(at=now,added=added,held=held)
