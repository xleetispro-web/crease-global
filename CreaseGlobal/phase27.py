"""Offline wicket selection by format, division and phase. No production override."""
import math, json, statistics, hashlib, time
from pathlib import Path
from functools import lru_cache
from collections import defaultdict
import engine_global as eg,engine_rules as er
VERSION='first-innings-phase-wicket-1'
ROOT=Path(__file__).parent

def fingerprint():
    return hashlib.sha256((ROOT/'engine_models.json.gz').read_bytes()).hexdigest()

def fit(rows):
    if not rows or any(r[0]>='2025-01-01' for r in rows):raise ValueError('training dates')
    # Exact line search on the simplex for the quadratic Brier objective.
    w=[0.]*5
    i=min(range(5),key=lambda j:sum((v[j]-y)**2 for _,_,v,y,*_ in rows))
    w[i]=1.
    for _ in range(40):
        residual=[math.sumprod(w,v)-y for _,_,v,y,*_ in rows]
        gradients=[sum(a*(r[2][j]-r[3]-a) for r,a in zip(rows,residual)) for j in range(5)]
        i=min(range(5),key=gradients.__getitem__)
        if gradients[i]>=-1e-10:break
        length=sum((r[2][i]-r[3]-a)**2 for r,a in zip(rows,residual))
        alpha=min(1.,-gradients[i]/length)
        w=[(1-alpha)*a for a in w];w[i]+=alpha
    return w

def metrics(rows,w):
    def score(y,p):
        q=max(1e-12,min(1-1e-12,p))
        return ((q-y)**2,-math.log(q if y else 1-q),q-y)
    out={}
    for label in ('reference','phase_prior','candidate'):
        pairs=[score(y,dict(reference=ref,phase_prior=phase,candidate=math.sumprod(v,w))[label]) for _,_,v,y,ref,phase in rows]
        out[label]=dict(zip(('brier','logloss','bias'),map(statistics.mean,zip(*pairs))))
    return out

def study():
    import world
    groups=defaultdict(list)
    with world.database() as c:
        games=list(c.execute("select id,date from games where date between '2024-01-01' and '2025-12-31' and coalesce(reason,'')='' order by date,id"))
    for key,day in games:
        m=world.replay(key,1)
        balls=m.pop('balls')
        group=m['format']+'/'+m['gender']
        if group not in eg.models() or m['date']!=day:continue
        cfg=er.rules(m['format'])
        end,unit,pp,death=cfg
        # Fixed legal counts. Use the earliest prefix at each count.
        checkpoints={a+(b-a)*i//4 for a,b in [(0,pp),(pp,end-death),(end-death,end)] for i in (1,3)}
        n=0
        for j,b in enumerate(balls[:-1],1):
            n+=int(b['legal'])
            if n not in checkpoints:continue
            checkpoints.remove(n)
            prepared=eg.prepare(balls[:j],m['format'],None,None,*[m[k] for k in ('gender','date','competition','venue','team')],prospective=True)
            if not isinstance(prepared,tuple) or prepared[1][5]:continue
            p=prepared[0]
            phase=er.phase(n,cfg)
            model=prepared[4]
            prior=er.smooth(model['stats'],phase,model['rate'],200)
            groups[group+'/'+phase].append((day,key,[x['wicket'] for x in p['engines']],int(balls[j]['wicket']),p['probs']['wicket'],prior))
    out={}
    for key,rows in sorted(groups.items()):
        train=[r for r in rows if r[0]<'2025-01-01']
        test=[r for r in rows if r[0]>='2025-01-01']
        count=lambda seq:len({r[1] for r in seq})
        item=out[key]=dict(train=count(train),comparison=count(test),n=len(test),status='Insufficient support')
        if min(count(train),count(test))<100 or sum(r[3] for r in train)<20:continue
        w=fit(train)
        item.update(weights=w,scores=metrics(test,w),status='Diagnostic only')
        s=item['scores']
        if all(s['candidate'][k]<min(s['reference'][k],s['phase_prior'][k]) for k in ('brier','logloss')):
            item['status']='Shadow eligible'
    return dict(version=VERSION,sha=fingerprint(),names=list(eg.NAMES),groups=out)

@lru_cache(1)
def artifact():
    raw=ROOT.joinpath('phase27.json').read_bytes()
    info=json.loads(raw)
    if info['version']!=VERSION or info['sha']!=fingerprint() or info['names']!=list(eg.NAMES):raise ValueError('Version mismatch')
    return info,hashlib.sha256(raw).hexdigest()

def shadow(doc):
    # Called before publication. Never change the selected forecast or reviewer text.
    info,sha=artifact()
    if doc.get('review_status') not in ('WARNING','CHECKS PASSED') or not doc['proof']['selected']['verified']:
        return dict(status='Withheld',reason='Unreviewed',weight=0)
    s=doc['state']
    held=lambda why:dict(status='Withheld',reason=why,weight=0)
    if s['innings']!=1 or s['target'] is not None or s['date']<'2026-01-01':return held('Outside sample')
    group='/'.join([s['format'],s['category'],er.phase(s['legal'],er.rules(s['format']))])
    rule=info['groups'].get(group,{})
    if rule.get('status')!='Shadow eligible':return held(rule.get('status','Unsupported'))
    votes=doc['proof']['engines']
    if [x['name'] for x in votes]!=info['names'] or not all(x['status']=='Executed' and 0<=x['wicket']<=1 for x in votes):return held('Votes')
    w=rule['weights']
    if not math.isclose(sum(w),1.) or not all(0<=a<=1 for a in w):return held('Weights')
    return dict(status='Research only',version=VERSION,model=sha,group=group,weights=w,state=s['id'],weight=0,
                wicket=math.sumprod(w,[x['wicket'] for x in votes]),reference=doc['joint']['wicket'],verified=False)

if __name__=='__main__':
    data=study()
    ROOT.joinpath('phase27.json').write_bytes(json.dumps(data,allow_nan=False,indent=2).encode())
    print([(k,v['status']) for k,v in data['groups'].items() if v.get('weights')])
