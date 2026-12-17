"""Independent per-delivery archive alignment and paired incumbent comparison. No network."""
from contextlib import closing
import json,math,statistics,collections,hashlib,time
import world,core,engine_global as eg,archive29 as ar,features29 as f,six29,train29 as train
def compare(data):
    with closing(ar.connect(data)) as db:
        raw=list(db.execute("select game,version,score from league order by game"))
        expected={k:count for k,count in db.execute("select game,attempts from audited where competition=? and day like '2026-%'",(f.WPL,))}
        if not raw or expected.keys()!={r[0] for r in raw}:return {}
        results=[];pairs=[];vers={v for _,v,_ in raw}
        if len(vers)!=1:raise ValueError('Ambiguous frozen season')
        version=vers.pop()
        prior=ar.read(db,'season')
        if prior and prior['version']==version:return prior
        timings=[];vectors=0;matches=[];buckets=collections.defaultdict(list)
        stages=collections.defaultdict(lambda:[0]*6)
        batters=collections.defaultdict(lambda:[0]*4);bowlers=collections.defaultdict(lambda:[0]*4)
        for key,ver,blob in raw:
            entry=ar.unpack(blob)
            assert len(entry['receipts'])==expected[key]
            info=world.raw(key)['info']
            game=[];missing=0;held=0;attempts=0
            for inn in (1,2):
                m=world.replay(key,inn);balls=m.pop('balls')
                receipt=[r for r in entry['receipts'] if r[0]==inn]
                assert len(balls)==len(receipt)
                for j,(ball,row) in enumerate(zip(balls,receipt,strict=True)):
                    attempts+=1
                    if row[1]!=j+1 or row[2]!=ball['runs'] or row[3]!=int(ball['wicket']):raise ValueError('Outcome mismatch')
                    actual=stages[ball['phase']]
                    for h,u in enumerate([1,ball['legal'],ball['runs'],ball['wicket'],ball['runs']==0,ball['extras']]):actual[h]+=u
                    a=batters[ball['batter']];a[0]+=ball['bat'];a[1]+=int(not ball['wide']);a[2]+=int(ball['bat'] in (4,6) and not ball['non_boundary']);a[3]+=int(ball['runs']==0)
                    b=bowlers[ball['bowler']];b[0]+=int(ball['legal']);b[1]+=ball['bat']+ball['wide']+ball['noball']
                    b[2]+=int(ball['dismissal'] in ('bowled','caught','caught and bowled','lbw','stumped','hit wicket'));b[3]+=int(ball['runs']==0)
                    if row[4] is None:held+=1;continue
                    pred=row[4]
                    if any(not 0<=p<=1 for p in pred) or not math.isclose(sum(row[5]),1.):raise ValueError('Invalid vector')
                    vectors+=1
                    if j in (0,13,47,90):
                        t=time.perf_counter();doc=six29.forecast(m,balls[:j],'audit',False)
                        timings.append((time.perf_counter()-t)*1000)
                        if not doc or not all(math.isclose(x,y,abs_tol=1e-10) for x,y in zip(doc['probabilities']+[doc['blend']],pred[:7],strict=True)):raise ValueError('Inference difference')
                    t=eg.prepare(balls[:j],m['format'],m['target'],None,*[m[z] for z in ('gender','date','competition','venue','team')],prospective=True)
                    if not isinstance(t,tuple):missing+=1;continue
                    record=([t[0]['probs']['wicket'],*[x['wicket'] for x in t[0]['engines']],*pred],row[3])
                    game.append(record);buckets[entry['date']].append(record)
            pairs.extend(game)
            def error(index):return statistics.mean((r[index]-y)**2 for r,y in game) if game else None
            matches.append(dict(id=key,day=entry['date'],venue=entry['ground'],teams=entry['teams'],totals=entry['score'],attempts=attempts,
              paired=len(game),free=held,withheld=missing,old=error(0),combined=error(12),sixth=error(11),winner=info['outcome'].get('winner'),toss=info['toss']))
        names=['Incumbent',*['Original '+n for n in eg.NAMES],*train.LABELS]
        scores={}
        for i,name in enumerate(names):
            ps=[(x[i],y) for x,y in pairs]
            loss=statistics.fmean(v*v+y*(1-2*v) for v,y in ps)
            ll=-statistics.fmean(math.log(max(1e-12,v if y else 1-v)) for v,y in ps)
            bins=collections.Counter()
            for v,y in ps:bins[min(9,int(10*v))]+=v-y
            scores[name]=dict(n=len(ps),brier=loss,logloss=ll,ece=sum(abs(a) for a in bins.values())/len(ps),
                hit=statistics.fmean((v>=.5)==bool(y) for v,y in ps))
        changes=[(sum((r[12]-y)**2-(r[0]-y)**2 for r,y in cases),len(cases)) for cases in buckets.values()]
        timings.sort()
        z=dict(at=time.time(),season='WPL 2026',version=version,matches=matches,attempts=sum(expected.values()),vectors=vectors,n=len(pairs),
            intervals=train.cluster(changes),scores=scores,phase=stages,bats=sorted(batters.items(),key=lambda x:-x[1][0])[:12],
            bowling=sorted(bowlers.items(),key=lambda x:-x[1][2])[:12],calls=len(timings),median=statistics.median(timings),
            p95=timings[int(.95*len(timings))],maximum=timings[-1])
        with db:ar.save(db,'season',z)
        return z
if __name__=='__main__':
    z=compare(core.DATA)
    print(z['attempts'],z['n'],z['intervals'],z['scores']['Incumbent'],z['scores']['Combined'])
