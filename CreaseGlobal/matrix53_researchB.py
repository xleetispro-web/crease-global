"""Offline, zero-weight paired development study. No deployment or live verification.
Reuses the frozen Cricsheet prefixes and validates the installed champion's output on each.
"""
from pathlib import Path
import sys
if __name__=='__main__': sys.path.insert(0,str(Path(__file__).resolve().parent))
from collections import Counter,defaultdict
from contextlib import contextmanager
from unittest.mock import patch
from datetime import datetime,timezone
import math,json,time,gzip,hashlib
import archive29,history,inference42,engine_rules
import matrix53_research as prior
from matrix53 import Book,digest,day,months24
from matrix53_archive import read

PROTOCOL=dict(version='matrix-53B-development-1',weight=0,target='Next attempted delivery, all team runs and team wicket including extras',
    classes=['0','1','2','3','4','6','other'],cuts=list(prior.CUTS),start='2026-01-01',
    confidence='Paired 95% normal intervals clustered by match for at least 30 matches. Descriptive, unadjusted.',
    scope='Historical development evidence only. Previously inspected tests through 14 Dec. Never read extension labels or later rows.',
    reserve='Do not open. Require new eligible prospectively issued outcomes after this protocol freezes.',
    groups=['T20','ODI'],features=['recentRole','direct','venuePhase'],minimum=dict(fit=[350,40],calibration=[80,8],selection=[80,8],test=[80,8]),
    liftFit='Single regularized score step for each event margin with all eligible covariates in the arm. Fixed L2 16. No intercept.',
    calibration='Bound the mixture of champion and adjusted joint laws to [0,1], minimize sum of wicket and run Briers on calibration.',
    selection='Smallest sum of binary and categorical Brier on selection rows. Ties prefer champion. All development results disclosed.',
    interval='Equal-tail 80% next-attempt total runs, generalized inverse CDF at 10% and 90%. MAE of median.',
    lowSupport='Zero, 1-23 or >=24 preceding legal meetings of these two players in the same phase and cohort. Missing identity separate.',
    freshness='Days since older of the last two role appearances. No live timestamps or network freshness inferred.')
BLOCKS=('recentRole','direct','venuePhase')
ARMS={'champion':(), **{k:(k,) for k in BLOCKS},'joint':BLOCKS,
      **{'drop-'+k:tuple(a for a in BLOCKS if a!=k) for k in BLOCKS}}
K=len(PROTOCOL['classes'])
def category(r):
    if type(r)!=int or r<0:raise ValueError('Invalid team runs')
    return r if r<=4 else 5 if r==6 else 6
def eligible(g):
    return PROTOCOL['start']<=g['day']<PROTOCOL['cuts'][-1] and g['available']<PROTOCOL['cuts'][-1]
def ready(parts):
    return all(len(parts.get(k,()))>=n and len(set(x['game'] for x in parts[k]))>=m
               for k,(n,m) in PROTOCOL['minimum'].items())
def filehash(p):return hashlib.sha256(p.read_bytes()).hexdigest()
@contextmanager
def installed(root,proto):
    here=Path(__file__).resolve().parent
    for mod in ('engine_rules.py','inference42.py','engine_global.py','engine.py'):
        if filehash(here/mod)!=filehash(root/mod):raise ValueError('Staged engine differs from laptop')
    if prior.digest_engine(root)!=proto['engine']:raise ValueError('Frozen model mismatch')
    bundle=json.loads(gzip.decompress((root/'engine_models.json.gz').read_bytes()))
    review=json.loads((root/'wicket_review.json').read_bytes())
    if review['models_sha256']!=proto['engine'][0]:raise ValueError('Review mismatch')
    # The staging tree intentionally omits private weights. Supply only verified bytes in this process.
    with patch.object(inference42,'models',lambda:bundle),patch.object(inference42,'review_wickets',lambda:review['groups']):
        yield
def flatten(law):
    merged=defaultdict(float)
    for event,p in law.items():
        if p<0 or not math.isfinite(p):raise ValueError('Invalid mass')
        merged[event[0],int(event[3])]+=p
    if not math.isclose(sum(merged.values()),1,abs_tol=1e-10):raise ValueError('Probability sum')
    return [(r,w,v)for (r,w),v in sorted(merged.items()) if v]
