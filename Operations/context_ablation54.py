"""Secondary, descriptive ground-only ablation on the already frozen origins.
Opens neither raw history nor a match outside the closed development folds.
"""
from pathlib import Path
from collections import defaultdict
import gzip,json,sqlite3,sys,math,random,statistics
from contextlib import closing
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'CreaseGlobal'))
import archive29,player54, matrix53_research as protocol
from matrix53 import digest
import matrix53_researchB as pair

def estimate(rows):
    return sum(x*(y-p) for _,p,x,y in rows)/(16+sum(p*(1-p)*x*x for _,p,x,y in rows))

def adjust(p,x,w):
    if not x or not w:return p
    return 1/(1+math.exp(-math.log(p/(1-p))-x*w))

def loss(p,y):return -math.log(p if y else 1-p)

def compare(rows,w):
    pairs=defaultdict(list);results=[];rng=random.Random(2054)
    for key,p,x,y in rows:
        q=adjust(p,x,w)
        pairs[key].append((q-y)**2-(p-y)**2)
        results.append((p,q,y))
    chunks=[(sum(vals),len(vals)) for vals in pairs.values()]
    def replicate():
        a=b=0
        for v,n in rng.choices(chunks,k=len(chunks)):a+=v;b+=n
        return a/b
    ci=sorted(replicate() for _ in range(2000))
    def meter(seq):
        cells=defaultdict(list)
        for p,y in seq:cells[min(9,int(p*10))].append(p-y)
        return dict(brier=sum((p-y)**2 for p,y in seq)/len(seq),
            logLoss=sum(loss(p,y) for p,y in seq)/len(seq),ece10=sum(abs(sum(v))for v in cells.values())/len(seq))
    base=meter([(p,y)for p,q,y in results]);after=meter([(q,y)for p,q,y in results])
    return dict(champion=base,challenger=after,delta=after['brier']-base['brier'],ci95=[ci[49],ci[1949]],events=len(rows),matches=len(pairs))

def run(index,pulse,pinned,matrix,training):
    read=lambda p:closing(sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True))
    extra=player54.supplement(player54.revision(pinned,player54.EXTRA_PIN))
    prior=json.loads(matrix.read_bytes())
    if protocol.digest_engine(training)!=prior['engines']:raise ValueError('engine')
    result={}
    with read(index) as m,read(pulse) as f:
        m.row_factory=sqlite3.Row
        for name,ref in prior['groups'].items():
            parts=defaultdict(list);ids=[];support=defaultdict(int);starts=defaultdict(int)
            for g in m.execute('select * from game where fmt=? and gender=? and scope=? and day>=? and day<? and available<? and hold="" order by day,id',(*name.split('/'),pair.PROTOCOL['start'],protocol.CUTS[-1],protocol.CUTS[-1])):
                fold=protocol.split(g)
                if fold not in pair.PROTOCOL['minimum']:continue
                k=g['id'];seq=f.execute('select packet from snapshots join active using(id,sha) where ver=? and id=? and sha=?',(prior['revision'],k,g['sha'])).fetchone()
                if not seq:continue
                v=extra['ground'].get(k)
                x=max(-2,min(2,v[3]-v[1])) if v else 0.
                for row in archive29.unpack(seq[0])['rows']:
                    if k!=row['game'] or row['day']!=g['day']:raise ValueError(k)
                    if fold=='test':ids.append((k,row['prefix']))
                    if v:support[fold]+=1
                    if k in extra['start']:starts[fold]+=1
                    parts[fold].append((k,row['q'],x,row['labels']['wicket']))
            if digest(ids)!=ref['testOrigins']:raise ValueError(name+' test origins')
            counts={k:[len(rows),len(set(t[0]for t in rows))]for k,rows in parts.items()}
            if counts!=ref['splits']:raise ValueError('fold mismatch')
            info=result[name]=dict(counts=counts,origins=digest(ids),groundSupport=dict(support),calendarDescriptiveOnly=dict(starts),productionWeight=0)
            if any(counts.get(k,[0])[0]<n or counts[k][1]<a for k,(n,a)in pair.PROTOCOL['minimum'].items()):
                info.update(held='Existing fold minimum');continue
            w=estimate(parts['fit'])
            def cost(alpha):
                return sum(loss(adjust(p,x,alpha*w),y)for _,p,x,y in parts['calibration'])
            alpha=min((0,.25,.5,.75,1.),key=cost)
            info.update(coef=w,scale=alpha,raw=compare(parts['test'],w),calibrated=compare(parts['test'],alpha*w))
            if abs(info['raw']['champion']['brier']-ref['test']['scores']['champion']['wicket'][0])>1e-10:raise ValueError('baseline')
    return result
