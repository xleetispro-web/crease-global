"""Paired, embargoed condition experiments. Offline only, standard library."""
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
import hashlib, math, statistics, re

BINARY=('wicket','boundary','extras','chase','match')
NUMERIC=('runs','current','next','6','10','12','innings')
TARGETS=BINARY+NUMERIC
FORMATS=('T20','Hundred','List A','ODI')
FIELDS=('wet_ball','ground_dew','wet_surface')
DAY=86400
MAX_ROWS=30000
MIN_GAMES=(30,10,10)
MIN_DAYS=(15,5,5)
MIN_ROWS=(600,120,120)
PARTS=('training','validation','holdout')

def number(x):
    return type(x) in (int,float) and abs(x)<=1e12 and math.isfinite(x)

def feature_map(f):
    return (type(f) is dict and len(f)<=512 and all(
        type(k) is str and k.isprintable() and 1<len(k)<512 and
        k.startswith(('condition/','context/','cross/','joint/','missing/'))
        and (number(v) or type(v) is bool) and abs(v)<=1e6 for k,v in f.items()))

def score_ok(t,x,label=False):
    if x is None:return False
    if type(x) is bool:return t in BINARY and label
    if not number(x) or x<0:return False
    if t in BINARY:return x in (0,1) if label else x<=1
    return x<=(100 if t=='runs' else 3000) and (not label or int(x)==x)

def clean(row,now):
    if type(row) is not dict or row.get('authorized') is not True:return 'unlicensed'
    if type(row.get('authorization')) is not str or not re.fullmatch('[0-9a-f]{64}',row['authorization']):return 'unlicensed'
    if row.get('format') not in FORMATS or row.get('gender') not in ('male','female'):return 'unsupported'
    if (type(row.get('game')) is not str or not 1<=len(row['game'])<=256
        or type(row.get('innings')) is not int or row['innings'] not in (1,2)
        or type(row.get('pos')) is not int or not 0<=row['pos']<=2000):return 'identity'
    try:
        day=date.fromisoformat(row['day'])
        if day.isoformat()!=row['day']:return 'date'
    except (ValueError,KeyError,TypeError):return 'date'
    cutoff,event,end=(row.get(k) for k in ('cutoff','event','settled_at'))
    if not all(number(x) for x in (cutoff,event,end)) or not 0<cutoff<event<=end<=now<253402300800:return 'timing'
    if end>now-2*DAY:return 'embargo'
    if abs((datetime.fromtimestamp(event,timezone.utc).date()-day).days)>1:return 'fixture_date'
    if row.get('use_until') is not None and (not number(row['use_until']) or row['use_until']<=now):return 'expired'
    if not feature_map(row.get('features')):return 'features'
    if not any(k.startswith('condition/') for k in row['features']):return 'unknown'
    if not all(type(row.get(k)) is dict for k in ('actual','base')):return 'labels'
    if not any(paired(row,t) for t in TARGETS):return 'empty'
    return None

def paired(r,t):
    return (score_ok(t,r['base'].get(t)) and score_ok(t,r['actual'].get(t),True)
        and (t!='chase' or r['innings']==2) and (t!='match' or r['innings']==1))

def collect(rows, now):
    """Caller selects the canonical revision. Never choose between duplicate outcomes."""
    groups=defaultdict(list)
    reasons=Counter()
    seen=set()
    games={}
    for n,r in enumerate(rows,1):
        if n>MAX_ROWS:raise ValueError('Condition study exceeds the 30,000-row batch limit.')
        problem=clean(r,now)
        if problem:
            reasons[problem]+=1
            continue
        key=r['game'],r['innings'],r['pos']
        if key in seen:raise ValueError('Condition study requires one sealed row per delivery.')
        seen.add(key)
        name=r['format']+'/'+r['gender']
        game=(name,r['day'])
        if games.setdefault(r['game'],game)!=game:raise ValueError('Inconsistent match identity.')
        groups[name].append(r)
    for seq in groups.values():
        seq.sort(key=lambda r:(r['day'],r['game'],r['innings'],r['pos']))
    return groups,dict(reasons)

def sizes(seq):
    return dict(rows=len(seq),matches=len({r['game'] for r in seq}),days=len({r['day'] for r in seq}),
        first=min((r['day'] for r in seq),default=None),last=max((r['day'] for r in seq),default=None))

def enough(counts):
    return all(n['rows']>=MIN_ROWS[j] and n['matches']>=MIN_GAMES[j] and n['days']>=MIN_DAYS[j]
               for j,n in enumerate(counts))

def game_pin(r):
    return hashlib.sha256(r['game'].encode()).hexdigest()

