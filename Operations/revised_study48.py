"""Laptop audit of revised T20 chase scenarios. No production import or model promotion."""
from collections import Counter,defaultdict
import sys,os,math,random,json,statistics
from pathlib import Path
sys.path.insert(0,os.getcwd())
import world,situation_state,chase48
def data():
    with world.database() as db:
        rows=db.execute("""select id,date from games where format='T20' and gender='male'
            and reason in ('Revised target','Modified conditions') order by date,id""").fetchall()
    for k,day in rows:
        try:obj=world.raw(k)
        except (KeyError,FileNotFoundError,ValueError):continue
        inn=obj['innings']
        if len(inn)!=2 or obj['info']['outcome'].get('method') not in ('D/L','DLS'):continue
        chase=inn[1]
        target=chase.get('target') or {}
        goal=chase48.positive(target.get('runs'))
        n=situation_state.overs(target.get('overs'))
        if not goal or not n or n>120:continue
        events=[]
        for o in chase['overs']:
            for b in o['deliveries']:
                ex=b.get('extras',{})
                wickets=sum(w['kind'] not in ('retired hurt','retired not out') for w in b.get('wickets',[]))
                events.append((b['runs']['total'],not ('noballs' in ex or 'wides' in ex),bool(wickets)))
        if sum(e[1] for e in events)>n or any(r>30 for r,_,_ in events):continue
        yield day,k,goal,n,events
def cases(game):
    _,_,need,left,balls=game
    lost=0
    for i,b in enumerate(balls):
        if left<1 or need<=0 or lost>=10:break
        yield i,need,left,lost,b
        need-=b[0];left-=b[1];lost+=b[2]
def key(need,left,lost):
    return (int(need*6>left*9),int(left<=30),int(lost>=5))
def category(b):return b[0] if b[0] in (0,1,2,3,4,6) else 5
def features(samples):
    hist=Counter(samples);n=len(samples)
    return [(sum(a for b,a in hist.items() if category(b)==j)+.5)/(n+3.5) for j in range(7)],(sum(b[2]*a for b,a in hist.items())+.5)/(n+1)
def calc(p,b):
    bins,w=p;v=b[2];j=category(b)
    return [(w-v)**2,-math.log(w if v else 1-w),sum((x-(j==k))**2 for k,x in enumerate(bins)),-math.log(bins[j]),w,int(v)]
def run():
    games=list(data());days=sorted(set(g[0] for g in games))
    cuts=[days[int(len(days)*s)] for s in (.6,.75,.85)]
    fit,cal,select,test=[[g for g in games if a<=g[0]<b]for a,b in zip(['']+cuts,cuts+['9999'])]
    bins=defaultdict(list);flat=[]
    for g in fit:
        for _,runs,n,w,b in cases(g):bins[key(runs,n,w)].append(b);flat.append(b)
    base=features(flat);table={k:features(v)for k,v in bins.items() if len(v)>=80}
    def state(r,n,w):return table.get(key(r,n,w),base)
    def adjust(p,t):
        x,q=p;return x,1/(1+math.exp(-(math.log(q/(1-q))+t)))
    crows=[(state(r,n,w),b) for g in cal for _,r,n,w,b in cases(g)]
    delta=min([d/50 for d in range(-20,21)],key=lambda t:sum(calc(adjust(p,t),b)[1] for p,b in crows))
    def exam(group,eval_sim=False):
        metrics=[[],[]];per=[];paths=[[],[]]
        for g in group:
            local=[];seen=False
            for i,r,n,w,b in cases(g):
                old=calc(base,b);new=calc(adjust(state(r,n,w),delta),b)
                metrics[0].append(old);metrics[1].append(new);local.append(new[0]-old[0])
                if eval_sim and not seen and n>=6 and n<=g[3]//2:
                    obs=cnt=0
                    for sid in g[4][i:]:
                        obs+=sid[0];cnt+=sid[1]
                        if cnt==6:break
                    if cnt<6:continue
                    seen=True
                    for z in range(2):
                        rng=random.Random(g[1])
                        def draw(a,b,c):
                            bucket=key(a,b,c)
                            return rng.choice(bins[bucket] if z and bucket in table else flat)
                        xs,_,_=chase48.simulate(r,n,w,6,draw,500)
                        paths[z].append((abs(statistics.mean(xs)-obs),int(xs[49]<=obs<=xs[449])))
            if local:per.append((sum(local),len(local)))
        def report(x):
            b,l,m,ml,p,y=map(statistics.mean,zip(*x))
            return dict(wicketBrier=b,wicketLog=l,runBrier=m,runLog=ml,meanPrediction=p,eventRate=y,calibrationBias=p-y)
        rnd=random.Random(38);sample=[]
        for _ in range(1000):
            d,n=map(sum,zip(*rnd.choices(per,k=len(per))))
            sample.append(d/n)
        sample.sort()
        return dict(games=len(per),attempts=len(metrics[0]),base=report(metrics[0]),pressure=report(metrics[1]),paired95=[sample[24],sample[974]],
                    sixBall=[dict(n=len(p),mae=statistics.mean(a for a,b in p),coverage80=statistics.mean(b for a,b in p))for p in paths if p])
    result=dict(scope='Cricsheet men T20 D/L. Final target available only retrospectively, no revision clock. Counterfactual, zero production weight. Historical samples may overlap earlier research.',
                cutoff=cuts,groups=[len(g) for g in (fit,cal,select,test)],fit=len(flat),calibration=len(crows),intercept=delta,
                selection=exam(select),later=exam(test,True),decision='Do not promote. Missing target effective times.',
                scoring='Binary team wicket and sum over seven exhaustive team run bins per attempt. Log losses in nats. Match bootstrap. One six-legal-ball window per match near halfway, complete windows only.')
    return result
if __name__=='__main__':
    if Path('private/server35.flag').exists() or os.environ.get('CREASE_OFFLINE')!='1':raise SystemExit('Offline laptop only')
    print(json.dumps(run(),indent=2))
