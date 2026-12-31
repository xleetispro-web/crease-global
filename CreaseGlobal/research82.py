"""Offline, deterministic historical ablations. Never invoked by a public request."""
from collections import defaultdict,Counter
from contextlib import closing
import math,time,random,hashlib
import history82 as h
import features29 as f,engine_rules as er,engine_global as eg,archive29,six29
SPLIT=('2026-01-01','2026-05-01','2026-07-01','2026-12-01')
ARMS={'recent form':(0,1),'direct matchup':(2,),'ground and competition':(3,4),'combined':(0,1,2,3,4)}
def offset(y,n):
    # Centered at an empirical reference from the fitted model later.
    return (y,n)
def inputs(c,links,game):
    day=game['day'];fmt=game['fmt'];scope=game['scope'];gender=game['gender']
    def prior(where,what,args):
        return c.execute(f"""select {what} from fixture f {where} where f.fmt=? and f.gender=? and f.scope=?
           and f.detail='indexed' and f.finish<? and f.available<? and """+args[0],(fmt,gender,scope,day,day,*args[1:]))
    profiles={}
    people=[x[0] for x in c.execute('select pid from line where id=?',(game['id'],))]
    for pid in people:
        window=list(prior('join line l using(id)','l.outs,l.b,l.w,l.legal',('l.pid=? and f.day>=? order by f.day desc,f.id desc limit 20',pid,h.ago(day,2))))
        if window:
            a,b,w,n=map(sum,zip(*window));profiles[pid]=((a,b),(w,n))
    pairs={}
    for a in people:
        for z,y,n in links.execute("""select bowl,sum(outs),sum(legal) from pair join game using(id) where bat=?
         and fmt=? and scope=? and gender=? and available<? and day<? and hold='' group by bowl""",(a,fmt,scope,gender,day,day)):
            if z in profiles:pairs[a,z]=(y,n)
    env=[]
    for field in ('site','competition'):
        q=prior('join period p using(id)','sum(p.wickets),sum(p.legal)',(f'f.{field}=? and f.hold="" and f.day>=? and p.tiebreak=0 and p.revised=0',game[field],h.ago(day,2))).fetchone()
        env.append(tuple(q) if q[1] and game[field] else (0,0))
    return profiles,pairs,env
def features(history,bat,bowl,base):
    profiles,pairs,env=history;empty=((0,0),(0,0))
    stats=[profiles.get(bat,empty)[0],profiles.get(bowl,empty)[1],pairs.get((bat,bowl),(0,0)),*env]
    return tuple((y-base*n)/(base*(n+size)) for (y,n),size in zip(stats,[60,60,20,600,600]))
def cases(game,doc,model,method,six,history):
    # Fixed pre-event state, unknown new striker/bowler are left unknown.
    parts=list(f.events(doc))
    if len(parts)!=2:return
    for i,(summary,balls,gap) in enumerate(parts,1):
        target=parts[0][0][1]+1 if i==2 else None
        s=f.State(game['fmt'],i,target);s.seq='---'
        context=er.context_keys(game['ground'],summary[0],game['competition'])
        ctx=six29.context(game['ground'],game['competition'],summary[0],i,doc['info'].get('toss',{}).get('winner'))
        cfg=s.cfg
        for j,b in enumerate(balls):
            b['extras']=b['runs']-b['bat'];b['wicket']=bool(b['wicket'])
            if j and not s.free:
                obs=er.features(cfg,s.n,s.score,s.lost,s.target,s.seq[-2:],s.free)
                pair=er.next_pair(balls[j-1],s.n,cfg)
                votes=er.predict(model,obs,context,pair)
                ens=er.aggregate(model,votes)
                pred={'ensemble':ens,'boost':votes[0]}[method]
                if max(votes)-min(votes)>.15 or (target and target-s.score<=6):
                    s.update(b);continue
                # Confirm the production selector against the first comparable prefix.
                if j==1:
                    q=eg.prepare(balls[:j],game['fmt'],target,None,game['gender'],game['day'],game['competition'],game['ground'],summary[0],prospective=True)
                    if isinstance(q,tuple):assert abs(q[0]['probs']['wicket']-pred)<1e-8
                x=features(history,pair[0],pair[2],model['rate'])
                votes6=six29.adjust(six29.raw(six,s.features(),s,ctx)[0],six['coeff'])
                yield int(bool(b['wicket'])),pred,x,(*votes,votes6[5],ens)
            s.update(b)
def fit(rows,cols):
    # Single predeclared ridge-regularized Newton step with champion logit as offset.
    dim=len(cols);hess=[[float(2*(a==b)) for b in cols]+[0.] for a in cols]
    for y,p,x,_ in rows:
        for i,a in enumerate(cols):
            hess[i][-1]+=x[a]*(y-p)
            for j,b in enumerate(cols):hess[i][j]+=p*(1-p)*x[a]*x[b]
    for i in range(dim):
        q=hess[i][i];hess[i]=[v/q for v in hess[i]]
        for j in range(dim):
            if j!=i:hess[j]=[v-hess[j][i]*w for v,w in zip(hess[j],hess[i])]
    return dict(zip(cols,[row[-1] for row in hess]))
