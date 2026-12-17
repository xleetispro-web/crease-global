"""Fixed protocol for conditional error analysis. Never publishes a model to inference."""
import json,math,statistics,collections,hashlib,zlib
from datetime import datetime,timezone
from ledger28 import unpack,pack,digest,eg,h
from collections import defaultdict,Counter
ORDER=['Champion','Phase prior',*eg.NAMES]
FIELDS=['base','prior','v0','v1','v2','v3','v4']
FAMILIES=['Bayesian roles','Sequence + pressure','Venue + phase','Pair + phase']
def examples(db,lo='2026-01-01',limit=140):
    # The live ledger has separate rights. This table contains dated replay prefixes only.
    q="""with pool as (select * from games where blocked='' and day>=? order by day desc,id limit ?)
     select day,cohort,venue,feed,sha,game,inn,pos,phase,seq,striker,arm,y,base,prior,v0,v1,v2,v3,v4,detail
     from scores join pool on game=id join events using(game,inn,pos)
     where free=0 order by day,game,inn,pos"""
    for row in db.execute(q,(lo,limit)):
        a=dict(row);info=unpack(a.pop('detail'))
        a['vec']=info['trace'][0]['inputs']['vector']
        a['method']=info['method']
        a['weights']=[v['weight'] for v in info['votes']]
        a['version']=info['fit']
        yield a

def metrics(seq):
    n=0;s=l=b=0.;bins=[[0,0.] for i in range(10)]
    for p,y in seq:
        if not (0<=p<=1 and y in (0,1)):raise ValueError('Probabilities')
        n+=1;s+=(p-y)**2;l-=math.log(max(1e-12,p if y else 1-p));b+=p-y
        bucket=bins[min(9,int(10*p))];bucket[0]+=1;bucket[1]+=p-y
    if not n:return {}
    return dict(n=n,brier=s/n,logloss=l/n,bias=b/n,ece=sum(abs(a[1]) for a in bins)/n)
def compare(data,extra=None):
    out={label:metrics((x[k],x['y']) for x in data) for label,k in zip(ORDER,FIELDS)}
    for label,values in (extra or {}).items():out[label]=metrics(zip(values,[x['y'] for x in data],strict=True))
    phase=out['Phase prior'].get('brier')
    if phase:
        for a in out.values():a['skill']=1-a['brier']/phase
    return out

def summarize(rows):
    votes=defaultdict(list);groups=defaultdict(list);pergame=defaultdict(list)
    for a in rows:
        votes[(a['cohort'],a['method'],tuple(a['weights']),a['version'])].append(a)
        pergame[a['game']].append(a)
        for kind,name in [('Phase',a['phase']),('Venue',a['venue']),('Striker',a['striker']),('Bowler',a['arm']),('Sequence',a['seq']),('Format','All')]:
            if name:groups[(kind,a['cohort'],name)].append(a)
    methods=[dict(group=k[0],method=k[1],weights=k[2],used=k[3],evaluated=len(r)) for k,r in votes.items()]
    findings=[]
    for (kind,group,name),g in groups.items():
        m=len(set(x['game'] for x in g))
        if len(g)<40 or m<2:continue
        best=sorted((sum((x[k]-x['y'])**2 for x in g)/len(g),e) for k,e in zip(FIELDS[2:],ORDER[2:]))
        findings.append([kind,group,name,m,len(g),best[0][1],best[0][0],best[-1][1],best[-1][0]])
    findings.sort(key=lambda x:-x[4])
    games={key:compare(g) for key,g in pergame.items()}
    return dict(methods=methods,findings=findings[:100],games=games,scores=compare(rows) if rows else {})
def horizons(db,lo='2026-01-01',hi='9999'):
    groups=defaultdict(list)
    for r in db.execute("""select target,expected,actual,loss,ref,cover,detail from windows join games on game=id
      where blocked='' and day>=? and day<? order by day,game,inn,pos""",(lo,hi)):
        groups[r['target']].append(r)
    out={}
    for k,rows in groups.items():
        loss=statistics.mean(r['loss'] for r in rows)
        best=min((statistics.mean(vals),name) for name,vals in zip(h.SIMPLE,zip(*(json.loads(r['ref']) for r in rows))))
        item=out[k]=dict(n=len(rows),loss=loss,strongest=best[1],reference=best[0])
        if k in ('ball','chase'):
            item.update(skill=1-loss/best[0] if best[0] else None)
            if k=='ball':
                item['logloss']=-statistics.mean(math.log(max(1e-12,r['expected'])) for r in rows)
                item['ece0']=metrics((unpack(r['detail'])['value']['0'],int(r['actual']==0)) for r in rows)['ece']
            else:item.update(metrics((r['expected'],r['actual']) for r in rows))
        else:
            covered=[r['cover'] for r in rows if r['cover']!=None]
            item['bands']=len(covered)
            if covered:item['coverage']=statistics.mean(covered)
    return out