def support(n):
    return 'none' if n==0 else 'sparse' if n<24 else '24+'
def blocks(book,g,base,r,prefix):
    fmt=g['fmt'];cut=g['day'];phase=r['phase']
    a,_,b=engine_rules.next_pair(prefix[-1],r['n'],engine_rules.rules(fmt))
    if prefix[-1]['wicket']:a=None
    known=bool(a and b)
    pairs=book.contact(a,b,cut,g['id'])[phase] if known else [0]*6
    roles=[];age=[];recent=[]
    for uid,key in ((a,'balls'),(b,'attempts')):
        rs=[x for x in book.before(uid,cut,g['id']) if x[-1].get(key) and x[0]>=months24(cut)] if uid else []
        if rs:age.append((day(cut)-day(rs[0][0])).days)
        # Conditional on actual role appearances, independent batting and bowling usage.
        roles.append(len(rs))
        z=Counter()
        for e in rs[:5]:z.update(e[-1])
        if key=='balls':
            recent.extend([(z['boundaries']-.12*z['balls'])/(z['balls']+40),z['opener']/(len(rs[:5])+3)])
        else:
            recent.extend([(z['dotBalls']-.4*z['legal'])/(z['legal']+40),z['extras']/(z['attempts']+40)])
    age_label='unknown' if len(age)<2 else '0-30d' if max(age)<=30 else '31-90d' if max(age)<=90 else '91d+'
    v=dict(recentRole=base['form']+recent,direct=base['pair'][:4] if known and pairs[0] else [0.]*4,
           venuePhase=base['venue']+base['league'])
    return v,dict(pair=support(pairs[5]) if known else 'unknown',form='both5+' if min(roles)>=5 else 'thin' if min(roles)>0 else 'missing',
         phase=phase,freshness=age_label,innings='first' if r['i']==1 else 'chase',competition=g['league'])
def extract(book,cache,db,raw,ver,observer=None):
    h=prior.History(book);stats=Counter();parts=defaultdict(list)
    for g in sorted(book.all.values(),key=lambda x:(x['day'],x['id'])):
        if not eligible(g):continue
        k=g['id']
        snap=cache.execute("""select sha,packet from snapshots join active using(id,sha)
                    where ver=? and id=?""",(ver,k)).fetchone()
        if snap is None:continue
        sha,data=snap;packet=archive29.unpack(data);fold=prior.split(g)
        stats['cached']+=len(packet['rows']);stats['incumbentAbstained']+=packet['abstained']
        if g['hold'] or sha!=g['sha']:stats['quarantined']+=len(packet['rows']);continue
        if fold=='crossing':stats['crossing']+=len(packet['rows']);continue
        if fold not in PROTOCOL['minimum']:raise ValueError('Reserved game')
        h.advance(g['day'])
        source,doc=archive29.source(db,raw,k)
        if source!=sha:stats['revision']+=len(packet['rows']);continue
        innings=history.parse(doc,k)
        for r in packet['rows']:
            inc=innings[r['i']-1];prefix=inc['balls'][:r['attempt']]
            if (r['day']!=g['day'] or r['game']!=k or r['scope']!=g['scope'] or digest(prefix)!=r['prefix']
                    or r['n']!=sum(x['legal'] for x in prefix) or inc['target']!=r['target']
                    or r['r']!=sum(x['runs'] for x in prefix) or r['w']!=sum(int(x['wicket']) for x in prefix)):raise ValueError('Prefix mismatch')
            prepared=inference42.prepare(prefix,g['fmt'],inc['target'],None,g['gender'],g['day'],inc['competition'],
                                     inc['venue'],inc['team'],prospective=True)
            if not isinstance(prepared,tuple):raise ValueError('Champion abstained')
            pred=prepared[0];law=flatten(prepared[5])
            if (not math.isclose(pred['probs']['wicket'],r['q'],abs_tol=1e-10) or
                    any(abs(v['wicket']-q)>1e-9 for v,q in zip(pred['engines'],r['votes'],strict=True))):
                raise ValueError('Champion changed')
            if observer is None:
                features=h.features(g,r,prefix,inc['team'],next(x for x in (g['team1'],g['team2'])if x!=inc['team']))
                if not features:stats['missingPrior']+=1;continue
                x,levels=blocks(book,g,features[0],r,prefix)
            else:
                x,levels,coverage=observer(h,g,r,prefix)
                features=(coverage,)
            # Resolve labels only once the pre-event features and base distribution are frozen.
            event=inc['balls'][r['attempt']];runs=event['runs'];w=int(event['wicket'])
            if runs!=r['labels']['runs'] or w!=r['labels']['wicket']:raise ValueError('Outcome mismatch')
            parts[fold].append(dict(game=k,origin=r['prefix'],x=x,level=levels,law=law,y=w,runs=runs,q=r['q'],features=features[0]))
    return parts,dict(stats)