def score(rows,coeff,scale=1):
    return [er.sigmoid(er.logit(p)+scale*sum(v*x[k]for k,v in coeff.items())) for _,p,x,_ in rows]
def losses(rows,pred):
    hits=defaultdict(lambda:[0,0,0]);brier=loss=0.
    for (y,_,__,___),p in zip(rows,pred,strict=True):
        brier+=(p-y)**2;loss-=math.log(max(1e-12,p if y else 1-p))
        z=hits[min(int(p*50),49)];z[0]+=1;z[1]+=p;z[2]+=y
    n=len(rows)
    return dict(n=n,brier=brier/n,logloss=loss/n,ece2pp=sum(abs(z[1]-z[2])for z in hits.values())/n,bias=sum(z[1]-z[2]for z in hits.values())/n)
def ci(rows,pred,groups):
    keys=list(groups);randomizer=random.Random(82);deltas=[]
    for v in range(500):
        length=delta=0
        for slot in keys:
            n,d=randomizer.choice(keys);length+=n;delta+=d
        deltas.append(delta/length)
    deltas.sort()
    return [deltas[12],deltas[487]]
def measure(test,groups,pred):
    vals=losses(test,pred)
    sums=[];i=0
    for count in groups:
        d=0
        for j in range(i,i+count):
            y,p,*_=test[j];d+=(pred[j]-y)**2-(p-y)**2
        i+=count;sums.append((count,d))
    assert i==len(test)
    vals.update(delta95=ci(test,pred,sums))
    return vals

def run(root,group):
    fmt,gender=group.split('/')
    model=eg.models()[group];method=eg.review_wickets()[group]['method']
    tr=[];va=[];test=[];sizes=[];sources=[];attempts=0
    with closing(h.open_index(h.path(root))) as c,closing(h.open_index(root.parent/'MatchPulse/ProfileIndex53/evidence.sqlite')) as mx,closing(h.open_index(root/'private/library.db')) as lib,closing(h.open_index(root/'deliveries.sqlite')) as raw,closing(h.open_index(root/'private/six29.db'))as sixdb:
        v=sixdb.execute("select version,data from models where cohort=? and fold<? order by fold desc limit 1",(group,SPLIT[0])).fetchone()
        six=archive29.unpack(v[1]);assert six['through']<SPLIT[0]
        for db in (c,mx,lib,raw):db.execute('begin')
        ids=[[],[],[]];dropped=Counter()
        for g in c.execute('select * from fixture where fmt=? and gender=? and day>=? and finish<? order by day,id',(fmt,gender,SPLIT[0],SPLIT[-1])):
            k=g['id'];i=0 if g['day']<SPLIT[1] else 1 if g['day']<SPLIT[2] else 2
            if g['hold'] or g['detail']!='indexed' or g['available']>=SPLIT[i+1] or g['finish']>=SPLIT[i+1]:
                dropped[g['hold'] or 'incomplete or date crossing']+=1;continue
            sha,doc=archive29.source(lib,raw,k)
            if sha!=g['hash']:dropped['superseded']+=1;continue
            hist=inputs(c,mx,g)
            rows=list(cases(g,doc,model,method,six,hist))
            if not rows:dropped['no eligible states']+=1;continue
            ids[i].append(k);(tr,va,test)[i].extend(rows)
            if i==2:sizes.append(len(rows));attempts+=g['attempts']
        assert len(set(sum(ids,[])))==sum(map(len,ids))
    val={};preds={'champion':[p for y,p,x,z in test]}
    for name,cols in ARMS.items():
        coeff=fit(tr,cols)
        trials=[(losses(va,score(va,coeff,m))['logloss'],m)for m in (0,.5,1)]
        val[name]=dict(coefficients=coeff,logloss=trials,chosen=min(trials)[1])
        preds[name]=score(test,coeff)
        if name=='combined':preds['validation-selected combined']=score(test,coeff,min(trials)[1])
    for j,name in enumerate((*f.NAMES,'stack')):
        preds[name]=[z[j]for y,p,x,z in test]
    return dict(group=group,method=method,weights=model['weights'],sixVersion=v[0],through=six['through'],
      matches=list(map(len,ids)),excludedMatches=dropped,attempts=attempts,omitted=attempts-len(test),states=list(map(len,(tr,va,test))),
      validation=val,results={name:measure(test,sizes,pred) for name,pred in preds.items()},
      support=[sum(x[i]!=0 for y,p,x,_ in test) for i in range(5)],idsHash=hashlib.sha256(repr(ids).encode()).hexdigest(),
      scope='Historical next-attempt wicket. No opening, free hit, final six runs or raw spread over 0.15. Existing retrospective archive. Intervals resample matches. No prospective accuracy or promotion.')
