"""Laptop only. T20 resource surface and innings-target audit. Does not deploy.
2024 fit, 2025 calibration, 2026 historical audit ending 14 December.
Every ten legal balls. No Perth incident, updated post-match player data or future features.
"""
import math,statistics as st,json,time,random,collections as co
from contextlib import closing
from pathlib import Path
import archive29 as ar,train29,world,core,make_data,horizons as hz

def sig(v):
    return 1/(1+math.exp(-max(-26,min(26,v))))
def dot(x,b):
    return math.sumprod(x,b)
def resource(left,need,hands):
    # All slopes are nonnegative in resource space. A dot changes the inputs,
    # never the preceding probability. Boundaries, runs, extras and targets can change direction.
    return (1.,left/60,-need/80,hands/5,-math.log1p(need/left),
        math.log1p(hands),math.sqrt(left*hands)/12,-need/math.sqrt(left)/12)
def logfit(data,mask=()):
    b=[0.]*len(data[0][0]);raw=[0.]*len(data)
    for _ in range(30):
        for j in range(len(b)):
            if j in mask:continue
            g=-.8*b[j];h=.8
            for i,(x,y) in enumerate(data):
                p=sig(raw[i]);g+=x[j]*(y-p);h+=x[j]**2*p*(1-p)
            v=b[j]+g/h if j==0 else max(0.,b[j]+g/h)
            for i,(x,y) in enumerate(data):raw[i]+=(v-b[j])*x[j]
            b[j]=v
    return b
def runfit(data):
    b=[0.]*len(data[0][0]);res=[y for x,y in data]
    for _ in range(45):
        for j in range(len(b)):
            x=[v[j] for v,y in data];d=(dot(x,res)-.5*b[j])/(dot(x,x)+.5)
            b[j]+=d
            for i,v in enumerate(x):res[i]-=d*v
    return b
def rows(group,db,src,pin,lo,hi,check):
    for g,info,parts in train29.stream(db,src,pin,group,lo,hi):
        if len(parts)!=2 or info.get('overs')!=20 or info.get('balls_per_over')!=6 or info.get('outcome',{}).get('method'):continue
        if any(s[4] or s[5] or s[3]>120 or (s[3]<120 and s[2]!=10 and not (i==1 and s[1]>parts[0][0][1])) for i,(s,bb,_) in enumerate(parts)):continue
        if any((sum(b['runs'] for b in bb),sum(b['wicket']for b in bb),sum(b['legal']for b in bb))!=tuple(s[1:4]) for s,bb,_ in parts):continue
        for i,(s,bb,_) in enumerate(parts):
            if not check and not i:continue
            if check:bb=[dict(b,wicket=bool(b['wicket']),extras=b['runs']-b['bat']) for b in bb]
            target=parts[0][0][1]+1 if i else None
            game=dict(format='T20',gender=group.split('/')[1],date=g['day'],origin='Live',scope=g['scope'],venue=g['ground'],competition=g['competition'],team=s[0],target=target,number=i+1)
            runs=lost=legal=0
            for n,v in enumerate(bb,1):
                runs+=v['runs'];lost+=v['wicket'];legal+=v['legal']
                if not v['legal'] or legal%10 or n>=len(bb) or legal>=120 or lost>=10:continue
                left=120-legal;need=(target-runs) if i else 0
                if i and need<=3:continue
                x=resource(left,need,10-lost)
                z=(1.,left/60,need/80,(10-lost)/5,math.sqrt(left*(10-lost))/12,runs/(legal+6),min(2,need/left),min(2,need/left)*left/80)
                base=hz.forecast(game,bb[:n])['horizons'] if check else {}
                yield (g['game'],g['scope'],legal,i,x,z,int(i and s[1]>=target),s[1]-runs,runs,need,base)
