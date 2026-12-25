"""Same-attempt audit of frozen, labelled votes. Never fits, deploys, or queries a provider."""
from collections import Counter,defaultdict
from math import log,isfinite
import json,random
import archive29, matrix53_archive as store, matrix53_research as protocol

NAMES=('Gradient boosting','Bayesian','Sequential','State bootstrap','Context','Sixth Sense shadow','Champion')
def score(records,index):
    clusters=defaultdict(list)
    n=len(records);brier=loss=0.;bins=defaultdict(list)
    for game,hit,votes,_ in records:
        p=votes[index];q=votes[-1]
        brier+=(p-hit)**2
        loss-=log(max(1e-15,p if hit else 1-p))
        bins[min(49,int(50*p))].append((p,hit))
        clusters[game].append((p-hit)**2-(q-hit)**2)
    ci=None
    if len(clusters)>=30:
        portions=[(sum(v),len(v)) for _,v in sorted(clusters.items())]
        rng=random.Random(5346)
        diffs=[]
        for _ in range(2000):
            z=rng.choices(portions,k=len(portions))
            diffs.append(sum(a for a,_ in z)/sum(b for _,b in z))
        diffs.sort();ci=[diffs[49],diffs[1949]]
    ece=sum(abs(sum(p-y for p,y in bucket)) for bucket in bins.values())/n
    reliability=[dict(lower=k/50,n=len(s),mean=sum(p for p,_ in s)/len(s),observed=sum(y for _,y in s)/len(s))
                 for k,s in sorted(bins.items())]
    return dict(brier=brier/n,logLoss=loss/n,calibration2=ece,delta95=ci,
       meanEffectiveWeight=sum(r[3][index] for r in records)/n if index<6 else None,reliability=reliability)

def evaluate(index,snapshots,base):
    result=dict(source='Frozen MatchPulse forecast archive. Development rows. No fresh forward or independent live result.',
       cutoff='2026-10-15 through 2026-12-14, availability before 15 December',groups={})
    with store.read(index) as db,store.read(snapshots) as cache:
        meta=json.loads(cache.execute("select info from checkpoints where step='protocol'").fetchone()[0])
        if meta['revision']!=base['frozen']:raise ValueError('Archive revision')
        result.update(revision=meta['revision'],engine=meta['engine'],six=meta['six'])
        for group in base['groups']:
            rows=[];seen=set()
            for g in db.execute("""select * from game where fmt=? and gender=? and scope=? and hold=''
                        and day>='2026-10-15' and available<'2026-12-15' order by day,id""",group.split('/')):
                if protocol.split(g)!='test':continue
                snap=cache.execute("""select packet from snapshots join active using(id,sha)
                                 where id=? and sha=? and ver=?""",(g['id'],g['sha'],meta['revision'])).fetchone()
                if not snap:continue
                for r in archive29.unpack(snap[0])['rows']:
                    key=(g['id'],r['i'],r['attempt'])
                    if key in seen or r['group']+'/'+r['scope']!=group or r['game']!=g['id']:raise ValueError('Origin mismatch')
                    seen.add(key)
                    v=r['votes']+[r['sense'],r['q']];w=r['weights']+[0]
                    if len(v)!=7 or len(w)!=6 or not all(isfinite(p) and 0<=p<=1 for p in v+w):raise ValueError('Invalid record')
                    if abs(sum(w)-1)>1e-6:raise ValueError('Weight total')
                    rows.append((g['id'],int(r['labels']['wicket']),v,w))
            if not rows:continue
            pos=sum(r[1] for r in rows)
            result['groups'][group]=dict(n=len(rows),games=len(set(r[0] for r in rows)),
               events=pos,prevalence=pos/len(rows),comparison={name:score(rows,i) for i,name in enumerate(NAMES)})
    return result