def partition(rows,lock):
    """60/20/20 in complete fixture days. Prior tests are never reused."""
    past=set(lock.get('days',[]))
    games=set(lock.get('games',[]))
    high=max(past,default='')
    rows=[r for r in rows if r['day'] not in past and game_pin(r) not in games]
    days=sorted({r['day'] for r in rows})
    n=len(days)
    i,j=int(.6*n),int(.8*n)
    if not i or i==j or j>=n:return rows,[],[]
    train=[r for r in rows if r['day']<days[i]]
    valid=[r for r in rows if days[i]<=r['day']<days[j]]
    test=[r for r in rows if r['day']>=days[j] and r['day']>high]
    # Entire matches are purged if any label or match finish crosses the later fold.
    def purge(earlier,later):
        start=min((r['cutoff'] for r in later),default=math.inf)
        overlap={r['game'] for r in earlier if r['settled_at']>=start}
        return [r for r in earlier if r['game'] not in overlap]
    return purge(train,valid+test),purge(valid,test),test

def reserve(lock,rows):
    days=set(lock.get('days',[]))|{r['day'] for r in rows}
    games=set(lock.get('games',[]))|{game_pin(r) for r in rows}
    return dict(days=sorted(days),games=sorted(games))

def loss(t,p,y):
    if t not in BINARY and t!='wet_state':return abs(p-y)
    q=max(1e-9,min(1-1e-9,p))
    return -math.log(q if y else 1-q)

def interval(rec,t,delta=0.0):
    if t in BINARY:return None
    pair=rec.get(t+'_interval')
    if type(pair) not in (list,tuple) or len(pair)!=2 or not all(map(number,pair)):return None
    if not 0<=pair[0]<=pair[1]<=3000:return None
    return tuple(max(0,x+delta) for x in pair)

def measures(t,values):
    # Each entry is (observation, point, interval). Empty coverage is deliberately null.
    n=len(values)
    res={'n':n}
    if not n:return res
    if t in BINARY or t=='wet_state':
        by=defaultdict(lambda:[0,0,0])
        for y,p,_ in values:
            b=by[min(9,int(p*10))]
            b[0]+=1;b[1]+=p;b[2]+=y
        res.update(log_loss=sum(loss(t,p,y) for y,p,_ in values)/n,
                   brier=sum((p-y)**2 for y,p,_ in values)/n,
                   predicted=sum(p for _,p,_ in values)/n,observed=sum(y for y,_,_ in values)/n,
                   ECE=sum(abs(a-b) for count,a,b in by.values())/n,
                   bins={str(i):dict(n=count,predicted=a/count,observed=b/count)
                         for i,(count,a,b) in sorted(by.items())})
    else:
        intervals=[(y,span) for y,p,span in values if span is not None]
        res.update(MAE=sum(abs(y-p) for y,p,_ in values)/n,bias=sum(p-y for y,p,_ in values)/n,
                   interval_n=len(intervals),
                   coverage=sum(a<=y<=b for y,(a,b) in intervals)/len(intervals) if intervals else None,
                   mean_width=sum(b-a for _,(a,b) in intervals)/len(intervals) if intervals else None)
    return res

def paired_deltas(t,records,ref,arm):
    # Average matches within fixture day and weight each day equally.
    errors=defaultdict(lambda:defaultdict(list))
    for r,preds in records:
        y=r['actual'][t]
        errors[r['day']][r['game']].append(loss(t,preds[ref][0],y)-loss(t,preds[arm][0],y))
    ds=[statistics.fmean(statistics.fmean(v) for v in g.values()) for g in errors.values()]
    if not ds:return None
    diff=statistics.fmean(ds)
    # Small-sample approximate intervals are descriptive, not a significance test.
    radius=1.96*statistics.stdev(ds)/math.sqrt(len(ds)) if len(ds)>=10 else None
    return dict(days=len(ds),mean=diff,approx95=[diff-radius,diff+radius] if radius is not None else None)

def prospective(t,rows):
    """Evaluate immutable predictions that actually ran, by version and diagnostic group."""
    records=[]
    by=defaultdict(list)
    for row in rows:
        f=row['features']
        sh=row.get('shadow')
        if not (paired(row,t) and type(sh) is dict and score_ok(t,sh.get(t))):continue
        p={k:(v[t],interval(v,t)) for k,v in (('base',row['base']),('shadow',sh))}
        record=(row,p)
        records.append(record)
        version=row.get('shadow_version')
        if not isinstance(version,str) or not 0<len(version)<=150 or not version.isprintable():version='unknown'
        by['version/'+version].append(record)
        for kind,prefix in (('phase','context/phase/'),('style','condition/style/')):
            keys=[k[len(prefix):] for k,v in f.items() if k.startswith(prefix) and v]
            by[kind+'/'+(keys[0] if len(keys)==1 else 'unknown')].append(record)
    def summarise(seq):
        out=sizes([r for r,p in seq])
        for k in ('base','shadow'):
            out[k]=measures(t,[(r['actual'][t],*p[k]) for r,p in seq])
        out['vs_base']=paired_deltas(t,seq,'base','shadow')
        return out
    if not records:return {'rows':0}
    return dict(summarise(records),groups={k:summarise(v) for k,v in sorted(by.items())})