def values(law):
    p=[0.]*(K+1)
    for r,w,mass in law:
        p[category(r)]+=mass
        p[-1]+=mass*w
    return p
def labels(row):
    out=[0.]*(K+1)
    out[category(row['runs'])]=1.
    out[-1]=row['y']
    return out
def vector(row,arm):
    return [x for b in ARMS[arm] for x in row['x'][b]]

def solve(A,b):
    # Solve a small symmetric positive-definite system. Every diagonal includes positive ridge.
    n=len(b)
    a=[r[:]+[y] for r,y in zip(A,b,strict=True)]
    for k in range(n):
        pivot=a[k][k]
        if not math.isfinite(pivot) or pivot<=0:raise ValueError('Ill-conditioned normal equation')
        a[k]=[y/pivot for y in a[k]]
        for i in range(n):
            if i!=k:
                step=a[i][k];a[i]=[x-step*y for x,y in zip(a[i],a[k])]
    return [row[-1] for row in a]

def train(rows):
    # One score step on each Bernoulli margin. A common joint-law tilt keeps wicket/run co-occurrence.
    columns=[(block,j)for block in BLOCKS for j in range(len(rows[0]['x'][block]))]
    n=len(columns);normal=[[[0.]*n for _ in range(n)]for _ in range(K+1)];score=[[0.]*n for _ in range(K+1)]
    for row in rows:
        xs=[(i,x)for i,x in enumerate(vector(row,'joint'))if x]
        for g,(p,y) in enumerate(zip(values(row['law']),labels(row),strict=True)):
            if not 0<p<1:continue
            grad=score[g];mat=normal[g];v=p*(1-p)
            for i,x in xs:
                grad[i]+=x*(y-p);a=mat[i];w=x*v
                for j,z in xs:a[j]+=w*z
    fitted={}
    for arm,blocks_used in ARMS.items():
        if not blocks_used:continue
        ids=[i for i,(b,k)in enumerate(columns)if b in blocks_used]
        fitted[arm]=[solve([[mat[i][j]+16*(i==j)for j in ids]for i in ids],[grad[i]for i in ids])
                     for mat,grad in zip(normal,score)]
    return fitted

def adjust(row,arm,beta):
    x=vector(row,arm)
    logs=[min(2.,max(-2.,math.sumprod(c,x))) for c in beta]
    q=[(r,w,p*math.exp(logs[category(r)]+w*logs[-1])) for r,w,p in row['law']]
    total=sum(z for _,_,z in q)
    return [(r,w,z/total) for r,w,z in q]
def blend(law,adjusted,weight):
    if not 0<=weight<=1:raise ValueError('Invalid shrinkage')
    if weight==0:return law
    return [(r,w,p+weight*(z-p)) for (r,w,p),(_,_,z)in zip(law,adjusted,strict=True)]
def calibrate(rows,arm,beta):
    num=den=0.
    for row in rows:
        p=values(row['law']);q=values(adjust(row,arm,beta));actual=labels(row)
        for u,v,y in zip(p,q,actual):
            num+=(v-u)*(y-u);den+=(v-u)**2
    return max(0.,min(1.,num/den)) if den>1e-12 else 0.
def predict(row,arm,model,weight):
    if arm=='champion' or weight[arm]==0:return row['law']
    return blend(row['law'],adjust(row,arm,model[arm]),weight[arm])