def metrics(values):
    d=co.defaultdict(list);by=co.defaultdict(list)
    for k,y,a,b,p,c in values:
        by[k].append((a-y)**2-(b-y)**2)
        for name,v in zip(('champion','surface','prior','withoutWickets'),(a,b,p,c)):
            d[name].append((v,y))
    if not by:return {}
    out=dict(matches=len(by),n=len(values),events=sum(t[1]for t in values))
    for name,pairs in d.items():
        bins=co.defaultdict(list)
        for p,y in pairs:bins[min(9,int(10*p))].append(p-y)
        out[name]=dict(brier=st.mean((p-y)**2 for p,y in pairs),
            loss=st.mean(-math.log(max(1e-12,p if y else 1-p)) for p,y in pairs),
            ece=sum(abs(sum(v)) for v in bins.values())/len(pairs))
    rng=random.Random(2078);blocks=[(sum(v),len(v))for v in by.values()]
    sims=[]
    for _ in range(500):
        z=rng.choices(blocks,k=len(blocks));sims.append(sum(v for v,n in z)/sum(n for v,n in z))
    out['brier_gain_95_match_cluster']=[sorted(sims)[i] for i in (12,487)]
    return out
def study(group,db,src,pin):
    train=list(rows(group,db,src,pin,'2023-12-31','2024-12-31',False))
    cal=list(rows(group,db,src,pin,'2024-12-31','2025-12-31',False))
    if min(len(train),len(cal))<500:return dict(held='low support')
    def calibrated(mask):
        beta=logfit([(r[4],r[6])for r in train],mask)
        center,scale=logfit([((1.,dot(r[4],beta)),r[6]) for r in cal])
        return [v*scale+(center if i==0 else 0) for i,v in enumerate(beta)]
    b=calibrated(());ablation=calibrated((3,5,6))
    run=runfit([(r[5],r[7])for r in train])
    prior=st.mean(y for k,y in {v[0]:v[6]for v in train}.items())
    data=co.defaultdict(list);scores=co.defaultdict(list)
    for k,scope,n,i,x,z,y,actual,score,need,h in rows(group,db,src,pin,'2025-12-31','2026-12-14',True):
        stage='early' if n<=36 else 'late' if n>=90 else 'middle'
        win=h.get('chase',{});f=h.get('innings',{})
        if i and win.get('status')=='Enabled' and win['spread']<=.25:
            for tag in ('all',stage,scope or 'Unknown'):
                data[tag].append((k,y,win['value'],sig(dot(x,b)),prior,sig(dot(x,ablation))))
        if f.get('status')=='Enabled' and f['value']>=score and f['spread']<=2*math.sqrt(120-n):
            for tag in ('all',stage):
                scores[('chase/' if i else 'first/')+tag].append((k,abs(actual+score-f['value']),abs(actual-min(need+5,max(0,dot(z,run)))) if i else None,f['low']<=actual+score<=f['high']))
    if not data['all']:raise ValueError('No matched evaluation prefixes')
    a=sig(dot(resource(28,90,1),b));d=sig(dot(resource(27,90,1),b));four=sig(dot(resource(27,86,1),b))
    assert d<=a and four>=d
    return dict(fit=len(train),cal=len(cal),fitMatches=len({v[0]for v in train}),calMatches=len({v[0]for v in cal}),
        model=dict(beta=b,ablation=ablation,runs=run),nearby=[a,d,four],
        chase={k:metrics(v) for k,v in data.items()},runs={k:dict(n=len(v),matches=len(set(x[0] for x in v)),
            mae=st.mean(x[1]for x in v),candidate=st.mean(x[2]for x in v)if v[0][2]!=None else None,
            coverage=st.mean(x[3]for x in v))for k,v in scores.items()})
def execute(dest):
    with closing(ar.connect(core.DATA,True)) as db,world.database() as src,make_data.database() as pin:
        out=dict(decision='Research only. Requires an untouched future sample and independent outcomes.',date='2026-12-14',version='continuous-resource-78')
        for group in ('T20/male','T20/female'):
            out[group]=study(group,db,src,pin)
            dest.write_text(json.dumps(out,indent=2))
            print(group,out[group].get('fit'),out[group].get('chase',{}).get('all'),flush=True)
if __name__=='__main__':
    import sys
    execute(Path(sys.argv[1]))
