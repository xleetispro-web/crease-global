"""Independent scorebook for existing authorized horizon models. No fitted parameters."""
import time,math,statistics,hashlib,json
from collections import Counter,defaultdict
from contextlib import closing
import core,world,horizons as hz,engine_global as eg,over_forecast as of,oversight,review17,match_forecast
import features29 as f,archive29 as ar
RUNS=('current','current_total','next','2','3','5','6','10','12','15','innings')
def actual(prefix,after,unit):
    # Settle by consuming attempts. Wides/no-balls add runs without using a legal slot.
    legal=sum(int(a['legal']) for a in prefix)
    score=sum(a['runs'] for a in prefix);bank=0;k=0
    for a in prefix:
        k+=a['legal'];bank=0 if a['legal'] and k%unit==0 else bank+a['runs']
    left=unit-legal%unit;changes=[0];total=0
    for a in after:
        total+=a['runs']
        if a['legal']:changes.append(total)
    def at(n):return changes[n] if n<len(changes) else total
    return dict(current=at(left),current_total=bank+at(left),next=at(left+unit)-at(left),innings=score+total,
        **{k:at(int(k)*unit) for k in RUNS if k.isdigit()})
def issue(m,prefix):
    # Same fitted delivery, horizon and guard functions. Omit unrelated Monte Carlo display paths.
    t=eg.prepare(prefix,m['format'],m['target'],None,*[m[z] for z in ('gender','date','competition','venue','team')])
    if not isinstance(t,tuple):return {}
    p=t[0];p['clock']=oversight.clock(prefix);p['expanded']=hz.forecast(m,prefix)
    if m['target'] is None:p['match']=match_forecast.forecast(m,prefix)
    oversight.inspect(p,m,prefix)
    extra=of.forecast(m,prefix,p);review17.guard_chase(m,p,extra,dict(banked=t[1][4]),dict(mix={}))
    out={}
    for block in (p['expanded'],extra):
        for key,v in block['horizons'].items():
            if v['status']!='Enabled':continue
            if key in RUNS:out[key]=[v['value'],v.get('low'),v.get('high')]
            elif key in ('ball','chase'):out[key]=v['value']
    win=p.get('match') or {}
    if win.get('status')=='Enabled':out['match']={win['team1']:win['win1'],win['team2']:win['win2'],'tie':win['tie']}
    return out
def check(m,prefix,out):
    complete,_=review17.run(m,prefix,False,{})
    if not complete:return not out
    expected={k:r['value'] for b in (complete[0]['expanded'],complete[1]) for k,r in b['horizons'].items()
              if r['status']=='Enabled' and k in RUNS}
    return expected=={k:r[0] for k,r in out.items() if k in RUNS}
