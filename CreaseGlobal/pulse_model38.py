"""Zero-weight, versioned MatchPulse candidates and joint historical continuation estimates."""
from collections import defaultdict
import hashlib,heapq,json,math,statistics
from pathlib import Path
import engine_rules as er
from pulse_learning38 import ARM,PROTOCOL,inputs
from pulse_archive38 import RULE,digest
def fit(rows,arm):
    # Logistic residual on the frozen champion log odds. Coordinate Newton updates, L2 shrinkage.
    if arm=='champion':return []
    xs=[inputs(r,arm) for r in rows];ys=[r['labels']['wicket'] for r in rows]
    score=[er.logit(r['q']) for r in rows]
    cols=[[ (j,x) for j,x in enumerate(col) if x] for col in zip(*xs)]
    coef=[0.]*len(cols);penalty=PROTOCOL['regularization']
    for step in range(9):
        for k,col in enumerate(cols):
            g=-coef[k]*penalty;h=penalty
            for j,x in col:
                q=er.sigmoid(score[j]);g+=(ys[j]-q)*x;h+=q*(1-q)*x*x
            delta=max(-.5,min(.5,g/h))
            coef[k]+=delta
            for j,x in col:score[j]+=delta*x
    return coef
def vote(row,arm,coefs,q=None):
    v=row['q'] if q is None else q
    return er.sigmoid(er.logit(v)+math.sumprod(inputs(row,arm),coefs)) if coefs else v
def predict(row,model):
    out={}
    for arm,(coef,fraction) in model.items():
        if arm=='both+sense' and row.get('sense') is None:continue
        q=row['q'];raw=vote(row,arm,coef)
        out[arm]=q+fraction*(raw-q)
    return out
def train(train,valid):
    out={}
    for arm in ARM:
        coef=fit(train,arm)
        delta=[(vote(r,arm,coef)-r['q'],r['labels']['wicket']-r['q']) for r in valid]
        # One calibration parameter per arm, no change to the reference.
        scale=max(0.,min(1.,sum(x*y for x,y in delta)/(sum(x*x for x,y in delta)+1e-10)))
        out[arm]=[coef,scale]
    return out

def group(row):return (row['group'],row['n'],row['i'])
def point(r):
    return [r['r']/(120 if r['fmt']=='T20' else 250),r['w']/5,(r['target'] or 0)/(90 if r['fmt']=='T20' else 170),
            r['pattern'][0],r['pattern'][4],r['pattern'][5]*.3,r['pattern'][6]*.25]
def build_bank(rows):
    bank=defaultdict(list)
    for r in rows:
        y=r['labels'];L=RULE[r['fmt']][0]
        part='tie' if y['result']=='tie' else 'defense' if y['result']=='defense' else 'early' if y['earlyWin'] else 'last'
        reply=y['reply'] if r['i']==1 else y['reply']-r['r']
        bank[group(r)].append((point(r),r['game'],r['available'],part,y['first']-r['r'] if r['i']==1 else y['first'],
             reply,y['replyOut'],[y[k] for k in ('2','3','5')],r['scope']))
    return bank
def joint(r,bank):
    # Same-stage donors, each an intact observed suffix. Never multiply marginals.
    x=point(r)
    sample=heapq.nsmallest(48,((sum((a-b)**2 for a,b in zip(x,t[0])),t[1],t) for t in bank.get(group(r),())
         if t[1]!=r['game'] and t[2]<r['day'] and t[8]==r['scope']))
    if len(sample)<25:return
    total=len(sample);partition=dict.fromkeys(('early','last','defense','tie'),0)
    other=dict.fromkeys(('outBelowPar','highDefense','tight','recovery'),0)
    added={k:[] for k in ('2','3','5')};risk=dict.fromkeys(added,0)
    t=r.get('target');ref=r['ref'];L=RULE[r['fmt']][0]
    for _,_,(_,game,day,part,first,reply,out,paths,_) in sample:
        partition[part]+=1
        # Project regulation margins in runs against the actual target once known.
        first=t-1 if t else max(r['r'],first+r['r'])
        chase=part in ('early','last')
        margin=0 if part=='tie' else max(1,(t-1 if t else first)-(r['r']+reply if t else reply))
        other['outBelowPar']+=int(not chase and out and max(r['r'] if t else 0,first-margin)<ref['par'])
        other['highDefense']+=int(part=='defense' and first>=ref['high'] and margin>=.15*ref['par'])
        other['tight']+=int(part in ('last','tie') or (part=='defense' and margin<=.04*ref['par']))
        other['recovery']+=int(bool(t and r['pattern'][0]<=-.1 and chase))
        for k,(runs,w) in zip(added,paths):
            # Short windows stop at the actual finish. Keep donor values for evaluation only.
            added[k].append(runs)
            risk[k]+=int(min(w,10-r['w'])>=2)
    for k in added:
        z=sorted(added[k]);added[k]=[statistics.fmean(z),z[total//10],z[min(total-1,9*total//10)]]
    part={k:v/total for k,v in partition.items()}
    result=dict(n=total,partition=part,win=part['early']+part['last'],joint={k:v/total for k,v in other.items()},
        clusters={k:v/total for k,v in risk.items()},added=added,
        examples=[dict(game=id,available=v[2]) for _,id,v in sample[:3]],maxDate=max(v[2] for _,_,v in sample))
    if not math.isclose(sum(part.values()),1) or result['joint']['highDefense']>part['defense']:raise ValueError('partition')
    return result