def rawscore(row,law):
    p=values(law)
    target=row['runs'];w=row['y'];c=category(target)
    support=defaultdict(float)
    for r,_,mass in law:support[r]+=mass
    cum=0.;q=[]
    for r,y in sorted(support.items()):
        cum+=y
        while len(q)<3 and cum>= (.1,.5,.9)[len(q)]:q.append(r)
    if not math.isclose(cum,1.,abs_tol=1e-10) or len(q)!=3:raise ValueError('Invalid support')
    win=p[-1];top=max(range(K),key=lambda i:p[i])
    ll=lambda x:-math.log(max(1e-15,x))
    return dict(wicket=(win-w)**2,wicketLoss=ll(win if w else 1-win),
           runsBrier=sum((v-(j==c))**2 for j,v in enumerate(p[:-1])),runsLoss=ll(p[c]),
           mae=abs(q[1]-target),coverage=int(q[0]<=target<=q[2]),width=q[2]-q[0],
           risk=win,trueWicket=w,top=p[top],hit=float(top==c),unsupported=int(p[c]==0))
def bands(s,anchor):
    groups=defaultdict(list)
    for v in s:groups[v['game']].append(v)
    n=len(s);m=len(groups)
    def stat(key):
        mu=sum(i[key]for i in s)/n
        delta=sum(i[key]-i[anchor][key]for i in s)/n
        ci=None
        if m>=30:
            variance=sum(sum(t[key]-t[anchor][key]-delta for t in g)**2 for g in groups.values())*m/(m-1)/n**2
            d=1.96*math.sqrt(variance);ci=[delta-d,delta+d]
        return mu,delta,ci
    return {k:stat(k)for k in ('wicket','wicketLoss','runsBrier','runsLoss','mae','coverage','width')}