def evaluate(game,season,verify=False):
    rows=[];checks=0;attempts=0
    for inning in (1,2):
        m=world.replay(game,inning);m['indexed']=True
        balls=m.pop('balls');attempts+=len(balls)
        limit,u,*_=hz.rules(m['format']);seen=set();n=0
        for j,ball in enumerate(balls):
            # Single fixed positions at start, 25%, 50%, 75% of scheduled legal balls.
            label={0:'Start',limit//4:'Quarter',limit//2:'Half',3*limit//4:'Three quarters'}.get(n)
            if n in seen:label=None
            seen.add(n);n+=ball['legal']
            if not (season or label):continue
            prefix=balls[:j];out=issue(m,prefix)
            if verify and (j==13 if season else label=='Half'):
                if not check(m,prefix,out):raise ValueError('Full path mismatch '+game+' '+str(j))
                checks+=1
            y=actual(prefix,balls[j:],u)
            q={}
            for k,v in out.items():
                if k in RUNS:
                    value,lo,hi=v
                    if not math.isfinite(value):raise ValueError('Unbounded')
                    q[k]=[value,y[k],lo,hi]
                elif k=='chase':q[k]=[v,int(y['innings']>=m['target'])]
                elif k=='ball':
                    r=str(ball['runs']);q[k]=[v,r if r in v else 'other']
                elif k=='match':
                    win=world.game(game)['result']
                    if win in v:q[k]=[v,win]
            rows.append([inning,j,label,q])
    return dict(rows=rows,attempts=attempts,checks=checks)
def run(data):
    begin=time.time();root=data/'windows30';root.mkdir(exist_ok=True)
    with closing(ar.connect(data,True)) as db:
        for g, in db.execute("select distinct cohort from models where fold='2025-12-31' order by cohort"):
            if g not in eg.models():continue
            ids=list(db.execute("select game,competition,attempts,day,sha from audited where cohort=? and day>='2026-01-01' and excluded='' order by day,game",(g,)))
            for j,(game,competition,n,day,h) in enumerate(ids):
                p=root/(game+'.bin')
                if p.exists():continue
                w=competition==f.WPL
                out=evaluate(game,w,w or j==0)
                if out['attempts']!=n or w and len(out['rows'])!=n:raise ValueError('Scorecard mismatch')
                out.update(group=g,day=day,source=h,wpl=w,game=game)
                tmp=p.with_suffix('.tmp');tmp.write_bytes(ar.pack(out));tmp.replace(p)
            print(g,len(ids),round(time.time()-begin,1),flush=True)
def summarize(rows):
    n=len(rows)
    if not n:return {}
    err=[x-y for x,y,*_ in rows]
    bands=[int(lo<=y<=hi) for x,y,lo,hi in rows if lo is not None and hi is not None]
    return dict(n=n,mae=statistics.fmean(map(abs,err)),bias=statistics.fmean(err),rmse=math.sqrt(statistics.fmean(x*x for x in err)),
        within5=statistics.fmean(abs(x)<=5 for x in err),bands=len(bands),coverage=statistics.fmean(bands) if bands else None)
def distribution(rows):
    if not rows:return {}
    loss=log=hit=0;bins=[[0,0.] for _ in range(20)]
    for values,y in rows:
        if not isinstance(values,dict):values={1:values,0:1-values}
        if not math.isclose(sum(values.values()),1,abs_tol=1e-7) or y not in values:raise ValueError('Distribution')
        best=max(values,key=values.get);hit+=best==y
        loss+=sum((v-int(k==y))**2 for k,v in values.items())/(2 if len(values)==2 else 1)
        log-=math.log(max(values[y],1e-12))
        b=bins[min(19,int(values[best]*20))];b[0]+=1;b[1]+=values[best]-(best==y)
    n=len(rows)
    return dict(n=n,brier=loss/n,hit=hit/n,logloss=log/n,ece=sum(abs(z) for _,z in bins)/n)
def totals(data):
    pools=defaultdict(lambda:defaultdict(list));games=[];checks=0;hits=0;after=0
    for file in sorted((data/'windows30').glob('*.bin')):
        doc=ar.unpack(file.read_bytes());g=doc['group'];checks+=doc['checks'];hits+=1
        late=doc['day']>hz.THROUGH
        if late:after+=1
        for i,j,label,q in doc['rows']:
            names=[]
            if doc['wpl']:names.extend(['WPL','wpl/'+doc['game']])
            if label:names.extend(['All',g,'Innings '+str(i),'First '+label if i==1 else 'Chase '+label,label,'After' if late else 'Retrospective'])
            for name in names:
                pool=pools[name];pool['positions'].append(1)
                for k,v in q.items():pool[k].append(v)
        if doc['wpl']:games.append(doc['game'])
    out={}
    for name,pool in pools.items():
        out[name]=dict(positions=len(pool['positions']),**{k:(summarize if k in RUNS else distribution)(v) for k,v in pool.items() if k!='positions'})
    return dict(matches=hits,after=after,checks=checks,games=games,groups=out)