def metrics(t,records):
    if not records:return {'n':0}
    summary=sizes([r for r,_ in records])
    for key in ('base','without_conditions','conditional'):
        summary[key]=measures(t,[(r['actual'][t],*p[key]) for r,p in records])
    summary['vs_base']=paired_deltas(t,records,'base','conditional')
    summary['vs_without_conditions']=paired_deltas(t,records,'without_conditions','conditional')
    stored=[]
    for r,p in records:
        sh=r.get('shadow')
        if type(sh) is dict and score_ok(t,sh.get(t)):
            stored.append((r,dict(base=p['base'],shadow=(sh[t],interval(sh,t)))))
    if stored:
        summary['prospective']={k:measures(t,[(r['actual'][t],*v[k]) for r,v in stored])
                                for k in ('base','shadow')}
        summary['prospective']['vs_base']=paired_deltas(t,stored,'base','shadow')
    return summary

def diagnostics(t,records):
    groups=defaultdict(list)
    for row,pred in records:
        f=row['features']
        for kind,prefix in (('phase','context/phase/'),('style','condition/style/')):
            keys=[k[len(prefix):] for k,v in f.items() if k.startswith(prefix) and v]
            key=keys[0] if len(keys)==1 else 'unknown'
            groups[kind+'/'+key].append((row,pred))
    return {k:metrics(t,v) for k,v in sorted(groups.items())}

def _transitions(rows,field):
    pairs=[]
    seen=set()
    prev={}
    for row in rows:
        legal=row.get('legal')
        obs=row.get('observation')
        val=row['features'].get('condition/'+field)
        if not (type(legal) is int and 0<=legal<=300 and val in (0,1) and type(obs) is dict):continue
        proof=obs.get(field)
        if not (type(proof) is str and proof and len(proof)<=256) or proof in seen:continue
        seen.add(proof)
        key=row['game'],row['innings']
        if key in prev:
            then,prior,stamp=prev[key]
            gap=legal-then
            if 1<=gap<=12 and row['cutoff']>stamp:
                pairs.append((gap,prior,val,row['game']))
        prev[key]=legal,val,row['cutoff']
    return pairs

def _pwet(dry,wet,start,gap):
    # Closed form of the d-step transition matrix. Intermediate reversals are possible.
    equilibrium=(1-dry)/(2-dry-wet)
    return equilibrium+(start-equilibrium)*(wet+dry-1)**gap

def _rates(pairs):
    counts=Counter((d,x,y) for d,x,y,_ in pairs)
    def score(a,b):
        return sum(n*loss('wet_state',_pwet(a,b,x,d),y) for (d,x,y),n in counts.items())
    dry=wet=.5
    step=.05
    for _ in range(5):
        _,dry,wet=min((score(a,b),a,b) for a in [dry+i*step for i in range(-10,11)]
                      for b in [wet+j*step for j in range(-10,11)] if 1e-6<a<1-1e-6 and 1e-6<b<1-1e-6)
        step/=10
    return dict(n=len(pairs),wet=wet,dry=dry,survival=statistics.fmean(wet if x else dry for d,x,y,_ in pairs),
                prevalence=statistics.fmean(y for d,x,y,_ in pairs))

def transition_metrics(rows,field,rates):
    pairs=_transitions(rows,field)
    return dict(n=len(pairs),games=len({game for d,x,y,game in pairs}),
                fitted=measures('wet_state',[(y,_pwet(rates['dry'],rates['wet'],x,d),None) for d,x,y,_ in pairs]),
                pooled=measures('wet_state',[(y,rates['prevalence'],None) for d,x,y,_ in pairs]))

def persistence(rows,validation=None):
    """Estimate each state from distinct direct reports in training only."""
    out={}
    for field in FIELDS:
        pairs=_transitions(rows,field)
        subsets=([p for p in pairs if p[1]==level] for level in (0,1))
        if not all(len(z)>=30 and len({x[3] for x in z})>=8 and 3<=sum(x[2] for x in z)<=len(z)-3
                   and any(x[0]==1 for x in z) for z in subsets):continue
        fit=_rates(pairs)
        if validation is not None:
            v=transition_metrics(validation,field,fit)
            if (v['n']<30 or v['games']<6 or v['fitted']['log_loss']>=v['pooled']['log_loss']
                    or v['fitted']['brier']>v['pooled']['brier']):continue
        out[field]=fit
    return out