def calibration(scores,kind):
    bins=defaultdict(lambda:[0,0.,0])
    for x in scores:
        p,y=(x['risk'],x['trueWicket'])if kind=='wicket' else (x['top'],x['hit'])
        i=min(99,int(p*100));bucket=(i//2)*2 if kind=='wicket' else (i//5)*5
        b=bins[bucket];b[0]+=1;b[1]+=p;b[2]+=y
    return dict(ece=sum(abs(y-z)for n,y,z in bins.values())/len(scores),bins=dict(sorted(bins.items())))
def evaluate(rr,model,weight,chosen=None):
    if not rr:return {}
    scores={arm:[dict(rawscore(t,predict(t,arm,model,weight)),game=t['game']) for t in rr]
             for arm in ('champion',*model)}
    for arm,batch in scores.items():
        for j,v in enumerate(batch):
            v['against']=scores['champion'][j]
            v['versusJoint']=scores.get('joint',scores['champion'])[j]
    def summarize(ids,arms,full):
        count=len(ids);games=len({rr[j]['game'] for j in ids});out={}
        for arm in arms:
            s=[scores[arm][i]for i in ids]
            b=bands(s,'against')
            if full:
                b['wicketCalibration']=calibration(s,'wicket')
                b['topRunCalibration']=calibration(s,'run')
                b['noRunSupport']=sum(t['unsupported']for t in s)
                if arm.startswith('drop-'):b['dropMinusJoint']=bands(s,'versusJoint')
            out[arm]=b
        return dict(n=count,games=games,eligiblePrecision=bool(games>=30 and count>=1500),
                    wicketRate=sum(rr[j]['y'] for j in ids)/count,
                    runCounts=dict(Counter(PROTOCOL['classes'][category(rr[j]['runs'])]for j in ids)),scores=out)
    total=summarize(range(len(rr)),scores.keys(),True)
    if chosen is not None:
        groups=defaultdict(list)
        for j,t in enumerate(rr):
            for category_name,name in t['level'].items():groups[category_name,name].append(j)
        for (axis,name),ids in groups.items():
            arms=['champion']
            if model:
                arms=list(dict.fromkeys(arms+['joint',chosen]+(['direct'] if axis=='pair' else [])))
            total.setdefault('by',{}).setdefault(axis,{})[name]=summarize(ids,arms,False)
    return total
def prior_check(rr,prior_file,metadata,group):
    if not prior_file.exists() or not metadata.get('fingerprint'):return None
    old=json.loads(prior_file.read_bytes())
    if prior.digest(old)!=metadata['fingerprint'] or old['group']!=group or old['weight']!=0:raise ValueError('Old coefficient fingerprint')
    scores={}
    for arm,(beta,w) in old['beta'].items():
        if arm=='calibrator':
            for row in rr:row['features']['calibrator']=[]
        p=[x['q']+w*(prior.predict(x,arm,beta)-x['q'])for x in rr]
        result=prior.metrics(rr,p)
        scores[arm]=[result['brier'],result['loss']]
        if (not math.isclose(scores[arm][0],metadata['test'][arm]['brier'],abs_tol=1e-12)
            or not math.isclose(scores[arm][1],metadata['test'][arm]['loss'],abs_tol=1e-12)):raise ValueError('Frozen development comparison changed')
    return scores
def choose(selection):
    def loss(k):
        v=selection['scores'][k];return v['wicket'][0]+v['runsBrier'][0]
    return min(selection['scores'],key=loss)
def cohort(parts,previous,old,group):
    counts={k:[len(v),len({t['game'] for t in v})] for k,v in parts.items()}
    result=dict(splits=counts,testOrigins=digest([(x['game'],x['origin']) for x in parts['test']]),
               eligibleFit=ready(parts),productionWeight=0)
    if not ready(parts):
        result.update(test=evaluate(parts['test'],{}, {},'champion'),hold='Below original split support threshold')
        return result
    result['priorReplay']=prior_check(parts['test'],old,previous,group)
    fit=train(parts['fit'])
    weights={arm:calibrate(parts['calibration'],arm,b)for arm,b in fit.items()}
    result.update(fingerprint=digest(fit),calibrationScale=weights,finishedUTC=datetime.now(timezone.utc).isoformat())
    selection=evaluate(parts['selection'],fit,weights)
    arm=choose(selection)
    result.update(selection=selection,selected=arm,test=evaluate(parts['test'],fit,weights,arm))
    return result

def run(root,index,pulse,prior_dir,dest):
    root=Path(root);index=Path(index);dest=Path(dest);prior_dir=Path(prior_dir)
    if any(dest.resolve().is_relative_to(x.resolve()) for x in (root,index.parent,prior_dir)) or (root/'private/server35.flag').exists():
        raise ValueError('Isolated laptop results folder required')
    dest.mkdir(exist_ok=True,parents=True)
    policy=dest/'protocol.json'
    if policy.exists() and json.loads(policy.read_bytes())!=PROTOCOL:raise ValueError('Keep protocol immutable')
    if not policy.exists():policy.write_text(json.dumps(PROTOCOL,indent=2),encoding='utf8')
    base=json.loads((prior_dir/'evaluation.json').read_bytes())
    start=time.perf_counter()
    with read(index) as d,read(pulse)as s,read(root/'private/library.db') as db,read(root/'deliveries.sqlite') as raw:
        for c in (d,s,db):c.execute('begin')
        meta=json.loads(s.execute("select info from checkpoints where step='protocol'").fetchone()[0])
        if meta['revision']!=base['frozen']:raise ValueError('Different frozen prefix archive')
        doc=dict(protocol=digest(PROTOCOL),archive=meta['revision'],method=meta['engine'],groups={},
                 pairedColumns=['mean','candidate minus champion','paired 95% interval or null for <30 matches'],
                 decision='Retain champion. Historical diagnostics only. No live settlements, no promotion.')
        with installed(root,meta):
            for group,meta0 in base['groups'].items():
                book=Book(d,*group.split('/'));parts,stats=extract(book,s,db,raw,meta['revision'])
                summary=cohort(parts,meta0,index.parent/('shadow-'+group.replace('/','-')+'.json'),group)
                summary.update(counts=stats)
                doc['groups'][group]=summary
                print(group,stats,summary.get('selected','held'),round(time.perf_counter()-start,2),flush=True)
                book.people.cache_clear();book.pairs.cache_clear()
        doc['seconds']=time.perf_counter()-start
        (dest/'paired.json').write_text(json.dumps(doc,indent=1,allow_nan=False),encoding='utf8')
if __name__=='__main__':run(*sys.argv[1:])
