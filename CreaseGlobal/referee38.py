"""Supplement to the locked replay. Disposable diagnostic models, never installed.
The original test block has been seen. Any promotion requires a later, untouched block.
"""
from collections import Counter,defaultdict
from contextlib import closing
import json,math,statistics
import pulse_audit38 as audit,pulse_model38 as model,pulse_archive38 as ar,pulse_runtime38 as rt
import core,archive29,world,engine_global as eg,inference42,evolution38 as evo

def enrich(db,rows):
    # Stream past data; do not load the world archive into the web worker.
    people=defaultdict(list);pairs=defaultdict(list);venues=defaultdict(list)
    games=iter(db.execute("""select available,packet from source join active using(id,sha)
        where ver=? and reason='' order by available,id""",(ar.REV,)))
    g=next(games,None);mid=None
    for r in rows:
        while g and g[0]<r['day']:
            v=archive29.unpack(g[1]);key=v['fmt']+'/'+v['gender']
            ref={k:v[k] for k in ('day','available','id','sha','revision')}
            for p,t in v['players'].items():
                a=people[key,p];a.append(dict(ref,players={p:t}))
                if len(a)>32:a.pop(0)
            if v['day']>='2017':
                for p,t in v['pairs'].items():
                    pairs[key,p].append(dict(ref,pairs={p:t}))
            if v['venue']:
                venues[key,v['venue'],v['competition']].append(v['stages'][0]['end'][0])
            g=next(games,None)
        if mid!=(r['game'],r['i']):
            mid=(r['game'],r['i']);m=world.replay(*mid)
            venue=db.execute("select packet from source join active using(id,sha) where id=? and ver=?",(mid[0],ar.REV)).fetchone()
            vid=archive29.unpack(venue[0])['venue']
        balls=m['balls'][:r['attempt']]
        assert ar.digest(balls)==r['prefix']
        k=r['group'];a,z,b=eg.next_pair(balls[-1],r['n'],eg.rules(m['format']))
        recent=[]
        for pid,bowls in [(a,False),(b,True),(z,False)]:
            recent+=evo.form(people[k,pid][::-1],pid,bowls)['vector']
        pair=evo.matchup(pairs[k,a+':'+b][::-1][:64],a,b,r['day']) if a and b else None
        totals=venues[k,vid,m['competition']][-30:] if vid else []
        avg=160 if r['fmt']=='T20' else 260
        r['extra']={'form':recent,'matchups':pair['vector'] if pair else [0]*4,
            'leagueVenue':[(sum(totals)-len(totals)*avg)/((len(totals)+10)*40)]}
        r['pairN']=pair['recent']['attempts'] if pair else 0
        if r['day']>='2026-09':
            result=inference42.prepare(balls,m['format'],m['target'],None,m['gender'],m['date'],m['competition'],m['venue'],m['team'],prospective=True)
            probs=result[0]['probs']
            assert abs(probs['wicket']-r['q'])<1e-10
            r['runsProb']=[probs[x] for x in eg.RUNS]
            assert abs(sum(r['runsProb'])-1)<1e-8

def cal(train,valid,arm):
    def sample(r):
        x=r['extra']
        return dict(r,profile=sum(x.values(),r['profile']) if arm=='extended' else x[arm])
    name='both+sense' if arm=='extended' else 'profiles'
    co=model.fit([sample(r) for r in train],name)
    def delta(r):return model.vote(sample(r),name,co)-r['q']
    d=[(delta(r),r['labels']['wicket']-r['q']) for r in valid]
    frac=max(0,min(1,sum(x*y for x,y in d)/(sum(x*x for x,y in d)+1e-10)))
    return lambda r:r['q']+frac*delta(r),frac

def bucket(r):return {0:0,1:1,2:2,3:3,4:4,6:5}.get(r['labels']['runs'],6)
def multi(rows):
    n=len(rows);err=log=den=hit=0;bins=defaultdict(list)
    for r in rows:
        p=r['runsProb'];y=bucket(r)
        err+=sum((x-(i==y))**2 for i,x in enumerate(p))
        log-=math.log(max(1e-12,p[y]))
        den+=sum((x-(i==y))**2 for i,x in enumerate(r['runsBase']))
        hit+=p.index(max(p))==y
        bins[int(max(p)*10)].append((max(p),int(p.index(max(p))==y)))
    return dict(n=n,brier=err/n,logLoss=log/n,top=hit/n,baseline=den/n,skill=1-err/den,
        topECE=sum(abs(sum(p-y for p,y in v)) for v in bins.values())/n)
def compare(rows):
    base=audit.metric([(r['base'],r['labels']['wicket']) for r in rows])
    scores={}
    for k in rows[0]['pred']:
        x=audit.metric([(r['pred'][k],r['labels']['wicket']) for r in rows])
        x.pop('bins');x['skill']=1-x['brier']/base['brier'] if base['brier'] else None
        if k!='champion':x['delta95']=audit.boot(rows,k,'champion')
        scores[k]=x
    windows={k:audit.score([r['est'][k]+[r['labels'][k][0]] for r in rows if k in r['est']])
             for k in ['current','next','2','3','5','innings']}
    return dict(matches=len(set(r['game'] for r in rows)),n=len(rows),baseline=base['brier'],binary=scores,
        runDistribution=multi(rows),windows=windows,recentPairs=sum(bool(r['pairN']) for r in rows))
def run(folder):
    if (core.DATA/'server35.flag').exists():raise ValueError('Laptop only')
    artifact=rt.read('model');rev=rt.read('audit')['origins']['revision']
    with closing(ar.open_db(folder)) as db:
        rows=[r for x, in db.execute('select packet from snapshots where ver=? order by id',(rev,)) for r in archive29.unpack(x)['rows']]
        rows.sort(key=lambda r:(r['day'],r['game'],r['i'],r['attempt']))
        enrich(db,rows)
    train=[r for r in rows if r['available']<'2026-07'];valid=[r for r in rows if '2026-07'<=r['day'] and r['available']<'2026-09']
    test=[r for r in rows if '2026-09'<=r['day']<'2027-01']
    scales={}
    for fmt in ['T20','ODI']:
        tr=[r for r in train if r['fmt']==fmt];va=[r for r in valid if r['fmt']==fmt]
        fn={};scales[fmt]={}
        for arm in ['form','matchups','leagueVenue','extended']:
            fn[arm],scales[fmt][arm]=cal(tr,va,arm)
        for div in set(r['group'] for r in tr):
            group=[r for r in tr if r['group']==div]
            rate=sum(r['labels']['wicket'] for r in group)/len(group)
            counts=Counter(map(bucket,group));pi=[counts[k]/len(group) for k in range(7)]
            for r in test:
                if r['group']!=div:continue
                r['base']=rate;r['runsBase']=pi
                r['pred']=model.predict(r,artifact['model'][fmt])
                r['pred'].update(zip(['Gradient','Bayesian','Sequential','Bootstrap','Context','Sixth'],r['votes']+[r['sense']]))
                r['pred'].update({k:f(r) for k,f in fn.items()})
    segments={}
    for key in ('group','fmt','competition'):
        for v in set(r[key] for r in test):
            segments[key+'/'+str(v)]=compare([r for r in test if r[key]==v])
    return dict(version=artifact['version'],split=[len(train),len(valid),len(test)],scales=scales,
        limits='Diagnostic only. Prior pairs since 2017. Training prevalence by division. Only joint engine has run probabilities.',
        full=compare(test),segments=segments)