def keys(r):
    a=r['cohort']+'|'+r['phase']+'|';v=r['vec'];pair=r['striker'] and r['arm']
    return [a+(r['striker'] or '-')+'|'+str(v[4]//3) if r['striker'] else None,
        a+r['seq']+'|'+str(v[4]//3)+'|'+str(v[2]//3),a+r['venue'],
        a+r['striker']+'|'+r['arm'] if pair else None]

def split(rows):
    days=sorted(set(r['day'] for r in rows if r['feed']=='Cricsheet update'))
    if len(days)<2:return [],[],[]
    # Keep contiguous complete dates apart. No random split or optimisation on the last block.
    gap=max(1,len(days)//5)
    c,t=days[-2*gap],days[-gap]
    fit=[r for r in rows if r['day']<c]
    cal=[r for r in rows if c<=r['day']<t]
    test=[r for r in rows if r['day']>=t]
    if not fit or len(fit)<2000 or sum(r['y'] for r in fit)<60 or len(cal)<400 or len(test)<400:return [],[],[]
    if not max(x['day'] for x in fit)<c<t:raise ValueError('Temporal split')
    return fit,cal,test
def describe(rows):
    return dict(n=len(rows),games=len(set(r['game'] for r in rows)),start=min(r['day'] for r in rows),end=max(r['day'] for r in rows),
                positives=sum(r['y'] for r in rows),updates=sum(r['feed']=='Cricsheet update' for r in rows))
def tune(pairs):
    # Shape-preserving shrinkage of each challenger toward the champion on calibration only.
    pairs=list(pairs)
    den=sum((p-r['base'])**2 for p,r in pairs)
    return max(0.,min(1.,sum((p-r['base'])*(r['y']-r['base']) for p,r in pairs)/den)) if den>1e-14 else 0.
def blend(r,p,w):return r['base']*(1-w)+p*w
def posterior(tab,key,prior,k):
    n,y=tab.get(key,(0,0))
    return (y+k*prior)/(n+k)
def select(rows):
    fit,cal,test=split(rows)
    if not fit:return None
    tables=[defaultdict(lambda:[0,0]) for _ in FAMILIES]
    for r in fit:
        for tab,key in zip(tables,keys(r)):
            if key:
                cell=tab[key];cell[0]+=1;cell[1]+=r['y']
    artifact={};pred={};mix={}
    for i,name in enumerate(FAMILIES):
        tab=tables[i]
        def predict(r,k):return posterior(tab,keys(r)[i],r['base'],k)
        ks=(8,32,128,512,2048)
        k=min(ks,key=lambda k:sum((predict(r,k)-r['y'])**2 for r in cal))
        w=tune((predict(r,k),r) for r in cal)
        pred[name]=[blend(r,predict(r,k),w) for r in test]
        mix[name]=dict(strength=k,mix=w,groups=len(tab),support=sum(v[0] for v in tab.values()))
        artifact[name]=dict(mix[name],table=dict(tab))
    scores=compare(test,pred)
    # A retrospective pass is never an activation decision.
    better=[k for k in FAMILIES if all(scores[k][m]<min(scores[b][m] for b in ORDER[:2]) for m in ('brier','logloss'))]
    artifact.update(protocol='conditional-wicket-28.1',source={r['game']:r['sha'] for r in fit+cal},
                    fingerprints=digest([(r['game'],r['inn'],r['pos'],r['base'],r['y']) for r in fit+cal]))
    version=digest(artifact)
    return artifact,dict(version=version,fit=describe(fit),cal=describe(cal),test=describe(test),scores=scores,mix=mix,
       decision='No promotion · '+('needs independent prospective evidence' if better else 'no challenger beat both references'),screen=better,
       evaluation={r['game']:r['sha'] for r in test})

def intervals(rows,model):
    # Descriptive paired match bootstrap. It cannot resolve dependence between games on one date.
    from random import Random
    rng=Random(28)
    bins=defaultdict(lambda:defaultdict(list))
    for r in rows:
        p=r['base']
        for i,name in enumerate(FAMILIES):
            obj=model[name]
            q=blend(r,posterior(obj['table'],keys(r)[i],p,obj['strength']),obj['mix'])
            bins[name][r['game']].append((q-r['y'])**2-(p-r['y'])**2)
        for name,obj in model['form'].items():
            diff=math.sumprod([max(-4.,min(4.,(x-a)/b)) if x!=None else 0.
                for x,a,b in zip(r['form'],obj['means'],obj['sd'])], obj['coeff'])
            z=min(1-1e-9,max(1e-9,p))
            q=blend(r,1/(1+math.exp(max(-32.,min(32.,math.log((1-z)/z)-diff)))),obj['mix'])
            bins[name][r['game']].append((q-r['y'])**2-(p-r['y'])**2)
    out={}
    for name,group in bins.items():
        items=[(sum(a),len(a)) for a in group.values()]
        def pooled(items):return sum(v for v,n in items)/sum(n for v,n in items)
        draws=sorted(pooled(rng.choices(items,k=len(items))) for _ in range(1200))
        out[name]=[pooled(items),draws[30],draws[1169]]
    return out

def drift(rows):
    # One paired gap per match: an alarm only, never sufficient for promotion.
    err=defaultdict(list)
    for r in rows:err[r['game']].append((r['base']-r['y'])**2-(r['prior']-r['y'])**2)
    gaps=[statistics.mean(v) for v in err.values()]
    se=statistics.stdev(gaps)/math.sqrt(len(gaps)) if len(gaps)>1 else None
    avg=statistics.mean(gaps) if gaps else None
    return dict(matches=len(gaps),gap=avg,se=se,alarm=len(gaps)>=30 and avg>2.58*se)
